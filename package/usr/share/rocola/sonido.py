"""Sonido de Rocola: GStreamer con ecualizador de 10 bandas, analizador y paso continuo entre canciones."""
import math
import re
import threading

import gi
gi.require_version('Gst', '1.0')
from gi.repository import GLib, Gst  # noqa: E402

BANDAS = 20
SEG = Gst.SECOND


class Sonido:
    def __init__(self, siguiente, cambio, fin, error, nivel):
        """siguiente() -> (uri, ini, fin) o None; cambio() al pasar solo a la siguiente; fin(); error(texto); nivel(lista)."""
        Gst.init(None)
        self.siguiente, self.cambio, self.fin_cb, self.error_cb, self.nivel_cb = siguiente, cambio, fin, error, nivel
        self.ini = self.fin = 0
        self.uri = None
        self._espera = None      # siguiente cancion ya entregada a GStreamer
        self._buscar = 0         # punto de partida pendiente al cargar
        self._grupo = None       # identifica la cancion que suena, para no confundirla con la siguiente
        self.quiere = False
        self.vol, self.vals = 70, [0] * 10
        self.pb = None
        self._armar()
        GLib.timeout_add(100, self._vigilar)

    def _armar(self):
        self.pb = Gst.ElementFactory.make('playbin', None)
        filtro = Gst.parse_bin_from_description(
            'queue max-size-buffers=0 max-size-bytes=0 max-size-time=6000000000 ! audioconvert ! audio/x-raw,format=F32LE ! '
            'volume name=pre ! equalizer-10bands name=eq ! spectrum name=esp bands=512 interval=80000000 threshold=-75 post-messages=true ! '
            'audioconvert ! audioresample', True)
        self.eq, self.pre = filtro.get_by_name('eq'), filtro.get_by_name('pre')
        self.pb.set_property('audio-filter', filtro)
        self.pb.set_property('flags', 0x2 | 0x10)
        self.pb.connect('about-to-finish', self._casi)
        bus = self.pb.get_bus()
        bus.add_signal_watch()
        self._escucha = bus.connect('message', self._mensaje)
        self.volumen(self.vol)
        self.ecualizar(self.vals)

    def _soltar(self):
        """Descarta el reproductor actual en otro hilo: si el PC se apago, cerrar su archivo puede tardar y congelaria la ventana."""
        viejo = self.pb
        bus = viejo.get_bus()
        bus.disconnect(self._escucha)
        bus.remove_signal_watch()
        viejo.set_property('volume', 0)
        threading.Thread(target=viejo.set_state, args=(Gst.State.NULL,), daemon=True).start()
        self._armar()

    # ---------- ordenes ----------
    def cargar(self, uri, ini=0, fin=0, desde=0, sonar=True):
        self._espera = None
        if self.uri:
            self._soltar()
        self.uri, self.ini, self.fin = uri, ini, fin
        self._grupo = None
        self._buscar = ini + desde
        self.quiere = sonar
        self.pb.set_property('uri', uri)
        self.pb.set_state(Gst.State.PAUSED if self._buscar or not sonar else Gst.State.PLAYING)

    def sonar(self, si):
        self.quiere = si
        if self.uri:
            self.pb.set_state(Gst.State.PLAYING if si else Gst.State.PAUSED)

    def detener(self):
        hubo, self.quiere, self.uri, self._espera, self._buscar = self.uri, False, None, None, 0
        if hubo:
            self._soltar()

    def ir_a(self, seg):
        if self.uri:
            if self._espera:
                # ya habia cargado la siguiente: se recarga la actual en el punto pedido
                self.cargar(self.uri, self.ini, self.fin, seg, self.quiere)
            else:
                self.pb.seek_simple(Gst.Format.TIME, Gst.SeekFlags.FLUSH | Gst.SeekFlags.ACCURATE, int((self.ini + seg) * SEG))

    def posicion(self):
        if self._buscar:
            return max(0, self._buscar - self.ini)
        ok, p = self.pb.query_position(Gst.Format.TIME)
        return max(0, p / SEG - self.ini) if ok else 0

    def volumen(self, v):
        self.vol = v
        self.pb.set_property('volume', (max(0, min(100, v)) / 100) ** 3)

    def ecualizar(self, vals):
        """Baja la entrada lo mismo que el mayor realce, para que no distorsione."""
        self.vals = list(vals)
        for i, v in enumerate(vals):
            self.eq.set_property(f'band{i}', float(max(-12, min(12, v))))
        self.pre.set_property('volume', 10 ** (-max(0, *vals) / 20))

    # ---------- eventos ----------
    def _casi(self, pb):
        if pb is not self.pb or self.fin:   # cancion dentro de un archivo con indice .cue: el corte lo maneja _vigilar
            return
        s = self.siguiente()
        if s and not s[1]:
            self._espera = s
            self.pb.set_property('uri', s[0])

    def _mensaje(self, _bus, m):
        t = m.type
        if t == Gst.MessageType.ASYNC_DONE and self._buscar:
            p, self._buscar = self._buscar, 0
            self.pb.seek_simple(Gst.Format.TIME, Gst.SeekFlags.FLUSH | Gst.SeekFlags.ACCURATE, int(p * SEG))
            if self.quiere:
                self.pb.set_state(Gst.State.PLAYING)
        elif t == Gst.MessageType.STREAM_START:
            g, antes = m.parse_group_id()[1], self._grupo
            self._grupo = g
            if self._espera and antes is not None and g != antes:
                self.uri, self.ini, self.fin = self._espera
                self._espera = None
                self.cambio()
        elif t == Gst.MessageType.EOS:
            self._espera = None
            self.fin_cb()
        elif t == Gst.MessageType.ERROR:
            err, _ = m.parse_error()
            self.detener()
            self.error_cb(err.message)
        elif t == Gst.MessageType.ELEMENT and m.get_structure() and m.get_structure().get_name() == 'spectrum' and self.quiere:
            r = re.search(r'magnitude=\(float\)[{<]([^}>]*)', m.get_structure().to_string())
            if r:
                self.nivel_cb(self._agrupar([float(x) for x in r.group(1).split(',')]))

    @staticmethod
    def _agrupar(mag):
        n, sal = len(mag), []
        for i in range(BANDAS):
            a = int(n * 2 ** ((i - BANDAS) * 0.42))
            b = max(a + 1, int(n * 2 ** ((i + 1 - BANDAS) * 0.42)))
            sal.append(round(max(0.04, min(1, (max(mag[a:b]) + 75 + i * 0.6) / 62)), 2))
        return sal

    def _vigilar(self):
        if self.fin and self.quiere and not self._buscar:
            ok, p = self.pb.query_position(Gst.Format.TIME)
            if ok and p / SEG >= self.fin - 0.03:
                s = self.siguiente()
                if s and s[0] == self.uri and math.isclose(s[1], self.fin, abs_tol=0.05):
                    _, self.ini, self.fin = s     # la que sigue esta pegada en el mismo archivo: no se corta
                    self.cambio()
                else:
                    self.pb.set_state(Gst.State.PAUSED)
                    self.fin = 0
                    self.fin_cb()
        return True
