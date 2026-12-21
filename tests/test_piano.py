"""Piano notation, tuning and playback checks without personal recordings."""
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import json
import sys
import unittest

import mido
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import build
import piano
from lesson import ROOT, load_lesson
from library import refresh_library


class Piano(unittest.TestCase):
    def setUp(self):
        temp=TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        self.data=json.loads((ROOT/'lessons/Jingle-Bells.json').read_text('utf8'))

    def validate(self):
        path=self.root/'lesson.json'
        path.write_text(json.dumps(self.data),'utf8')
        return load_lesson(path)

    def test_sue_performance_matches_every_midi_event(self):
        d=self.validate()
        score=build.written_bars(d)
        self.assertEqual(len(score),16)
        self.assertIn(7.5,score[0]['columns'])
        midi=mido.MidiFile(file=BytesIO(build.midi_bytes(d,'Jingle Bells')),charset='utf-8')
        start=score[0]['start_ms']
        self.assertAlmostEqual(midi.length,(d['end_ms']-start)/1000,places=4)
        expected=[(k,n['at_ms']-start,n['length_ms'],n['velocity']) for b in score
                  for n in b['notes'] for k in piano.keys(n)]
        self.assertEqual(len(expected),284)
        self.assertEqual([event[0] for event in expected[:5]],[45,48,53,60,69])
        self.assertEqual([m.program for m in midi if m.type=='program_change'],[0])
        self.assertEqual([m.key for m in midi if m.type=='key_signature'],['F'])
        active={}
        count=0
        now=0
        for event in midi:
            now+=event.time*1000
            self.assertNotIn(event.type,('pitchwheel','control_change','sysex'))
            if event.type=='note_on':
                key,on,length,velocity=expected[count]
                self.assertEqual((event.note,event.velocity),(key,velocity))
                self.assertAlmostEqual(now,on,delta=.5)
                self.assertNotIn(key,active)
                active[key]=on+length
                count+=1
            if event.type=='note_off':
                self.assertAlmostEqual(now,active.pop(event.note),delta=.5)
        self.assertEqual(count,len(expected))
        self.assertFalse(active)

    def test_performance_title_in_library_player_and_midi(self):
        d=self.validate()
        folder=self.root/'output/lessons'/d['id']
        title='Jingle Bells — Very Out of Tune Piano'
        with patch.object(build,'media',return_value=(b'wav',[5],b'mp4',b'webm',b'cover')):
            build.build(d,None,folder,False)
        refresh_library(self.root,[d],[d])
        page=(folder/'index.html').read_text('utf8')
        self.assertIn(f'<title>{title}</title>',page)
        self.assertIn(f'<h1>{title}</h1>',page)
        self.assertIn(f'<h2>{title}</h2>',(self.root/'dist/index.html').read_text('utf8'))
        midi=mido.MidiFile(folder/'Jingle-Bells-Piano.mid',charset='utf-8')
        self.assertEqual(midi.tracks[0].name,title)
        self.assertEqual(d['song'],'Jingle Bells')

    def test_other_piece_two_hands_chord_rest_and_library(self):
        self.data.update(song='Duet',id='Duet',performer='Pat',meter='3/4',flats=0,
                         end_ms=3000,bars=[
            dict(start_ms=0,notes=[
                dict(slot=0,hand='R',pitches=['G4','C4','E4'],at_ms=0,length_ms=1100,units=6),
                dict(slot=0,hand='L',pitches=['G2'],at_ms=23,length_ms=450,units=2),
                dict(slot=2,hand='L',pitches=['C3'],at_ms=500,length_ms=800,units=4)]),
            dict(start_ms=1500,notes=[
                dict(slot=1,hand='R',pitches=['F#4'],at_ms=1730,length_ms=330,units=2)])])
        del self.data['style']
        del self.data['title_note']
        del self.data['badly_tuned']
        del self.data['sections']
        d=self.validate()
        self.assertEqual(d['style'],'Piano')
        folder=self.root/'output/lessons/Duet'
        with patch.object(build,'media',return_value=(b'wav',[5],b'mp4',b'webm',b'cover')):
            build.build(d,None,folder,False)
        page=(folder/'index.html').read_text('utf8')
        self.assertIn('<title>Duet — Piano</title>',page)
        self.assertIn('id="keyboard"',page)
        self.assertIn('id="roll"',page)
        self.assertNotRegex(page,r'@[A-Z_]+@')
        self.assertNotIn('Jingle Bells',page)
        self.assertNotIn('Sue',page)
        self.assertTrue((folder/'Duet-Piano-Sheet-Music.pdf').read_bytes().startswith(b'%PDF'))
        midi=mido.MidiFile(folder/'Duet-Piano.mid',charset='utf-8')
        self.assertEqual([e.note for e in midi if e.type=='note_on'],[60,64,67,43,48,66])
        refresh_library(self.root,[d],[d])
        home=(self.root/'dist/index.html').read_text('utf8')
        self.assertIn('data-group="piano"',home)
        self.assertIn('Piano · Played by Pat',home)
        self.assertIn('lessons/Duet/opening.svg',home)
        self.assertTrue((self.root/'dist/lessons/Duet/opening.svg').is_file())

    def test_invalid_chords_hand_timing_and_rhythm(self):
        first,melody=self.data['bars'][0]['notes'][:2]
        for edit in ({'pitches':['A2','G##2']},{'pitches':['C4','C4']},
                     {'pitches':['Bb2','A#2']},{'pitches':['D8']},{'pitches':[]},
                     {'pitches':['C4']},{'length_ms':1100},{'hand':'R'},
                     {'staccato':'yes'},{'hand':'both'},{'units':.5},{'tuning':405}):
            with self.subTest(edit=edit),patch.dict(first,edit),self.assertRaises(ValueError):
                self.validate()
        with patch.dict(melody,units=1.5),self.assertRaises(ValueError):
            self.validate()

    def test_detuned_chord_analysis_uses_reference_only_for_recognition(self):
        sr=12000
        t=np.arange(sr//2)/sr
        signal=sum(.25*np.sin(2*np.pi*t*405*2**((n-69)/12)) for n in (60,64,69))
        rows=list(piano.candidates(np.r_[np.zeros(2400),signal,np.zeros(1800)],sr,405))
        self.assertAlmostEqual(rows[0][0],200,delta=20)
        self.assertTrue({'C4','E4','A4'}<=set(rows[0][2].split()))
        self.assertEqual(piano.number('A4'),69)
