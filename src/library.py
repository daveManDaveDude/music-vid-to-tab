"""Discover reviewed lessons and render a static, offline tune picker."""
from html import escape
from pathlib import Path
from shutil import copyfile
from string import Template

from lesson import check, load_lesson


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
        key = lesson['id'].casefold()
        check(key not in ids, f'Duplicate lesson ID in {ids.get(key)} and {path.name}')
        ids[key] = path.name
        lessons[path] = lesson
    return lessons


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
    return ''.join(frets)


def render(template, lessons, prefix):
    before, block = template.split('<!-- tune -->')
    block, after = block.split('<!-- /tune -->')
    card = Template(block.strip())
    cards = []
    for d in sorted(lessons, key=lambda item: (item['song'].casefold(), item['id'])):
        minutes, seconds = divmod(round(duration(d) / 1000), 60)
        credit = [escape(d['artist'])] if d['artist'] else []
        if d['performer']:
            credit.append('Played by ' + escape(d['performer']))
        cards.append(card.substitute(
            id=d['id'], base=prefix + 'lessons/' + d['id'] + '/',
            title=escape(d['song']), credit=' · '.join(credit),
            performer=escape(d['performer']), bassist=escape(d['bassist']),
            style=escape(d['style']), bpm=tempo(d), time=f'{minutes}:{seconds:02}',
            preview=preview(d['bars'][0]), notes=sum(len(b['notes']) for b in d['bars'])
        ))
    return before.replace('@COUNT@', str(len(cards))) + '\n'.join(cards) + after


def refresh_library(root, lessons, built):
    """Publishable files stay local in dist until an explicit deployment."""
    site = root / 'dist'
    out = root / 'output'
    site.mkdir(exist_ok=True)
    out.mkdir(exist_ok=True)
    for d in built:
        folder = Path('lessons') / d['id']
        (site / folder).mkdir(parents=True, exist_ok=True)
        for name in ('index.html', 'cover.jpg'):
            copyfile(out / folder / name, site / folder / name)

    # A checkout can reuse existing players without having their raw recordings.
    playable = []
    for d in lessons:
        folder = site / 'lessons' / d['id']
        if (folder / 'index.html').is_file() and (folder / 'cover.jpg').is_file():
            playable.append(d)
        else:
            print(f"Build {d['id']} with its video to include it in the library")

    template = Path(__file__).with_name('library.html.in').read_text('utf8')
    for directory, prefix in [(site, ''), (root, 'dist/'), (out, '../dist/')]:
        (directory / 'index.html').write_text(render(template, playable, prefix), 'utf8')
    print('Updated library:', len(playable), 'tunes')
