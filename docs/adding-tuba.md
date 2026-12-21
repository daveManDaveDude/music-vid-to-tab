# Add a tuba performance

Use one recording and one reviewed JSON file per take. [Ceirion’s Troika](../lessons/Troika.json) is a complete E♭ example with a pickup, a pause and a pedal-note cadenza. For assisted transcription, send the [tuba prompt](../ASTRA.md#tuba) along with the file.

## Record and analyse

Keep the instrument, right-hand fingers and left-hand side valve in the picture. Record a short tail after the last pedal dies away. Identify the instrument’s open pitch. An E♭ bass and a B♭ bass can play the same sounding note with different fingerings.

Follow the [one-time setup](../README.md#build-the-example-without-a-video), then run these commands in PowerShell. Change the ID, path, key and valve count for the next take.

```powershell
$python = ".\.work\venv\Scripts\python.exe"
$id = "Pedal-Study"
$video = "recordings/$id.mp4"
& $python src/analyse.py $video $id --instrument tuba --tuba-key Eb --valve-count 4
Import-Csv ".work/$id/attacks.csv" | Format-Table
```

The CSV estimates concert pitch, source times, loudness, valves and partial. Partial 1 is the pedal for that valve combination. Look for harmonics that are multiples of the same frequency. A phone can record very little of the pedal itself. Inspect both hands when a pitch changes. The same valve combination can sound different partials and the same pitch may have several fingerings.

## Write the lesson

Save the following example as `lessons/Pedal-Study.json` and replace the example timings and notes with the actual performance. These two bars show how a change of register can happen while keeping the fourth valve down. The builder suggests fingerings when the `valves` field is omitted. Enter what the player actually used after checking the video.

```json
{
  "version": 1,
  "id": "Pedal-Study",
  "instrument": "tuba",
  "tuba_key": "Eb",
  "valve_count": 4,
  "song": "Pedal Study",
  "artist": "",
  "performer": "",
  "style": "Register study",
  "video": "../recordings/Pedal-Study.mp4",
  "crop": [0, 0, 480, 854],
  "notation": "treble",
  "meter": "2/4",
  "flats": 2,
  "end_ms": 4500,
  "review": [],
  "sections": [{"name": "Cadenza", "start_bar": 2}],
  "bars": [
    {"start_ms": 500, "notes": [
      {"slot": 0, "pitch": "Bb2", "units": 2, "at_ms": 500, "length_ms": 750},
      {"slot": 2, "pitch": "F2", "units": 2, "at_ms": 1500, "length_ms": 870}
    ]},
    {"start_ms": 2500, "notes": [
      {"slot": 0, "pitch": "Bb1", "units": 2, "at_ms": 2500, "length_ms": 450, "staccato": true},
      {"slot": 2, "pitch": "Bb0", "units": 2, "at_ms": 3500, "length_ms": 820}
    ]}
  ]
}
```

| Field | Meaning |
| --- | --- |
| `tuba_key` | Required. Use `Eb` for an E♭ bass or `Bb` for a B♭ contrabass. |
| `valve_count` | 3 or 4. The four-valve diagram shows three top pistons and a side valve. |
| `notation` | Start in transposed `treble` (default) or concert `bass`. Both PDFs are always built. |
| `flats`, `sharps` | Concert key signature. Each written part must stay within four flats or sharps. |
| `pitch`, `valves` | Concert note from Bb0 through Bb3 and an optional array of valve numbers. Use `[]` for open, `[1, 2]` for first and second, or `[4]` for fourth. |
| `meter`, `slots` | 2/4, 3/4 or 4/4. Each beat has two eighth-note slots. Shorten the first or last bar for a pickup or partial ending. |
| `slot`, `units` | Written onset from zero and length in eighths. Use 1, 2, 3, 4, 6, 8 or paired 0.5 units. Leave gaps for rests. |
| `start_ms`, `at_ms`, `length_ms`, `end_ms` | Absolute source bar start, note attack, sounding duration and lesson end. Preserve breaths and rubato. |
| `velocity`, `staccato`, `tie_units` | MIDI strength from 1 to 127, optional printed dot and optional continuation into the next bar without another attack. |
| `sections` | Define [named sections](../README.md#practice-sections) using the printed bar numbers. In *Troika*, the cadenza starts at bar 9 after a pickup and eight full bars. |
| `review` | Record unresolved pitches, fingerings and timestamps here. A nonempty list blocks building. |

A written middle C sounds E♭2 on E♭ bass or B♭1 on B♭ bass in [brass band treble notation](https://www.ibew.org.uk/dvarch/DV01735.pdf#page=20). MIDI always uses the concert pitch. Under an **8vb** bracket, play an octave below the printed note. The player's pitch label already accounts for that octave. The frequency display gives the standard concert frequency for the note in either clef.

Fingerings use ideal valve intervals. Check alternatives and the actual instrument’s [fourth valve and compensation](https://www.yamaha.com/en/musical_instrument_guide/tuba/play/play002.html). The engine models a single line, three top valves and an optional side valve. Flag five-valve fingerings, unusual tunings, multiphonics, triplets or passages that cannot be represented with the supported rhythms before building.

## Build and check

```powershell
& $python src/build.py "lessons/$id.json" --check
if ($LASTEXITCODE -eq 0) { & $python src/build.py "lessons/$id.json" --player-only }
```

Open `output/lessons/<id>/index.html`. Check the first attack, a change of partial, every pedal and the final release. Change clefs during playback. Verify the valves stay down on a sustained fingering, the score follows each note and the frequency stays at concert pitch. Try the cadenza shortcut and both audio sources at half speed. Check each PDF against its on-screen part and listen to the downloaded MIDI. The built-in synth reinforces low harmonics that phone microphones can miss. Other MIDI players use their own tuba sound.

Use `--assets-only` for MIDI and PDFs without the recording. Omit `--player-only` from the full build when you intend to update the local library and `dist/`. The HTML contains the performance. Publish only when requested.
