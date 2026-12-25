"""Discover reviewed lessons and render a static, offline tune picker."""
from html import escape
from pathlib import Path
from shutil import copyfile
from string import Template

from lesson import ROOT, check, load_lesson, lesson_title
from brass import PROGRAMS

INSTRUMENT_NAMES = {'bass': 'Bass guitar', 'guitar': 'Guitar', 'piano': 'Piano', **{name: name.title() for name in PROGRAMS}}


def discover(directory, *, strict=False):
    lessons = {}
    ids = {}
    for path in sorted(directory.glob('*.json')):
        try:
            lesson = load_lesson(path)
        except ValueError as error:
            if strict:
                raise ValueError(f'{path.name}: {error}') from error
            print(f'Skipping {path.name}: {error}')
            continue
        for field in ('id', 'previous_id'):
            if field in lesson:
                key = lesson[field].casefold()
                check(key not in ids, f'Duplicate lesson ID in {ids.get(key)} and {path.name}')
                ids[key] = path.name
        lessons[path] = lesson
    return lessons


def note_count(lesson):
    collection={'guitar':'strings','piano':'pitches'}.get(lesson['instrument'])
    return sum(len(n[collection]) if collection else 1 for bar in lesson['bars'] for n in bar['notes'])


def duration(d):
    return d['end_ms'] - d['bars'][0]['start_ms']


def tempo(d):
    return round(30000 * sum(b['slots'] for b in d['bars']) / duration(d))


def preview(bar):
    """Place the opening frets in their written columns, including sixteenths."""
    columns = sorted(set(range(bar['slots'])) | {n['slot'] for n in bar['notes']})
    frets = []
    for note in bar['notes']:
        string, fret = note['play'][0], note['play'][1:]
        x = 100 * (columns.index(note['slot']) + .5) / len(columns)
        y = 100 * 'GDAE'.index(string) / 3
        frets.append(f'<b style="left:{x:.3f}%;top:{y:.3f}%">{fret}</b>')
    strings = ''.join(f'<i data-string="{name}"></i>' for name in 'GDAE')
    return f'<div class="strings">{strings}{"".join(frets)}</div>'


def render(template, lessons, prefix):
    before, block = template.split('<!-- tune -->')
    block, after = block.split('<!-- /tune -->')
    card = Template(block.strip())
    cards = []
    counts = {}
    for d in sorted(lessons, key=lambda item: (item['song'].casefold(), item['id'])):
        minutes, seconds = divmod(round(duration(d) / 1000), 60)
        base = prefix + 'lessons/' + d['id'] + '/'
        instrument = d['instrument']
        name = INSTRUMENT_NAMES[instrument]
        counts[instrument] = counts.get(instrument, 0) + 1
        credit = [escape(d['artist'])] if d['artist'] else []
        if d['performer']:
            credit.append('Played by ' + escape(d['performer']))
        cards.append(card.substitute(
            id=d['id'], previous_id=d.get('previous_id', ''), base=base,
            instrument=instrument, instrument_name=name,
            description=' · '.join([name, *credit]),
            title=escape(lesson_title(d)), credit=' · '.join(credit),
            performer=escape(d['performer']), bassist=escape(d.get('bassist','')),
            style=escape(d['style']), bpm=tempo(d), time=f'{minutes}:{seconds:02}',
            preview=preview(d['bars'][0]) if instrument=='bass' else f'<img src="{base}opening.svg" alt="" loading="lazy">',
            notes=note_count(d)
        ))
    filters = ''.join(
        f'<button class="filter" data-group="{key}" aria-pressed="false">'
        f'{INSTRUMENT_NAMES[key]} <span class="count">{counts[key]}</span></button>'
        for key in sorted(counts, key=INSTRUMENT_NAMES.get)
    )
    before = before.replace('@COUNT@', str(len(cards))).replace('@INSTRUMENTS@', filters)
    return before + '\n'.join(cards) + after


def site_files(lesson):
    return ('index.html','cover.jpg') + (() if lesson['instrument']=='bass' else ('opening.svg',))


def refresh_library(root, lessons, built):
    """Publishable files stay local in dist until an explicit deployment."""
    site = root / 'dist'
    out = root / 'output'
    site.mkdir(exist_ok=True)
    out.mkdir(exist_ok=True)
    for d in built:
        folder = Path('lessons') / d['id']
        (site / folder).mkdir(parents=True, exist_ok=True)
        for name in site_files(d):
            copyfile(out / folder / name, site / folder / name)

    # A checkout can reuse existing players without having their raw recordings.
    playable = []
    for d in lessons:
        folder = site / 'lessons' / d['id']
        if all((folder / name).is_file() for name in site_files(d)):
            playable.append(d)
        else:
            print(f"Build {d['id']} with its video to include it in the library")

    template = Path(__file__).with_name('library.html.in').read_text('utf8')
    for directory, prefix in [(site, ''), (root, 'dist/'), (out, '../dist/')]:
        (directory / 'index.html').write_text(render(template, playable, prefix), 'utf8')
    print('Updated library:', len(playable), 'tunes')


def write_bookmark_redirects(root):
    """Include old URLs in the static site without tracking a second player."""
    players = root / 'dist/lessons'
    marker = '<!doctype html>\n<!-- Generated lesson redirect -->'
    for lesson in discover(root / 'lessons').values():
        old = lesson.get('previous_id')
        if not old:
            continue
        current = lesson['id']
        check((players / current / 'index.html').is_file(), f'Missing player for {current}')
        page = players / old / 'index.html'
        check(not page.exists() or page.read_text('utf8').startswith(marker),
              f'Refusing to overwrite an existing player at {old}')
        url = f'/lessons/{current}/'
        page.parent.mkdir(parents=True, exist_ok=True)
        page.write_text(f'''{marker}
<html lang="en"><meta charset="utf-8"><meta name="robots" content="noindex">
<title>{escape(lesson_title(lesson))} · Music Practice</title>
<link rel="canonical" href="{url}">
<script>location.replace("{url}" + location.search + location.hash)</script>
<noscript><meta http-equiv="refresh" content="0;url={url}"></noscript>
<a href="{url}">Open {escape(lesson_title(lesson))}</a></html>
''', 'utf8')


if __name__ == '__main__':
    write_bookmark_redirects(ROOT)
