"""Biblioteca de Rocola: lee las carpetas de musica (sin modificarlas), las ordena y guarda copias sin conexion.

Cada archivo se identifica con una clave: la ruta dentro de su carpeta, con el prefijo @xxxxxxxx/ que indica que carpeta es.
La primera carpeta de quienes vienen de Needle no lleva prefijo, para conservar sus favoritas y copias.
"""
import hashlib
import json
import os
import re
import shutil
import sqlite3
import struct
import threading
import unicodedata
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor

import mutagen

VERSION_LECTURA = 1
EXT = {'.flac', '.wav', '.m4a', '.mp4', '.mp3', '.ogg', '.oga', '.opus', '.wma', '.aac', '.aif', '.aiff', '.ape'}
IMG = {'.jpg', '.jpeg', '.png', '.webp'}
GENERICAS = {'flac music', 'compilations', 'music', 'musica', 'varios', 'unknown artist', 'unknown artist -', 'cd', 'albums'}
VA = 'Varios artistas'
DESCONOCIDO = re.compile(r'^(unknown( artist| album)?\s*-?|(int.rprete|artista|.lbum|autor|t.tulo) desconocido.*|desconocido|untitled|sin t.tulo|<unknown>)$', re.I)
NOMBRE_CORTO = re.compile(r'^[A-Z0-9_]{1,8}( \(\d\))?\.(ogg|wma|mp3)$', re.I)


def norm(s):
    s = unicodedata.normalize('NFKD', s or '')
    s = ''.join(c for c in s if not unicodedata.combining(c)).lower().replace('&', ' and ')
    return re.sub(r'[^\w]+', ' ', s, flags=re.U).replace('_', ' ').strip()


def ident(s):
    return hashlib.sha1(s.encode('utf-8', 'surrogatepass')).hexdigest()[:14]


PREFIJO = re.compile(r'^@([0-9a-f]{8})(?:/|$)')


def prefijo(raiz_id):
    return f'@{raiz_id}/' if raiz_id else ''


def partir(clave):
    """(id de carpeta, ruta dentro de ella)"""
    m = PREFIJO.match(clave)
    return (m.group(1), clave[m.end():]) if m else ('', clave)


def limpiar_texto(v):
    if v is None:
        return None
    if isinstance(v, (list, tuple)):
        v = v[0] if v else None
        if v is None:
            return None
    v = str(v).replace('\x00', ' ').strip()
    return None if not v or DESCONOCIDO.match(v) else v


def entero(v):
    if isinstance(v, (list, tuple)):
        v = v[0] if v else 0
    if isinstance(v, (list, tuple)):
        v = v[0] if v else 0
    m = re.match(r'\s*(\d+)', str(v if v is not None else ''))
    return int(m.group(1)) if m else 0


def sin_marcas(s):
    """Quita anotaciones tecnicas de un nombre de carpeta: [FLAC], (2005), {...}."""
    s = re.sub(r'\[[^\]]*\]|\{[^}]*\}', ' ', s)
    s = re.sub(r'\((?:\s*\d{4}[^)]*|[^)]*(?:flac|vinyl|24.?bit|kbps|lp \d)[^)]*)\)', ' ', s, flags=re.I)
    s = re.sub(r'\b(flac|vinyl|\d{3}\s?kbps|vtwin88cube|24bit)\b', ' ', s, flags=re.I)
    return re.sub(r'\s+', ' ', s).strip(' -_.') or s.strip()


def clave_album(s):
    s = re.sub(r'[\[(]\s*(disc|disk|cd|disco)\s*\d+\s*[\])]', ' ', s, flags=re.I)
    s = re.sub(r'[,\-: ]+\b(disc|disk|cd|disco)\s*\d+\s*$', ' ', s, flags=re.I)
    return norm(sin_marcas(s))


def artista_principal(s):
    return re.split(r'\s+(?:feat\.?|ft\.?|featuring)\s+|\s*[\[(](?:feat|ft)\.?\s', s, maxsplit=1, flags=re.I)[0].strip()


