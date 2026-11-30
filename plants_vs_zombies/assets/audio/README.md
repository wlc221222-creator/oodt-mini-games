# Music and effects

The four active `music_*.ogg` tracks were rendered from `sounds/mainmusic.mo3`
in the user's locally installed game archive. Scene positions were checked
against `Music::PlayMusic` in the PvZ-Portable reference implementation:
https://github.com/wszqkzqk/PvZ-Portable/blob/main/src/Lawn/System/Music.cpp

- `music_garden.ogg`: Crazy Dave main theme, order 0x98.
- `music_choose.ogg`: Choose Your Seeds, order 0x7A.
- `music_day.ogg`: Grasswalk, order 0x00.
- `music_night.ogg`: Moongrains, order 0x30.

Music is by Laura Shigihara; original game audio rights belong to the respective
rightsholders, including PopCap Games / Electronic Arts. This is a local,
noncommercial course project; extraction does not grant redistribution rights.

The twelve non-music WAV effects are unchanged project-created synthesized
tones/noise. The three old synthesized `music_*.wav` files are retained as
historical assets and are not played. `tools/generate_pvz_audio.py` regenerates
the synthetic WAVs only, never overwriting the original-game OGG tracks.
Playback uses pygame; the renderer and conversion tools are not runtime dependencies.
