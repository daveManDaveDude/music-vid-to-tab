"""Check discovery and the public library without any personal recordings."""
import json
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import build
from lesson import EXAMPLE, ROOT
from library import discover, render, write_bookmark_redirects


class Library(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.lessons = self.root / 'lessons'
        self.lessons.mkdir()
        self.data = json.loads(EXAMPLE.read_text('utf8'))

    def add(self, name, **changes):
        path = self.lessons / (name + '.json')
        path.write_text(json.dumps(dict(self.data, id=name, **changes)), 'utf8')
        return path

    def run_build(self, *args):
        with patch.object(build, 'ROOT', self.root), patch.object(sys, 'argv', ['build.py', *args]):
            build.main()

    def test_new_tune_reuses_players_and_excludes_drafts(self):
        for path in (EXAMPLE, ROOT / 'lessons/Smooth-Operator.json'):
            data = json.loads(path.read_text('utf8'))
            (self.lessons / path.name).write_text(json.dumps(data), 'utf8')
            folder = self.root / 'dist/lessons' / data['id']
            folder.mkdir(parents=True)
            (folder / 'index.html').write_text('Existing player', 'utf8')
            (folder / 'cover.jpg').write_bytes(b'cover')
        self.add('Pending', song='Draft title', review=['check octave'])
        self.add('Unbuilt', song='Missing video')
        third = self.add('Tune-3', song='A <groove> & "bass"', artist='', bassist='',
                         performer='Alex', video='../recordings/private.mov')
        (self.root / 'src').mkdir()
        template = ROOT / 'src/player.html.in'
        (self.root / 'src/player.html.in').write_bytes(template.read_bytes())
        media = (b'wav', [10], b'mp4', b'webm', b'jpeg')
        with patch.object(build, 'probe', return_value=(1920,1080,20000)) as probe, \
                patch.object(build, 'media', return_value=media):
            self.run_build(str(third))
        probe.assert_called_once_with(self.root / 'recordings/private.mov')
        for folder, prefix in [('', 'dist/'), ('dist', ''), ('output', '../dist/')]:
            home = (self.root / folder / 'index.html').read_text('utf8')
            self.assertEqual(home.count('<article '), 3)
            self.assertIn('A &lt;groove&gt; &amp; &quot;bass&quot;', home)
            self.assertIn('Played by Alex', home)
            self.assertIn('Played by Jack', home)
            self.assertIn('Played by Janet', home)
            self.assertIn(f'href="{prefix}lessons/Tune-3/index.html"', home)
            self.assertIn(f'src="{prefix}lessons/Tune-3/cover.jpg"', home)
            self.assertIn(f'href="{prefix}lessons/Smooth-Operator/index.html"', home)
            self.assertIn(f'src="{prefix}lessons/Smooth-Operator/cover.jpg"', home)
            self.assertIn('data-id="Smooth-Operator" data-previous-id="Bass-001"', home)
            self.assertNotIn('lessons/Bass-001/', home)
            for excluded in ['Draft title', 'Missing video', 'private.mov', 'video/mp4']:
                self.assertNotIn(excluded, home)
        site = self.root / 'dist/lessons'
        self.assertEqual((site / 'Smooth-Operator/index.html').read_text('utf8'), 'Existing player')
        self.assertEqual((site / 'Tune-3/cover.jpg').read_bytes(), b'jpeg')
        self.assertIn('href="../../index.html"', (site / 'Tune-3/index.html').read_text('utf8'))

    def test_duplicate_id(self):
        self.add('Tune-1')
        (self.lessons / 'other.json').write_text(json.dumps(dict(self.data, id='tune-1')), 'utf8')
        with self.assertRaisesRegex(ValueError, 'Duplicate lesson ID'):
            discover(self.lessons)

    def test_previous_id_cannot_claim_another_tune(self):
        self.add('First')
        self.add('Second', previous_id='first')
        with self.assertRaisesRegex(ValueError, 'Duplicate lesson ID'):
            discover(self.lessons)

    def test_public_bookmarks_follow_renames_without_overwriting_players(self):
        self.add('New', previous_id='Old', song='A & B')
        site = self.root / 'dist/lessons'
        (site / 'New').mkdir(parents=True)
        with self.assertRaisesRegex(ValueError, 'Missing player'):
            write_bookmark_redirects(self.root)
        (site / 'New/index.html').write_text('Current player', 'utf8')
        write_bookmark_redirects(self.root)
        write_bookmark_redirects(self.root)
        page = site / 'Old/index.html'
        html = page.read_text('utf8')
        self.assertIn('location.replace("/lessons/New/" + location.search + location.hash)', html)
        self.assertIn('content="0;url=/lessons/New/"', html)
        self.assertIn('href="/lessons/New/">Open A &amp; B</a>', html)
        page.write_text('Existing player', 'utf8')
        with self.assertRaisesRegex(ValueError, 'Refusing to overwrite'):
            write_bookmark_redirects(self.root)
        self.assertEqual(page.read_text('utf8'), 'Existing player')

    def test_instrument_filters_follow_the_built_lessons(self):
        template = (ROOT / 'src/library.html.in').read_text('utf8')
        self.add('First')
        self.add('Second')
        brass = ROOT / 'lessons/Away-in-a-Manger.json'
        (self.lessons / brass.name).write_bytes(brass.read_bytes())
        data = list(discover(self.lessons).values())
        home = render(template, data, '')
        self.assertIn('<title>Music Practice</title>', home)
        self.assertIn('Bass guitar <span class="count">2</span>', home)
        self.assertIn('Euphonium <span class="count">1</span>', home)
        self.assertEqual(home.count('data-instrument="bass"'), 2)
        self.assertEqual(home.count('data-instrument="euphonium"'), 1)
        only_bass = render(template, [d for d in data if d['instrument']=='bass'], '')
        self.assertNotIn('data-group="euphonium"', only_bass)
        self.assertNotIn('data-group="bass"', render(template, [], ''))

    def test_assets_and_checks_leave_home_unchanged(self):
        self.add('Only')
        self.run_build('--all', '--assets-only', '--check')
        self.run_build('--all', '--assets-only')
        self.assertFalse((self.root / 'index.html').exists())
        self.assertFalse((self.root / 'dist').exists())
        self.assertTrue((self.root / 'output/lessons/Only/Only-Bass.mid').is_file())
        self.add('Bad', crop=[])
        with self.assertRaisesRegex(ValueError, 'Bad.json'):
            self.run_build('--all', '--assets-only', '--check')
