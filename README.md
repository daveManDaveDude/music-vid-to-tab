# Music Vid to Tab

Turn a recorded bass performance into an offline practice player, a MIDI file and three printable scores. Each tune lives in a JSON file under [lessons/](lessons/). Adding a tune requires no changes to the player or the build scripts.

**[Add a tune](docs/adding-tunes.md)** · [Instructions for Astra](ASTRA.md) · [Worked transcription](lessons/Fluorescent-Adolescent.json)

## Try the player

Open the repository’s `index.html` in a browser. The included example is **Fluorescent Adolescent** by Arctic Monkeys. Nick O’Malley played the original bass line. Jack plays the demonstration.

- Hear the recording by default, or switch to the MIDI bass.
- Watch the player’s hands or the animated fretboard.
- Read standard notation above matching fret numbers, or use either view alone.
- Click a note to jump to it, slow the recording down or loop selected bars.
- Download the MIDI and the tab, sheet music and combined PDFs.

Space plays or pauses, the arrow keys move between bars, and L toggles looping.

## Build the example without a video

The builder uses Windows fonts (Segoe UI and Consolas). Run these commands in PowerShell from the repository root with Python 3.10 or newer. The virtual environment keeps dependencies local to the project.

```powershell
python -m venv .work/venv
$python = ".\.work\venv\Scripts\python.exe"
& $python -m pip install -r requirements.txt
& $python src/build.py lessons/Fluorescent-Adolescent.json --assets-only
```

Expect **49 attacks** across eight full bars and a one-beat ending. Look in `output/lessons/Fluorescent-Adolescent/` for the MIDI file and three PDFs. The example JSON references a local MOV on the original author’s machine. To regenerate the interactive page, supply the same untrimmed take with `--video` instead of using `--assets-only`.

## Add your own performance

1. Save the original recording under `recordings/`. Choose a unique ID for the take.
2. Use [the tune guide](docs/adding-tunes.md) to analyse the clip and create `lessons/<id>.json`. The analyser suggests pitches and attack times. Review those suggestions against the audio and both hands.
3. Validate and build the JSON. The resulting `output/lessons/<id>/index.html` works offline. A new build leaves the repository homepage and `dist/` alone.

**Sharing the HTML shares the recording.** Each generated player embeds cropped video and audio. Git ignores new files in `recordings/`, `.work/` and `output/lessons/`. The repository already contains the demonstration media. To share only notation and playback data, choose the PDFs and MIDI.

## Current scope

Version 1 supports single-note lines in 4/4, standard four-string E A D G tuning, frets 0–12 and an eighth-note grid. The MIDI follows the measured attacks and changing bar lengths. The printed rhythm uses the written grid. Sixteenth-note passages, triplets, chords and alternate tunings need additional engine support.

## Project map

| File | Purpose |
| --- | --- |
| [src/analyse.py](src/analyse.py) | Finds likely attacks and ranks pitch and fingering candidates. |
| [src/lesson.py](src/lesson.py) | Validates the lesson format, timing, fret choices and review status. |
| [src/build.py](src/build.py) | Builds MIDI, scores and the self-contained player. |
| [src/player.html.in](src/player.html.in) | Provides the interactive player template. |
| [tests/test_lessons.py](tests/test_lessons.py) | Checks example timing, a second score and invalid inputs. |

Run the offline tests with `& $python -m unittest discover -s tests -v` after setup.
