# Song bank

Every file here is loaded by `simlab/common/bounce_plan.py` and can be picked by the music
templates (2D `marble_music`, 3D `marble_xylophone`). No code change is needed to add a song.

- `<key>.json`: `{"name", "composer", "bpm", "license", "notes": [[midi, beats], ...]}`,
  a single melody line, about 16-30 s, MIDI 48-91.
- `<key>.mid` / `<key>.midi`: a standard MIDI file. The highest note at each onset becomes the
  melody (drums ignored), snapped to 16ths and shifted by octaves into the bars' range.
  The video title uses the file name (`my_song.mid` -> "My Song"), so name files clearly.

Owner-supplied MIDI files are the owner's responsibility. The bi-weekly review only adds
public-domain melodies. No self-composed songs (owner's rule).