def desde_nombre(rel):
    """Titulo, artista, album y numero deducidos de carpetas y nombre de archivo."""
    partes = rel.split('/')
    raiz = os.path.splitext(partes[-1])[0]
    carpetas = partes[:-1]
    disco = 0
    if carpetas and re.match(r'^(cd|disc|disco|disk)\s*[-_]?\s*(\d+)', carpetas[-1], re.I):
        disco = entero(re.sub(r'^\D+', '', carpetas[-1]))
        carpetas = carpetas[:-1]
    artista = album = None
    if carpetas:
        nombre = sin_marcas(carpetas[-1])
        nombre = re.sub(r'^\d{4}\s*-\s*', '', nombre)
        abuelo = carpetas[-2] if len(carpetas) > 1 and norm(carpetas[-2]) not in GENERICAS else None
        if ' - ' in nombre:
            a, b = [x.strip() for x in nombre.split(' - ', 1)]
            if abuelo and norm(abuelo) not in (norm(a), norm(b)):
                artista, album = sin_marcas(abuelo), nombre
            elif abuelo and norm(abuelo) == norm(b):
                artista, album = b, a
            else:
                artista, album = a, b
        elif norm(nombre) not in GENERICAS:
            if len(carpetas) > 1:
                artista, album = (sin_marcas(abuelo) if abuelo else None), nombre
            else:
                artista = nombre
    num, titulo = 0, raiz
    m = (re.match(r'^(\d)-(\d{1,3})[\s._-]+(.+)$', raiz) or None)
    if m:
        disco, num, titulo = int(m.group(1)), int(m.group(2)), m.group(3)
    else:
        m = re.match(r'^([A-D])(\d{1,2})[.\s_-]+(.+)$', raiz)
        if m:
            num, titulo = (ord(m.group(1)) - 65) * 20 + int(m.group(2)), m.group(3)
        else:
            m = re.match(r'^(\d{1,3})(?:\s*[-._)]+\s*|\s+)(.+)$', raiz) if carpetas and norm(carpetas[-1]) != 'varios' else None
            if m:
                num, titulo = int(m.group(1)), m.group(2)
    titulo = titulo.strip(' -')
    if ' - ' in titulo:
        a, b = [x.strip() for x in titulo.split(' - ', 1)]
        if artista is None or norm(a) == norm(artista) or num:
            artista, titulo = a, b
    return {'t': titulo.replace('_', ' ').strip() or raiz, 'a': artista, 'al': album, 'n': num, 'd': disco}


def vorbis_latin1(ruta):
    """Etiquetas OGG antiguas guardadas en Latin-1 (mutagen las entrega con simbolos rotos)."""
    with open(ruta, 'rb') as f:
        b = f.read(1 << 16)
    out = {}
    i = b.find(b'\x03vorbis')
    if i < 0:
        return out
    try:
        i += 7
        n, = struct.unpack_from('<I', b, i)
        i += 4 + n
        cant, = struct.unpack_from('<I', b, i)
        i += 4
        for _ in range(min(cant, 60)):
            n, = struct.unpack_from('<I', b, i)
            i += 4
            if n > 4000 or i + n > len(b):
                break
            crudo = b[i:i + n]
            i += n
            try:
                txt = crudo.decode('utf-8')
            except UnicodeDecodeError:
                txt = crudo.decode('cp1252', 'replace')
            k, _, v = txt.partition('=')
            out.setdefault(k.lower(), v)
    except struct.error:
        pass
    return out


def formato(ext, info):
    """(nombre, calidad comparable). Sin perdida siempre gana; despues resolucion o kbps."""
    rate = int(getattr(info, 'sample_rate', 0) or 0)
    bits = int(getattr(info, 'bits_per_sample', 0) or 0)
    br = int(getattr(info, 'bitrate', 0) or 0)
    codec = str(getattr(info, 'codec', '') or '').lower()
    nom = {'.flac': 'FLAC', '.wav': 'WAV', '.aif': 'AIFF', '.aiff': 'AIFF', '.ape': 'APE'}.get(ext)
    if ext in ('.m4a', '.mp4') and codec.startswith('alac'):
        nom = 'ALAC'
    if nom:
        khz = f'{rate / 1000:.1f}'.replace('.0', '')
        return (f'{nom} {bits or 16}/{khz}' if rate else nom), 10_000_000 + (bits or 16) * rate
    nom, factor = {'.m4a': ('AAC', 1.3), '.mp4': ('AAC', 1.3), '.aac': ('AAC', 1.3), '.mp3': ('MP3', 1), '.ogg': ('OGG', 1.2),
                   '.oga': ('OGG', 1.2), '.opus': ('Opus', 1.5), '.wma': ('WMA', 1)}.get(ext, (ext[1:].upper(), 1))
    k = round(br / 1000)
    for est in (96, 128, 160, 192, 224, 256, 320):
        if abs(k - est) <= 6:
            k = est
    return (f'{nom} {k}' if k else nom), int(k * factor)


