"""Offline regression checks. No recording or browser needed."""
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import sys
import unittest

import mido

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from build import build, systems, written_bars, midi_bytes, staff_y
from lesson import load_lesson, EXAMPLE, pitch, ROOT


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

    def test_high_register_lesson(self):
        self.lesson=load_lesson(ROOT/'lessons/Smooth-Operator.json')
        self.assertEqual(self.lesson['id'],'Smooth-Operator')
        self.assertEqual(self.lesson['song'],'Smooth Operator')
        self.assertEqual(self.lesson['artist'],'Sade')
        self.assertEqual(self.lesson['bassist'],'Paul Spencer Denman')
        self.assertEqual(self.lesson['performer'],'Janet')
        self.assert_outputs()
        self.assertEqual({p.name for p in self.folder.glob('*.pdf')},
                         {f'Smooth-Operator-Bass-{part}.pdf' for part in ('Combined','Tab','Sheet-Music')})
        track=mido.MidiFile(self.folder/'Smooth-Operator-Bass.mid',charset='utf-8').tracks[0]
        self.assertEqual(track.name,'Smooth Operator — Paul Spencer Denman’s bass line')
        self.assertEqual([e.text for e in track if e.type=='text'],
                         ['Original recording by Sade','Video performance by Janet'])
        bars=written_bars(self.lesson)
        self.assertEqual(len(bars),14)
        self.assertTrue(bars[7]['notes'][0]['tied'])
        self.assertTrue(all(not b['treble'] for b in bars[:8]))
        self.assertTrue(all(b['treble'] for b in bars[8:]))
        self.assertEqual(bars[8]['columns'],[0,1,2,3,4,4.5,5,6,7])
        self.assertEqual(staff_y(pitch('G19'),1)+60,10)
        self.assertEqual(staff_y(pitch('G15'),1)+60,20)
        midi=mido.MidiFile(file=BytesIO(midi_bytes(self.lesson,'Test')))
        pitches=[e.note for e in midi if e.type=='note_on' and e.velocity]
        self.assertEqual(len(pitches),92)
        self.assertEqual(pitches.count(62),2)
        self.assertEqual(max(pitches),62)
        self.assertEqual([e.value for e in midi if e.type=='control_change' and e.control==6],[14])
        bends=[e.pitch for e in midi if e.type=='pitchwheel']
        self.assertEqual(bends[-2:],[-8192,0])

    def test_upper_limit_and_sixteenths(self):
        self.lesson.update(sharps=0,end_ms=2000,bars=[dict(start_ms=0,notes=[
            dict(slot=0,play='G22',at_ms=0,length_ms=420,units=2,slide_to=24),
            dict(slot=2,play='G24',at_ms=500,length_ms=100,units=.5),
            dict(slot=2.5,play='G23',at_ms=625,length_ms=100,units=.5)
        ])])
        self.assert_outputs()
        self.lesson['bars'][0]['notes'].pop()
        with self.assertRaisesRegex(ValueError,'pair of sixteenths'):
            self.validated()

    def test_invalid_continuations(self):
        for key,value in [('fall_ms',600),('tie_units',2),('slide_to',25)]:
            with self.subTest(key=key),self.assertRaises(ValueError):
                self.lesson=load_lesson(EXAMPLE)
                self.lesson['bars'][0]['notes'][0][key]=value
                self.validated()

    def test_change_register_between_adjacent_bars(self):
        self.lesson.update(performer='',end_ms=4000,bars=[
            dict(start_ms=t,notes=[dict(slot=0,play=p,at_ms=t,length_ms=850,units=4)])
            for t,p in [(0,'E3'),(2000,'G19')]])
        self.assert_outputs()
        self.assertEqual(systems(written_bars(self.validated())),[[0],[1]])

    def test_review_and_bad_values(self):
        for key,value in [('review',['check octave']),('crop',[0,1,45,40]),('meter','3/4'),('id','../test'),
                          ('download_stem','../test'),('download_stem',42),('previous_id','../test')]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.lesson=load_lesson(EXAMPLE)
                self.lesson[key]=value
                self.validated()
        for key,value in [('play','A25'),('slot',4),('length_ms',-1),('velocity',140),('at_ms',0),('tech','X')]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.lesson=load_lesson(EXAMPLE)
                self.lesson['bars'][0]['notes'][0][key]=value
                self.validated()

