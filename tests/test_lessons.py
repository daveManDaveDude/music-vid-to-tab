"""Offline regression checks. No recording or browser needed."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import sys
import unittest

import mido

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from build import build, systems
from lesson import load_lesson, EXAMPLE, pitch


class Lessons(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder=Path(tmp.name)
        self.lesson=load_lesson(EXAMPLE)

    def validated(self):
        path=self.folder/'fixture.json'
        path.write_text(json.dumps(self.lesson),'utf8')
        return load_lesson(path)

    def assert_outputs(self):
        d=self.validated()
        build(d,None,self.folder,True)
        pdfs=list(self.folder.glob('*.pdf'))
        self.assertEqual(len(pdfs),3)
        for p in pdfs:
            self.assertTrue(p.read_bytes().startswith(b'%PDF'))
        midi=mido.MidiFile(next(self.folder.glob('*.mid')),charset='utf-8')
        attacks=[]
        elapsed=0
        for event in midi:
            elapsed+=event.time*1000
            if event.type=='note_on' and event.velocity:
                attacks.append((event.note,elapsed))
        expected=[n for b in d['bars'] for n in b['notes']]
        self.assertEqual(len(attacks),len(expected))
        for (key,t),note in zip(attacks,expected):
            self.assertEqual(key,pitch(note['play']))
            self.assertAlmostEqual(t,note['at_ms']-d['bars'][0]['start_ms'],delta=1)
        self.assertAlmostEqual(elapsed,d['end_ms']-d['bars'][0]['start_ms'],delta=1)

    def test_example(self):
        self.assertEqual(sum(len(b['notes']) for b in self.lesson['bars']),49)
        self.assert_outputs()

    def test_alternate_score(self):
        self.lesson.update(id='Exercise',artist='',bassist='',song='Exercise',sharps=0,
                           end_ms=20000,bars=[dict(start_ms=i*2000,notes=[
                               dict(slot=0,play='E7',at_ms=i*2000,length_ms=480,units=2),
                               dict(slot=2,play='A9',at_ms=i*2000+500,length_ms=220,units=1),
                               dict(slot=4,play='D3',at_ms=i*2000+1000,length_ms=810,units=4)
                           ]) for i in range(10)])
        self.assertEqual(len(systems(self.lesson['bars'])),5)
        self.assert_outputs()

    def test_review_and_bad_values(self):
        for key,value in [('review',['check octave']),('crop',[0,1,45,40]),('meter','3/4'),('id','../test')]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.lesson=load_lesson(EXAMPLE)
                self.lesson[key]=value
                self.validated()
        for key,value in [('play','A13'),('slot',4),('length_ms',-1),('velocity',140),('at_ms',0),('tech','X')]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.lesson=load_lesson(EXAMPLE)
                self.lesson['bars'][0]['notes'][0][key]=value
                self.validated()

