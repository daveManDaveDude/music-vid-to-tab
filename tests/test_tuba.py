"""Tuba analysis, fingering, score and timing without the original movie."""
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
import tuba
from analyse import brass_candidates
from lesson import ROOT, load_lesson, note_key
from library import render


class Tuba(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.data = json.loads((ROOT/'lessons/Troika.json').read_text('utf8'))

    def validate(self):
        path = self.root/'take.json'
        path.write_text(json.dumps(self.data), 'utf8')
        return load_lesson(path)

    def test_fingerings_and_different_registers(self):
        for tuning in tuba.FUNDAMENTALS:
            for key in brass.TUBA_PITCHES:
                valves = tuba.fingering(key, tuning, 4)
                self.assertIsNotNone(tuba.partial(key, tuning, valves))
        for key, harmonic in [(22,1), (34,2), (41,3)]:
            self.assertEqual(tuba.fingering(key,'Eb',4), [4])
            self.assertEqual(tuba.partial(key,'Eb',[4]), harmonic)
            self.assertEqual(tuba.partial(key,'Bb',[]), harmonic)
        self.assertEqual(tuba.fingering(41,'Eb',3),[1,3])
        self.assertEqual(tuba.validate_note(dict(pitch='F2',valves=[1,3]),'Eb',4,'test'),41)
        self.assertEqual(tuba.validate_note(dict(pitch='G2',valves=[3]),'Eb',3,'test'),43)

    def test_bad_metadata_rejected(self):
        for changes in [dict(valve_count=3),dict(valve_count=5),dict(tuba_key='C'),dict(tuba_key=None)]:
            with self.subTest(changes=changes),patch.dict(self.data,changes),self.assertRaises(ValueError):
                self.validate()
        bar = self.data['bars'][-1]
        for flag in (True,1,'yes'):
            with patch.dict(bar,cadenza=flag),self.assertRaisesRegex(ValueError,'cadenza'):
                self.validate()
        for changes in [dict(pitch='A0'),dict(pitch='B3'),dict(staccato=1),
                        *[dict(valves=v) for v in ([1,1],[True],[2],[],[5],'4')]]:
            with self.subTest(changes=changes),patch.dict(bar['notes'][0],changes),self.assertRaises(ValueError):
                self.validate()
        with self.assertRaises(ValueError):brass.number('Bb0')

    def test_two_transpositions_and_printed_octave(self):
        d = self.validate()
        for tuning,semitones,sharps in [('Eb',21,1),('Bb',26,0)]:
            d['tuba_key']=tuning
            for clef in ('treble','bass'):
                part=brass.part(d,clef)
                treble=clef=='treble'
                self.assertEqual(part['offset']+12,semitones if treble else 0)
                self.assertEqual((part['sharps'],part['flats']),(sharps,0) if treble else (0,2))
                bars=build.written_bars(part)
                self.assertEqual(bars[-1]['octave_slots'],[0,4])
                self.assertEqual(bars[-2]['octave_slots'],[])
                self.assertEqual(note_key(bars[-1]['notes'][0]),22)

    def test_pedal_from_overtones_without_fundamental(self):
        sr=12000
        phase=2*np.pi*28.8*np.arange(sr//2)/sr
        x=sum(np.sin(h*phase) for h in (3,6,7,8,9,11,12,13))*.07
        rows=list(brass_candidates(x,sr,instrument='tuba',tuba_key='Eb'))
        self.assertEqual(rows[0][2:4],['Bb0','4'])
        self.assertEqual(rows[0][-1],1)

    def test_timing_midi_and_cadenza(self):
        d=self.validate()
        notes=[n for b in d['bars'] for n in b['notes']]
        self.assertEqual(len(notes),55)
        midi=mido.MidiFile(file=BytesIO(build.midi_bytes(d,'Test')),charset='utf-8')
        ms=d['bars'][0]['start_ms']
        events=[]
        markers={}
        for event in midi:
            ms+=event.time*1000
            if event.type=='program_change':self.assertEqual(event.program,58)
            if event.type=='key_signature':self.assertEqual(event.key,'Bb')
            if event.type=='marker':markers[event.text]=ms
            if event.type in ('note_on','note_off'):events.append((event.type,event.note,ms))
        self.assertAlmostEqual(markers['Cadenza'],14112,delta=1)
        self.assertAlmostEqual(ms,d['end_ms'],delta=1)
        self.assertEqual(len(events),2*len(notes))
        for i,n in enumerate(notes):
            for j,kind in enumerate(('note_on','note_off')):
                action,key,at=events[2*i+j]
                self.assertEqual((action,key),(kind,note_key(n)))
                self.assertAlmostEqual(at,n['at_ms']+j*n['length_ms'],delta=1)
        self.assertEqual([key for kind,key,at in events if kind=='note_on'][-5:],[46,34,34,22,22])

    def test_example_and_library(self):
        doc=(ROOT/'docs/adding-tuba.md').read_text('utf8')
        self.data=json.loads(re.search(r'```json\s*([^`]+)```',doc)[1])
        for tuning in ['Eb','Bb']:
            self.data['tuba_key']=tuning
            d=self.validate()
            with patch.object(build,'media',return_value=(b'wav',[1],b'video',b'webm',b'jpg')):
                build.build(d,None,self.root,False)
            page=(self.root/'index.html').read_text('utf8')
            self.assertNotRegex(page,r'@[A-Z_]+@')
            self.assertIn(tuning[0]+'♭ treble',page)
            self.assertIn('drawValves(true)',page)
            self.assertIn('"name": "Cadenza", "start": 1, "stop": 2',page)
            self.assertIn('initSections();',page)
            for suffix in (f'-{tuning}-Treble.pdf','-Concert-Bass.pdf','.mid'):
                self.assertTrue((self.root/(d['id']+'-Tuba'+suffix)).is_file())
            home=render((ROOT/'src/library.html.in').read_text('utf8'),[d],'')
            self.assertIn('data-group="tuba"',home)
            self.assertIn('id="icon-tuba"',home)
            self.assertIn('lessons/'+d['id']+'/',home)
