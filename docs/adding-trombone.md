# Add a trombone lesson

Give the assistant the video path, performer and tune with the [trombone prompt in ASTRA.md](../ASTRA.md#trombone). For a manual transcription, follow the steps below. [Brychan’s Silent Night](../lessons/Silent-Night.json) is a complete example. Future takes only need a recording and a new JSON file.

## Record and analyse

Film from the slide side. Use a landscape frame wide enough for the player's hand at full reach. Keep the mouthpiece, bell rim, moving hand brace and left thumb in shot. Allow a little silence before and after playing. Use the untrimmed recording as the clock for every time measurement.

After the [one-time setup](../README.md#build-the-example-without-a-video), run the following in PowerShell from the project root. Choose a fresh ID and replace the path with your own recording.

```powershell
$python = ".\.work\venv\Scripts\python.exe"
$id = "Slide-Study"
$video = "recordings/$id.mp4"
$lesson = "lessons/$id.json"
& $python src/analyse.py $video $id --instrument trombone
Import-Csv ".work/$id/attacks.csv" | Select-Object -First 12
```

The analyser prints the displayed frame dimensions and writes a CSV of candidate notes. Each row gives the source start and end in milliseconds, concert pitch, possible positions and relative level. In the position column, `6/V1/V6` means sixth on the straight horn, or first or extended sixth with the F attachment. Only the first of these is the usual straight-horn choice. V stands for the F valve. Check the video before choosing.

## Check the hands and the sound

- Start with a clear first position. Compare the moving crossbar with the fixed brace and bell at the middle of each sustained note. Allow for perspective and tuning adjustments. A change of camera angle changes the pixel distances.
- Listen for the fundamental and the spacing between harmonics. In first position, B♭2, F3, B♭3 and D4 are different partials of the same tube. A stationary slide can mean a pitch change or a repeated attack. Check the tongue and the sound.
- Compare alternate positions with the recorded hand. A concert F3 can be played in first or sixth. On an instrument with an F attachment, a concert C3 in first position needs the trigger. Watch for the left thumb moving just before the attack.
- Inspect quick movements a few frames at a time. Ignore a passing pitch in a normal slide change. Mark genuine re-articulations separately. Keep the full duration of a held note across a bar line.
- Check uncertain notes against the [University of Mississippi slide chart](https://olemiss.edu/lowbrass/lowbrassmethods/charts/tromboneposition.pdf). Keep timestamped questions in `review` until resolved.

## Write the metadata

Save UTF-8 JSON in `lessons/Slide-Study.json`. This invented exercise uses an 854 × 480 frame. It contrasts two positions for F3, a third-position E♭3 and a trigger C3. Replace the timings, notes and credits for the new take.

```json
{
  "version": 1,
  "instrument": "trombone",
  "id": "Slide-Study",
  "song": "Slide Study",
  "artist": "",
  "performer": "",
  "style": "Exercise",
  "video": "../recordings/Slide-Study.mp4",
  "crop": [0, 0, 854, 480],
  "notation": "treble",
  "meter": "3/4",
  "flats": 2,
  "gain_db": 1,
  "end_ms": 4200,
  "review": [],
  "bars": [
    {"start_ms": 600, "notes": [
      {"slot": 0, "pitch": "F3", "position": 1, "units": 2, "at_ms": 600, "length_ms": 515},
      {"slot": 2, "pitch": "F3", "position": 6, "units": 2, "at_ms": 1200, "length_ms": 480},
      {"slot": 4, "pitch": "Eb3", "position": 3, "units": 2, "at_ms": 1800, "length_ms": 520}
    ]},
    {"start_ms": 2400, "notes": [
      {"slot": 0, "pitch": "C3", "position": 1, "trigger": true, "units": 2, "at_ms": 2400, "length_ms": 560},
      {"slot": 2, "pitch": "Bb2", "position": 1, "units": 4, "at_ms": 3000, "length_ms": 1120}
    ]}
  ]
}
```

| Field | Meaning |
| --- | --- |
| `instrument`, `id` | Use `"trombone"` and a unique filename-safe ID. Use the same ID for the JSON filename. |
| `video`, `crop` | The path is relative to the JSON. Use even pixel values for left, top, width and height in the displayed frame. |
| `pitch` | Sounding concert pitch, E2–F4. Use names like `Bb3` or `F#3`. Store the concert octave even if reading a treble part. |
| `position` | Integer 1–7 with the slide closed at 1. Omitting it selects the first supported position for that pitch and trigger state. Always enter the observed position when known. The engine validates the combination and derives its partial. |
| `trigger` | Optional boolean, false by default. Set true for each F-attachment note, using positions 1–6 on the longer tube. Use a number in `position` even when the PDF shows V1. |
| `notation` | Default `"treble"` for B♭ treble, written a major ninth above concert pitch. Set `"bass"` to open in concert bass clef. Both PDFs and one concert-pitch MIDI are produced either way. |
| `flats`, `sharps` | Enter one concert key signature, up to four flats or two sharps. For example, concert B♭ major has two flats and becomes C major for B♭ treble. |
| `meter`, `slots` | Use 2/4, 3/4 or 4/4. Each quarter beat is two eighth-note slots. Use a shorter `slots` in the first or last bar for a pickup or partial ending. |
| `slot`, `units` | Written start from zero, then duration in eighths. Use 1, 2, 3, 4, 6 or 8 when they fit. Use 0.5 only in pairs. Leave gaps for rests. An empty `notes` list in a full bar gives a measure rest. |
| `start_ms`, `end_ms` | Absolute bar starts and the end of the final written beat in the source recording. Start on the first played note and include the last release. |
| `at_ms`, `length_ms` | Actual attack in source milliseconds and audible duration. Leave space for breaths and avoid overlaps. |
| `tie_units` | Finish a written note at the bar line and specify how many slots it continues into the next bar. Leave those slots free and include the entire sustain in `length_ms`. |
| `gain_db`, `velocity` | Optional recording gain in dB with peak protection, and optional per-note MIDI velocity from 1 to 127. |
| `review` | A nonempty array blocks the build. Include source timestamps and unresolved alternatives. |

The guide uses nominal slide positions for a B♭ tenor and an optional single F attachment. It supports partials 2–6 and 8 within the pitch range. The movement between attacks is animated. It does not capture small intonation adjustments, continuous glissandi, second valves or the flat seventh partial. Flag unsupported passages before building.

## Build and check

```powershell
& $python src/build.py $lesson --check
if ($LASTEXITCODE -eq 0) { & $python src/build.py $lesson }
```

To check or export without the video, add `--assets-only` to both commands. A full build refreshes the local library from metadata. Open the new card or `output/lessons/<id>/index.html`.

1. Follow the orange hand brace. The active number marks the sounding position. The next note and its number appear on the right. The F trigger lights up on V notes. Compare first and last notes, quick changes, rests and repeats with the recording.
2. Select notes and loop a passage at half speed. Switch from the take to MIDI and change clef mid-note. Check the moving slide, audio and highlighted note together. The score scrolls independently of the video.
3. Compare both downloaded PDFs with the staff and slide positions. The files end in `-Trombone-Bb-Treble.pdf` and `-Trombone-Concert-Bass.pdf`. Verify the concert pitches, timing, rests and release in `<id>-Trombone.mid`. The external MIDI uses General MIDI trombone, zero-based program 57.

The offline page embeds the video and audio. Keep the original recording in an ignored folder and publish only when requested.
