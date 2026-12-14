# Sound in Task Zen

The 16 built-in tracks and four chimes play offline on the free plan. [My songs](README.md#my-songs) also lets you choose music from your library and save Apple Music and Spotify song links. The recordings below are separate from the software license.

## Classical recordings

| Work and original file | Recording | Status | Source filename for the build script |
| --- | --- | --- | --- |
| [Satie · Gymnopédie No. 1](https://commons.wikimedia.org/wiki/File:Erik_Satie_-_gymnopedies_-_la_1_ere._lent_et_douloureux.ogg) | Robin Alciatore, courtesy of Musopen | Public domain | `Satie.ogg` |
| [Bach · Prelude in C major, BWV 846](https://commons.wikimedia.org/wiki/File:Kimiko_Ishizaka_-_Bach_-_Well-Tempered_Clavier%2C_Book_1_-_01_Prelude_No._1_in_C_major%2C_BWV_846.ogg) | Kimiko Ishizaka, Open Well-Tempered Clavier | CC0 | `Prelude.ogg` |
| [Bach · Prelude from Cello Suite No. 1, BWV 1007](https://commons.wikimedia.org/wiki/File:Bach_Cello_Suite_1_Prelude_%28BWV_1007%29_Played_by_Chris.ogg) | Chris, uploaded by Fopseh | CC0 | `Cello.ogg` |
| [Chopin · Nocturne in E-flat major, Op. 9 No. 2](https://commons.wikimedia.org/wiki/File:Chopin.Nocturne.Es-Dur.opus.9.2.ogg) | Membeth | CC0 | `Nocturne.ogg` |
| [Tárrega · Gran Vals](https://commons.wikimedia.org/wiki/File:Francisco_T%C3%A1rrega_-_Gran_Vals.ogg) | Joni Ikäläinen | CC0 | `Waltz.ogg` |
| [Bach · Goldberg Variations, Aria, BWV 988](https://commons.wikimedia.org/wiki/File:Goldberg_Variations_BWV_988_01_Aria.flac) | Kimiko Ishizaka, Open Goldberg Variations | CC0 | `Goldberg.flac` |

The linked Wikimedia Commons pages document the recordings themselves, including the [CC0 dedication](https://creativecommons.org/publicdomain/zero/1.0/) or the performer's public domain release. Task Zen trims the leaders and tails, filters subsonic rumble, balances loudness and encodes each performance as stereo AAC.

## Nature sounds

| Sound and original file | Recording | Status | Source filename for the build script |
| --- | --- | --- | --- |
| [Rain & distant thunder](https://commons.wikimedia.org/wiki/File:Light_Rain_Distant_Thunder_July_5th_2016.wav) | kvgarlic | CC0 | `Rain.wav` |
| [Dawn chorus](https://commons.wikimedia.org/wiki/File:R%C3%A9veil_des_oiseaux.ogg) | Joseph Sardin, LaSonothèque | CC0 | `Dawn.ogg` |
| [Forest stream](https://commons.wikimedia.org/wiki/File:Swale.ogg) | Ksd5, Swale | CC0 | `Brook.ogg` |
| [Open fire](https://commons.wikimedia.org/wiki/File:Dry_grass_burning_in_open_fireplace.ogg) | ezwa, via PDSounds | Public domain | `Hearth.ogg` |
| [Desert night](https://www.nps.gov/subjects/sound/sounds-crickets.htm) | US National Park Service, Mojave National Preserve | Public domain | `Cricket.mp3` |
| [Pacific swells](https://www.nps.gov/subjects/sound/sounds-ocean.htm) | US National Park Service, Olympic National Park | Public domain | `OceanOlympicNP.mp3` |

The [National Park Service Sound Gallery](https://www.nps.gov/subjects/sound/gallery.htm) identifies its recordings as public domain. The nature mixes use filters, overlapping edits, loudness balancing and AAC encoding. Desert night and Open fire add a soft stereo layer to the field recordings. Pacific swells places two passages from the park recording over an original stereo surf bed. The National Park Service does not sponsor or endorse Task Zen.

## Original audio and rebuilding

First light, Under the canopy, Blue hour, Slow horizons and the Bloom chime come from [compose.py](../TaskZenTools/compose.py). The Check, Bowl and Drop chimes are synthesized by [soundscapes.py](../TaskZenTools/soundscapes.py).

The audio files are checked in. To reauthor them, install FFmpeg, put the originals from the table in one directory using the source filenames shown, then run these commands at the repository root. The scripts replace their own outputs under `ios/TaskZen/Media/`.

```sh
uv run --no-project --with numpy --with scipy python ios/TaskZenTools/compose.py
uv run --no-project --with numpy --with scipy --with pyloudnorm python ios/TaskZenTools/soundscapes.py /path/to/recordings
```
