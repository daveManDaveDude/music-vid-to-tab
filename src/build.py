"""Build music lessons, printable scores, MIDI and the local tune library."""
import argparse
import array
import base64
import html
import json
import re
import subprocess
import tempfile
import wave
from bisect import bisect_right
from io import BytesIO
from pathlib import Path

import imageio_ffmpeg
from mido import MidiFile, MidiTrack, Message, MetaMessage
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.graphics import renderPDF, renderSVG
from reportlab.graphics.shapes import Drawing, Group, Ellipse, Line, String, Path as ShapePath

import trombone
import tuba
import piano
import guitar
from brass import PROGRAMS, PITCHES as BRASS_PITCHES, TUBA_PITCHES, part as written_part
from lesson import EXAMPLE, ROOT, TECH, check, load_lesson, pitch, note_key, lesson_title
from lesson import first_bar, section_ranges, TUNING
from analyse import probe
from library import discover, refresh_library, tempo, note_count

PPQ=960

def midi_bytes(d,title):
    bars=d['bars']
    instrument=d.get('instrument','bass')
    starts=[b['start_ms'] for b in bars]+[d['end_ms']]
    tempos=[round((starts[i+1]-starts[i])*2000/b['slots']) for i,b in enumerate(bars)]
    ticks=[0]
    for b in bars:ticks.append(ticks[-1]+b['slots']*PPQ//2)
    # A final fermata lengthens only the last chord, leaving the lead-in in time.
    final=bars[-1]['notes'][-1] if bars[-1]['notes'] else {}
    if final.get('fermata'):
        hold=final['strings'][0]['at_ms']
        starts.insert(-1,hold)
        ticks.insert(-1,ticks[-2]+int(final['slot']*PPQ/2))
        tempos[-1]=round((hold-starts[-3])*2000/final['slot'])
        tempos.append(round((starts[-1]-hold)*2000/final['units']))
    def tick(ms):
        i=min(len(tempos)-1,bisect_right(starts,ms)-1)
        return ticks[i]+round((ms-starts[i])*1000*PPQ/tempos[i])
    midi=MidiFile(type=0,ticks_per_beat=PPQ,charset='utf-8')
    track=MidiTrack()
    midi.tracks.append(track)
    events=[]
    def add(t,kind,**kw):
        cls=MetaMessage if kind in ('track_name','text','set_tempo','time_signature','marker','end_of_track','key_signature') else Message
        events.append((t,cls(kind,**kw)))
    add(0,'track_name',name=title)
    if d['artist']:add(0,'text',text='Original recording by '+d['artist'])
    if d['performer']:add(0,'text',text='Video performance by '+d['performer'])
    add(0,'time_signature',numerator=int(d['meter'][0]),denominator=4)
    techniques={n.get('tech') for b in bars for n in b['notes']}
    if instrument!='bass':
        add(0,'key_signature',key=['Ab','Eb','Bb','F','C','G','D','A','E'][4+d['sharps']-d['flats']])
    programs={**PROGRAMS,'piano':piano.PROGRAM,'bass':36 if techniques&{'T','P'} else 34 if 'K' in techniques else 33}
    if instrument=='guitar':
        opens=guitar.open_keys(d['tuning'])
        # String channels allow unisons and slides against ringing open strings.
        for channel in range(6):
            add(0,'program_change',program=guitar.PROGRAM,channel=channel)
            for cc,v in [(101,0),(100,0),(6,12),(38,0),(101,127),(100,127)]:
                add(0,'control_change',control=cc,value=v,channel=channel)
    else:
        add(0,'program_change',program=programs[instrument])
    bend_range=max([2]+[int(n['play'][1:]) for b in bars for n in b['notes'] if 'fall_ms' in n])
    if instrument=='bass':
        for cc,v in [(101,0),(100,0),(6,bend_range),(38,0),(101,127),(100,127)]:
            add(0,'control_change',control=cc,value=v)
    pickup=first_bar(d)==0
    markers={s['start']:s['name'] for s in section_ranges(d)}
    for i,b in enumerate(bars):
        add(ticks[i],'set_tempo',tempo=tempos[i])
        add(ticks[i],'marker',text='Pickup' if pickup and i==0 else f'Bar {i+1-pickup}')
        if i in markers:add(ticks[i],'marker',text=markers[i])
        for n in b['notes']:
            if instrument=='guitar':
                for s in n['strings']:
                    channel=s['string']-1
                    key=guitar.key(opens,s)
                    on=tick(s['at_ms'])
                    off=tick(s['at_ms']+s['length_ms'])
                    add(on,'note_on',channel=channel,note=key,velocity=s['velocity'])
                    if 'slide' in s:
                        slide=s['slide']
                        a,b=slide['start_ms'],slide['end_ms']
                        steps=max(12,round((b-a)/6))
                        for j in range(steps+1):
                            amount=round(8192*(slide['to']-s['fret'])*j/(12*steps))
                            add(tick(a+(b-a)*j/steps),'pitchwheel',channel=channel,pitch=min(8191,amount))
                    add(off,'note_off',channel=channel,note=key,velocity=0)
                    if 'slide' in s:add(off,'pitchwheel',channel=channel,pitch=0)
                continue
            ms=n['at_ms']
            stop=ms+n['length_ms']
            keys=piano.keys(n) if instrument=='piano' else [note_key(n)]
            for key in keys:
                add(tick(ms),'note_on',note=key,velocity=n['velocity'])
                add(tick(stop),'note_off',note=key,velocity=0)
            if 'slide_to' in n or 'fall_ms' in n:
                shift=n.get('slide_to',0)-int(n['play'][1:])
                span=n.get('fall_ms',109)
                steps=max(16,round(span/6))
                for step in range(steps+1):
                    amount=round(8192*shift*step/(steps*bend_range))
                    add(tick(stop-span+(span-13)*step/steps),'pitchwheel',pitch=min(8191,amount))
                add(tick(stop+1),'pitchwheel',pitch=0)
    if final.get('fermata'):add(ticks[-2],'set_tempo',tempo=tempos[-1])
    add(tick(starts[-1]),'end_of_track')
    last=0
    for at,event in sorted(events,key=lambda e:e[0]):
        track.append(event.copy(time=at-last))
        last=at
    stream=BytesIO()
    midi.save(file=stream)
    return stream.getvalue()

FLATS=(10,3,8,1)

def staff_y(key,flats=0):
    # Electric bass is written an octave higher. Treble clef adds 60 below.
    step=[0,0,1,1,2,3,3,4,4,5,5,6][key%12]+(key%12 in FLATS[:flats])
    return 15-5*((key//12-3)*7+step-2)

def written_bars(d):
    # Expand only the printed score. A tie never adds a MIDI attack.
    bars=[]
    carry=[]
    for source in d['bars']:
        notes=carry+source['notes']
        carry=[dict({k:n[k] for k in ('play','pitch','valves','position','trigger') if k in n},slot=0,units=n['tie_units'],tied=True)
               for n in notes if 'tie_units' in n]
        columns=sorted(set(range(source['slots'])) | {n['slot'] for n in notes})
        bars.append(dict(source,notes=notes,columns=columns))
    for i,bar in enumerate(bars):
        if d.get('instrument')=='guitar':
            bar.update(treble=True,clef=-3 if i==0 else -4)
            opens=guitar.open_keys(d['tuning'])
            for n in bar['notes']:
                keys=sorted(set(guitar.key(opens,s) for s in n['strings']))
                ys=[staff_y(k,d['flats'])+60 for k in keys]
                targets=[staff_y(opens[-s['string']]+s['slide']['to'],d['flats'])+60
                         for s in n['strings'] if 'slide' in s]
                check(min(ys+targets)>=-20 and max(ys+targets)<=90,
                      f"Bar {i+1}, {n['strings'][0]['at_ms']} ms needs extended guitar ledger lines")
                check(all(a-b>=10 for a,b in zip(ys,ys[1:])),
                      f"Bar {i+1}, {n['strings'][0]['at_ms']} ms needs offset noteheads for adjacent pitches")
            continue
        if d.get('instrument')=='piano':
            bar['clef']=-1 if i==0 else -2
            for n in bar['notes']:
                ys=[staff_y(k-12,d['flats'])+(60 if n['hand']=='R' else 0) for k in piano.keys(n)]
                check(min(ys)>=-20 and max(ys)<=60,
                      f"Bar {i+1}, {n['at_ms']} ms needs octave notation beyond two ledger lines")
                check(all(a-b>=10 for a,b in zip(ys,ys[1:])),
                      f"Bar {i+1}, {n['at_ms']} ms needs offset noteheads for adjacent pitches")
            continue
        if d.get('instrument') in PROGRAMS:
            bar['treble']=d.get('treble',d['notation']=='treble')
            bar['clef']=(-1 if i==0 else -2)-(2 if bar['treble'] else 0)
            if d['instrument']=='tuba':
                # Only lift low notes on the page, never the guide or MIDI.
                part=d if 'offset' in d else written_part(d,d['notation'])
                def height(n):
                    return staff_y(note_key(n)+part['offset'],part['flats'])+(60 if part['treble'] else 0)
                bar['octave_slots']=[n['slot'] for n in bar['notes'] if height(n)>65]
            continue
        keys=[pitch(n['play']) for n in bar['notes']]
        keys.extend(pitch(n['play'][0]+str(n['slide_to'])) for n in bar['notes'] if 'slide_to' in n)
        bar['treble']=max(keys,default=0)>=53
        if bar['treble'] and min(keys)<47:
            raise ValueError(f'Bar {i+1} needs a mid-bar clef change')
        bar['clef']=(-1 if i==0 else -2)-(2 if bar['treble'] else 0)
    return bars

def engraving(d,index,hand=None):
    bars=d['bars']
    header=index<0
    first=index in (-1,-3)
    treble=hand=='R' if hand else index in (-3,-4) if header else bars[index]['treble']
    width=(96 if first else 76) if header else 26*len(bars[index]['columns'])
    if hand and not header:width+=10
    is_guitar=d.get('instrument')=='guitar'
    if is_guitar:opens=guitar.open_keys(d['tuning'])
    bottom_margin=102 if is_guitar else 90 if d.get('instrument')=='tuba' else 74
    drawing = Drawing(width, bottom_margin+30)
    ink = HexColor('#20211e')
    def line(x,y,u,v,weight=1):
        drawing.add(Line(x,bottom_margin-y,u,bottom_margin-v,strokeColor=ink,strokeWidth=weight))
    def shape(commands):
        path=ShapePath(fillColor=ink,strokeColor=None)
        for pts in commands:
            coords=[v if i%2==0 else bottom_margin-v for i,v in enumerate(pts)]
            (path.moveTo if pts is commands[0] else path.lineTo if len(pts)==2 else path.curveTo)(*coords)
        path.closePath()
        drawing.add(path)
    def oval(x,y,rx,ry,angle=0):
        group=Group()
        group.translate(x,bottom_margin-y)
        group.rotate(angle)
        group.add(Ellipse(0,0,rx,ry,fillColor=ink,strokeColor=None))
        drawing.add(group)
    for y in range(0,41,10):
        line(0,y,width,y,.85)
    def sharp(x,y):
        for dx in (-2,2):line(x+dx,y-11-dx*.24,x+dx,y+11-dx*.24,.95)
        for dy in (-4,4):line(x-4.2,y+dy+1.3,x+4.2,y+dy-1.3,2.5)
    def flat(x,y):
        line(x-2,y-13,x-2,y+5,1.2)
        shape([(x-2,y-1),(x+3,y-7,x+9,y-1,x-2,y+5),
               (x+5,y-1,x+1,y-4,x-2,y+1)])
    signature=([0,15,-5,10] if treble else [10,25,5,20])[:d['sharps']]
    flat_signature=([20,5,25,10] if treble else [30,15,35,20])[:d['flats']]
    def position(key):
        return staff_y(key,d['flats'])+(60 if treble else 0)
    if header:
        line(0,0,0,40,1.2)
        if treble:
            # G clef curls around the second line from the bottom.
            shape([(18,35),(7,30,12,19,21,19),(37,19,37,42,20,42),
                   (7,42,0,29,8,17),(13,9,28,0,25,-10),
                   (23,-13,15,-5,17,5),(26,50),
                   (29,64,11,66,10,56),(11,56),(13,64,27,62,24,50),
                   (15,4),(13,-6,17,-16,23,-18),(34,0,18,9,12,19),
                   (2,32,12,40,20,40),(32,40,31,23,21,23),
                   (15,23,12,31,18,35)])
            oval(14,56,4,4)
        else:
            shape([(6,10),(6,-4,28,-5,28,10),(28,21,15,30,4,34),
                   (16,26,22,19,22,10),(22,-1,10,-2,8,9)])
            oval(10,10,4,4)
            for y in (5,15): oval(33,y,1.8,1.8)
        for j,y in enumerate(signature):sharp(42+j*9,y)
        for j,y in enumerate(flat_signature):flat(42+j*9,y)
        if first:
            if d['meter']=='3/4':
                shape([(79,5),(80,0,92,-1,92,5),(92,8,89,10,87,10),
                       (96,11,93,20,85,19),(81,19,78,17,79,14),(81,14),
                       (83,21,90,17,87,12),(86,11,84,11,83,11),(83,9),
                       (88,9,89,3,86,3),(84,2,82,3,81,5)])
                oval(81,5,2,2);oval(81,15,2,2)
            elif d['meter']=='2/4':
                shape([(79,6),(79,-1,92,-1,92,6),(92,11,85,11,81,15),
                       (90,15),(92,13),(91,19),(79,19),(79,16),
                       (81,12,88,9,88,5),(88,2,82,1,81,6)])
                oval(81,6,2,2)
            for y in ((1,21) if d['meter']=='4/4' else (21,)):
                shape([(79,y+12),(86,y),(90,y),(80.5,y+12),(92,y+12),(92,y+14),(79,y+14)])
                shape([(86,y+8),(90,y+4),(90,y+18),(86,y+18)])
        return drawing
    line(width-.55,0,width-.55,40,1.1)
    if index==len(bars)-1:
        line(width-2,0,width-2,40,4)
        line(width-8,0,width-8,40)
    bar=bars[index]
    notes={n['slot']:n for n in bar['notes'] if not hand or n['hand']==hand}
    octave=bar.get('octave_slots',[])
    if octave:
        # One bracket for each run. Stop before any normally written note.
        start=None
        for slot in [*notes,bar['slots']]:
            if slot in octave:
                if start is None:start=26*bar['columns'].index(slot)
            elif start is not None:
                end=(width if slot==bar['slots'] else 26*bar['columns'].index(slot))-4
                drawing.add(String(start+1,5,'8vb',fontName='Helvetica-BoldOblique',fontSize=11,fillColor=ink))
                for x in range(start+22,end,7):line(x,81,min(x+4,end),81,1)
                line(end,81,end,74,1)
                start=None
    altered={}
    stems={}
    def accidental_for(key):
        y=position(key)
        accidental=-1 if key%12 in FLATS[:d['flats']] else int(key%12 in (1,3,6,8,10))
        default=any((y-v)%35==0 for v in signature)-any((y-v)%35==0 for v in flat_signature)
        return accidental if accidental!=altered.get(y,default) else None
    def head(x,key,size=1,whole=False):
        y=position(key)
        for ly in (range(-10,y-1,-10) if y<0 else range(50,y+1,10)):
            line(x-9,ly,x+9,ly,1.15)
        accidental=accidental_for(key)
        if accidental is not None:
            if accidental==1:sharp(x-10,y)
            elif accidental==-1:flat(x-10,y)
            else:
                line(x-12,y-10,x-12,y+4)
                line(x-8,y-4,x-8,y+10)
                for delta in (-3,3):line(x-12,y+delta+1,x-8,y+delta-1,1.8)
            altered[y]=accidental
        oval(x,y,6.4*size,4.45*size,21)
        if whole:
            drawing.add(Ellipse(x,bottom_margin-y,4.4,2.3,fillColor=HexColor('#ffffff'),strokeColor=None))
    occupied=set()
    origin=18 if hand else 13
    for slot,n in notes.items():
        x=origin+26*bar['columns'].index(slot)
        if is_guitar:
            keys=sorted(set(guitar.key(opens,s) for s in n['strings']))
        else:
            keys=[k-12 for k in piano.keys(n)] if hand else [note_key(n)+d.get('offset',0)]
        if slot in octave:keys=[keys[0]+12]
        top,bottom=position(keys[-1]),position(keys[0])
        if is_guitar and len(keys)>1 and n['strings'][-1]['at_ms']-n['strings'][0]['at_ms']>=60:
            # Arpeggio across the chord. Exact offsets stay in the MIDI.
            wave=x-19 if any(accidental_for(k) is not None for k in keys) else x-11
            for y in range(top-3,bottom+2,6):
                line(wave,y,wave+2,y+2.5,1.25)
                line(wave+2,y+2.5,wave,y+6,1.25)
        for key in keys:
            y=position(key)
            head(x,key,whole=n['units']>=4)
            if n['units'] in (1.5,3,6):oval(x+11,y-5 if y%10==0 else y,1.7,1.7)
        occupied.update(c for c in bar['columns'] if slot<=c<slot+n['units'])
        if n['units']<8:stems[slot]=(x,top,bottom)
        if n.get('staccato'):
            up=top+bottom>40
            edge=bottom if up else top
            distance=9 if edge<=0 or edge>=40 else 10 if edge%10 else 15
            oval(x,edge+(1 if up else -1)*distance,1.8,1.8)
        if 'tie_units' in n or n.get('tied'):
            sign=1 if y>20 else -1
            a,b=(0,x-2) if n.get('tied') else (x+2,width)
            tip,mid=y+sign*6,y+sign*10
            shape([(a,mid),(a,mid,b-4,mid,b,tip),(b-5,mid+sign*2,a,mid+sign*2,a,mid)]
                  if n.get('tied') else [(a,tip),(a+4,mid,b,mid,b,mid),(b,mid+sign*2,a+5,mid+sign*2,a,tip)])
        if 'fall_ms' in n:line(x+15,y+3,x+39,y+18,1.6)
        if n.get('fermata'):
            fy=min(-4,top-10)
            oval(x,fy,1.9,1.9)
            shape([(x-9,fy+1),(x-9,fy-12,x+9,fy-12,x+9,fy+1),
                   (x+6,fy-9,x-6,fy-9,x-9,fy+1)])
        if is_guitar:
            for s in n['strings']:
                if 'slide' not in s:continue
                y=position(guitar.key(opens,s))
                dest=opens[-s['string']]+s['slide']['to']
                if accidental_for(dest) is None:
                    line(x+8,y,x+20,position(dest),1.3)
                else:
                    sign=1 if dest>guitar.key(opens,s) else -1
                    line(x+7,y+2*sign,x+11,y-2*sign,1.3)
                head(x+26,dest,.67)
        if 'slide_to' in n:
            dest=key+n['slide_to']-int(n['play'][1:])
            target_y=position(dest)
            line(x+8,y+(.8 if target_y>=y else -.8),x+20,target_y,1.3)
            head(x+26,dest,.67)
    for col,slot in enumerate(bar['columns']):
        x=origin+26*col
        if slot not in occupied:
            if slot%1:continue  # A subdivision used only by the other hand.
            if not notes and bar['slots']==2*int(d['meter'][0]):
                # A whole-measure rest hangs beneath the fourth line.
                line(width/2-6,12.4,width/2+6,12.4,4.8)
                break
            if d.get('instrument')=='tuba' and slot%4==0 and slot+4<=bar['slots'] and not occupied.intersection(range(slot,slot+4)):
                occupied.update(range(slot,slot+4))
                line(x+33,17.6,x+45,17.6,4.8)
                continue
            if slot%2==0 and slot+1<bar['slots'] and slot+1 not in occupied:
                # Group two empty eighths on a beat into a quarter rest.
                occupied.add(slot+1)
                shape([(x-3,5),(x+5,15),(x+1,21),(x+6,28),
                       (x-2,24,x-5,29,x,35),(x-10,29,x-5,21,x+3,25),
                       (x-4,18),(x,12)])
                continue
            oval(x-2,16,2.5,2.5)
            line(x-2,18,x+4,15,1.3)
            line(x+4,14,x-1,30,1.5)
        if slot not in stems:continue
        _,top,bottom=stems.pop(slot)
        eighth=notes[slot]['units']==1
        pair=notes[slot]['units']==.5
        dotted=notes[slot]['units']==1.5
        mixed=(hand or is_guitar) and eighth and slot%2==0 and slot+1 in stems and notes[slot+1]['units']==.5
        if is_guitar and mixed and abs(top-stems[slot+1][1])>40:mixed=False
        if mixed or dotted or pair or (eighth and slot%2==0 and slot+1 in stems and notes[slot+1]['units']==1):
            u,high,low=stems.pop(slot+notes[slot]['units'])
            group=[(x,top,bottom),(u,high,low)]
            if mixed:group.append(stems.pop(slot+1.5))
            high=min(v[1] for v in group)
            low=max(v[2] for v in group)
            down=high+low<=40
            sign=-1 if down else 1
            beam=low+30 if down else high-30
            for px,a,b in group:
                py=a if down else b
                line(px+sign*5.55,py-sign,px+sign*5.55,beam,1.25)
            last=group[-1][0]+sign*5.55+.6
            line(x+sign*5.55-.6,beam,last,beam,4.6)
            if pair or mixed:line((u if mixed else x)+sign*5.55-.6,beam+sign*8,last,beam+sign*8,4)
            if dotted:line(u+sign*5.55-11,beam+sign*8,u+sign*5.55+.6,beam+sign*8,4)
        else:
            sign=1 if top+bottom>40 else -1
            sx=x+sign*5.55
            y=bottom if sign>0 else top
            extra=18 if is_guitar and bottom-top>=35 else 24 if bottom>top else 34
            tip=(top if sign>0 else bottom)-sign*extra
            line(sx,y-sign,sx,tip,1.25)
            if eighth:
                reach=min(1,(width-sx-2)/10) if is_guitar else 1
                shape([(sx,tip),(sx+2,tip+sign*7,sx+14*reach,tip+sign*9,sx+6*reach,tip+sign*23),
                       (sx+9*reach,tip+sign*12,sx+3*reach,tip+sign*9,sx,tip+sign*7)])
    return drawing

PIANO_GAP=88

def grand_staff(d,index):
    """Two staves share columns, bar lines and a brace at the start of a system."""
    header=index<0
    left=14 if header else 0
    right=engraving(d,index,'R')
    width=left+right.width
    drawing=Drawing(width,104+PIANO_GAP)
    for part,y in [(right,PIANO_GAP),(engraving(d,index,'L'),0)]:
        group=Group()
        group.translate(left,y)
        for obj in part.contents:group.add(obj)
        drawing.add(group)
    ink=HexColor('#20211e')
    x=left if header else width-.55
    drawing.add(Line(x,74,x,34+PIANO_GAP,strokeColor=ink,strokeWidth=1.1))
    if index==len(d['bars'])-1:
        for offset,weight in [(2,4),(8,1)]:
            drawing.add(Line(width-offset,74,width-offset,34+PIANO_GAP,strokeColor=ink,strokeWidth=weight))
    if header:
        brace=ShapePath(fillColor=ink,strokeColor=None)
        mid=54+PIANO_GAP/2
        brace.moveTo(11,34)
        brace.curveTo(-5,52,17,mid-14,1,mid)
        brace.curveTo(17,mid+14,-5,74+PIANO_GAP-18,11,74+PIANO_GAP)
        brace.curveTo(1,74+PIANO_GAP-18,24,mid+14,4,mid)
        brace.curveTo(24,mid-14,1,52,11,34)
        brace.closePath()
        drawing.add(brace)
    return drawing

def systems(bars):
    rows=[]
    for i,bar in enumerate(bars):
        ending=i==len(bars)-1 and bar.get('slots',8)<=4
        if not rows or bar.get('treble')!=bars[i-1].get('treble') or (len(rows[-1])==2 and not ending):
            rows.append([])
        rows[-1].append(i)
    return rows

def tab_notes(d,bar):
    """Use the same top-to-bottom row numbers for printed and interactive tab."""
    for n in bar['notes']:
        if d['instrument']=='guitar':
            label=guitar.TECH[n['tech']] if len(n['strings'])==1 or n['tech']!='F' else 'Chord'
            for s in n['strings']:
                yield n['slot'],s['string']-1,s['fret'],label,n['units'],'',s.get('slide',{}).get('to')
        else:
            mark='tie' if n.get('tied') else 'fall' if 'fall_ms' in n else ''
            yield (n['slot'],'GDAE'.index(n['play'][0]),int(n['play'][1:]),
                   TECH.get(n.get('tech'),'Hold'),n['units'],mark,n.get('slide_to'))

def pdf_bytes(d,title,art,kind,bpm):
    stream=BytesIO()
    w,h=A4
    c=Canvas(stream,pagesize=A4,pageCompression=1)
    brass=d.get('instrument') in PROGRAMS
    keyboard=d.get('instrument')=='piano'
    c.setTitle(title+' · '+d['part_label'] if brass else title)
    c.setAuthor(d['artist'] or d['performer'])
    credit='Video performance by '+d['performer'] if d['performer'] else 'Performer unknown'
    is_guitar=d['instrument']=='guitar'
    strings=guitar.labels(d['tuning'])[::-1] if is_guitar else list('GDAE')
    instrument=d['instrument'].title() if brass or keyboard or is_guitar else 'Electric bass'
    c.setSubject(f"{instrument} • {kind} • {credit}")
    ink='#1B1D21'; gray='#59626A'; rule='#D4D7D7'; accent='#C74019'
    def txt(x,y,s,sz=10,f='Text',color=ink,align='left',limit=515):
        c.setFillColor(HexColor(color))
        c.setFont(f,min(sz,limit/max(.01,pdfmetrics.stringWidth(s,f,1))))
        {'left':c.drawString,'mid':c.drawCentredString,'right':c.drawRightString}[align](x,h-y,s)
    def line(x,y,u,v,col=ink,weight=.7):
        c.setStrokeColor(HexColor(col));c.setLineWidth(weight)
        c.line(x,h-y,u,h-v)
    bars=d['bars']
    rows=systems(bars)
    pickup=first_bar(d)==0
    sections={s['start']:s['name'] for s in section_ranges(d)}
    if keyboard:
        rows=[list(range(i,min(i+2,len(bars)))) for i in range(0,len(bars),2)]
    if brass:
        per_line=4 if d['meter']!='4/4' else 3
        rows=[]
        separate_pickup=pickup and d['instrument']!='tuba'
        for i in range(int(separate_pickup),len(bars)):
            if not rows or len(rows[-1])>=per_line or i in sections:rows.append([])
            rows[-1].append(i)
        if separate_pickup:
            if not rows:rows.append([])
            rows[0].insert(0,0)
    used={n.get('tech') for b in bars for n in b['notes']}
    legend='      '.join(f'{code}  {name}' for code,name in TECH.items() if code in used)
    if kind!='Sheet music' and any(n.get('tied') for b in bars for n in b['notes']):legend+='      ( )  Hold previous note'
    if any('fall_ms' in n for b in bars for n in b['notes']):legend+='      \\  Slide off'
    per_page=min(6,max(4,len(rows))) if brass else 4
    if is_guitar and kind=='Sheet music + tab':per_page=3
    if d['instrument']=='tuba':per_page=min(per_page,5)
    for page in range(0,len(rows),per_page):
        for j,a in enumerate([3,6,10,5,8,3]):
            line(41+j*4,42+a,41+j*4,42-a,accent,2.7)
        txt(73,45,'    /    '.join(filter(None,[d['artist'].upper(),kind.upper()])),10,'Bold',accent,limit=320)
        txt(w-39,45,d['style'].upper(),10,'Bold',gray,'right',150)
        txt(38,84,title,22,'Strong')
        txt(w-39,113,f"{d['meter']}     •     ≈ {bpm} BPM",10.5,'Bold',ink,'right')
        tuning='Tuning   '+' '.join(strings[::-1]) if is_guitar else 'Standard tuning   E A D G'
        txt(39,113,'Grand staff' if keyboard else d['part_label'] if brass else tuning,10.5,'Bold',gray)
        txt(w/2+12,113,credit,10.5,'Text',gray,'mid',190)
        line(39,129,w-39,129,ink,1.3)
        for row,group in enumerate(rows[page:page+per_page]):
            y=(184+row*600/per_page) if brass else (168+row*153)
            if d['instrument']=='tuba':y-=10
            if is_guitar:y=177+row*580/per_page
            show_staff=kind not in ('Bass tab','Guitar tab')
            show_tab=kind!='Sheet music'
            combined_guitar=is_guitar and show_staff and show_tab
            if combined_guitar:y=174+row*201
            prefix=bars[group[0]]['clef']
            lead=art[prefix].width if show_staff else 26
            row_width=lead+sum(art[i].width for i in group)
            scale=min(.85 if keyboard else 1.15,(w-78)/row_width)
            if combined_guitar:scale=min(scale,.98)
            if d['instrument']=='tuba':scale=min(.94,scale)
            x=(w-scale*row_width)/2 if keyboard else 39
            def draw_art(i):
                c.saveState()
                c.translate(x,h-y-(art[i].height-30)*scale)
                c.scale(scale,scale)
                renderPDF.draw(art[i],c,0,0)
                c.restoreState()
            if show_staff:draw_art(prefix)
            x+=lead*scale
            tab=y+(71 if show_staff else 10)
            gap=11 if show_staff else 15
            if is_guitar:
                tab=y+(96 if show_staff else 7)
                gap=10 if show_staff else 13
            if show_tab:
                for j,s in enumerate(strings):
                    txt(x-12,tab+j*gap+3,s,9,'Bold',gray,'mid')
            for i in group:
                width=art[i].width*scale
                label='Pickup' if pickup and i==0 else str(i+1-pickup).zfill(2)
                if i in sections:label+='   '+sections[i]
                label_y=14 if keyboard else 25 if d['instrument'] in ('trombone','tuba') else 35 if brass else 23
                if is_guitar and show_staff:label_y=30 if combined_guitar else 34
                txt(x+3,y-label_y,label,9,'Bold',accent,limit=max(12,width-5))
                if show_staff:draw_art(i)
                if keyboard:
                    x+=width
                    continue
                if brass:
                    if d['instrument']=='tuba':
                        baseline=y+(100 if any(bars[j]['octave_slots'] for j in group) else 81)*scale
                        for n in bars[i]['notes']:
                            if n.get('tied'):continue
                            cx=x+(13+26*bars[i]['columns'].index(n['slot']))*scale
                            mark=''.join(map(str,n['valves'])) or '0'
                            txt(cx,baseline,mark,9,'Bold',gray,'mid',24*scale)
                    if d['instrument']=='trombone':
                        for n in bars[i]['notes']:
                            if n.get('tied'):continue
                            cx=x+(13+26*bars[i]['columns'].index(n['slot']))*scale
                            mark=('V' if n['trigger'] else '')+str(n['position'])
                            txt(cx,y+max(51,70*scale),mark,9,'Bold',gray,'mid')
                    x+=width
                    continue
                if show_tab:
                    for j in range(len(strings)):line(x,tab+j*gap,x+width,tab+j*gap,gray,.55)
                    line(x,tab,x,tab+gap*(len(strings)-1),ink,1)
                def digit(cx,cy,num):
                    c.setFillColor(HexColor('#ffffff'))
                    c.rect(cx-7,h-cy-5,14,10,fill=1,stroke=0)
                    txt(cx,cy+3.5,str(num),11,'Mono',ink,'mid')
                for slot,string,fret,tech,units,mark,target in tab_notes(d,bars[i]):
                    cx=x+(13+26*bars[i]['columns'].index(slot))*scale
                    if show_tab:
                        cy=tab+gap*string
                        digit(cx,cy,'('+str(fret)+')' if mark=='tie' else fret)
                        if mark=='fall':line(cx+9,cy-3,cx+26*scale,cy+5,accent,1.2)
                        if target is not None:
                            digit(cx+26*scale,cy,target)
                            slope=3 if target<fret else -3
                            line(cx+7,cy-slope,cx+26*scale-7,cy+slope,accent,1)
                for n in bars[i]['notes']:
                    cx=x+(13+26*bars[i]['columns'].index(n['slot']))*scale
                    if is_guitar:
                        if n['tech']!='F':
                            txt(cx,tab+gap*5+12 if show_tab else y+100*scale,n['tech'],8,'Bold',accent,'mid')
                    else:
                        txt(cx,y+(117 if show_staff and show_tab else 82),n.get('tech',''),8,'Bold',accent,'mid')
                if not show_staff:
                    for col,k in enumerate(bars[i]['columns']):
                        count=[str(int(k//2)+1),'e','&','a'][int(k*2)%4]
                        txt(x+(13+26*col)*scale,y+100,count,9,'Text',gray,'mid')
                x+=width
            if show_tab:
                line(x,tab,x,tab+gap*(len(strings)-1),ink,2 if group[-1]==len(bars)-1 else 1)
                if group[-1]==len(bars)-1:line(x-4,tab,x-4,tab+gap*(len(strings)-1),ink,1)
        line(39,762,w-39,762,rule)
        if is_guitar:
            txt(39,782,'0  Open string      H  Hammer-on      R  Pull-off      /  Slide up      \\  Slide down' if show_tab
                else 'H  Hammer-on      R  Pull-off      A wavy line indicates a rolled chord.',10,'Bold')
            txt(39,804,'Guitar sounds one octave below the written notes. Let the strings ring together.' if show_staff
                else 'Read from the highest string at the top to the lowest at the bottom.',9,'Text',gray)
        elif keyboard:
            txt(39,782,'Right hand   /   Treble clef        Left hand   /   Bass clef',10,'Bold')
            txt(39,804,'A dot above or below a chord means play it short.' if
                any(n.get('staccato') for b in bars for n in b['notes']) else 'Notes sound as written.',9,'Text',gray)
        elif brass:
            txt(39,782,instrument+'   /   '+d['part_label'],10,'Bold')
            if d['instrument']=='trombone':
                key='Numbers show slide positions'
                if any(n['trigger'] for b in bars for n in b['notes']):
                    key+='    /    V = F trigger'
                txt(w-39,782,key,9,'Bold',gray,'right',250)
            if d['instrument']=='tuba':
                txt(w-39,782,'Valves    /    0 = open    /    12 = press 1 and 2 together',9,'Bold',gray,'right',260)
                interval={'Eb':'major thirteenth','Bb':'major sixteenth'}[d['tuba_key']]
                info=f'Written a {interval} above concert pitch.' if d['treble'] else 'Concert pitch.'
                if any(b['octave_slots'] for b in bars):info+='    8vb = play one octave lower under the bracket.'
            else:info='Written a major ninth above concert pitch.' if d['treble'] else 'Notes sound as written.'
            txt(39,804,info,9,'Text',gray)
        else:
            txt(39,782,legend,10,'Bold')
            txt(39,804,'Electric bass sounds one octave below the written notes.' if show_staff else '0   Open string      /   Slide up      \\   Slide down',9,'Text',gray)
        txt(w-39,804,f'{page//per_page+1} / {(len(rows)+per_page-1)//per_page}',9,'Bold',gray,'right')
        c.showPage()
    c.save()
    return stream.getvalue()

def media(d,movie):
    ff=imageio_ffmpeg.get_ffmpeg_exe()
    first=d['bars'][0]['start_ms']
    start=max(first-10,0)
    length=(d['end_ms']-first)/1000
    source=[ff,'-v','error','-ss',str(start/1000),'-i',str(movie),'-t',str(length)]
    raw=subprocess.check_output(source+['-map','0:a:0','-vn','-ac','1','-ar','24000','-f','s16le','-'])
    samples=array.array('h',raw)
    check(abs(len(samples)-length*24000)<1200,'Audio ends before the selected interval')
    peak=max(map(abs,samples))
    check(peak>0,'Empty audio')
    gain=min(10**(d['gain_db']/20),32000/peak)
    samples=array.array('h',(round(v*gain) for v in samples))
    buf=BytesIO()
    with wave.open(buf,'wb') as wav:
        wav.setparams((1,2,24000,0,'NONE','not compressed'))
        wav.writeframes(samples.tobytes())
    peaks=[]
    for i in range(200):
        part=samples[len(samples)*i//200:len(samples)*(i+1)//200]
        peaks.append(round((sum(v*v for v in part)/len(part))**.36))
    x,y,w,h=d['crop']
    with tempfile.TemporaryDirectory() as folder:
        clip=Path(folder)/'hands.mp4'
        webm=clip.with_suffix('.webm')
        cover=clip.with_suffix('.jpg')
        video=source+['-map','0:v:0','-an','-map_metadata','-1']
        crop=f'crop={w}:{h}:{x}:{y},setsar=1'
        # Keep longer full-frame recordings compact alongside the WebM fallback.
        crf='22' if w*h*length>14_000_000 else '18'
        subprocess.run(video+['-vf',crop,'-c:v','libx264','-crf',crf,'-pix_fmt','yuv420p',
                              '-g','30','-movflags','+faststart',clip],check=True)
        # Compact alternative for viewers without an H.264 decoder.
        subprocess.run(video+['-vf',crop+",scale='min(640,iw)':-2",'-c:v','libvpx-vp9',
                              '-pix_fmt','yuv420p','-g','30','-row-mt','1','-threads','4',
                              '-speed','4','-b:v','0','-crf','35',webm],check=True)
        subprocess.run(video+['-vf',crop,'-ss',str(length*.16),'-frames:v','1','-q:v','3',cover],check=True)
        return buf.getvalue(),peaks,clip.read_bytes(),webm.read_bytes(),cover.read_bytes()

def encode(data):
    return base64.b64encode(data).decode('ascii')

def svg_art(art):
    return {i:encode(renderSVG.drawToString(img).encode()) for i,img in art.items()}

def opening_staff(art,prefix,count):
    """Lightweight library preview using the same glyphs as the lesson."""
    items=[art[prefix]]
    for i in range(count):
        if i and sum(item.width for item in items)+art[i].width>520:break
        items.append(art[i])
    drawing=Drawing(sum(item.width for item in items),items[0].height)
    x=0
    for item in items:
        group=Group()
        group.translate(x,0)
        for obj in item.contents:group.add(obj)
        drawing.add(group)
        x+=item.width
    return renderSVG.drawToString(drawing)

def fretted_score(d,title,bpm,files):
    first=d['bars'][0]['start_ms']
    bars=written_bars(d)
    d=dict(d,bars=bars)
    art={i:engraving(d,i) for i in range(-4,len(bars))}
    is_guitar=d['instrument']=='guitar'
    name='Guitar' if is_guitar else 'Bass'
    for code,kind in [('PDF',name+' tab'),('SCORE','Sheet music'),('COMBINED','Sheet music + tab')]:
        files[code]=pdf_bytes(d,title,art,kind,bpm)
    stem=d.get('download_stem',d['id'])+'-'+name
    names={key:stem+suffix for key,suffix in
           [('MID','.mid'),('PDF','-Tab.pdf'),('SCORE','-Sheet-Music.pdf'),('COMBINED','-Combined.pdf')]}
    public=[dict(start=(b['start_ms']-first)/1000,slots=b['slots'],columns=b['columns'],clef=b['clef'],
                 notes=list(tab_notes(d,b))) for b in bars]
    strings=guitar.labels(d['tuning']) if is_guitar else list(TUNING)
    opens=guitar.open_keys(d['tuning']) if is_guitar else list(TUNING.values())
    pitches=range(min(opens),max(opens)+25)
    return names,{'LESSON':json.dumps(public),'ART':json.dumps(svg_art(art)),
                  'INSTRUMENT':d['instrument'],'STRING_COUNT':str(len(strings)),
                  'TUNING':' '.join(strings),'METER':d['meter'],
                  'STRINGS':json.dumps(strings[::-1]),'OPEN_KEYS':json.dumps(opens[::-1]),
                  'FIRST_BAR':str(first_bar(d)),'HEIGHT':str(art[0].height),
                  'STAFF_Y':json.dumps({i:staff_y(i,d['flats']) for i in pitches}),
                  'FLATS':json.dumps(FLATS[:d['flats']])},opening_staff(art,-3,len(bars)) if is_guitar else None

def brass_score(d,title,bpm,files):
    first=d['bars'][0]['start_ms']
    instrument=d['instrument']
    tuning=d.get('tuba_key','Bb')
    stem=d.get('download_stem',d['id'])+'-'+instrument.title()
    names={'MID':stem+'.mid'}
    parts={}
    for clef in ('treble','bass'):
        part=written_part(d,clef)
        bars=part['bars']=written_bars(part)
        prefix=-3 if part['treble'] else -1
        art={i:engraving(part,i) for i in [prefix,prefix-1,*range(len(bars))]}
        if d['notation']==clef:preview=opening_staff(art,prefix,len(bars))
        files[clef.upper()]=pdf_bytes(part,title,art,'Sheet music',bpm)
        names[clef.upper()]=stem+(f'-{tuning}-Treble.pdf' if part['treble'] else '-Concert-Bass.pdf')
        positions={}
        for key in (TUBA_PITCHES if instrument=='tuba' else BRASS_PITCHES):
            written=key+part['offset']+12
            pc=written%12
            base='C C# D D# E F F# G G# A A# B'.split()
            name=base[pc+1]+'♭' if pc in FLATS[:part['flats']] else base[pc].replace('#','♯')
            positions[key]=[name+str(written//12-1),staff_y(written-12,part['flats'])+(60 if part['treble'] else 0)]
        parts[clef]=dict(art=svg_art(art),prefix=prefix,positions=positions,height=art[0].height,
                         octave=[b.get('octave_slots',[]) for b in bars])
    def controls(n):
        if instrument=='tuba':
            return dict(valves=n['valves'],partial=tuba.partial(note_key(n),tuning,n['valves']))
        return trombone.guide(n) if instrument=='trombone' else n['valves']
    public=[dict(start=(b['start_ms']-first)/1000,slots=b['slots'],columns=b['columns'],
                 notes=[[n['slot'],note_key(n),controls(n),n['units'],n.get('tied',False)] for n in b['notes']])
            for b in bars]
    return names,{'LESSON':json.dumps(public),'PARTS':json.dumps(parts),'NOTATION':d['notation'],
                  'INSTRUMENT':tuning[0]+'♭ tuba' if instrument=='tuba' else instrument.title(),
                  'TREBLE_LABEL':tuning[0]+'♭ treble','VALVES':str(d.get('valve_count',0)),
                  'METER':d['meter']},preview

def piano_score(d,title,bpm,files):
    bars=written_bars(d)
    part=dict(d,bars=bars)
    art={i:grand_staff(part,i) for i in range(-2,len(bars))}
    files['SCORE']=pdf_bytes(part,title,art,'Sheet music',bpm)
    stem=d.get('download_stem',d['id'])+'-Piano'
    names={'MID':stem+'.mid','SCORE':stem+'-Sheet-Music.pdf'}
    public=[]
    for i,b in enumerate(bars):
        groups=[]
        for n in b['notes']:
            hand=n['hand']
            keys=piano.keys(n)
            top=30+(60 if hand=='R' else PIANO_GAP)
            heights=[top+staff_y(key-12,d['flats']) for key in keys]
            groups.append(dict(hand=hand,slot=n['slot'],keys=keys,ys=heights))
        public.append(dict(start=(b['start_ms']-bars[0]['start_ms'])/1000,
                           slots=b['slots'],columns=b['columns'],notes=groups))
    data={'LESSON':json.dumps(public),'ART':json.dumps(svg_art(art)),'METER':d['meter'],
          'INSTRUMENT':'Piano','HEIGHT':str(art[0].height),
          'FLATS':json.dumps(FLATS[:d['flats']])}
    return names,data,opening_staff(art,-1,len(bars))

def template(name):
    return Path(__file__).with_name(name).read_text('utf8')

def build(d,movie,out,assets_only):
    bpm=tempo(d)
    brass=d.get('instrument') in PROGRAMS
    keyboard=d.get('instrument')=='piano'
    default_note=d['instrument'].title() if d['instrument']!='bass' else d['bassist']+'’s bass line' if d['bassist'] else 'Bass line'
    title=lesson_title(d,default_note)
    for label,font in [('Text','segoeui'),('Bold','segoeuib'),('Strong','seguibl'),('Mono','consolab')]:
        pdfmetrics.registerFont(TTFont(label,'C:/Windows/Fonts/'+font+'.ttf'))
    files={'MID':midi_bytes(d,title)}
    names,score,preview=(piano_score if keyboard else brass_score if brass else fretted_score)(d,title,bpm,files)
    if not assets_only:
        wav,peaks,video,webm,cover=media(d,movie)
        player=html.escape(d['performer'])
        values={'TITLE':html.escape(title),'ARTIST':html.escape(d['artist']+' · ' if d['artist'] else ''),
                'SONG':html.escape(lesson_title(d)),
                'CREDIT':'Video performance by '+player if player else 'Performer unknown',
                'HANDS':player+'’s hands' if player else 'Hands',
                'TAKE':player+'’s take' if player else 'Recording',
                'TAKE_SELECTED':'false' if d.get('badly_tuned') else 'true',
                'MIDI_SELECTED':'true' if d.get('badly_tuned') else 'false',
                'SECTIONS':json.dumps(section_ranges(d)).replace('<',r'\u003c'),
                'PLAYER':player or 'Performer','BPM':str(bpm),**score,
                'VIDEO':encode(video),'WEBM':encode(webm),'WAV':encode(wav),'WAVEFORM':json.dumps(peaks)}
        values.update({k:encode(v) for k,v in files.items()})
        values.update({k+'_NAME':v for k,v in names.items()})
        if brass or keyboard:
            instrument=d['instrument']
            layout='piano' if keyboard else 'brass'
            panel,mode=template(layout+'.html.in').split('<!-- score controls -->')
            source=template('score.html.in').replace('@GUIDE_PANEL@',panel.strip()).replace('@SCORE_MODE@',mode.strip())
            source=source.replace('@GUIDE@',template(layout+'.js.in'))
            css=template(instrument+'.css')
            if instrument=='tuba':css=template('euphonium.css')+'\n'+css
            source=source.replace('@GUIDE_CSS@',css)
        else:
            source=template('player.html.in')
        if brass:
            source=source.replace('@DIAGRAM@',template('slide.svg' if instrument=='trombone' else 'valves.svg'))
            guide=template(instrument+'.js.in')
            if instrument in ('euphonium','tuba'):
                guide=template('valves.js.in')+'\n'+guide
            source=source.replace('@GUIDE_JS@',guide)
        for key,name in [('CONTROLS','controls.html.in'),('PLAYBACK','playback.js.in'),('COMMON','common.css')]:
            source=source.replace('@'+key+'@',template(name))
        page=re.sub(r'@([A-Z_]+)@',lambda m:values[m[1]],source)
    out.mkdir(exist_ok=True,parents=True)
    for key,data in files.items():
        (out/names[key]).write_bytes(data)
    if not assets_only:
        (out/'index.html').write_text(page,'utf8')
        (out/'cover.jpg').write_bytes(cover)
        if preview:(out/'opening.svg').write_text(preview,'utf8')
    print('Built',out)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('lesson',nargs='?',type=Path,help='Lesson JSON (default: worked example)')
    parser.add_argument('--all',action='store_true',help='Build every reviewed tune in lessons/')
    parser.add_argument('--video',type=Path,help='Local source override')
    parser.add_argument('--check',action='store_true',help='Validate only')
    parser.add_argument('--assets-only',action='store_true',help='MIDI and PDF only. No movie required.')
    parser.add_argument('--player-only',action='store_true',help='Build the local lesson without updating the library or dist.')
    args=parser.parse_args()
    if args.all and (args.lesson or args.video):
        parser.error('Use --all without a lesson path or video override')
    path=(args.lesson or EXAMPLE).resolve()
    update_home=not (args.assets_only or args.check or args.player_only) and (args.all or path.parent==ROOT/'lessons')
    library=discover(ROOT/'lessons',strict=args.check) if args.all or update_home else {}
    selected=library if args.all else {path:library.get(path) or load_lesson(path)}
    for path,d in selected.items():
        written_bars(d)
        movie=(args.video or path.parent/Path(d['video']).expanduser()).expanduser().resolve()
        if not args.assets_only:
            width,height,length=probe(movie)
            x,y,w,h=d['crop']
            check(x+w<=width and y+h<=height,f'Crop outside displayed {width}x{height}')
            check(d['end_ms']<=length+10,'Lesson ends after video')
        print(d['song'],len(d['bars']),'bars including any partial ending,',note_count(d),'attacks')
        if not args.check:
            build(d,movie,ROOT/'output'/'lessons'/d['id'],args.assets_only)
    if update_home:
        refresh_library(ROOT,library.values(),selected.values())

if __name__=='__main__':
    try:main()
    except (ValueError,OSError,subprocess.CalledProcessError) as exc:
        raise SystemExit(f'Lesson error: {exc}') from exc

