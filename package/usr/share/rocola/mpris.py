"""Teclas multimedia y panel de Ubuntu (interfaz estandar MPRIS)."""
import os

from gi.repository import Gio, GLib

XML = '''<node><interface name="org.mpris.MediaPlayer2">
<method name="Raise"/><method name="Quit"/>
<property name="CanQuit" type="b" access="read"/><property name="CanRaise" type="b" access="read"/><property name="HasTrackList" type="b" access="read"/>
<property name="Identity" type="s" access="read"/><property name="DesktopEntry" type="s" access="read"/>
<property name="SupportedUriSchemes" type="as" access="read"/><property name="SupportedMimeTypes" type="as" access="read"/></interface>
<interface name="org.mpris.MediaPlayer2.Player">
<method name="Next"/><method name="Previous"/><method name="Pause"/><method name="PlayPause"/><method name="Stop"/><method name="Play"/>
<method name="Seek"><arg direction="in" type="x"/></method>
<method name="SetPosition"><arg direction="in" type="o"/><arg direction="in" type="x"/></method>
<signal name="Seeked"><arg type="x"/></signal>
<property name="PlaybackStatus" type="s" access="read"/><property name="Rate" type="d" access="read"/><property name="Metadata" type="a{sv}" access="read"/>
<property name="Volume" type="d" access="read"/><property name="Position" type="x" access="read"/><property name="MinimumRate" type="d" access="read"/>
<property name="MaximumRate" type="d" access="read"/><property name="CanGoNext" type="b" access="read"/><property name="CanGoPrevious" type="b" access="read"/>
<property name="CanPlay" type="b" access="read"/><property name="CanPause" type="b" access="read"/><property name="CanSeek" type="b" access="read"/>
<property name="CanControl" type="b" access="read"/></interface></node>'''
RUTA = '/org/mpris/MediaPlayer2'
REP = 'org.mpris.MediaPlayer2.Player'
V = GLib.Variant


class Mpris:
    def __init__(self, app):
        self.app, self.con = app, None
        try:
            self.con = Gio.bus_get_sync(Gio.BusType.SESSION, None)
            for i in Gio.DBusNodeInfo.new_for_xml(XML).interfaces:
                self.con.register_object(RUTA, i, self._metodo, self._prop, None)
            Gio.bus_own_name_on_connection(self.con, 'org.mpris.MediaPlayer2.rocola', Gio.BusNameOwnerFlags.NONE, None, None)
        except Exception:
            self.con = None

    def _metodo(self, _c, _s, _p, _i, m, args, inv):
        a = self.app
        s = a.son.quiere
        if m == 'Raise':
            a.win.present()
        elif m == 'Quit':
            a.win.close()
        elif m == 'PlayPause' or (m == 'Play' and not s) or (m in ('Pause', 'Stop') and s):
            a.cmd_play({})
        elif m == 'Next':
            a.cmd_next({})
        elif m == 'Previous':
            a.cmd_prev({})
        elif m == 'Seek':
            a.cmd_pos({'s': a.son.posicion() + args.unpack()[0] / 1e6})
        elif m == 'SetPosition':
            a.cmd_pos({'s': args.unpack()[1] / 1e6})
        inv.return_value(None)

    def _estado(self):
        return 'Playing' if self.app.son.quiere else 'Paused' if self.app.actual() else 'Stopped'

    def _meta(self):
        p = self.app.actual()
        if not p:
            return V('a{sv}', {})
        a = p.get('album')
        d = {'mpris:trackid': V('o', '/io/github/quichamahuida/rocola/p' + p['id']), 'mpris:length': V('x', int(p['s'] * 1e6)), 'xesam:title': V('s', p['t']),
             'xesam:artist': V('as', [p['a'] or 'Artista desconocido']), 'xesam:album': V('s', a['t'] if a else p['al'] or '')}
        car = os.path.join(self.app.bib.dir_car, (a['id'] if a else p['id']) + '.png')
        if os.path.exists(car):
            d['mpris:artUrl'] = V('s', GLib.filename_to_uri(car, None))
        return V('a{sv}', d)

    def _prop(self, _c, _s, _p, _i, n):
        fijas = {'Identity': V('s', 'Rocola'), 'DesktopEntry': V('s', 'io.github.quichamahuida.Rocola'), 'HasTrackList': V('b', False), 'Rate': V('d', 1.0),
                 'MinimumRate': V('d', 1.0), 'MaximumRate': V('d', 1.0), 'SupportedUriSchemes': V('as', []), 'SupportedMimeTypes': V('as', [])}
        if n in fijas:
            return fijas[n]
        if n == 'PlaybackStatus':
            return V('s', self._estado())
        if n == 'Metadata':
            return self._meta()
        if n == 'Volume':
            return V('d', self.app.e['vol'] / 100)
        if n == 'Position':
            return V('x', int(self.app.son.posicion() * 1e6))
        return V('b', True)

    def cambio(self):
        if self.con:
            self.con.emit_signal(None, RUTA, 'org.freedesktop.DBus.Properties', 'PropertiesChanged',
                                 V('(sa{sv}as)', (REP, {'PlaybackStatus': V('s', self._estado()), 'Metadata': self._meta()}, [])))

    def salto(self, s):
        if self.con:
            self.con.emit_signal(None, RUTA, REP, 'Seeked', V('(x)', (int(s * 1e6),)))
