# Rocola

A floating music player for your own files, with the feel of the jukebox players of the early 2000s.
*Un reproductor flotante para tu propia música, con el aire de los de comienzos de los 2000. [Español abajo](#español).*

- Floats over your desktop: no window frame, a turning record, and a compact mode.
- Reads several folders at once: local, external drives and network shares. It never changes your files.
- Same album in two places? It shows the best quality and falls back to the other copy if a folder goes offline.
- Saves network albums to your computer for offline listening.
- Looks for new music every time you open it.
- 10-band equalizer, playlists, favorites, gapless playback, media keys.
- FLAC, WAV, ALAC, AAC, MP3, OGG, Opus, WMA, and single-file albums with a `.cue` sheet.
- English and Spanish. No account, no ads, no tracking, no internet use.

![Rocola](docs/rocola.png)

## Install (Ubuntu 24.04 or later)

Download the `.deb` file from [Releases](https://github.com/Quichamahuida/rocola/releases) and run, in the folder where you saved it:

    sudo apt install ./rocola_2.1.1_all.deb

## Run from source

    sudo apt install python3-gi python3-mutagen gir1.2-gtk-4.0 gir1.2-webkit-6.0 gir1.2-gstreamer-1.0 \
      gstreamer1.0-plugins-good gstreamer1.0-plugins-ugly gstreamer1.0-libav
    python3 package/usr/share/rocola/rocola.py

Build the package with `dpkg-deb --root-owner-group -b package/ rocola.deb`, where `package/` holds the `DEBIAN` and `usr` folders.

## Reporting a problem

Say your Ubuntu version and what you were doing, and attach `~/.local/share/rocola/registro.txt` if it exists. It can contain names of your music files. Open an [issue](https://github.com/Quichamahuida/rocola/issues) or write to belmaquija@gmail.com.

## Authorship and AI disclosure

The idea, the references and the decisions come from Quichamahuida, a music and programming hobbyist, not a professional developer. The design was worked out together with Claude, an AI by Anthropic, which wrote the code and this documentation. Human reviews and contributions are welcome.

## License

GPL-3.0-or-later. Typeface: Barlow Semi Condensed, SIL Open Font License.

---

## Español

- Flota sobre el escritorio: sin marco de ventana, con un vinilo que gira y un modo compacto.
- Lee varias carpetas a la vez: locales, discos externos y de red. Nunca modifica tus archivos.
- Si un álbum está en dos lugares, muestra la mejor calidad y usa la otra copia si una carpeta se desconecta.
- Guarda álbumes de red en tu equipo para escucharlos sin conexión.
- Busca música nueva cada vez que la abres.
- Ecualizador de 10 bandas, listas, favoritas, paso continuo entre canciones y teclas multimedia.
- FLAC, WAV, ALAC, AAC, MP3, OGG, Opus, WMA y álbumes de un solo archivo con índice `.cue`.
- Español e inglés. Sin cuenta, sin publicidad, sin rastreo y sin usar internet.

**Instalar (Ubuntu 24.04 o posterior):** descarga el archivo `.deb` desde [Releases](https://github.com/Quichamahuida/rocola/releases) y, en la carpeta donde lo guardaste, ejecuta `sudo apt install ./rocola_2.1.1_all.deb`

**Informar un problema:** indica tu versión de Ubuntu y qué estabas haciendo, y adjunta `~/.local/share/rocola/registro.txt` si existe. Puede contener nombres de tus archivos de música. Abre un [issue](https://github.com/Quichamahuida/rocola/issues) o escribe a belmaquija@gmail.com.

**Autoría y uso de IA:** la idea, las referencias y las decisiones son de Quichamahuida, persona aficionada a la música y a la programación, que no es programadora profesional. El diseño se trabajó junto con Claude, una IA de Anthropic, que escribió el código y esta documentación. Se agradecen revisiones y aportes.
