# Add a euphonium tune

A new performance needs the original video and one reviewed JSON file in `lessons/`. The [worked example](../lessons/Away-in-a-Manger.json) is Janet playing *Away in a Manger*. The player shows her portrait video and valve movements together. The score starts in B-flat treble clef and can switch to concert bass clef.

## Record and review

Keep the camera steady. Include the three top pistons and the hand that operates a side valve. A portrait frame works well. Leave a little silence before and after the performance. Keep the original recording intact because all timings use its clock.

For assisted transcription, provide the video path and the [euphonium prompt in ASTRA.md](../ASTRA.md#euphonium). For a manual pass, complete the [one-time setup](../README.md#build-the-example-without-a-video) and run these PowerShell commands from the project root. Replace the example ID and file path for each take.

```powershell
$python = ".\.work\venv\Scripts\python.exe"
$id = "Evening-Carol"
$video = "recordings/$id.mp4"
$lesson = "lessons/$id.json"
& $python src/analyse.py $video $id --instrument euphonium --valve-count 4
Import-Csv ".work/$id/attacks.csv" | Select-Object -First 12
```

Use `--valve-count 3` for a three-valve instrument. The analyser reports the displayed dimensions and suggests concert pitches, valve combinations, start and end times, and levels. It looks for stable pitches and dips between repeated notes. A split attack can produce a short extra pitch. A soft tongue can be missed. Check the sound against the video, especially at breaths, partial changes and repeated notes. The start of a stable pitch may follow the actual attack.

## Write the metadata

Create `lessons/Evening-Carol.json` for this example. The following invented exercise demonstrates a one-beat pickup and two beats in the last measure. Replace all timings, pitches and credits for your own take. Use a unique ID. The example assumes a 480 × 854 video.

```json
{
  "version": 1,
  "id": "Evening-Carol",
  "instrument": "euphonium",
  "song": "Evening Carol",
  "artist": "",
  "performer": "",
  "style": "Exercise",
  "video": "../recordings/Evening-Carol.mp4",
  "crop": [0, 0, 480, 854],
  "valve_count": 4,
  "notation": "treble",
  "meter": "3/4",
  "flats": 1,
  "gain_db": 0,
  "end_ms": 4100,
  "review": [],
  "bars": [
    {"start_ms": 500, "slots": 2, "notes": [
      {"slot": 0, "pitch": "C3", "valves": [4], "units": 2, "at_ms": 500, "length_ms": 540}
    ]},
    {"start_ms": 1100, "notes": [
      {"slot": 0, "pitch": "F3", "valves": [], "units": 2, "at_ms": 1100, "length_ms": 550},
      {"slot": 2, "pitch": "G3", "valves": [1, 2], "units": 2, "at_ms": 1700, "length_ms": 570},
      {"slot": 4, "pitch": "A3", "valves": [2], "units": 2, "at_ms": 2300, "length_ms": 560}
    ]},
    {"start_ms": 2900, "slots": 4, "notes": [
      {"slot": 0, "pitch": "Bb3", "valves": [], "units": 4, "at_ms": 2900, "length_ms": 1120}
    ]}
  ]
}
```

| Field | How to set it |
| --- | --- |
| `instrument` | Use `"euphonium"`. Omission selects the existing bass guitar format. Omit bass fields such as `tuning`, `bassist`, `play` and `tech`. |
| `video`, `crop` | Resolve the source relative to the JSON. Give left, top, width and height in even pixels of the displayed frame. Preserve the portrait aspect and keep both hands in view. |
| `valve_count` | Use 3 or 4. Four means three top valves plus a left-hand side valve. The camera view shows 3, 2, 1 from left to right. |
| `notation` | `"treble"` is the default. Choose `"bass"` to start in concert bass clef. Both scores are generated either way. |
| `meter`, `slots` | Choose 2/4, 3/4 or 4/4 for the whole tune. Each beat uses two eighth-note slots. A full 3/4 bar has six slots. Give a shorter `slots` value for a pickup or partial ending. The pickup precedes numbered bar 1. |
| `flats`, `sharps` | Enter the concert signature once, using up to four flats or two sharps. The treble part moves two steps clockwise on the circle of fifths. Concert F major has one flat and becomes written G major with one sharp. |
| `pitch` | Use concert pitch from E2 through F4, for example `"Bb3"` or `"F#3"`. MIDI stays at concert pitch. A concert C3 appears as D4 in B-flat treble clef and C3 in bass clef. |
| `valves` | Give the actual pressed valve numbers, e.g. `[1,2]`, or `[]` for open. Omitting this field uses a conventional fingering. Check the video for alternatives such as valve 4 in place of 1 and 3. |
| `slot`, `units` | Written start from zero and duration in eighths. Lengths include 1, 2, 3, 4, 6 and 8 when they fit the bar. Use 0.5 only for paired sixteenths. Gaps print as eighth rests. |
| `start_ms`, `end_ms` | Use the original recording’s clock for each bar boundary and the end of the last written beat. Include time for the final release. |
| `at_ms`, `length_ms` | Record the measured attack and audible duration in milliseconds. Avoid overlaps. Leave space for breaths. A second tongued attack needs a second note even if the valves stay still. |
| `tie_units` | For a note held into the next measure, let its written duration reach the bar line. Specify the number of slots held in the next bar and include the full sound in `length_ms`. Leave those next slots free. |
| `velocity`, `gain_db` | Optional MIDI velocity per note, 1–127, default 95. Recording gain applies to the whole take and has peak protection. |
| `review` | List unresolved questions with timestamps. Clear them after review. Unresolved lessons cannot build. |

Use single-note lines. Chords, tuplets, meter changes, four valves in one row and pitch ranges outside these limits need further support. Ask for a notation or instrument extension when needed.

## Build and verify

```powershell
& $python src/build.py $lesson --check
if ($LASTEXITCODE -eq 0) { & $python src/build.py $lesson }
```

Add `--assets-only` to either command when the video is unavailable. A full build refreshes the local library. Publishing requires a separate request.

Open `output/lessons/<id>/index.html`. Check that the note highlight follows the recording, the valve numbers match the hands and the video stays still while the score scrolls. Switch clefs during a held note. Loop a passage at half speed in both recording and MIDI modes. Confirm the PDF button changes with the clef.

| Output | Purpose |
| --- | --- |
| `<id>-Euphonium-Bb-Treble.pdf` | B-flat treble part for brass band players. |
| `<id>-Euphonium-Concert-Bass.pdf` | Concert-pitch bass clef part. |
| `<id>-Euphonium.mid` | Concert-pitch MIDI with measured timings. External players receive the General MIDI tuba program, zero-based 58. The browser synthesises a brass tone using the recording’s harmonic balance. |
| `index.html` | Offline player with video, audio, score, valve animation and downloads. |
| `cover.jpg`, `opening.svg` | Library image and opening music preview. |

The HTML embeds the performance. Keep the original file under an ignored recording folder. Review the local library before sharing a commit or publishing a performance.

For the transposition and fingering reference, see the [University of Mississippi euphonium chart](https://olemiss.edu/lowbrass/lowbrassmethods/charts/euphoniumtcfingering.pdf).
