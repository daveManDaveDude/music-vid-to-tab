# Add a piano lesson

Use [Sue’s Jingle Bells](../lessons/Jingle-Bells.json) as a complete example. A new tune needs a recording and one JSON file. The engine generates an offline player, a two-staff PDF and an acoustic grand piano MIDI. The keyboard and score read the same MIDI file the player offers for download.

## Measure the take

1. Keep an untrimmed copy of the video under `unproc-video/` or `recordings/`. Follow the [piano workflow](../ASTRA.md#piano). Check orientation and choose an even-pixel crop around both hands across the whole take.
2. Run the analyser. It writes the file `.work/<id>/attacks.csv` without modifying the recording. Start with the default reference of 440 Hz when tuning is unknown.

```powershell
$python = ".\.work\venv\Scripts\python.exe"
$video = "unproc-video/piano-jingle bells.mov"
$id = "Jingle-Bells"
& $python src/analyse.py $video $id --instrument piano
Import-Csv ".work/$id/attacks.csv" | Select-Object -First 12
```

Each row gives a possible onset in source milliseconds, a level, candidate keys and strong spectral peaks in Hz. Chords often share harmonics. A phone microphone can make a bass note’s second harmonic much louder than its fundamental. Look for the fundamental and several multiples, then verify the keys on screen. Count actual repeated strikes. Ignore mechanical sounds and strings still ringing from the last chord.

### When the piano is out of tune

Find a clear note on screen. Middle C is C4, immediately to the left of the central pair of black keys. A4 is the white key between the second and third black keys in the next group of three. Check the octave with the audio. For a known key with MIDI number `k` and measured fundamental `f`, the equivalent reference is `f * 2 ** ((69 - k) / 12)`. Compare several keys before settling on a reference.

Sue’s repeated A4 sounds around 405–407 Hz. Her middle C is around 240 Hz. Use this analysis command for her take.

```powershell
& $python src/analyse.py $video $id --instrument piano --reference-hz 405
```

Record the physical keys in JSON. The reference is only a pitch-finding aid. The MIDI uses program 0, A4 = note 69 and no pitch bends or tuning messages. The browser synthesizes at A4 = 440 Hz. **Sue’s take** plays the original pitches.

## Write the metadata

Save `lessons/<id>.json` in UTF-8. This short example shows two independent rhythms. Replace the sample times, source path and crop with measurements from the new take.

```json
{
  "version": 1,
  "id": "First-Piano",
  "instrument": "piano",
  "song": "First Piano",
  "artist": "",
  "performer": "Sam",
  "video": "../recordings/example.mov",
  "crop": [0, 80, 960, 440],
  "meter": "2/4",
  "end_ms": 1500,
  "bars": [
    {
      "start_ms": 300,
      "notes": [
        {"hand": "L", "slot": 0, "pitches": ["C3", "E3", "G3"], "units": 2, "at_ms": 300, "length_ms": 200, "velocity": 75, "staccato": true},
        {"hand": "R", "slot": 0, "pitches": ["E4"], "units": 1, "at_ms": 300, "length_ms": 255},
        {"hand": "R", "slot": 1, "pitches": ["F4"], "units": 1, "at_ms": 600, "length_ms": 285},
        {"hand": "R", "slot": 2, "pitches": ["G4"], "units": 2, "at_ms": 900, "length_ms": 550}
      ]
    }
  ]
}
```

- Use a unique filename-safe ID. Leave unknown credits empty. Set `flats` or `sharps` to the number of accidentals in the key signature, up to four. Sue's F major uses `"flats": 1`. Optional `gain_db` changes recording level with peak protection.
- Use `title_note` for a short description of this take after the song name. Sue’s lesson uses `"title_note": "Very Out of Tune Piano"`. It appears in the library, player, PDF and MIDI track title. It has no effect on tuning or the lesson URL.
- Use `"badly_tuned": true` to start in MIDI mode. Sue’s original sound is still available under **Sue’s take**. Her [practice sections](../README.md#practice-sections) cover the verse in bars 1–8 and chorus in bars 9–16.
- Use absolute source times in milliseconds, starting on a played downbeat. Give each bar its own `start_ms`. Set `end_ms` after the final release. The bar times drive the MIDI tempo map. Use `slots` for a short pickup or ending.
- Write one event per hand at an attack. Sort events by `at_ms`. Hands can start simultaneously or a little apart. List all keys struck together in that hand's `pitches`, using names such as `Bb2`, `C4` or `F#3`. Each chord shares an attack, release and velocity. The same key must be released before the next strike.
- `slot` is the printed position in eighths, counting from zero. `units` is the printed length in eighths. Use 1, 2, 3, 4, 6 or 8, pairs of 0.5, or a dotted eighth and sixteenth (1.5 then 0.5) on a beat. Leave gaps for rests. The two hands use separate rhythms.
- `length_ms` is the performed duration. For a detached chord, use the shorter duration and set `staccato` to true for a printed dot. Set `velocity` from 1 through 127, default 85. Treat audible decay as evidence when estimating releases.
- Put unresolved questions with timestamps in `review`. A nonempty list blocks building.

## Notation limits

The score uses fixed right-hand treble and left-hand bass clefs with up to two ledger lines above or below each staff. It supports one rhythmic voice per hand, up to five keys per chord, and 2/4, 3/4 or 4/4 throughout. The current engraving needs at least a written third between notes in the same chord. Adjacent noteheads, independent voices within a hand, pedal markings, cross-bar ties, triplets, changing clefs or meter, and octave signs need further engraving work. Flag these when present.

## Build and check

```powershell
& $python src/build.py "lessons/$id.json" --check
if ($LASTEXITCODE -eq 0) { & $python src/build.py "lessons/$id.json" --player-only }
```

Open `output/lessons/<id>/index.html`. Check a chord, a repeated note, a rest and the last release. Teal shows the left hand, orange the right. Switch between **Video + keys** and **Keys**. Click a note, loop one bar at half speed and compare the two audio sources. Verify that each hand’s highlights match the recording and the score scrolls independently. Inspect both staves on every PDF page. Compare the downloaded files with the local files.

Use `--assets-only` for just the PDF and MIDI without a recording. When ready to refresh the local library and `dist/`, run the same build without `--player-only`. Sharing a player also shares its embedded recording. Publishing is separate.