def leer_archivo(base, rel):
    """Datos de un archivo. Nunca escribe."""
    ruta = os.path.join(base, rel)
    ext = os.path.splitext(rel)[1].lower()
    d = {}
    dur, fmt, cal = 0, ext[1:].upper(), 0
    try:
        m = mutagen.File(ruta, easy=True)
        if m is not None:
            dur = float(getattr(m.info, 'length', 0) or 0)
            fmt, cal = formato(ext, m.info)
            tg = m.tags or {}
            claves = {'t': ('title', 'Title', 'TIT2'), 'a': ('artist', 'Author', 'TPE1'), 'aa': ('albumartist', 'album artist', 'WM/AlbumArtist', 'TPE2'),
                      'al': ('album', 'WM/AlbumTitle', 'TALB'), 'n': ('tracknumber', 'track', 'WM/TrackNumber', 'TRCK'),
                      'd': ('discnumber', 'WM/PartOfSet', 'TPOS'), 'y': ('date', 'WM/Year', 'TDRC')}
            for k, nombres in claves.items():
                for nn in nombres:
                    try:
                        v = tg.get(nn)
                    except Exception:
                        v = None
                    if v:
                        d[k] = v
                        break
            if ext in ('.ogg', '.oga') and any('\ufffd' in str(x) for x in d.values()):
                l1 = vorbis_latin1(ruta)
                for k, nn in (('t', 'title'), ('a', 'artist'), ('al', 'album'), ('aa', 'albumartist')):
                    if nn in l1:
                        d[k] = l1[nn]
    except Exception:
        pass
    g = desde_nombre(rel)
    t, a, al = limpiar_texto(d.get('t')), limpiar_texto(d.get('a')), limpiar_texto(d.get('al'))
    y = re.search(r'\d{4}', str(d.get('y') or ''))
    return {'t': t or g['t'], 'a': a or g['a'], 'aa': limpiar_texto(d.get('aa')), 'al': al or g['al'], 'n': entero(d.get('n')) or g['n'],
            'd': entero(d.get('d')) or g['d'], 'y': int(y.group()) if y else 0, 's': round(dur, 2), 'f': fmt, 'c': cal}


def leer_cue(ruta):
    with open(ruta, 'rb') as f:
        b = f.read(200_000)
    for cod in ('utf-8-sig', 'cp1252'):
        try:
            txt = b.decode(cod)
            break
        except UnicodeDecodeError:
            continue
    else:
        txt = b.decode('latin-1')
    album, art, archivos, pistas, act = None, None, [], [], None
    for ln in txt.splitlines():
        ln = ln.strip()
        m = re.match(r'(\w+)\s+"?(.*?)"?\s*$', ln)
        if not m:
            continue
        k, v = m.group(1).upper(), m.group(2)
        if k == 'FILE':
            mm = re.match(r'FILE\s+"?(.+?)"?\s+\w+\s*$', ln, re.I)
            archivos.append(mm.group(1) if mm else v)
        elif k == 'TRACK':
            act = {'n': entero(v), 't': None, 'a': None, 'ini': None}
            pistas.append(act)
        elif k == 'TITLE':
            if act is None:
                album = v
            else:
                act['t'] = v
        elif k == 'PERFORMER':
            if act is None:
                art = v
            else:
                act['a'] = v
        elif k == 'INDEX' and act is not None:
            mm = re.match(r'INDEX\s+01\s+(\d+):(\d+):(\d+)', ln, re.I)
            if mm:
                act['ini'] = int(mm.group(1)) * 60 + int(mm.group(2)) + int(mm.group(3)) / 75
    return album, art, archivos, [p for p in pistas if p['ini'] is not None]


