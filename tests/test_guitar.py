"""Six-string validation, notation, player and MIDI checks without a recording."""
import json
import sys
import unittest
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import mido

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import build
import guitar
from lesson import EXAMPLE, ROOT, load_lesson
from library import note_count, refresh_library


class Guitar(unittest.TestCase):
    def setUp(self):
        temp=TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        self.lesson=self.root/'exercise.json'
        self.data=dict(version=1,id='Exercise',song='Exercise',instrument='guitar',artist='',performer='Pat',
                       video='exercise.mp4',crop=[0,0,640,360],meter='3/4',end_ms=1500,bars=[
            dict(start_ms=0,notes=[
                dict(slot=0,units=2,strings=[
                    dict(string=2,fret=5,at_ms=0,length_ms=480,slide=dict(to=7,start_ms=100,end_ms=410)),
                    dict(string=1,fret=0,at_ms=35,length_ms=1200)]),
                dict(slot=2,units=4,strings=[dict(string=6,fret=0,at_ms=500,length_ms=960)])
            ])])

    def validate(self):
        self.lesson.write_text(json.dumps(self.data),'utf8')
        return load_lesson(self.lesson)

    def test_video_and_fretboard_choices_for_both_instruments(self):
        media=(b'wav',[1],b'mp4',b'webm',b'cover')
        for lesson in (load_lesson(EXAMPLE),self.validate()):
            with self.subTest(instrument=lesson['instrument']),patch.object(build,'media',return_value=media):
                out=self.root/lesson['id']
                build.build(lesson,None,out,False)
                page=(out/'index.html').read_text('utf8')
                controls=page.split('aria-label="Playing view">')[1].split('</div>')[0]
                self.assertIn('id="showVideo" aria-pressed="true"',controls)
                self.assertIn('id="showNeck" aria-pressed="false"',controls)
                self.assertIn('id="showBoth" aria-pressed="false"',controls)
                initial=page.split('<script>',1)[1].split('</script>',1)[0]
                self.assertIn("matchMedia('(min-width: 768px) and (min-height: 600px)')",initial)
                self.assertIn("displayView(roomForBoth.matches?'both':'video')",initial)
                self.assertIn("roomForBoth.removeEventListener('change',defaultView)",page)
                self.assertIn('aria-label="Both video and fretboard"',controls)
                self.assertEqual(page.count('<video id="hands"'),1)
                self.assertEqual(page.count('<canvas id="neck"'),1)

    def test_standard_tuning_unison_and_independent_slide(self):
        d=self.validate()
        self.assertEqual(guitar.open_keys(d['tuning']),[40,45,50,55,59,64])
        midi=mido.MidiFile(file=BytesIO(build.midi_bytes(d,'Exercise')))
        self.assertEqual([(m.channel,m.note) for m in midi if m.type=='note_on'],[(1,64),(0,64),(5,40)])
        self.assertEqual({m.channel for m in midi if m.type=='pitchwheel'},{1})
        out=self.root/'output/lessons/Exercise'
        with patch.object(build,'media',return_value=(b'wav',[1],b'mp4',b'webm',b'cover')):
            build.build(d,None,out,False)
        refresh_library(self.root,[d],[d])
        home=(self.root/'index.html').read_text('utf8')
        self.assertIn('data-group="guitar"',home)
        self.assertIn('dist/lessons/Exercise/opening.svg',home)
        self.assertIn('3 notes',home)
        player=(out/'index.html').read_text('utf8')
        self.assertNotRegex(player,r'@[A-Z_]+@')
        self.assertIn('E A D G B E',player)
        self.assertIn('Exercise — Guitar',player)
        self.assertNotIn('Out Getting Ribs',player)
        self.assertEqual(len(list(out.glob('*.pdf'))),3)

    def test_alternate_tuning_and_all_performance_clocks(self):
        d=load_lesson(ROOT/'lessons/Out-Getting-Ribs.json')
        opens=guitar.open_keys(d['tuning'])
        self.assertEqual(opens,[38,45,50,54,59,64])
        self.assertEqual(len(d['bars']),21)
        self.assertEqual(note_count(d),154)
        start=d['bars'][0]['start_ms']
        expected=[s for b in d['bars'] for n in b['notes'] for s in n['strings']]
        midi=mido.MidiFile(file=BytesIO(build.midi_bytes(d,d['song'])),charset='utf-8')
        self.assertEqual([m.program for m in midi if m.type=='program_change'],[27]*6)
        markers=[m.text for m in midi if m.type=='marker' and not m.text.startswith('Bar ')]
        self.assertEqual(markers,[s['name'] for s in d['sections']])
        active={}
        bends={}
        now=count=0
        for event in midi:
            now+=event.time*1000
            if event.type=='note_on':
                s=expected[count]
                count+=1
                self.assertNotIn(event.channel,active)
                self.assertEqual(event.channel,s['string']-1)
                self.assertEqual(event.note,opens[-s['string']]+s['fret'])
                self.assertEqual(event.velocity,s['velocity'])
                self.assertAlmostEqual(now,s['at_ms']-start,delta=1.5)
                self.assertEqual(bends.get(event.channel,0),0)
                active[event.channel]=s
            elif event.type=='pitchwheel':
                bends[event.channel]=event.pitch
            elif event.type=='note_off':
                s=active.pop(event.channel)
                dest=s.get('slide',{}).get('to',s['fret'])
                self.assertAlmostEqual(bends.get(event.channel,0)*12/8192,dest-s['fret'],delta=.002)
                self.assertAlmostEqual(now,s['at_ms']-start+s['length_ms'],delta=1.5)
        self.assertEqual(count,len(expected))
        self.assertFalse(active)
        self.assertAlmostEqual(now,d['end_ms']-start,delta=.1)

    def test_reject_invalid_strokes(self):
        chord=self.data['bars'][0]['notes'][0]
        note=chord['strings'][0]
        for obj,field,value in [(self.data,'tuning',['D2']*6),(self.data,'tuning','DADF#BE'),
                                (note,'string',1),(note,'string',7),(note,'fret',25),
                                (note,'at_ms',100),(note,'length_ms',300),(note['slide'],'to',21),
                                (chord,'units',.5),(chord,'tech','?'),(chord,'fermata',True),
                                (self.data['bars'][0]['notes'][1]['strings'][0],'string',1)]:
            with self.subTest(field=field,value=value),patch.dict(obj,{field:value}):
                with self.assertRaises(ValueError):
                    self.validate()
