"""Practice controls and exported markers share the printed bar numbers."""
from io import BytesIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import mido

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import build
from lesson import ROOT, load_lesson, section_ranges


class Sections(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)

    def read(self, name):
        return json.loads((ROOT/'lessons'/f'{name}.json').read_text('utf8'))

    def validate(self, data):
        path = self.folder/'example.json'
        path.write_text(json.dumps(data), 'utf8')
        return load_lesson(path)

    def player(self, d):
        with patch.object(build, 'media', return_value=(b'wav',[1],b'mp4',b'webm',b'cover')):
            build.build(d, None, self.folder, False)
        return (self.folder/'index.html').read_text('utf8')

    def test_examples_keep_printed_numbers_and_pickup(self):
        sue = self.validate(self.read('Jingle-Bells'))
        self.assertEqual(section_ranges(sue), [dict(name='Verse',start=0,stop=8),
                                                dict(name='Chorus',start=8,stop=16)])
        self.assertTrue(sue['badly_tuned'])
        troika = self.read('Troika')
        expected = [dict(name='Cadenza',start=9,stop=14)]
        self.assertEqual(section_ranges(self.validate(troika)), expected)
        del troika['sections']
        troika['bars'][9]['cadenza'] = True
        self.assertEqual(section_ranges(self.validate(troika)), expected)

    def test_pickup_short_loop_and_implicit_end(self):
        data = self.read('Away-in-a-Manger')
        data['sections'] = [dict(name='Lead in',start_bar=0),dict(name='Tune',start_bar=1),
                            dict(name='One bar',start_bar=3,end_bar=3),dict(name='Close',start_bar=15)]
        d = self.validate(data)
        self.assertEqual([(s['start'],s['stop']) for s in section_ranges(d)],[(0,1),(1,3),(3,4),(15,17)])

    def test_invalid_inputs_fail_at_load(self):
        data = self.read('Smooth-Operator')
        for bad in [1, None, 'true', []]:
            with self.subTest(bad=bad), self.assertRaisesRegex(ValueError,'badly_tuned'):
                self.validate(dict(data,badly_tuned=bad))
        bar = dict(name='Solo',start_bar=2)
        for bad in [None, {}, ['Solo'], [{}], [bar,bar], [bar,dict(bar,start_bar=1)],
                    *[[dict(bar,**change)] for change in (
                        dict(name=' '),dict(name='A\nB'),dict(name=5),dict(start_bar=True),
                        dict(start_bar=0), dict(start_bar=1.5),dict(start_bar=15),
                        dict(end_bar=1),dict(end_bar=15),dict(end_bar=False),dict(stop=4))]]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.validate(dict(data,sections=bad))

    def test_every_instrument_shares_controls_markers_and_initial_source(self):
        for take in ['Smooth-Operator','Away-in-a-Manger','Silent-Night','Troika','Jingle-Bells']:
            with self.subTest(take=take):
                data = self.read(take)
                data['sections'] = [dict(name='Middle eight',start_bar=2,end_bar=3)]
                data['badly_tuned'] = True
                d = self.validate(data)
                page = self.player(d)
                section, = section_ranges(d)
                self.assertIn(json.dumps([section]),page)
                self.assertIn('initSections();',page)
                self.assertIn('id="synth" aria-pressed="true"',page)
                self.assertIn('id="take" aria-pressed="false"',page)
                self.assertIn('barLabel(',page)
                self.assertNotRegex(page,r'@[A-Z_]+@')
                midi = mido.MidiFile(file=BytesIO(build.midi_bytes(d,'Test')),charset='utf-8')
                now = d['bars'][0]['start_ms']
                marks = {}
                for event in midi:
                    now += event.time*1000
                    if event.type=='marker':marks[event.text]=now
                self.assertAlmostEqual(marks['Middle eight'],marks['Bar 2'])
                self.assertAlmostEqual(marks['Middle eight'],d['bars'][section['start']]['start_ms'],delta=1)

    def test_default_recording_and_safe_names(self):
        data = self.read('Jingle-Bells')
        del data['badly_tuned']
        data['sections'] = []
        page = self.player(self.validate(data))
        self.assertIn('id="take" aria-pressed="true"',page)
        self.assertIn('const sections=[];',page)
        data.update(badly_tuned=False,sections=[dict(name='A </script> & B', start_bar=1)])
        page = self.player(self.validate(data))
        self.assertNotIn('A </script> & B',page)
        self.assertIn(r'A \u003c/script> & B',page)
        self.assertIn('id="synth" aria-pressed="false"',page)
