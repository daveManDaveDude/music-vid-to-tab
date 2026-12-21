"""No personal video is needed for these score, MIDI and player checks."""
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import json
import sys
import unittest

import mido
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import build
import euphonium
from analyse import brass_candidates
from lesson import load_lesson, note_key, ROOT
from library import refresh_library


class Euphonium(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.data = json.loads((ROOT / 'lessons/Away-in-a-Manger.json').read_text('utf8'))

    def validate(self):
        path = self.root / 'test.json'
        path.write_text(json.dumps(self.data), 'utf8')
        return load_lesson(path)

    def test_concert_midi_pickup_and_endings(self):
        lesson = self.validate()
        expected = [n for b in lesson['bars'] for n in b['notes']]
        self.assertEqual(len(expected), 52)
        self.assertEqual([n['pitch'] for n in expected[-4:]], ['G3','D3','E3','F3'])
        self.assertEqual(expected[0]['valves'], [4])
        first = lesson['bars'][0]['start_ms']
        midi = mido.MidiFile(file=BytesIO(build.midi_bytes(lesson,'Euphonium')), charset='utf-8')
        ms = 0
        attacks, stops, labels = [], [], []
        for e in midi:
            ms += e.time * 1000
            if e.type == 'time_signature':
                self.assertEqual((e.numerator,e.denominator), (3,4))
            if e.type == 'program_change':
                self.assertEqual(e.program, 58)
            if e.type == 'note_on':
                attacks.append((ms,e.note))
            if e.type == 'note_off':
                stops.append(ms)
            if e.type == 'marker':
                labels.append(e.text)
        self.assertEqual(labels, ['Pickup'] + [f'Bar {n}' for n in range(1,17)])
        self.assertEqual(len(attacks), len(expected))
        self.assertEqual(len(stops), len(expected))
        for n,(start,key),end in zip(expected,attacks,stops):
            self.assertEqual(key, note_key(n))
            self.assertAlmostEqual(start, n['at_ms']-first, delta=1)
            self.assertAlmostEqual(end, n['at_ms']+n['length_ms']-first, delta=1)
        self.assertAlmostEqual(ms, lesson['end_ms']-first, delta=1)

    def test_two_parts_one_performance(self):
        lesson = self.validate()
        treble = euphonium.part(lesson,'treble')
        bass = euphonium.part(lesson,'bass')
        self.assertEqual((treble['sharps'],bass['flats']), (1,1))
        self.assertEqual(build.staff_y(48+treble['offset'])+60, 45)  # Written D4
        self.assertEqual(build.staff_y(48+bass['offset']), 25)       # Concert C3
        folder = self.root / 'output/lessons' / lesson['id']
        with patch.object(build,'media',return_value=(b'wav',[5],b'mp4',b'webm',b'photo')):
            build.build(lesson,None,folder,False)
        self.assertEqual(len(list(folder.glob('*.pdf'))),2)
        self.assertEqual(len(list(folder.glob('*.mid'))),1)
        page = (folder / 'index.html').read_text('utf8')
        self.assertNotIn('Fretboard',page)
        self.assertNotIn('Tab PDF',page)
        self.assertNotIn('unproc-video',page)
        self.assertIn("setClef('treble')",page)
        self.assertIn('id="valves"',page)
        self.assertNotRegex(page, r'@[A-Z_]+@')
        refresh_library(self.root,[lesson],[lesson])
        home = (self.root / 'dist/index.html').read_text('utf8')
        self.assertIn('Euphonium · Played by Janet',home)
        self.assertNotIn('class="strings"',home)
        self.assertIn('lessons/Away-in-a-Manger/opening.svg',home)
        self.assertTrue((self.root / 'dist/lessons/Away-in-a-Manger/opening.svg').is_file())

    def test_another_tune_three_valves_tie_and_dotted_half(self):
        self.data.update(id='Three',song='Three',valve_count=3,meter='4/4',flats=0,notation='bass',
                         end_ms=4000,bars=[
            dict(start_ms=0,notes=[
                dict(slot=0,pitch='C3',at_ms=0,length_ms=1490,units=6),
                dict(slot=6,pitch='D3',at_ms=1500,length_ms=950,units=2,tie_units=2,valves=[3])]),
            dict(start_ms=2000,notes=[
                dict(slot=2,pitch='Bb3',at_ms=2500,length_ms=1490,units=6)])])
        lesson = self.validate()
        self.assertEqual(lesson['bars'][0]['notes'][0]['valves'], [1,3])
        bars = build.written_bars(lesson)
        self.assertTrue(bars[1]['notes'][0]['tied'])
        self.assertEqual(bars[1]['notes'][0]['valves'],[3])
        build.build(lesson,None,self.root,True)
        self.assertEqual(len(list(self.root.glob('*.pdf'))),2)
        self.assertFalse((self.root / 'index.html').exists())
        midi = mido.MidiFile(self.root / 'Three-Euphonium.mid',charset='utf-8')
        self.assertEqual([n.note for n in midi if n.type=='note_on'],[48,50,58])

    def test_invalid_valves_pitch_and_overlap(self):
        n = self.data['bars'][0]['notes'][0]
        for changes in ({'pitch':'F8'},{'valves':[5]},{'valves':[4,4]},
                        {'valves':[]},{'valves':[True]},{'length_ms':900},{'play':'E3'}):
            with self.subTest(changes=changes), patch.dict(n,changes), self.assertRaises(ValueError):
                self.validate()
        self.data['valve_count']=3
        with self.assertRaisesRegex(ValueError,'valves'):
            self.validate()

    def test_harmonic_analysis_suggests_valves(self):
        sr=12000
        t=np.arange(sr//2)/sr
        sounds=[]
        for key in (48,48,53,55,58):
            phase=2*np.pi*t*440*2**((key-69)/12)
            sounds.extend([np.sin(phase)*.3+np.sin(phase*2)*.6+np.sin(phase*3)*.25,np.zeros(1800)])
        rows=list(brass_candidates(np.concatenate(sounds),sr,4))
        self.assertEqual([r[2] for r in rows],['C3','C3','F3','G3','Bb3'])
        self.assertEqual([r[3] for r in rows],['4','4','open','1+2','open'])
