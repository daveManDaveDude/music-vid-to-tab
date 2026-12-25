# Adding a guitar recording

Start with [the lesson workflow](../ASTRA.md#guitar) and [Jack’s example](../lessons/Out-Getting-Ribs.json). Set `instrument` to `"guitar"` and enter the six open pitches from the lowest string to the highest. Include octaves to distinguish strings with the same name. Omitting `tuning` gives standard E2 A2 D3 G3 B3 E4.

For the example, keep the masked, full-length recording in `recordings/Out-Getting-Ribs-Hands.mp4`. Its clock matches the original. The player uses the interval from the first bar to `end_ms`. The source should already contain any privacy edits, since the builder crops and embeds the selected footage and creates a cover from it.

```powershell
$python = ".\.work\venv\Scripts\python.exe"
& $python src/analyse.py recordings/Out-Getting-Ribs-Hands.mp4 Out-Getting-Ribs --instrument guitar --tuning D2 A2 D3 'F#3' B3 E4
& $python src/build.py lessons/Out-Getting-Ribs.json --check
& $python src/build.py lessons/Out-Getting-Ribs.json --player-only
```

Review the suggested string/fret pairs in `.work/<id>/attacks.csv` against the fretting hand. Listen for quiet strings, sympathetic vibration and repeated plucks. Use `--assets-only` to build the scores and MIDI without media.

## Reading a stroke

Each item in a bar’s `notes` represents one written position. This example picks two strings 65 ms apart and lets them ring together.

```json
{
  "slot": 0,
  "units": 2,
  "strings": [
    {"string": 6, "fret": 0, "at_ms": 1000, "length_ms": 900, "velocity": 85},
    {"string": 3, "fret": 0, "at_ms": 1065, "length_ms": 650, "velocity": 78}
  ]
}
```

- String 1 is the highest and appears at the top of the tab. String 6 is the lowest. Fret 0 means open. Frets go up to 24.
- List strings in attack order. Use absolute source milliseconds and stop each note before the same string plays again. The player and MIDI keep the separate times, even when two strings play the same pitch. A wavy line marks a chord rolled over at least 60 ms.
- Count `slot` and `units` in eighths. Lengths can be 0.5, 1, 1.5, 2, 3, 4, 6 or 8. Pair sixteenths or follow a dotted eighth on a beat with a sixteenth. Use 2/4, 3/4 or 4/4. An optional pickup and short ending use the bar’s `slots` field.
- On a stroke use `tech` of `H` for a hammer-on or `R` for a pull-off. The default is `F` for a picked note.
- For a continuous slide add e.g. `"slide": {"to": 7, "start_ms": 1100, "end_ms": 1280}` to a fretted string. Give the stroke at least two eighths. The landing appears one column later and uses the same MIDI attack. Both frets must be above zero and at most 12 frets apart.
- For a held ending use `"fermata": true` on the last stroke when it starts after the downbeat and fills the rest of the bar. MIDI stretches the closing chord separately.

Guitar sounds one octave below the treble staff. The current score uses one written rhythm, with independent string durations in playback. Chords needing offset noteheads for neighbouring pitches, extended ledger lines, separate written voices, triplets and changing metres need further notation support. Keep uncertain passages in `review` until resolved.
