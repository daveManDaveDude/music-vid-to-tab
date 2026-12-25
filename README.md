# Music Practice

Turn recorded guitar, bass guitar, piano, euphonium, trombone and tuba performances into offline practice players, MIDI and printable scores. Each tune lives in a JSON file under [lessons/](lessons/). Add a new performance by writing its metadata and building it.

**[Add a guitar tune](docs/adding-guitar.md)** · **[Add a bass tune](docs/adding-tunes.md)** · **[Add a piano tune](docs/adding-piano.md)** · **[Add a euphonium tune](docs/adding-euphonium.md)** · **[Add a trombone tune](docs/adding-trombone.md)** · **[Add a tuba tune](docs/adding-tuba.md)** · [Instructions for Astra](ASTRA.md)

## Try the player

Open [the library](index.html) in a browser or visit [Music Practice](https://music-practice.davemandave.chatgpt.site/). Choose an instrument to see its tunes. Each card previews the opening tab or sheet music. Search by tune, artist, instrument or player, sort by title, player or tempo, and use the heart to save favourites in this browser.

Brychan plays [Silent Night](lessons/Silent-Night.json) on trombone. Janet plays [Away in a Manger](lessons/Away-in-a-Manger.json) on euphonium and [Smooth Operator](lessons/Smooth-Operator.json) by Sade on bass. Jack plays Nick O’Malley’s bass line from [Fluorescent Adolescent](lessons/Fluorescent-Adolescent.json) by Arctic Monkeys. Select a card to open the player, then choose **Library** to return.

- Hear the recording by default. A lesson marked `badly_tuned` starts with MIDI selected. You can switch between the two at any time.
- For piano, follow both hands on an animated keyboard and a grand staff. Teal indicates the left hand and orange indicates the right. Choose **Keys** for a larger view. [Sue’s Jingle Bells](lessons/Jingle-Bells.json) demonstrates standard-tuned MIDI for an out-of-tune recording.
- Guitar and bass open in **Both** view when the browser window is at least 768 pixels wide and 600 pixels tall. Smaller windows start with the hands video. Select any view to keep it as you resize or rotate the screen. Choose **Combined**, **Tab** or **Sheet music** separately for the notation.
- For guitar, follow all six strings in the tuning shown above the video. [Jack’s Out Getting Ribs](lessons/Out-Getting-Ribs.json) by King Krule uses D A D F♯ B E. The fretboard shows which notes ring together during rolled chords and slides.
- For euphonium, follow the animated valves beside the portrait video.
- For trombone, match the moving hand brace to the numbered positions. Follow the partial and F trigger, then look ahead to the next note and position.
- For tuba, follow the valves and watch the partial change. In [Ceirion’s Troika](lessons/Troika.json), use the repeat icon beside **Cadenza** to loop the ending down to pedal B♭.
- Click a note to jump to it, slow the recording down or loop selected bars.
- Download the MIDI and the score. Brass players can switch between transposed treble and concert bass clef. The PDF follows the selected clef. Guitar and bass also offer tab and combined PDFs.

Space plays or pauses, the arrow keys move between bars, and L toggles looping.

## Practice sections

For any instrument, add an optional `sections` list to the lesson JSON alongside `bars`. These are the practice settings for Sue’s [Jingle Bells](lessons/Jingle-Bells.json).

```json
{
  "badly_tuned": true,
  "sections": [
    {"name": "Verse", "start_bar": 1, "end_bar": 8},
    {"name": "Chorus", "start_bar": 9, "end_bar": 16}
  ]
}
```

Use the bar numbers shown on the score. Bar 0 refers to a pickup, when present. List sections in increasing order of start bar. The end bar is included. Omit `end_bar` to continue to the next section or the end of the tune. For example, `{"name": "Cadenza", "start_bar": 9}` covers bars 9–13 in *Troika*. Section names appear above the music, in the PDFs and as markers in the MIDI file.

Select a name to jump there and clear any active loop. Select its repeat icon to loop those bars. Select the icon again to clear the loop, or adjust the bar selectors to practise a smaller passage. If the buttons don’t fit beside the title, open **Sections** to see all the names and ranges. Playback continues if it was running and stays paused if you were reading the score.

Set `"badly_tuned": true` at the top level to start with MIDI selected. Omit it or use `false` for the recorded audio. This setting is independent of the title, the instrument and the pitches in the MIDI file. Rebuild the lesson after editing its JSON.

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
2. Follow the [instrument workflow](ASTRA.md) to analyse the clip and create `lessons/<id>.json`. The analyser suggests pitches and attack times. Review those suggestions against the audio and both hands.
3. Run `& $python src/build.py lessons/<id>.json` with your chosen ID. This builds the player and refreshes the local library from the JSON files. Open `index.html` to try it. No playlist or manual HTML edits are needed.

A single build reuses the other players in `dist/lessons/`. With all the original recordings available, use `& $python src/build.py --all` to regenerate every reviewed player. To preview a single lesson in `output/lessons/` without changing the homepage or `dist/`, add `--player-only`. Validation and assets-only exports also leave the library unchanged. Publishing is a separate step.

**Sharing a player shares its recording.** Each player embeds cropped video and audio. Git ignores the originals in `recordings/` and `unproc-video/`, plus the working copies in `.work/` and `output/lessons/`. The site under `dist/` includes the players and cover photos. To share only notation and playback data, choose the PDFs and MIDI.

## Current scope

The MIDI follows measured attacks and changing bar lengths. Bass and brass use single-note lines and can tie into the following bar. Piano supports a separate rhythm and chords for each hand. All instruments support paired sixteenths. Triplets and meter changes need additional engine support.

| Instrument | Supported metadata |
| --- | --- |
| Bass, the default for existing JSON files | 4/4, four strings in E A D G tuning, frets 0–24. |
| Guitar | Six strings, standard or alternate tuning, frets 0–24, 2/4, 3/4 or 4/4. Supports chords, separate releases, slides and a final fermata. |
| Piano | Grand staff, 2/4, 3/4 or 4/4, simultaneous chords, short articulations and dotted eighths. See the [notation limits](docs/adding-piano.md#notation-limits). |
| Euphonium | Three valves or three plus a side valve, concert E2–F4, 2/4, 3/4 or 4/4, optional pickup and partial ending. |
| Tenor trombone | B-flat, positions 1–7, optional F trigger, concert E2–F4, 2/4, 3/4 or 4/4, optional pickup and partial ending. |
| Tuba | E♭ or B♭, three or four valves, concert B♭0–B♭3, 2/4, 3/4 or 4/4, pedal notes, octave brackets and an optional ending cadenza. |

[Janet’s Smooth Operator lesson](lessons/Smooth-Operator.json) follows the opening groove into the high melody. [Sade’s original recording](https://www.youtube.com/watch?v=4TYv2PhG89A) features Paul Spencer Denman on bass. To rebuild it locally, run `& $python src/build.py lessons/Smooth-Operator.json` with the matching recording under `unproc-video/`. Open `output/lessons/Smooth-Operator/index.html` to play the lesson. Add `--assets-only` to generate just the MIDI and PDFs without the recording.

## Project map

| File | Purpose |
| --- | --- |
| [src/analyse.py](src/analyse.py) | Finds likely attacks and ranks pitch and fingering candidates. |
| [src/lesson.py](src/lesson.py) | Validates the lesson format, timing, fret choices and review status. |
| [src/build.py](src/build.py) | Builds MIDI, scores and the self-contained player. |
| [src/playback.js.in](src/playback.js.in) and [src/controls.html.in](src/controls.html.in) | Shared recording and MIDI playback, waveform, looping, speed and navigation. |
| [src/player.html.in](src/player.html.in) | Guitar and bass views, fretboard and synthesis. |
| [src/guitar.py](src/guitar.py) | Guitar tuning, string pitches and alternative fret positions. |
| [src/score.html.in](src/score.html.in) | Shared player layout for piano and brass. |
| [src/piano.py](src/piano.py), [src/piano.js.in](src/piano.js.in) and [src/piano.css](src/piano.css) | Piano analysis, chord validation, keyboard animation and tuned synthesis. |
| [src/brass.py](src/brass.py), [src/brass.html.in](src/brass.html.in) and [src/brass.js.in](src/brass.js.in) | Shared transposition, score, clef controls and brass synthesis. |
| [src/euphonium.py](src/euphonium.py), [src/euphonium.js.in](src/euphonium.js.in) and [src/valves.svg](src/valves.svg) | Fingering checks and moving valves. |
| [src/trombone.py](src/trombone.py), [src/trombone.js.in](src/trombone.js.in) and [src/slide.svg](src/slide.svg) | Positions, partials and the moving slide and trigger. |
| [src/tuba.py](src/tuba.py), [src/tuba.js.in](src/tuba.js.in) and [src/valves.js.in](src/valves.js.in) | Tuba fingerings, partials, pedal display and shared piston animation. |
| [src/library.py](src/library.py) and [src/library.html.in](src/library.html.in) | Discover lessons and render the searchable library. |
| [tests/test_lessons.py](tests/test_lessons.py) | Checks example timing, a second score and invalid inputs. |

Run the offline tests with `& $python -m unittest discover -s tests -v` after setup.
