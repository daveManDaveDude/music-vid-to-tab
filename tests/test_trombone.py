"""Exercise the trombone workflow without needing anyone's recording."""
from io import BytesIO
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import mido
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import brass
import build
import trombone
from analyse import brass_candidates
from lesson import ROOT, load_lesson, note_key
from library import refresh_library


class Trombone(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.data = json.loads((ROOT / 'lessons/Silent-Night.json').read_text('utf8'))

    def validate(self):
        path = self.root / 'test.json'
        path.write_text(json.dumps(self.data), 'utf8')
        return load_lesson(path)

    def test_positions_and_partials(self):
        for key in brass.PITCHES:
            self.assertTrue(trombone.positions(key))
        self.assertEqual(trombone.positions(40), {7: 2})
        self.assertEqual(trombone.positions(53), {1: 3, 6: 4})
        self.assertEqual(trombone.positions(48), {6: 3})
        self.assertEqual(trombone.positions(48, True)[1], 3)
        self.assertEqual(trombone.positions(62), {1: 5, 4: 6})
        note = dict(pitch='C3')
        trombone.validate_note(note, 'test')
        self.assertEqual(trombone.guide(note), dict(position=6, trigger=False, partial=3))

    def test_incompatible_controls_are_rejected(self):
        note = self.data['bars'][0]['notes'][0]
        for change in [dict(position=p) for p in (0,2,8,'1',True,1.5)] + [
                dict(trigger=1), dict(pitch='C3'), dict(pitch='D2'),
                dict(valves=[]), dict(slide_to=2), dict(play='D1')]:
            with self.subTest(change=change), patch.dict(note, change), self.assertRaises(ValueError):
                self.validate()
        self.data['valve_count'] = 4
        with self.assertRaisesRegex(ValueError, 'valve_count'):
            self.validate()

    def test_take_midi_matches_concert_pitches_releases_and_silence(self):
        lesson = self.validate()
        bars = lesson['bars']
        notes = [n for b in bars for n in b['notes']]
        self.assertEqual((len(bars),len(notes)), (24,46))
        self.assertEqual(bars[20]['notes'], [])
        self.assertEqual([(n['pitch'],n['position']) for n in notes if n['trigger']], [('C3',1)])
        self.assertEqual(brass.part(lesson,'treble')['flats'],0)
        self.assertEqual(brass.part(lesson,'bass')['flats'],2)
        midi = mido.MidiFile(file=BytesIO(build.midi_bytes(lesson,'Test')), charset='utf-8')
        ms = bars[0]['start_ms']
        events, markers = [], []
        for event in midi:
            ms += event.time*1000
            if event.type=='program_change':
                self.assertEqual(event.program,57)
            if event.type=='time_signature':
                self.assertEqual((event.numerator,event.denominator),(3,4))
            if event.type=='key_signature':
                self.assertEqual(event.key,'Bb')
            if event.type=='marker':
                markers.append(event.text)
            if event.type in ('note_on','note_off'):
                events.append((event.type,event.note,ms))
        self.assertEqual(markers, [f'Bar {i}' for i in range(1,25)])
        self.assertEqual(len(events),2*len(notes))
        for i,n in enumerate(notes):
            for offset,event in enumerate(('note_on','note_off')):
                kind,key,t = events[2*i+offset]
                self.assertEqual((kind,key),(event,note_key(n)))
                self.assertAlmostEqual(t,n['at_ms']+offset*n['length_ms'],delta=1)
        self.assertAlmostEqual(ms,lesson['end_ms'],delta=1)

    def test_analyser_offers_alternatives(self):
        sr = 12000
        t = np.arange(sr//2)/sr
        phase = 2*np.pi*440*2**((48-69)/12)*t
        x = np.sin(phase)*.3 + np.sin(2*phase)*.5 + np.sin(3*phase)*.2
        rows = list(brass_candidates(x,sr,instrument='trombone'))
        self.assertEqual(rows[0][2],'C3')
        self.assertEqual(rows[0][3].split('/')[:2],['6','V1'])

    def test_guide_example_and_tied_trigger(self):
        guide = (ROOT / 'docs/adding-trombone.md').read_text('utf8')
        self.data = json.loads(re.search(r'```json\s*([^\x60]+)```',guide)[1])
        lesson = self.validate()
        first,second = lesson['bars']
        self.assertEqual([trombone.guide(n)['partial'] for n in first['notes'][:2]], [3,4])
        self.data['notation'] = 'bass'
        note = first['notes'][-1]
        note.update(pitch='C3',position=1,trigger=True,tie_units=2,length_ms=1150)
        second['notes'].pop(0)
        self.data['bars'] = [first,second]
        lesson = self.validate()
        held = build.written_bars(lesson)[1]['notes'][0]
        self.assertTrue(held['trigger'] and held['tied'])
        self.assertEqual(held['position'],1)
        midi = mido.MidiFile(file=BytesIO(build.midi_bytes(lesson,'Study')), charset='utf-8')
        self.assertEqual([n.note for n in midi if n.type=='note_on'], [53,53,48,46])

    def test_library_and_player(self):
        lesson = self.validate()
        folder = self.root / 'output/lessons' / lesson['id']
        with patch.object(build,'media',return_value=(b'wav',[5],b'mp4',b'webm',b'photo')):
            build.build(lesson,None,folder,False)
        self.assertEqual(sorted(p.name for p in folder.glob('*.pdf')), [
            'Silent-Night-Trombone-Bb-Treble.pdf','Silent-Night-Trombone-Concert-Bass.pdf'])
        self.assertTrue((folder / 'Silent-Night-Trombone.mid').is_file())
        page = (folder / 'index.html').read_text('utf8')
        for text in ['Silent Night','Brychan','id="slide"','id="outer"','id="stops"',
                     '"trigger": true', "setClef('treble')"]:
            self.assertIn(text,page)
        for text in ['Euphonium','valveCount','Fretboard','unproc-video','Tab PDF']:
            self.assertNotIn(text,page)
        self.assertNotRegex(page,r'@[A-Z_]+@')
        refresh_library(self.root,[lesson],[lesson])
        home = (self.root / 'dist/index.html').read_text('utf8')
        self.assertIn('Trombone · Played by Brychan',home)
        self.assertIn('data-group="trombone"',home)
        self.assertTrue((self.root / 'dist/lessons/Silent-Night/opening.svg').is_file())
