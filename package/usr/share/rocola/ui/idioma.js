'use strict';
// El texto en español es la clave. Para sumar un idioma, agrega otra tabla como EN.
const EN = {
  'Álbumes': 'Albums', 'Artistas': 'Artists', 'Listas': 'Playlists', 'Varios': 'Singles', 'En este equipo': 'On this computer',
  'Lista': 'List', 'Carátulas': 'Covers', 'Modo compacto': 'Compact mode', 'Ampliar': 'Expand', 'Minimizar': 'Minimize', 'Cerrar': 'Close', 'Opciones': 'Options',
  'Elige una canción': 'Pick a song', 'Ecualizador': 'Equalizer', 'En cola': 'Queue', 'Aleatorio': 'Shuffle', 'Repetir': 'Repeat', 'Repetir una': 'Repeat one', 'Buscar': 'Search',
  'Buscar canción, álbum o artista': 'Search song, album or artist', 'Volumen': 'Volume', 'Posición en la canción': 'Position in the song', 'Secciones': 'Sections', 'Reproducción': 'Playback', 'Biblioteca': 'Library', 'Canciones en cola': 'Queued songs',
  'Anterior': 'Previous', 'Siguiente': 'Next', 'Reproducir': 'Play', 'Pausar': 'Pause', 'Agregar a favoritas': 'Add to favorites', 'Quitar de favoritas': 'Remove from favorites',
  'Título': 'Title', 'Artista': 'Artist', 'Formato': 'Format', 'Duración': 'Length', 'Guardar': 'Save', 'Desconocido': 'Unknown',
  'Biblioteca al día': 'Library up to date', 'Leyendo biblioteca': 'Reading library', 'Buscando carpetas': 'Looking for folders', 'Leyendo {a} de {b}': 'Reading {a} of {b}', '{x} sin conexión': '{x} offline', 'Volver a leer la biblioteca': 'Read the library again',
  'este equipo': 'this computer', 'Cancelar': 'Cancel', 'Quitar de este equipo': 'Remove from this computer', 'Guardar en este equipo': 'Save to this computer', 'Más opciones': 'More options',
  'No encontré nada con ese nombre.': 'Nothing found with that name.',
  'Aún no hay música en este equipo. Usa la flecha de un álbum de red para guardarlo, o agrega una carpeta local en Opciones.': 'There is no music on this computer yet. Use the arrow on a network album to save it, or add a local folder in Options.',
  'Leyendo tu biblioteca por primera vez. Puede tardar varios minutos; después solo se leen los cambios.': 'Reading your library for the first time. It can take several minutes; after that, only changes are read.',
  'No encontré música en tus carpetas.': 'No music found in your folders.', 'No puedo ver tus carpetas de música. Revisa que estén conectadas.': 'Your music folders are not reachable. Check that they are connected.',
  'Abriendo tu biblioteca.': 'Opening your library.', 'Nueva lista': 'New playlist', 'Ver todos': 'Show all', 'Canciones sueltas': 'Single songs', 'En Varios': 'In Singles', 'Por identificar': 'To identify', 'Favoritas': 'Favorites',
  'Marca canciones con el corazón y aparecerán aquí.': 'Mark songs with the heart and they will show up here.', 'Vacía. Agrega canciones con el botón de tres puntos.': 'Empty. Add songs with the three-dot button.',
  'Toca una canción y su álbum aparecerá aquí.': 'Click a song and its album will show up here.', 'Quitar de la cola': 'Remove from queue',
  'canción': 'song', 'canciones': 'songs', 'álbum': 'album', 'álbumes': 'albums',
  'Reproducir a continuación': 'Play next', 'Agregar a la cola': 'Add to queue', 'Agregar a «{x}»': 'Add to “{x}”', 'Agregar a una lista nueva': 'Add to a new playlist', 'Quitar de esta lista': 'Remove from this playlist', 'Corregir título y artista': 'Fix title and artist',
  'Corregir datos': 'Fix details', 'Crear': 'Create', 'Nombre': 'Name', 'Cambiar nombre': 'Rename', 'Borrar lista': 'Delete playlist', 'Borrar': 'Delete', '¿Borrar «{x}»? Las canciones no se borran.': 'Delete “{x}”? The songs are not deleted.',
  'Plano': 'Flat', 'Graves': 'Bass', 'Voces': 'Vocals', 'Noche': 'Night', 'Guardar como ajuste nuevo': 'Save as new preset', 'Volver al valor original': 'Reset this preset', 'Borrar este ajuste': 'Delete this preset', 'Ajuste nuevo': 'New preset', 'Elegir ajuste': 'Choose preset',
  'Carpetas de música': 'Music folders', 'Idioma': 'Language', 'Automático': 'Automatic', 'Acerca de Rocola': 'About Rocola', 'Agregar carpeta': 'Add folder', 'Agregar «{x}»': 'Add “{x}”', 'Listo': 'Done', 'Quitar': 'Remove',
  'Disponible': 'Available', 'Sin conexión': 'Offline', 'en este equipo': 'on this computer', 'red o disco externo': 'network or external drive',
  '¿Quitar «{x}» de la biblioteca? Tus archivos originales no se tocan. Se borran las copias que Rocola guardó en este equipo desde esa carpeta.': 'Remove “{x}” from the library? Your original files are not touched. Copies that Rocola saved on this computer from that folder are deleted.',
  '¿Dónde está tu música?': 'Where is your music?', 'Rocola solo lee tus archivos: no los mueve, no los cambia y no los sube a internet. Puedes sumar más carpetas después.': 'Rocola only reads your files: it does not move them, change them or upload them. You can add more folders later.',
  'Usar «{x}»': 'Use “{x}”', 'Elegir otra carpeta': 'Choose another folder', 'Elegir carpeta': 'Choose folder',
  'Versión {x}': 'Version {x}', 'Un reproductor para tu propia música, con el aire de los que usábamos a comienzos de los 2000.': 'A player for your own music, with the feel of the ones we used in the early 2000s.',
  'Idea y dirección de Quichamahuida, persona aficionada a la música y a la programación. El diseño se trabajó junto con Claude, una IA de Anthropic, que escribió el código.': 'Idea and direction by Quichamahuida, a music and programming hobbyist. The design was worked out together with Claude, an AI by Anthropic, which wrote the code.',
  'Software libre, licencia GPL 3 o posterior. Letra: Barlow, licencia OFL.': 'Free software, GPL 3 or later. Typeface: Barlow, OFL license.'
};
let lengua = 'es';
const T = (t, v) => { let s = lengua === 'en' ? (EN[t] ?? t) : t; if (v) for (const k in v) s = s.replace('{' + k + '}', v[k]); return s; };
function traducirPagina() {
  document.documentElement.lang = lengua;
  document.querySelectorAll('[data-t]').forEach((e) => { e.textContent = T(e.dataset.t); });
  document.querySelectorAll('[data-l]').forEach((e) => { e.setAttribute('aria-label', T(e.dataset.l)); if (e.hasAttribute('title')) e.title = T(e.dataset.l); });
}
