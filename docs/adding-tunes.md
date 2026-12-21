# Add a new tune

A lesson needs an original recording and one reviewed JSON file. The ID determines the output directory, so use a new ID for each performance you want to keep. For example, use `First-Groove` and `First-Groove-Take-02` for two takes of the same piece.

The steps below cover four-string bass. For other instruments, follow [the piano guide](adding-piano.md), [the euphonium guide](adding-euphonium.md), [the trombone guide](adding-trombone.md) or [the tuba guide](adding-tuba.md).

## 1. Record the take

Keep the camera steady. Show both hands, the nut and the fret markers. A short count-in helps identify the first downbeat. Let the last note finish before stopping the camera. Keep the bass louder than any backing track.

Keep the source file unchanged after transcription. Trimming it shifts every timestamp. Use the full recording for the build, even when the lesson uses only part of it.

## 2. Prepare the project

Complete the [one-time setup](../README.md#build-the-example-without-a-video). Run the following in PowerShell from the project root. The examples use a fictional exercise called First Groove. Substitute your own ID and file extension consistently.

```powershell
$python = ".\.work\venv\Scripts\python.exe"
$id = "First-Groove"
$video = "recordings/$id.mov"
$lesson = "lessons/$id.json"
New-Item -ItemType Directory -Force recordings | Out-Null
```

Put your video at the path in `$video`. Check for an existing lesson or output folder before reusing the ID. Windows filenames are usually case-insensitive.

## 3. Create the metadata

### With an assistant

Provide the clip or its local path and use this request in a chat with access to the repository and video tools.

> Follow ASTRA.md to create a new lesson for [song] by [band]. The original bassist is [name]. [Performer] plays this video. Use ID [id]. Check the audio against both hands, report uncertain notes with timestamps, and build and verify the player, MIDI and three PDFs. Keep the lesson local.

[Astra](../ASTRA.md) is the project’s video review workflow. It includes the field reference and review instructions. No separate Astra installation is required. After the assistant prepares the lesson, review the credits and any open questions before continuing.

### By hand

Run the analyser to get the displayed frame dimensions, clip length and a list of possible notes.

```powershell
& $python src/analyse.py $video $id
Import-Csv ".work/$id/attacks.csv" | Select-Object -First 10
```

The CSV gives the source time in milliseconds, estimated loudness and three pitch guesses. Compare each attack with the video. A string ringing after a slap can create several rows. A soft hammer-on can be missing. If the pitch is B1, for example, use the fretting hand to choose between `A2` and `E7`.

Copy the [one-bar example](First-Groove.json) once. Use this step only when creating the lesson manually.

```powershell
if (Test-Path -LiteralPath $lesson) { throw "Choose an unused lesson ID" }
Copy-Item -LiteralPath docs/First-Groove.json -Destination $lesson
```

Open the copy in a text editor. Replace the example values, including the ID, crop, notes and times. The example contains five invented attacks and assumes a 1920 × 1080 recording. You can try its MIDI and PDFs without a recording using `& $python src/build.py docs/First-Groove.json --assets-only`.

## 4. Check the musical details

**Credits.** Use `artist` for the band, `bassist` for the original player and `performer` for the person on camera. Leave unknown credits empty. If the piece is unidentified, give it a working title. See the [first lesson](../lessons/Fluorescent-Adolescent.json) for repeated bars and slides.

**Video.** The `video` path is relative to the JSON file. For a file under `lessons/`, use `../recordings/First-Groove.mov`. Use forward slashes in JSON. Set `crop` to `[left, top, width, height]` in even pixels. The example crop reaches pixel 1760 horizontally and 900 vertically. Check these boundaries against the displayed video dimensions and both hands at the extremes of the riff.

**Time.** Measure all times from the beginning of the original file, including the count-in. Each bar starts at its own `start_ms`. The next bar’s start sets the preceding bar’s tempo. Set `end_ms` to the end of the last written beat, allowing the last note to finish. A full bar has eight slots. The last bar may specify `"slots": 2`, `4` or `6` for a shorter ending.

| Spoken count | 1 | & | 2 | & | 3 | & | 4 | & |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Slot | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
| Example fret | E0 | — | E3 | — | A0 | A2 | A3 | — |

In the example, the third fret of the E string lands on beat 2. Its written position is `slot: 2` and its quarter-note length is `units: 2`. Jack could play it a little late and mute it early. The example preserves that feel with `at_ms: 1508` and `length_ms: 415`. A dash in the table means there is no new attack.

Use `units` of 1, 2, 3, 4 or 8 for an eighth, quarter, dotted quarter, half or whole note. Two sixteenths share an eighth slot. Give each `units: 0.5` and use successive positions such as 2 and 2.5. Unoccupied slots become eighth rests. Start the first bar with a played downbeat. See the [lesson format](../ASTRA.md#lesson-format-version-1) for technique codes, ties, slides and limits. Keep unresolved questions in `review` until checked.

**High notes.** The engine accepts frets 0–24. Confirm which string is sounding by comparing both hands and the fret markers. In [Janet’s take](../lessons/Smooth-Operator.json) the high D at 21.7 seconds is `G19`. The score changes to treble clef for the upper passage. Electric bass still sounds an octave below the written pitch. A bar spanning both extremes may need a mid-bar clef change, which the builder flags for review.

## 5. Validate and build

```powershell
& $python src/build.py $lesson --check
if ($LASTEXITCODE -eq 0) { & $python src/build.py $lesson }
```

The full build writes six files under `output/lessons/<id>/`.

| File | Use |
| --- | --- |
| `index.html` | Open locally in a browser for synchronised hands, fretboard, tab and score. |
| `cover.jpg` | Still from the cropped video for the tune’s library card. |
| `<id>-Bass.mid` | Import into a MIDI player or recording software. |
| `<id>-Bass-Combined.pdf` | Print the score and fret numbers in alignment. |
| `<id>-Bass-Tab.pdf` | Print just the tablature. |
| `<id>-Bass-Sheet-Music.pdf` | Print just the staff notation. |

The lesson ID determines its URL and download names. For example, [Janet’s Smooth Operator lesson](../lessons/Smooth-Operator.json) opens at `/lessons/Smooth-Operator/` and produces `Smooth-Operator-Bass.mid` and matching PDFs. To change only the download filenames, set `download_stem`.

To rename an existing lesson, rename its JSON file and change its `id` to match. Set `previous_id` to the old ID so the library can transfer saved favourites. Move the corresponding folders under `dist/lessons/` and `output/lessons/` to the new name before rebuilding. Keep the original recording path unchanged.

To keep old bookmarks working, add `/dist/lessons/<previous_id>/index.html` to `.gitignore` using the old ID. Run `python src/library.py` in the Sites checkout before packaging. It creates a forwarding page for each previous ID without copying any recordings.

To check metadata without video, combine `--check --assets-only`. To export only MIDI and the PDFs, use `--assets-only`. That leaves any older HTML in place. To use a moved recording without changing the JSON, append `--video "D:/Music/First-Groove.mov"` to both the check and build commands.

For a quiet recording, set `gain_db` in the lesson JSON and run the full build again. The default is +1 dB. Janet’s take uses +5 dB. The builder limits gain to protect the peaks, leaving the original recording and MIDI unchanged.

### How the library updates

The full build copies the new player and cover to `dist/lessons/<id>/`. It scans `lessons/*.json` for validated lessons with a built player and cover. The title, credits, style, tempo, duration, note count and opening tab come from the metadata. The ID must be unique even when ignoring case. Lessons with pending review items or missing outputs stay off the list.

Open the project’s `index.html` or serve `dist/` to see the library. Choose the new card and check that **Library** takes you back. The other tunes reuse their existing players, so you only need the recording for the new tune. Run `& $python src/build.py --all` to rebuild all reviewed lessons when their original recordings are available. No build command publishes the site.

## 6. Play it back

- Compare the first attack, one position change and the final note against the video at half speed. Listen to both the recording and MIDI.
- Loop a tricky bar. Check that the fret, pitch and highlighted note agree. Confirm the crop includes both hands throughout.
- Check the page breaks in all three PDFs. In the combined score, each notehead should line up with its fret number.
- For corrections, edit the JSON and rebuild that lesson. Reload the library and open the player to check both. The hosted copy changes only after publication.

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| Python cannot import a package | Use the project Python path above and run `& $python -m pip install -r requirements.txt`. |
| No local media or invalid crop | Check the JSON-relative path, file extension, displayed orientation and crop boundaries. |
| Onset outside its slot | Confirm absolute milliseconds, zero-based slot numbers and the following bar’s downbeat. |
| Same-string overlap | Check when the preceding note was muted. Its sounding length must end by the next attack on that string. |
| Build blocked by review items | Recheck the listed timestamps. Record the resolved values, then empty the list. |
| Player still shows an old take | Check the ID inside the JSON and open its generated folder. Run a full build after an assets-only export. |

## Save the tune in Git

Review the JSON for personal paths and credits. For a metadata-only contribution, stage the lesson explicitly and inspect the change.

```powershell
git add -- $lesson
git diff --cached --stat
git diff --cached -- $lesson
```

The source under `recordings/` and generated folder under `output/lessons/` stay local by default. Someone with only the JSON can rebuild MIDI and PDFs. They need the matching recording to rebuild the interactive player.

When sharing the performance is intended, include the updated `index.html`, `dist/index.html` and `dist/lessons/<id>/` in the commit. Review the contents of `dist/` before publishing. Anyone with the player can access its embedded recording, even though the download links only offer MIDI and PDFs.
