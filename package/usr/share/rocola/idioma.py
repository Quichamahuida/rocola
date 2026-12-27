"""Textos que envia el programa. Los de la pantalla estan en ui/idioma.js."""
from gi.repository import GLib

EN = {
    'Algo falló. El detalle quedó en registro.txt.': 'Something went wrong. Details are in registro.txt.',
    'Se agregó 1 canción nueva a tu biblioteca.': '1 new song was added to your library.',
    'Se agregaron {x} canciones nuevas a tu biblioteca.': '{x} new songs were added to your library.',
    'Artista desconocido': 'Unknown artist',
    'Varios': 'Singles',
    'Lista': 'Playlist',
    'No pude reproducir «{x}».': 'Could not play “{x}”.',
    'No pude reproducir la canción.': 'Could not play the song.',
    'Esa canción está en una carpeta que ahora no responde.': 'That song is in a folder that is not available right now.',
    'Agregada a la cola.': 'Added to the queue.',
    '{x} canciones agregadas a la cola.': '{x} songs added to the queue.',
    'Agregada a «{x}».': 'Added to “{x}”.',
    'La carpeta «{x}» dejó de responder. Puedes seguir con la música de este equipo.': 'The folder “{x}” stopped responding. You can still play the music on this computer.',
    'La carpeta no responde. Revisa que esté conectada e intenta de nuevo.': 'The folder is not responding. Check that it is connected and try again.',
    'No pude leer «{x}».': 'Could not read “{x}”.',
    'La carpeta apareció vacía y no cambié nada.': 'The folder looked empty, so nothing was changed.',
    'No hay espacio suficiente en este equipo.': 'Not enough space on this computer.',
    'La copia quedó incompleta.': 'The copy was incomplete.',
    'No se guardó completo.': 'It was not fully saved.',
    'Esa música está sonando. Cambia de canción para quitarla.': 'That music is playing. Change the song to remove it.',
    'Carpeta de música': 'Music folder',
    'Esa carpeta ya está en la biblioteca.': 'That folder is already in the library.',
    'Esa carpeta está dentro de otra que ya agregaste, o la contiene.': 'That folder overlaps with one you already added.',
}
actual = 'es'


def elegir(preferido):
    """preferido: 'es', 'en' o 'auto' (idioma del sistema)."""
    global actual
    sistema = 'es' if GLib.get_language_names()[0].lower().startswith('es') else 'en'
    actual = preferido if preferido in ('es', 'en') else sistema
    return actual


def T(txt, x=''):
    return (EN.get(txt, txt) if actual == 'en' else txt).replace('{x}', str(x))
