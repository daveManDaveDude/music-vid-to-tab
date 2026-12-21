# Music Practice

Turn recorded bass guitar and euphonium performances into offline practice players, MIDI and printable scores. Each tune lives in a JSON file under [lessons/](lessons/). Add a new performance by writing its metadata and building it.

**[Add a bass tune](docs/adding-tunes.md)** · **[Add a euphonium tune](docs/adding-euphonium.md)** · [Instructions for Astra](ASTRA.md)

## Try the player

Open [the library](index.html) in a browser or visit [Music Practice](https://music-practice.davemandave.chatgpt.site/). Choose **Bass guitar** or **Euphonium** to see the tunes for that instrument. Each card previews the opening tab or sheet music. Search by tune, artist, instrument or player, sort by title, player or tempo, and use the heart to save favourites in this browser.

Janet plays [Away in a Manger](lessons/Away-in-a-Manger.json) on euphonium and [Untitled 001](lessons/Bass-001.json) on bass. Jack plays Nick O’Malley’s bass line from [Fluorescent Adolescent](lessons/Fluorescent-Adolescent.json) by Arctic Monkeys. Select a card to open the player, then choose **Library** to return.

- Hear the recording by default, or switch to MIDI.
- For bass, watch the hands or animated fretboard. Read standard notation above matching fret numbers, or use either view alone.
- For euphonium, follow the animated valves beside the portrait video. Choose B-flat treble or concert bass clef.
- Click a note to jump to it, slow the recording down or loop selected bars.
- Download the MIDI and the score. The euphonium PDF follows the selected clef. Bass also offers tab and combined PDFs.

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
3. Run `& $python src/build.py lessons/<id>.json` with your chosen ID. This builds the player and refreshes the local library from the JSON files. Open `index.html` to try it. No playlist or manual HTML edits are needed.

A single build reuses the other players in `dist/lessons/`. With all the original recordings available, use `& $python src/build.py --all` to regenerate every reviewed player. Validation and assets-only exports leave the library unchanged. Publishing is a separate step.

**Sharing a player shares its recording.** Each player embeds cropped video and audio. Git ignores the originals in `recordings/` and `unproc-video/`, plus the working copies in `.work/` and `output/lessons/`. The site under `dist/` includes the players and cover photos. To share only notation and playback data, choose the PDFs and MIDI.

## Current scope

Both instruments support single-note lines. The MIDI follows measured attacks and changing bar lengths. The printed rhythm uses eighths, paired sixteenths, dotted quarters and longer notes. A held note can tie into the following bar. Triplets, unpaired sixteenths, chords and meter changes need additional engine support.

| Instrument | Supported metadata |
| --- | --- |
| Bass, the default for existing JSON files | 4/4, four strings in E A D G tuning, frets 0–24. |
| Euphonium | Three valves or three plus a side valve, concert E2–F4, 2/4, 3/4 or 4/4, optional pickup and partial ending. |

[Janet’s lesson](lessons/Bass-001.json) shows how to follow an opening groove with a high melody. Its working title is *Untitled 001*. To rebuild it locally, run `& $python src/build.py lessons/Bass-001.json` with the matching recording under `unproc-video/`. The new player opens from `output/lessons/Bass-001/index.html`. Add `--assets-only` to generate just the MIDI and PDFs without the recording.

## Project map

| File | Purpose |
| --- | --- |
| [src/analyse.py](src/analyse.py) | Finds likely attacks and ranks pitch and fingering candidates. |
| [src/lesson.py](src/lesson.py) | Validates the lesson format, timing, fret choices and review status. |
| [src/build.py](src/build.py) | Builds MIDI, scores and the self-contained player. |
| [src/playback.js.in](src/playback.js.in) and [src/controls.html.in](src/controls.html.in) | Shared recording and MIDI playback, waveform, looping, speed and navigation. |
| [src/player.html.in](src/player.html.in) | Bass views, fretboard and synthesis. |
| [src/euphonium.py](src/euphonium.py) and [src/euphonium.html.in](src/euphonium.html.in) | Fingering checks, transposition and the portrait player. |
| [src/euphonium.js.in](src/euphonium.js.in) and [src/valves.svg](src/valves.svg) | Interactive sheet music, moving valves and brass synthesis. |
| [src/library.py](src/library.py) and [src/library.html.in](src/library.html.in) | Discover lessons and render the searchable library. |
| [tests/test_lessons.py](tests/test_lessons.py) | Checks example timing, a second score and invalid inputs. |

Run the offline tests with `& $python -m unittest discover -s tests -v` after setup.