class Biblioteca:
    VACIA, LLENO, CORTADA = 'vacia', 'lleno', 'cortada'    # motivos de falla; el texto lo pone la ventana

    def __init__(self, datos, cache):
        self.datos, self.cache = datos, cache
        self.offline = os.path.join(datos, 'sin-conexion')
        self.dir_car = os.path.join(cache, 'caratulas')
        for d in (datos, self.offline, self.dir_car):
            os.makedirs(d, exist_ok=True)
        self.db_ruta = os.path.join(datos, 'biblioteca.db')
        with self._db() as c:
            c.execute('CREATE TABLE IF NOT EXISTS archivos(rel TEXT PRIMARY KEY, m INTEGER, z INTEGER, v INTEGER, j TEXT)')
            c.execute('CREATE TABLE IF NOT EXISTS extra(k TEXT PRIMARY KEY, j TEXT)')
        self.pistas, self.albumes, self.varios, self.todas, self.imagenes = {}, [], [], {}, {}
        self.raices = {}         # id -> {'r': ruta, 'local': esta en el disco de este equipo}
        self.listas = set()      # carpetas que responden ahora
        self.correcciones = {}
        self._car_lock = defaultdict(threading.Lock)

    def _db(self):
        c = sqlite3.connect(self.db_ruta, timeout=30)
        return c

    def ruta(self, clave):
        rid, rel = partir(clave)
        z = self.raices.get(rid)
        return os.path.join(z['r'], rel) if z else None

    # ---------- lectura ----------
    def escanear(self, rid, avance=lambda h, t: None, seguir=lambda: True):
        """Relee solo lo nuevo o cambiado. Si la carpeta falla a medias, no borra nada de lo ya conocido."""
        base, pre = self.raices[rid]['r'], prefijo(rid)
        vistos, imagenes, cues, errores = {}, defaultdict(list), [], []
        pila = ['']
        while pila:
            rel = pila.pop()
            try:
                with os.scandir(os.path.join(base, rel)) as it:
                    ents = list(it)
            except OSError as e:
                errores.append(str(e))
                if rel == '':
                    raise
                continue
            for e in ents:
                if e.name.startswith(('.', '$')):
                    continue
                r = f'{rel}/{e.name}' if rel else e.name
                try:
                    if e.is_dir(follow_symlinks=False):
                        pila.append(r)
                        continue
                    ext = os.path.splitext(e.name)[1].lower()
                    if ext in EXT:
                        st = e.stat()
                        vistos[pre + r] = (int(st.st_mtime), st.st_size)
                    elif ext in IMG:
                        st = e.stat()
                        if st.st_size < 15_000_000:
                            imagenes[os.path.dirname(pre + r)].append((e.name, st.st_size))
                    elif ext == '.cue':
                        cues.append(pre + r)
                except OSError as err:
                    errores.append(str(err))
            if not seguir():
                return False
        con = self._db()
        prev = {r[0]: r[1:] for r in con.execute('SELECT rel,m,z,v FROM archivos') if partir(r[0])[0] == rid}
        if not vistos and len(prev) > 20:
            raise OSError(self.VACIA)
        self.agregadas = 0
        nuevos = [r for r, (m, z) in vistos.items() if prev.get(r) != (m, z, VERSION_LECTURA)]
        hechos = 0
        avance(0, len(nuevos))
        with ThreadPoolExecutor(8) as ex:
            for i in range(0, len(nuevos), 64):
                if not seguir():
                    con.commit()
                    return False
                lote = nuevos[i:i + 64]
                for r, j in zip(lote, ex.map(lambda x: leer_archivo(base, partir(x)[1]), lote)):
                    if j['s'] or os.path.exists(self.ruta(r)):
                        con.execute('REPLACE INTO archivos VALUES(?,?,?,?,?)', (r, *vistos[r], VERSION_LECTURA, json.dumps(j)))
                    else:
                        errores.append(r)
                con.commit()
                hechos += len(lote)
                avance(hechos, len(nuevos))
        if not errores:
            con.executemany('DELETE FROM archivos WHERE rel=?', [(r,) for r in prev if r not in vistos])
            con.execute('REPLACE INTO extra VALUES(?,?)', ('imagenes:' + rid, json.dumps(imagenes)))
            dcue = {}
            for r in cues:
                try:
                    dcue[r] = leer_cue(self.ruta(r))
                except OSError:
                    pass
            con.execute('REPLACE INTO extra VALUES(?,?)', ('cues:' + rid, json.dumps(dcue)))
        con.commit()
        if prev:        # en la primera lectura todo es nuevo: no se anuncia
            self.agregadas = sum(r not in prev and r not in errores for r in nuevos)
        con.close()
        return True

    # ---------- orden ----------
    def cargar(self):
        con = self._db()
        filas = [(r, z, json.loads(j)) for r, z, j in con.execute('SELECT rel,z,j FROM archivos ORDER BY rel')]
        extra = {k: json.loads(j) for k, j in con.execute('SELECT k,j FROM extra')}
        con.close()
        imagenes, cues = {}, {}
        for rid in self.raices:
            imagenes.update(extra.get('imagenes:' + rid, extra.get('imagenes', {}) if not rid else {}))
            cues.update(extra.get('cues:' + rid, extra.get('cues', {}) if not rid else {}))
        self.imagenes = imagenes
        pistas = []
        for rel, z, j in filas:
            rid = partir(rel)[0]
            if rid in self.raices:
                pistas.append({'id': ident(rel), 'rel': rel, 'z': z, 'dir': os.path.dirname(rel), 'ini': 0, 'fin': 0, 'rid': rid,
                               'loc': bool(self.raices[rid].get('local')), 'alt': [], **j})
        pistas = self._aplicar_cues(pistas, cues)
        for p in pistas:
            c = self.correcciones.get(p['id'])
            if c:
                p['t'], p['a'] = c.get('t') or p['t'], c.get('a') or p['a']
        por_dir = defaultdict(list)
        for p in pistas:
            por_dir[(p['dir'], clave_album(p['al']) if p['al'] else None)].append(p)
        sueltas, grupos = [], defaultdict(list)
        for (d, k), ps in por_dir.items():
            dr = partir(d)[1]
            suelta = dr == '' or norm(dr.split('/')[0]) == 'varios' or not k
            cortos = [p for p in ps if NOMBRE_CORTO.match(os.path.basename(p['rel']))]
            if suelta or (len(cortos) == len(ps) and len(ps) < 4):
                sueltas += ps
                continue
            art = self._artista_album(ps)
            grupos[(norm(art), k)].append((d, art, ps))
        albumes = []
        for (_, k), dirs in grupos.items():
            albumes.append(self._unir(dirs))
        mejores = {(norm(artista_principal(p['a'] or '')), norm(p['t'])): p for a in albumes for p in a['ps']}
        self.varios = self._limpiar_sueltas(sueltas, mejores)
        albumes.sort(key=lambda a: (norm(a['ar']), a['y'] or 9999, norm(a['t'])))
        self.albumes = albumes
        self.todas = {p['id']: p for p in pistas}
        self.pistas = {p['id']: p for a in albumes for p in a['ps']}
        self.pistas.update({p['id']: p for p in self.varios})
        for a in albumes:
            for p in a['ps']:
                p['album'] = a

    @staticmethod
    def _aplicar_cues(pistas, cues):
        por_rel = {p['rel']: p for p in pistas}
        for rcue, (album, art, archivos, marcas) in cues.items():
            if len(archivos) != 1 or len(marcas) < 2:
                continue
            d = os.path.dirname(rcue)
            raiz = os.path.splitext(archivos[0])[0].lower()
            cand = [p for p in pistas if p['dir'] == d and os.path.splitext(os.path.basename(p['rel']))[0].lower() == raiz]
            if not cand:
                en_dir = [p for p in pistas if p['dir'] == d]
                cand = en_dir if len(en_dir) == 1 else []
            if not cand or cand[0]['rel'] not in por_rel or cand[0]['s'] < marcas[-1]['ini']:
                continue
            base = cand[0]
            del por_rel[base['rel']]
            for i, m in enumerate(marcas):
                fin = marcas[i + 1]['ini'] if i + 1 < len(marcas) else base['s']
                k = f"{base['rel']}#{m['n']}"
                por_rel[k] = {**base, 'id': ident(k), 't': m['t'] or f"Pista {m['n']}", 'a': m['a'] or art or base['a'], 'aa': art or base['aa'],
                              'al': album or base['al'], 'n': m['n'], 's': round(fin - m['ini'], 2), 'ini': m['ini'], 'fin': fin, 'alt': []}
        return list(por_rel.values())

    @staticmethod
    def _artista_album(ps):
        aas = Counter(p['aa'] for p in ps if p['aa'])
        if aas:
            aa = aas.most_common(1)[0][0]
            return VA if norm(aa) in ('various artists', 'various', 'va', 'varios artistas', 'varios') else aa
        nombres = [artista_principal(p['a']) for p in ps if p['a']]
        if not nombres:
            return VA
        c = Counter(norm(x) for x in nombres)
        k, n = c.most_common(1)[0]
        return next(x for x in nombres if norm(x) == k) if n >= 0.6 * len(nombres) else VA

    def _unir(self, dirs):
        """Un album puede estar en varias carpetas: gana la mejor calidad y se conservan las canciones que solo estan en la otra."""
        def puntaje(x):
            d, _, ps = x
            cals = sorted(p['c'] for p in ps)
            return (cals[len(cals) // 2], len(ps), ps[0]['loc'], bool(self.imagenes.get(d)))
        dirs = sorted(dirs, key=puntaje, reverse=True)
        elegidas, claves, ocultas = [], defaultdict(list), 0
        for d, _, ps in dirs:
            agregadas = []
            for p in sorted(ps, key=lambda p: -p['c']):
                k = norm(p['t'])
                igual = next((o for o in claves[k] if not p['s'] or not o['s'] or abs(p['s'] - o['s']) < 8), None)
                if igual:
                    igual['alt'].append(p)      # queda de reserva por si la mejor no esta disponible
                    ocultas += 1
                    continue
                agregadas.append(p)
                if p['rel'].count('#') == 0 and any(q is not p and norm(q['t']) == k and q['f'].split()[0] != p['f'].split()[0] for q in ps):
                    claves[k].append(p)
            for p in agregadas:
                if p not in claves[norm(p['t'])]:
                    claves[norm(p['t'])].append(p)
            elegidas += agregadas
        elegidas.sort(key=lambda p: (p['d'] or 1, p['n'] or 999, p['rel']))
        d0, art, _ = dirs[0]
        titulos = Counter(sin_marcas(p['al']) for p in elegidas)
        t = titulos.most_common(1)[0][0]
        fmt = Counter(p['f'] for p in elegidas).most_common(1)[0][0]
        return {'id': ident(f'{norm(art)}|{clave_album(t)}'), 't': t, 'ar': art, 'y': max((p['y'] for p in elegidas), default=0), 'f': fmt,
                'ps': elegidas, 'dirs': [d for d, _, _ in dirs], 'ocultas': ocultas}

    @staticmethod
    def _limpiar_sueltas(ps, mejores):
        """Quita copias repetidas entre las sueltas (misma cancion o mismo archivo con otro nombre)."""
        def orden(p):
            b = os.path.basename(p['rel'])
            return (-p['c'], not p['loc'], bool(NOMBRE_CORTO.match(b)), norm(partir(p['dir'])[1]) != 'varios', p['rel'])
        salida, por_nombre, por_archivo = [], defaultdict(list), {}
        for p in sorted(ps, key=orden):
            k = (norm(artista_principal(p['a'] or '')), norm(p['t']))
            huella = (p['z'], round(p['s'])) if not p['fin'] else None
            igual = por_archivo.get(huella) if huella else None
            if not igual and k[0]:
                igual = next((o for o in por_nombre[k] if abs(p['s'] - o['s']) < 4), None)
                m = mejores.get(k)
                if not igual and m and m['c'] >= p['c'] and abs(m['s'] - p['s']) < 6:
                    igual = m
            if igual:
                igual['alt'].append(p)
                continue
            por_nombre[k].append(p)
            if huella:
                por_archivo[huella] = p
            salida.append(p)
        salida.sort(key=lambda p: (not p['a'], norm(p['a'] or ''), norm(p['t'])))
        return salida

    def resumen(self):
        """Datos que usa la ventana."""
        gu = self.guardadas()

        def aqui(p):
            return any(q['rel'] in gu or (q['loc'] and q['rid'] in self.listas) for q in (p, *p['alt']))

        def pista(p):
            return [p['id'], p['t'], p['a'] or '', round(p['s']), p['f'], p['n'], os.path.basename(p['rel']), int(aqui(p)), sorted({q['rid'] for q in (p, *p['alt'])})]
        return {'albumes': [{'id': a['id'], 't': a['t'], 'ar': a['ar'], 'y': a['y'], 'f': a['f'], 'g': all(aqui(p) for p in a['ps']), 'loc': all(p['loc'] for p in a['ps']),
                             'mb': round(sum({p['rel']: p['z'] for p in a['ps']}.values()) / 1e6), 'ps': [pista(p) for p in a['ps']]} for a in self.albumes],
                'varios': [pista(p) for p in self.varios], 'gv': bool(self.varios) and all(aqui(p) for p in self.varios), 'lv': all(p['loc'] for p in self.varios),
                'sueltasG': [p['id'] for p in self.varios if aqui(p)], 'espacio': round((sum(gu.values()) + sum({p['rel'].split('#')[0]: p['z'] for p in self.todas.values() if p['loc']}.values())) / 1e6)}

    # ---------- copias sin conexion ----------
    def guardadas(self):
        out = {}
        for raiz, _, fs in os.walk(self.offline):
            for f in fs:
                if not f.endswith('.parcial'):
                    r = os.path.join(raiz, f)
                    out[os.path.relpath(r, self.offline)] = os.path.getsize(r)
        return out

    def copia(self, p):
        r = os.path.join(self.offline, p['rel'])
        if os.path.isfile(r):
            return r
        r = self.ruta(p['rel']) if p['loc'] else None
        return r if r and os.path.isfile(r) else None

    def donde(self, p):
        """(ruta, version, esta en este equipo) de la mejor copia disponible, o None."""
        for q in (p, *p['alt']):
            r = self.copia(q)
            if r:
                return r, q, True
            if q['rid'] in self.listas and not q['loc']:
                return self.ruta(q['rel']), q, False
        return None

    def olvidar(self, rid):
        """Quita una carpeta de la biblioteca y sus copias. No toca los originales."""
        con = self._db()
        claves = [r[0] for r in con.execute('SELECT rel FROM archivos') if partir(r[0])[0] == rid]
        self.quitar([{'rel': c, 'alt': []} for c in claves])
        con.executemany('DELETE FROM archivos WHERE rel=?', [(c,) for c in claves])
        con.executemany('DELETE FROM extra WHERE k=?', [('imagenes:' + rid,), ('cues:' + rid,)] + ([('imagenes',), ('cues',)] if not rid else []))
        con.commit()
        con.close()

    def guardar(self, ps, avance=lambda h, t: None, seguir=lambda: True):
        rels = {p['rel']: p['z'] for p in ps if not self.copia(p)}
        total = sum(rels.values())
        if shutil.disk_usage(self.offline).free < total + 2_000_000_000:
            raise OSError(self.LLENO)
        hecho = 0
        for rel, z in rels.items():
            dst = os.path.join(self.offline, rel)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            tmp = dst + '.parcial'
            try:
                with open(self.ruta(rel), 'rb') as f, open(tmp, 'wb') as g:
                    while True:
                        if not seguir():
                            raise InterruptedError
                        b = f.read(1 << 20)
                        if not b:
                            break
                        g.write(b)
                        hecho += len(b)
                        avance(hecho, total)
                    g.flush()
                    os.fsync(g.fileno())
                if os.path.getsize(tmp) != z:
                    raise OSError(self.CORTADA)
                os.replace(tmp, dst)
            finally:
                if os.path.exists(tmp):
                    os.unlink(tmp)

    def quitar(self, ps):
        """Borra solo copias propias, nunca la musica original."""
        raiz = os.path.realpath(self.offline)
        for p in [q for p in ps for q in (p, *p['alt'])]:
            r = os.path.realpath(os.path.join(raiz, p['rel']))
            if r.startswith(raiz + os.sep) and os.path.isfile(r):
                os.unlink(r)
                d = os.path.dirname(r)
                while d != raiz and not os.listdir(d):
                    os.rmdir(d)
                    d = os.path.dirname(d)

    # ---------- caratulas ----------
    def caratula(self, clave):
        """Ruta de la caratula reducida, o None. clave = id de album o de cancion."""
        if not re.fullmatch(r'[0-9a-f]{14}', clave):
            return None
        dst = os.path.join(self.dir_car, clave + '.png')
        nada = os.path.join(self.dir_car, clave + '.no')
        if os.path.exists(dst):
            return dst
        if os.path.exists(nada) and os.path.getmtime(nada) >= os.path.getmtime(self.db_ruta) - 1:
            return None
        with self._car_lock[clave]:
            if os.path.exists(dst):
                return dst
            a = next((x for x in self.albumes if x['id'] == clave), None)
            ps = a['ps'] if a else ([self.pistas[clave]] if clave in self.pistas else [])
            if not ps:
                return None
            datos = None
            todo = all(q['rid'] in self.listas for q in ps)
            if a:
                for d in a['dirs']:
                    rid = partir(d)[0]
                    if rid not in self.listas:
                        continue
                    n = self._mejor_imagen(self.imagenes.get(d, []))
                    if n:
                        try:
                            with open(os.path.join(self.ruta(d), n), 'rb') as f:
                                datos = f.read()
                            break
                        except OSError:
                            pass
            if datos is None:
                for p in ps[:2]:
                    r = self.donde(p)
                    datos = r and self._incrustada(r[0])
                    if datos:
                        break
            if datos and self._reducir(datos, dst):
                return dst
            if todo:
                open(nada, 'w').close()
            return None

    @staticmethod
    def _mejor_imagen(lista):
        def pts(x):
            n = os.path.splitext(x[0].lower())[0]
            if re.search(r'back|disc|cd|spek|^\d+$|jolly|inlay|tray|matrix|foto|bakk', n):
                return -1
            if n.startswith(('cover', 'folder')):
                return 5
            if 'front' in n:
                return 4
            return 1 if n == 'albumartsmall' else 3
        lista = [(pts(x), x[1], x[0]) for x in lista]
        lista = [x for x in lista if x[0] >= 0]
        return max(lista)[2] if lista else None

    @staticmethod
    def _incrustada(ruta):
        try:
            m = mutagen.File(ruta)
            if m is None:
                return None
            if getattr(m, 'pictures', None):
                return m.pictures[0].data
            tg = m.tags or {}
            if 'covr' in tg and tg['covr']:
                return bytes(tg['covr'][0])
            if hasattr(tg, 'getall') and tg.getall('APIC'):
                return tg.getall('APIC')[0].data
            if 'metadata_block_picture' in tg:
                import base64
                from mutagen.flac import Picture
                return Picture(base64.b64decode(tg['metadata_block_picture'][0])).data
        except Exception:
            pass
        return None

    @staticmethod
    def _reducir(datos, dst):
        import gi
        gi.require_version('GdkPixbuf', '2.0')
        from gi.repository import Gio, GLib, GdkPixbuf
        try:
            s = Gio.MemoryInputStream.new_from_bytes(GLib.Bytes.new(datos))
            pb = GdkPixbuf.Pixbuf.new_from_stream_at_scale(s, 420, 420, True, None)
            pb.savev(dst + '.tmp', 'png', [], [])
            os.replace(dst + '.tmp', dst)
            return True
        except GLib.Error:
            return False

    @staticmethod
    def colores(ruta):
        """Dos colores de la caratula para tenir el vidrio."""
        import gi
        gi.require_version('GdkPixbuf', '2.0')
        from gi.repository import GLib, GdkPixbuf
        try:
            pb = GdkPixbuf.Pixbuf.new_from_file_at_scale(ruta, 16, 16, False)
        except GLib.Error:
            return None
        px, n, rs = pb.get_pixels(), pb.get_n_channels(), pb.get_rowstride()
        cs = [tuple(px[y * rs + x * n + i] for i in range(3)) for y in range(16) for x in range(16)]
        sat = lambda c: max(c) - min(c)
        med = tuple(sum(c[i] for c in cs) // len(cs) for i in range(3))
        vivos = sorted(cs, key=sat)[-24:]
        viv = tuple(sum(c[i] for c in vivos) // len(vivos) for i in range(3))
        return ['#%02x%02x%02x' % med, '#%02x%02x%02x' % viv]
