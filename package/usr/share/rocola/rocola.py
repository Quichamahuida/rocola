#!/usr/bin/python3
"""Rocola: reproductor de musica para Linux.

Licencia GPL-3.0-or-later.
"""
import json
import os
import random
import re
import signal
import socket
import sys
import threading
import time
import traceback
import urllib.parse

import gi
gi.require_version('Gtk', '4.0')
gi.require_version('Gdk', '4.0')
gi.require_version('WebKit', '6.0')
from gi.repository import Gdk, Gio, GLib, Gtk, WebKit  # noqa: E402

AQUI = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, AQUI)
import idioma  # noqa: E402
from biblioteca import Biblioteca  # noqa: E402
from idioma import T  # noqa: E402
from mpris import Mpris  # noqa: E402
from sonido import Sonido  # noqa: E402

APP = 'io.github.quichamahuida.Rocola'
VERSION = '2.1.1'
DATOS = os.path.join(GLib.get_user_data_dir(), 'rocola')
CACHE = os.path.join(GLib.get_user_cache_dir(), 'rocola')
MIME = {'.html': 'text/html', '.css': 'text/css', '.js': 'text/javascript', '.woff2': 'font/woff2', '.svg': 'image/svg+xml', '.png': 'image/png'}
INICIAL = {'carpetas': [], 'idioma': 'auto', 'vol': 70, 'eq': 'Plano',
           'ajustes': {'Plano': [0] * 10, 'Graves': [5, 4, 3, 1, 0, 0, 0, 0, 0, 0], 'Voces': [-2, -1, 0, 1, 2, 3, 3, 2, 0, -1],
                       'Noche': [-4, -3, -1, 0, 1, 1, 1, 0, -1, -2]},
           'fav': [], 'listas': [], 'correcciones': {}, 'cola': [], 'idx': -1, 'azar': False,
           'repetir': 'no', 'modo': 'Lista', 'ancho': 1060, 'alto': 680, 'zoom': 0.82, 'forma': 3}


def registro(*a):
    try:
        with open(os.path.join(DATOS, 'registro.txt'), 'a', encoding='utf-8') as f:
            print(time.strftime('%Y-%m-%d %H:%M:%S'), *a, file=f)
    except OSError:
        pass


def traer_anteriores():
    """Rocola se llamo antes Jules y Needle: si hay datos de esas versiones y ninguno de esta, los toma con sus copias y favoritas."""
    for nuevo in (DATOS, CACHE):
        for nombre in ('jules-player', 'needle'):
            viejo = os.path.join(os.path.dirname(nuevo), nombre)
            if os.path.isdir(viejo) and not os.path.exists(nuevo):
                try:
                    os.rename(viejo, nuevo)
                except OSError:
                    pass


def servidor_de(carpeta):
    """Equipo que comparte la carpeta (segun los montajes), o None si es una carpeta local."""
    for fuente in ('/proc/mounts', '/etc/fstab'):
        try:
            with open(fuente, encoding='utf-8', errors='replace') as f:
                for ln in f:
                    p = ln.split()
                    if len(p) > 2 and not ln.lstrip().startswith('#') and p[2] in ('cifs', 'smb3', 'nfs', 'nfs4'):
                        punto = p[1].replace('\\040', ' ').rstrip('/')
                        if carpeta == punto or carpeta.startswith(punto + '/'):
                            m = re.match(r'//([^/]+)/', p[0])
                            return (m.group(1), 445) if m else (p[0].split(':')[0], 2049)
        except OSError:
            pass
    return None


