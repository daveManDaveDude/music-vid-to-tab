# Music Vid to Tab

Turn a recorded bass performance into an offline practice player, a MIDI file and three printable scores. Each tune lives in a JSON file under [lessons/](lessons/). Adding a tune requires no changes to the player or the build scripts.

**[Add a tune](docs/adding-tunes.md)** · [Instructions for Astra](ASTRA.md) · [Worked transcription](lessons/Fluorescent-Adolescent.json)

## Try the player

Open [the library](index.html) in a browser or visit the [live site](https://fluorescent-adolescent-bass-tab.davemandave.chatgpt.site/). Choose **Fluorescent Adolescent** by Arctic Monkeys, played here by Jack, or **Untitled 001**, played by Janet. Nick O’Malley played the original bass line on *Fluorescent Adolescent*.

Search by tune, artist or player, sort by title, player or tempo, and use the heart to save favourites in this browser. Each card shows the opening bar. Select a card to open the player, then choose **Library** to return.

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
3. Run `& $python src/build.py lessons/<id>.json` with your chosen ID. This builds the player and refreshes the local library from the JSON files. Open `index.html` to try it. No playlist or manual HTML edits are needed.

A single build reuses the other players in `dist/lessons/`. With all the original recordings available, use `& $python src/build.py --all` to regenerate every reviewed player. Validation and assets-only exports leave the library unchanged. Publishing is a separate step.

**Sharing a player shares its recording.** Each player embeds cropped video and audio. Git ignores the originals in `recordings/` and `unproc-video/`, plus the working copies in `.work/` and `output/lessons/`. The site under `dist/` includes the players and cover photos. To share only notation and playback data, choose the PDFs and MIDI.

## Current scope

Version 1 supports single-note lines in 4/4, standard four-string E A D G tuning and frets 0–24. The MIDI follows the measured attacks and changing bar lengths. The printed rhythm uses eighths, paired sixteenths, dotted quarters and longer notes. A held note can tie into the following bar. Triplets, unpaired sixteenths, chords and alternate tunings need additional engine support.

[Janet’s lesson](lessons/Bass-001.json) shows how to follow an opening groove with a high melody. Its working title is *Untitled 001*. To rebuild it locally, run `& $python src/build.py lessons/Bass-001.json` with the matching recording under `unproc-video/`. The new player opens from `output/lessons/Bass-001/index.html`. Add `--assets-only` to generate just the MIDI and PDFs without the recording.

## Project map

| File | Purpose |
| --- | --- |
| [src/analyse.py](src/analyse.py) | Finds likely attacks and ranks pitch and fingering candidates. |
| [src/lesson.py](src/lesson.py) | Validates the lesson format, timing, fret choices and review status. |
| [src/build.py](src/build.py) | Builds MIDI, scores and the self-contained player. |
| [src/player.html.in](src/player.html.in) | Provides the interactive player template. |
| [src/library.py](src/library.py) and [src/library.html.in](src/library.html.in) | Discover lessons and render the searchable library. |
| [tests/test_lessons.py](tests/test_lessons.py) | Checks example timing, a second score and invalid inputs. |

Run the offline tests with `& $python -m unittest discover -s tests -v` after setup.