class Rocola(Gtk.Application):
    def __init__(self):
        super().__init__(application_id=APP)
        traer_anteriores()
        os.makedirs(DATOS, exist_ok=True)
        self.ruta_estado = os.path.join(DATOS, 'ajustes.json')
        self.e = json.loads(json.dumps(INICIAL))
        try:
            with open(self.ruta_estado, encoding='utf-8') as f:
                g = json.load(f)
            if 'carpetas' not in g:      # viene de Needle: una sola carpeta, en español
                g['carpetas'] = [{'id': '', 'r': g.pop('carpeta', '/mnt/musica'), 'local': False}]
                g['idioma'] = 'es'
            g['ajustes'] = {**self.e['ajustes'], **g.get('ajustes', {})}
            if g.get('forma', 1) < 2 or 'zoom' not in g:
                g.update({k: INICIAL[k] for k in ('ancho', 'alto', 'zoom')})
            self.e.update(g)
            self.e['forma'] = 3
            self._pend_guardar = 0
            self._guardar_ya()
            if self.e['eq'] not in self.e['ajustes']:
                self.e['eq'] = 'Plano'
        except FileNotFoundError:
            pass
        except (OSError, ValueError):
            try:
                os.replace(self.ruta_estado, self.ruta_estado + '.danado')
            except OSError:
                pass
        idioma.elegir(self.e['idioma'])
        self.win = None
        self._toque = None
        self.lista_js = self.cerrando = self.compacto = False
        self.nuevas = 0
        self.leyendo, self.por_leer = None, []   # carpeta que se esta leyendo y las que esperan
        self.fuente = None                       # carpeta de la que sale la cancion actual; None si esta en este equipo
        self.guardando, self.cancelar = [], set()
        self.fallos = 0
        self.orden = []
        self._pend_guardar = 0
        self._reanudar = 0

    # ---------- ventana ----------
    def do_activate(self):
        if self.win:
            self.win.present()
            for rid in self.bib.listas:      # la abrieron otra vez: busca musica nueva
                self.leer(rid)
            return
        self.bib = Biblioteca(DATOS, CACHE)
        self.bib.correcciones = self.e['correcciones']
        self._raices()
        self.bib.cargar()
        self.son = Sonido(self._siguiente_uri, self._paso_solo, self._termino, self._fallo, self._nivel)
        self.son.volumen(self.e['vol'])
        self.son.ecualizar(self.e['ajustes'][self.e['eq']])
        self.mpris = Mpris(self)
        self._ordenar()
        ctx = WebKit.WebContext.get_default()
        ctx.register_uri_scheme('rocola', self._recurso)
        ucm = WebKit.UserContentManager()
        ucm.register_script_message_handler('n', None)
        ucm.connect('script-message-received::n', self._de_js)
        self.web = WebKit.WebView(user_content_manager=ucm)
        s = self.web.get_settings()
        s.set_enable_developer_extras(False)
        s.set_enable_back_forward_navigation_gestures(False)
        fondo = Gdk.RGBA()
        fondo.parse("rgba(0,0,0,0)")
        self.web.set_background_color(fondo)
        self.web.connect('context-menu', lambda *a: True)
        self.web.connect('decide-policy', self._politica)
        self.web.connect('web-process-terminated', lambda w, r: (registro('la vista se cerro', r), w.reload()))
        self.web.load_uri('rocola://app/index.html')
        self.win = Gtk.ApplicationWindow(application=self, title='Rocola', default_width=self.e['ancho'], default_height=self.e['alto'])
        self.win.set_icon_name(APP)
        self.win.set_decorated(False)
        self.win.add_css_class('flota')
        css = Gtk.CssProvider()
        css.load_from_data('window.flota {background: none; box-shadow: none;}', -1)
        Gtk.StyleContext.add_provider_for_display(self.win.get_display(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        self.web.set_zoom_level(self.e['zoom'])
        # recuerda donde se apoyo el mouse, para poder arrastrar la ventana sin barra de titulo
        self.gesto = Gtk.GestureClick(button=1, propagation_phase=Gtk.PropagationPhase.CAPTURE)
        self.gesto.connect('pressed', self._apoyar)
        self.web.add_controller(self.gesto)
        self.win.set_child(self.web)
        self.win.connect('close-request', self._cerrar)
        tec = Gtk.EventControllerKey()
        tec.connect('key-pressed', self._tecla)
        self.web.add_controller(tec)
        self.win.present()
        for c in self.e['carpetas']:
            self._vigilar(c)
        threading.Thread(target=self._trabajar_copias, daemon=True).start()
        GLib.timeout_add(500, self._tic)
        GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGTERM, lambda: self._cerrar() or self.quit())

    def _apoyar(self, g, _n, x, y):
        dx, dy = self.win.get_surface_transform()
        self._toque = (g.get_current_event_device(), x + dx, y + dy, g.get_current_event_time())

    def cmd_mover(self, m):
        if not self._toque:
            return
        disp, x, y, t = self._toque
        self._toque = None
        s = self.win.get_surface()
        borde = {'n': 'NORTH', 's': 'SOUTH', 'e': 'EAST', 'w': 'WEST', 'ne': 'NORTH_EAST', 'nw': 'NORTH_WEST', 'se': 'SOUTH_EAST', 'sw': 'SOUTH_WEST'}.get(m.get('b'))
        if borde:
            if not self.compacto:
                s.begin_resize(getattr(Gdk.SurfaceEdge, borde), disp, 1, x, y, t)
        else:
            s.begin_move(disp, 1, x, y, t)
        # el escritorio se queda con el mouse y no avisa cuando se suelta
        self.gesto.reset()

    def cmd_minimizar(self, _):
        self.win.minimize()

    def cmd_cerrar(self, _):
        GLib.idle_add(self.win.close)

    def cmd_zoom(self, m):
        antes = self.e['zoom']
        z = INICIAL['zoom'] if m['d'] == 0 else max(0.6, min(1.4, round(antes + m['d'], 2)))
        if z == antes:
            return
        self.e['zoom'] = z
        self.web.set_zoom_level(z)
        if self.compacto:
            self.win.set_default_size(*self._mini())
            self.e['ancho'], self.e['alto'] = round(self.e['ancho'] * z / antes), round(self.e['alto'] * z / antes)
        elif not self.win.is_maximized():
            self.win.set_default_size(round(self.win.get_width() * z / antes), round(self.win.get_height() * z / antes))
        self._guardar()

    def _mini(self):
        return round(628 * self.e['zoom']), round(202 * self.e['zoom'])

    def _tecla(self, _c, k, _code, mod):
        if k in (Gdk.KEY_AudioPlay, Gdk.KEY_AudioPause):
            self.cmd_play({})
            return True
        if mod & Gdk.ModifierType.CONTROL_MASK and k in (Gdk.KEY_q, Gdk.KEY_w):
            self.win.close()
            return True
        return False

    def _cerrar(self, *_):
        self.cerrando = True
        if not self.compacto and not self.win.is_maximized() and self.win.get_width() > 400:
            self.e['ancho'], self.e['alto'] = self.win.get_width(), self.win.get_height()
        self._guardar_ya()
        self.son.detener()
        return False

    @staticmethod
    def _politica(_w, dec, tipo):
        if tipo in (WebKit.PolicyDecisionType.NAVIGATION_ACTION, WebKit.PolicyDecisionType.NEW_WINDOW_ACTION):
            if not dec.get_navigation_action().get_request().get_uri().startswith('rocola://app/'):
                dec.ignore()
                return True
        return False

    def _recurso(self, req):
        ruta = urllib.parse.unquote(urllib.parse.urlparse(req.get_uri()).path).lstrip('/')
        if ruta.startswith('car/'):
            clave = ruta[4:]

            def trabajo():
                try:
                    r = self.bib.caratula(clave)
                    datos = open(r, 'rb').read() if r else None
                except Exception:
                    registro(traceback.format_exc())
                    datos = None
                GLib.idle_add(self._responder, req, datos, 'image/png')
            CARATULAS.submit(trabajo)
            return
        r = os.path.realpath(os.path.join(AQUI, 'ui', ruta))
        datos = None
        if r.startswith(os.path.join(AQUI, 'ui') + os.sep) and os.path.isfile(r):
            with open(r, 'rb') as f:
                datos = f.read()
        self._responder(req, datos, MIME.get(os.path.splitext(r)[1], 'application/octet-stream'))

    @staticmethod
    def _responder(req, datos, mime):
        if datos is None:
            req.finish_error(GLib.Error.new_literal(Gio.io_error_quark(), 'no existe', Gio.IOErrorEnum.NOT_FOUND))
        else:
            req.finish(Gio.MemoryInputStream.new_from_bytes(GLib.Bytes.new(datos)), len(datos), mime)
        return False

    def js(self, tipo, dato=None):
        if self.lista_js and not self.cerrando:
            txt = json.dumps(dato, ensure_ascii=True).replace('</', '<\\/')
            self.web.evaluate_javascript(f'N.{tipo}({txt})', -1, None, None, None, None)
        return False

    def avisar(self, texto):
        GLib.idle_add(self.js, 'aviso', texto)

    def _de_js(self, _ucm, val):
        try:
            m = json.loads(val.to_string())
            getattr(self, 'cmd_' + m.pop('c'))(m)
        except Exception:
            registro(traceback.format_exc())
            self.avisar(T('Algo falló. El detalle quedó en registro.txt.'))

    # ---------- estado ----------
    def _guardar(self):
        if not self._pend_guardar:
            self._pend_guardar = GLib.timeout_add_seconds(2, self._guardar_ya)

    def _guardar_ya(self):
        if self._pend_guardar:
            GLib.source_remove(self._pend_guardar)
        self._pend_guardar = 0
        tmp = self.ruta_estado + '.tmp'
        try:
            with open(tmp, 'w', encoding='utf-8') as f:
                json.dump(self.e, f, ensure_ascii=False, indent=1)
            os.replace(tmp, self.ruta_estado)
        except OSError:
            registro(traceback.format_exc())
        return False

    def cmd_lista(self, _):
        self.lista_js = True
        self.enviar_ajustes()
        self.enviar_biblioteca()
        self.enviar_cola()
        self.enviar_actual()
        self.enviar_red()
        if self.leyendo is None:
            self._anunciar()

    def enviar_ajustes(self):
        musica = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_MUSIC)
        d = {k: self.e[k] for k in ('vol', 'eq', 'ajustes', 'fav', 'listas', 'azar', 'repetir', 'modo', 'idioma')}
        d.update(carpetas=[{'id': c['id'], 'r': c['r'], 'n': self._nombre(c), 'local': c.get('local', False)} for c in self.e['carpetas']], lengua=idioma.actual,
                 version=VERSION, base=list(INICIAL['ajustes']), musica=musica if musica and os.path.isdir(musica) and musica != GLib.get_home_dir() else None)
        self.js('ajustes', d)

    def cmd_idioma(self, m):
        self.e['idioma'] = m['v']
        idioma.elegir(m['v'])
        self.enviar_ajustes()
        self.enviar_actual()
        self._guardar()

    def enviar_biblioteca(self):
        self.js('biblioteca', self.bib.resumen())
        return False

    def enviar_red(self):
        self.js('red', {'si': sorted(self.bib.listas), 'leyendo': self.leyendo is not None})
        return False

    def enviar_cola(self):
        ps = [self.bib.pistas.get(i) or self.bib.todas.get(i) for i in self.e['cola']]
        if None in ps:
            act = self.e['cola'][self.e['idx']] if 0 <= self.e['idx'] < len(self.e['cola']) else None
            if self.bib.todas:
                self.e['cola'] = [i for i in self.e['cola'] if i in self.bib.todas]
                self.e['idx'] = self.e['cola'].index(act) if act in self.e['cola'] else -1
                self._ordenar()
            ps = [p for p in ps if p]
        self.js('cola', {'ps': [[p['id'], p['t'], p['a'] or '', round(p['s'])] for p in ps], 'i': self.e['idx']})

    def actual(self):
        c, i = self.e['cola'], self.e['idx']
        return self.bib.todas.get(c[i]) if 0 <= i < len(c) else None

    def enviar_actual(self):
        p = self.actual()
        self.mpris.cambio()
        if not p:
            self.js('actual', None)
            return
        a = p.get('album')
        clave = a['id'] if a else p['id']
        self.js('actual', {'id': p['id'], 't': p['t'], 'a': p['a'] or T('Artista desconocido'), 'al': a['t'] if a else (p['al'] or T('Varios')), 'alid': a['id'] if a else None,
                           's': p['s'], 'f': p['f'], 'local': self.fuente is None and self._aqui(p), 'de': self._nombre_de(self.fuente if self.fuente is not None else p['rid']), 'i': self.e['idx'], 'son': self.son.quiere, 'pos': self.son.posicion() or self._reanudar})

        def tinte():
            r = self.bib.caratula(clave)
            c = r and self.bib.colores(r)
            GLib.idle_add(self.js, 'tinte', c)
        CARATULAS.submit(tinte)

    # ---------- reproduccion ----------
    def _ordenar(self):
        n = len(self.e['cola'])
        self.orden = list(range(n))
        if self.e['azar'] and n:
            random.shuffle(self.orden)
            if self.e['idx'] in self.orden:
                self.orden.remove(self.e['idx'])
                self.orden.insert(0, self.e['idx'])

    def _vecino(self, paso, solo=False):
        """Indice de la cola que corresponde, o None al terminar."""
        if not self.orden:
            return None
        if solo and self.e['repetir'] == 'una':
            return self.e['idx']
        k = (self.orden.index(self.e['idx']) if self.e['idx'] in self.orden else -1) + paso
        if 0 <= k < len(self.orden):
            return self.orden[k]
        return self.orden[k % len(self.orden)] if self.e['repetir'] != 'no' else None

    def _aqui(self, p):
        d = self.bib.donde(p)
        return bool(d and d[2])

    def _uri(self, p):
        """(uri, inicio, fin, carpeta) de la mejor version disponible."""
        d = self.bib.donde(p)
        return d and (GLib.filename_to_uri(d[0], None), d[1]['ini'], d[1]['fin'], None if d[2] else d[1]['rid'])

    def _siguiente_uri(self):
        i = self._vecino(1, True)
        p = i is not None and self.bib.todas.get(self.e['cola'][i])
        u = p and self._uri(p)
        return u[:3] if u else None

    def _paso_solo(self):
        i = self._vecino(1, True)
        if i is not None:
            self.e['idx'] = i
            p = self.actual()
            u = p and self._uri(p)
            self.fuente = u[3] if u else None
        self.fallos = 0
        self.enviar_actual()
        self._guardar()

    def _termino(self):
        i = self._vecino(1, True)
        if i is None:
            self.son.detener()
            self.enviar_actual()
        else:
            self.tocar(i, auto=True)

    def _fallo(self, texto):
        p = self.actual()
        registro('no se pudo reproducir', p and p['rel'], texto)
        self.fallos += 1
        self.avisar(T('No pude reproducir «{x}».', p['t']) if p else T('No pude reproducir la canción.'))
        i = self._vecino(1)
        if self.fallos < 4 and i is not None and i != self.e['idx']:
            self.tocar(i, auto=True)
        else:
            self.fallos = 0
            self.enviar_actual()

    def tocar(self, i, auto=False, desde=0):
        if not 0 <= i < len(self.e['cola']):
            return
        u = None
        saltos = 0
        while True:
            p = self.bib.todas.get(self.e['cola'][i])
            u = p and self._uri(p)
            if u or not auto or saltos >= len(self.e['cola']):
                break
            self.e['idx'] = i
            i, saltos = self._vecino(1), saltos + 1
            if i is None:
                break
        if not u:
            self.avisar(T('Esa canción está en una carpeta que ahora no responde.'))
            if auto:
                self.son.detener()
                self.enviar_actual()
            return
        self.e['idx'] = i
        self._reanudar = 0
        self.fuente = u[3]
        self.son.cargar(u[0], u[1], u[2], desde)
        self.enviar_actual()
        self._guardar()

    def cmd_tocar(self, m):
        """Nueva cola a partir de un album, lista o seccion."""
        ids = [x for x in m['ids'] if x in self.bib.todas]
        if not ids:
            return
        i = ids.index(m['id']) if m.get('id') in ids else 0
        if not self._uri(self.bib.todas[ids[i]]):
            self.avisar(T('Esa canción está en una carpeta que ahora no responde.'))
            return
        self.e['cola'], self.e['idx'] = ids, i
        self._ordenar()
        self.enviar_cola()
        self.tocar(i)

    def cmd_cola_ir(self, m):
        self.tocar(m['i'])

    def cmd_agregar(self, m):
        ids = [x for x in m['ids'] if x in self.bib.todas]
        if not self.e['cola']:
            self.e['cola'], self.e['idx'] = ids, -1
        elif m.get('luego'):
            k = self.e['idx'] + 1
            self.e['cola'][k:k] = ids
        else:
            self.e['cola'] += ids
        self._ordenar()
        if m.get('luego') and self.e['azar'] and self.e['idx'] >= 0:
            nuevos = list(range(self.e['idx'] + 1, self.e['idx'] + 1 + len(ids)))
            self.orden = [self.e['idx']] + nuevos + [x for x in self.orden if x not in nuevos and x != self.e['idx']]
        self.enviar_cola()
        self._guardar()
        self.avisar(T('Agregada a la cola.') if len(ids) == 1 else T('{x} canciones agregadas a la cola.', len(ids)))

    def cmd_cola_quitar(self, m):
        i = m['i']
        if not 0 <= i < len(self.e['cola']):
            return
        era = i == self.e['idx']
        sonaba = self.son.quiere
        del self.e['cola'][i]
        if i < self.e['idx'] or era:
            self.e['idx'] -= 1
        self._ordenar()
        if era:
            self.son.detener()
            if self.e['idx'] + 1 < len(self.e['cola']) and sonaba:
                self.tocar(self.e['idx'] + 1, auto=True)
        self.enviar_cola()
        self.enviar_actual()
        self._guardar()

    def cmd_play(self, _):
        if self.son.uri:
            self.son.sonar(not self.son.quiere)
            self.enviar_actual()
        elif self.e['cola']:
            self.tocar(max(0, self.e['idx']), desde=self._reanudar)

    def cmd_next(self, _):
        i = self._vecino(1)
        if i is not None:
            self.tocar(i, auto=True)

    def cmd_prev(self, _):
        i = self._vecino(-1)
        if self.son.posicion() > 4 or i is None:
            self.cmd_pos({'s': 0})
        else:
            self.tocar(i)

    def cmd_pos(self, m):
        if self.son.uri:
            self.son.ir_a(max(0, float(m['s'])))
            self.mpris.salto(float(m['s']))
        else:
            self._reanudar = float(m['s'])

    def cmd_vol(self, m):
        self.e['vol'] = max(0, min(100, int(m['v'])))
        self.son.volumen(self.e['vol'])
        self._guardar()

    def cmd_eq(self, m):
        if m['n'] in self.e['ajustes']:
            self.e['eq'] = m['n']
            if 'v' in m and len(m['v']) == 10:
                self.e['ajustes'][m['n']] = [max(-12, min(12, int(x))) for x in m['v']]
            self.son.ecualizar(self.e['ajustes'][m['n']])
            self._guardar()

    def cmd_eq_nuevo(self, m):
        n = m['n'].strip()[:24]
        if n:
            self.e['ajustes'][n] = list(self.e['ajustes'][self.e['eq']])
            self.e['eq'] = n
            self.enviar_ajustes()
            self._guardar()

    def cmd_eq_borrar(self, _):
        if self.e['eq'] not in INICIAL['ajustes']:
            del self.e['ajustes'][self.e['eq']]
            self.e['eq'] = 'Plano'
            self.son.ecualizar(self.e['ajustes']['Plano'])
            self.enviar_ajustes()
            self._guardar()

    def cmd_eq_original(self, _):
        if self.e['eq'] not in INICIAL['ajustes']:
            return
        self.e['ajustes'][self.e['eq']] = list(INICIAL['ajustes'][self.e['eq']])
        self.son.ecualizar(self.e['ajustes'][self.e['eq']])
        self.enviar_ajustes()
        self._guardar()

    def cmd_azar(self, _):
        self.e['azar'] = not self.e['azar']
        self._ordenar()
        self.enviar_ajustes()
        self._guardar()

    def cmd_repetir(self, _):
        self.e['repetir'] = {'no': 'todo', 'todo': 'una', 'una': 'no'}[self.e['repetir']]
        self.enviar_ajustes()
        self._guardar()

    def cmd_modo(self, m):
        self.e['modo'] = m['v']
        self._guardar()

    # ---------- favoritas y listas ----------
    def cmd_fav(self, m):
        f = self.e['fav']
        f.remove(m['id']) if m['id'] in f else f.append(m['id'])
        self.enviar_ajustes()
        self._guardar()

    def cmd_listas(self, m):
        ls, h = self.e['listas'], m['h']
        if h == 'crear':
            ls.append({'n': m['n'].strip()[:80] or T('Lista'), 'ids': m.get('ids', [])})
        elif 0 <= m['i'] < len(ls):
            if h == 'borrar':
                del ls[m['i']]
            elif h == 'nombre':
                ls[m['i']]['n'] = m['n'].strip()[:80] or ls[m['i']]['n']
            elif h == 'sumar':
                ls[m['i']]['ids'] += [x for x in m['ids'] if x not in ls[m['i']]['ids']]
                self.avisar(T('Agregada a «{x}».', ls[m['i']]['n']))
            elif h == 'sacar':
                ls[m['i']]['ids'].remove(m['id'])
        self.enviar_ajustes()
        self._guardar()

    def cmd_corregir(self, m):
        self.e['correcciones'][m['id']] = {'t': m['t'].strip(), 'a': m['a'].strip()}
        self.bib.cargar()
        self.enviar_biblioteca()
        self.enviar_cola()
        self.enviar_actual()
        self._guardar()

    # ---------- carpetas ----------
    @staticmethod
    def _nombre(c):
        return os.path.basename(c['r'].rstrip('/')) or c['r']

    def _nombre_de(self, rid):
        return next((self._nombre(c) for c in self.e['carpetas'] if c['id'] == rid), '')

    def _raices(self):
        self.bib.raices = {c['id']: {'r': c['r'], 'local': c.get('local', False)} for c in self.e['carpetas']}
        self.bib.listas &= set(self.bib.raices)

    def _vigilar(self, c):
        """Revisa cada pocos segundos si la carpeta responde. Una carpeta de red caida puede tardar mucho, por eso cada una va en su hilo."""
        def ciclo():
            primera, falla = True, 0
            while not self.cerrando and any(x['id'] == c['id'] for x in self.e['carpetas']):
                si, local = self._responde(c['r'])
                falla = 0 if si else falla + 1
                if si != (c['id'] in self.bib.listas) and (si or falla > 1 or primera) or primera:
                    GLib.idle_add(self._cambio, c, si, local)
                primera = False
                time.sleep(12 if si else 6)
        threading.Thread(target=ciclo, daemon=True).start()

    @staticmethod
    def _responde(ruta):
        """(responde, esta en el disco de este equipo)"""
        srv = servidor_de(ruta)
        if srv:
            try:
                socket.create_connection(srv, 2.5).close()
            except OSError:
                return False, False
        ok = []

        def probar():
            try:
                with os.scandir(ruta) as it:
                    algo = next(it, None) is not None
                ok.append((algo or not srv, not srv and os.stat(ruta).st_dev == os.stat(GLib.get_home_dir()).st_dev))
            except OSError:
                ok.append((False, False))
        t = threading.Thread(target=probar, daemon=True)
        t.start()
        t.join(15)
        return ok[0] if ok else (False, False)

    def _cambio(self, c, si, local):
        if c not in self.e['carpetas']:
            return False
        rid, estaba = c['id'], c['id'] in self.bib.listas
        self.bib.listas = self.bib.listas | {rid} if si else self.bib.listas - {rid}
        if si and local != c.get('local', False):
            c['local'] = local
            self._raices()
            self.bib.cargar()
            self._guardar()
            self.enviar_ajustes()
        self.enviar_red()
        self.enviar_biblioteca()
        if not si and estaba and self.son.uri and self.fuente == rid:
            self._reanudar = self.son.posicion()
            self.son.detener()
            self.enviar_actual()
            self.avisar(T('La carpeta «{x}» dejó de responder. Puedes seguir con la música de este equipo.', self._nombre(c)))
        if si and not estaba:
            self.leer(rid)
            self.enviar_actual()
        return False

    def cmd_leer(self, _):
        if self.bib.listas:
            for rid in self.bib.listas:
                self.leer(rid)
        elif self.e['carpetas']:
            self.avisar(T('La carpeta no responde. Revisa que esté conectada e intenta de nuevo.'))

    def leer(self, rid):
        if rid not in self.por_leer and rid != self.leyendo:
            self.por_leer.append(rid)
        if self.leyendo is None and self.por_leer:
            self._leer_una(self.por_leer.pop(0))

    def _leer_una(self, rid):
        self.leyendo = rid
        self.enviar_red()
        ult = [0]

        def avance(h, t):
            if time.time() - ult[0] > 0.4 or h == t:
                ult[0] = time.time()
                GLib.idle_add(self.js, 'avance', [h, t])

        def trabajo():
            ok = False
            nombre = self._nombre_de(rid)
            try:
                ok = self.bib.escanear(rid, avance, lambda: not self.cerrando and rid in self.bib.raices)
            except Exception as err:
                registro(traceback.format_exc())
                if rid in self.bib.raices:
                    self.avisar(T('No pude leer «{x}».', nombre) + self._motivo(err))
            GLib.idle_add(self._leida, ok)
        threading.Thread(target=trabajo, daemon=True).start()

    @staticmethod
    def _motivo(err):
        return ' ' + {Biblioteca.VACIA: T('La carpeta apareció vacía y no cambié nada.'), Biblioteca.LLENO: T('No hay espacio suficiente en este equipo.'),
                      Biblioteca.CORTADA: T('La copia quedó incompleta.')}.get(str(err), str(err))

    def _leida(self, ok):
        rid, self.leyendo = self.leyendo, None
        if rid not in self.bib.raices:       # la quitaron mientras se leia
            self.bib.olvidar(rid)
        if ok:
            self._refrescar()
            self.nuevas += self.bib.agregadas
        self.por_leer = [x for x in self.por_leer if x in self.bib.listas]
        if self.por_leer:
            self._leer_una(self.por_leer.pop(0))
        else:
            self.enviar_red()
            self._anunciar()
        return False

    def _anunciar(self):
        """Avisa cuantas canciones nuevas hubo; si la pantalla aun no esta lista, espera a que lo este."""
        if self.nuevas and self.lista_js:
            self.avisar(T('Se agregó 1 canción nueva a tu biblioteca.') if self.nuevas == 1 else
                        T('Se agregaron {x} canciones nuevas a tu biblioteca.', self.nuevas))
            self.nuevas = 0

    def _refrescar(self):
        self.bib.cargar()
        self.enviar_biblioteca()
        self.enviar_cola()
        self.enviar_actual()

    def cmd_carpeta_elegir(self, _):
        dlg = Gtk.FileDialog(title=T('Carpeta de música'), initial_folder=Gio.File.new_for_path(GLib.get_home_dir()))

        def listo(d, r):
            try:
                f = d.select_folder_finish(r)
            except GLib.Error:
                return
            if f and f.get_path():
                self.cmd_carpeta_sumar({'r': f.get_path()})
        dlg.select_folder(self.win, None, listo)

    def cmd_carpeta_sumar(self, m):
        r = os.path.normpath(m['r'])
        for c in self.e['carpetas']:
            if c['r'] == r:
                self.avisar(T('Esa carpeta ya está en la biblioteca.'))
                return
            if c['r'].startswith(r.rstrip('/') + '/') or r.startswith(c['r'].rstrip('/') + '/'):
                self.avisar(T('Esa carpeta está dentro de otra que ya agregaste, o la contiene.'))
                return
        c = {'id': '%08x' % random.getrandbits(32), 'r': r, 'local': False}
        self.e['carpetas'].append(c)
        self._raices()
        self._guardar_ya()
        self.enviar_ajustes()
        self.enviar_red()
        self._vigilar(c)

    def cmd_carpeta_quitar(self, m):
        c = next((x for x in self.e['carpetas'] if x['id'] == m['id']), None)
        if not c:
            return
        if self.son.uri:
            self.son.detener()
        self.e['carpetas'].remove(c)
        self._raices()
        if self.leyendo != c['id']:
            self.bib.olvidar(c['id'])
        self._refrescar()
        self.enviar_ajustes()
        self.enviar_red()
        self._guardar_ya()

    # ---------- copias en este equipo ----------
    def cmd_guardar(self, m):
        ps = [self.bib.todas[x] for x in m['ids'] if x in self.bib.todas]
        if m['si']:
            if not all(p['loc'] or p['rid'] in self.bib.listas for p in ps):
                self.avisar(T('La carpeta no responde. Revisa que esté conectada e intenta de nuevo.'))
                return
            if not any(k == m['k'] for k, _ in self.guardando):
                self.cancelar.discard(m['k'])
                self.guardando.append((m['k'], [p for p in ps if not p['loc']]))
                self.js('copia', {'k': m['k'], 'p': 0})
        else:
            if any(k == m['k'] for k, _ in self.guardando):
                self.cancelar.add(m['k'])
                return
            act = self.actual()
            if act and self.son.uri and act['rel'] in {p['rel'] for p in ps}:
                self.avisar(T('Esa música está sonando. Cambia de canción para quitarla.'))
                return
            self.bib.quitar(ps)
            self.enviar_biblioteca()

    def _trabajar_copias(self):
        while not self.cerrando:
            if not self.guardando:
                time.sleep(0.4)
                continue
            k, ps = self.guardando[0]
            ult = [0]

            def avance(h, t):
                if time.time() - ult[0] > 0.4:
                    ult[0] = time.time()
                    GLib.idle_add(self.js, 'copia', {'k': k, 'p': round(100 * h / max(1, t))})
            try:
                self.bib.guardar(ps, avance, lambda: k not in self.cancelar and not self.cerrando)
                self.bib.caratula(k)
            except InterruptedError:
                pass
            except Exception as err:
                registro(traceback.format_exc())
                self.avisar(T('No se guardó completo.') + self._motivo(err))
            self.guardando.pop(0)
            GLib.idle_add(self.js, 'copia', {'k': k, 'p': None})
            GLib.idle_add(self.enviar_biblioteca)

    # ---------- modo compacto ----------
    def cmd_compacto(self, m):
        si = bool(m['si'])
        if si == self.compacto:
            return
        self.compacto = si
        if si:
            self._max = self.win.is_maximized()
            if self._max:
                self.win.unmaximize()
            else:
                self.e['ancho'], self.e['alto'] = self.win.get_width(), self.win.get_height()

        def medir():
            if self.compacto:
                self.win.set_default_size(*self._mini())
            else:
                self.win.set_resizable(True)
                self.win.set_default_size(self.e['ancho'], self.e['alto'])
                if self._max:
                    self.win.maximize()
            return False
        GLib.timeout_add(120 if si and self._max else 10, medir)
        self.js('compacto', si)

    # ---------- avisos periodicos ----------
    def _tic(self):
        if self.son.quiere and self.son.uri:
            self.js('pos', round(self.son.posicion(), 1))
        return not self.cerrando

    def _nivel(self, v):
        if self.win.is_visible():
            self.js('nivel', v)


if __name__ == '__main__':
    from concurrent.futures import ThreadPoolExecutor
    CARATULAS = ThreadPoolExecutor(4)
    GLib.set_prgname(APP)
    GLib.set_application_name('Rocola')
    cod = Rocola().run([sys.argv[0]])
    os._exit(cod)
