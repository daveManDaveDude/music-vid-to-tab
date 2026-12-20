"""Validate a lesson before reading media or writing any outputs."""
import json
import math
import re
from pathlib import Path

TUNING = dict(E=28, A=33, D=38, G=43)
TECH = {'F':'Fingerstyle','T':'Thumb slap','P':'Pop','K':'Pick','H':'Hammer-on','R':'Pull-off'}
ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT/'lessons/Fluorescent-Adolescent.json'

def pitch(play):
    return TUNING[play[0]] + int(play[1:])

def check(ok, message):
    if not ok:
        raise ValueError(message)

def number(v):
    return type(v) in (int,float) and math.isfinite(v)

def fields(obj, required, optional, loc):
    check(isinstance(obj,dict), f'{loc} must be an object')
    missing=set(required.split())-obj.keys()
    extra=obj.keys()-set((required+' '+optional).split())
    check(not missing, f'{loc} missing {sorted(missing)}')
    check(not extra, f'{loc} unknown fields {sorted(extra)}')

def load_lesson(path):
    d=json.loads(Path(path).read_text('utf-8-sig'))
    fields(d,'version id song artist bassist performer video crop meter tuning end_ms bars',
           'gain_db style sharps review','lesson')
    check(d['version']==1 and d['meter']=='4/4' and d['tuning']=='EADG',
          'Version 1 requires 4/4 and four-string EADG tuning')
    d.setdefault('style','Electric bass')
    d.setdefault('gain_db',1)
    d.setdefault('sharps',0)
    for key in ('id','song','artist','bassist','performer','style','video'):
        v=d[key]
        check(isinstance(v,str) and v.isprintable() and (v.strip() or key in ('artist','bassist')),f'Invalid {key}')
    check(re.fullmatch('[A-Za-z0-9][A-Za-z0-9_-]{0,79}',d['id']), 'Use a filename-safe id')
    check(type(d['sharps']) is int and 0<=d['sharps']<=4,'sharps must be 0 through 4')
    check(number(d['gain_db']) and -12<=d['gain_db']<=12,'Invalid gain_db')
    check(isinstance(d['crop'],list) and len(d['crop'])==4 and all(type(v) is int and v>=0 and v%2==0 for v in d['crop']) and min(d['crop'][2:])>=32,'crop needs even x, y, width, height in pixels')
    check(isinstance(d.get('review',[]),list) and not d.get('review'), f"Resolve the review items first: {d.get('review')}")
    bars=d['bars']
    check(isinstance(bars,list) and len(bars)>0,'Provide bars')
    for i,b in enumerate(bars):
        fields(b,'start_ms notes','slots',f'bar {i+1}')
        check(number(b['start_ms']) and b['start_ms']>=0, f'Invalid bar {i+1} start_ms')
        b.setdefault('slots',8)
        check(type(b['slots']) is int and (b['slots']==8 or (i==len(bars)-1 and b['slots'] in (2,4,6))), 'Only the last bar can be partial (2, 4 or 6 slots)')
        check(isinstance(b['notes'],list),f'bar {i+1} needs a notes array')
    check(number(d['end_ms']),'end_ms is required in milliseconds')
    active={}
    last=-1
    for i,b in enumerate(bars):
        loc=f'bar {i+1}'
        start=b['start_ms']
        end=bars[i+1]['start_ms'] if i+1<len(bars) else d['end_ms']
        unit=(end-start)/b['slots']
        check(60<=unit<=1500,f'{loc} invalid timing, check bar boundaries in ms')
        next_slot=0
        for j,n in enumerate(b['notes']):
            ref=f'{loc} note {j+1}'
            fields(n,'slot play at_ms length_ms units','tech velocity slide_to',ref)
            n.setdefault('tech','F')
            n.setdefault('velocity',95)
            slot=n['slot']
            check(type(slot) is int and slot>=next_slot and type(n['units']) is int and n['units'] in (1,2,4,8) and slot+n['units']<=b['slots'],ref+' overlapping or invalid written rhythm')
            next_slot=slot+n['units']
            play=n['play']
            check(isinstance(play,str) and re.fullmatch('[EADG]([0-9]|1[0-2])',play), ref+' expected string + fret 0–12')
            check(type(n['velocity']) is int and 1<=n['velocity']<=127 and isinstance(n['tech'],str) and n['tech'] in TECH,ref+' invalid velocity or technique')
            at=n['at_ms']
            check(number(at) and start<=at<end and at>last and abs(at-start-slot*unit)<unit*.75,ref+' onset outside its slot or out of order')
            check(number(n['length_ms']) and 15<=n['length_ms'] and at+n['length_ms']<=d['end_ms'],ref+' invalid sounding length')
            check(at>=active.get(play[0],0),ref+' same-string overlap')
            check(at>=active.get(pitch(play),0),ref+' overlapping MIDI pitch')
            if 'slide_to' in n:
                target=n['slide_to']
                check(type(target) is int and 0<=target<=12 and abs(target-int(play[1:])) in (1,2) and slot+1<b['slots'] and n['length_ms']>=115,ref+' unsupported slide')
                check(all(stop<=at for stop in active.values()),ref+' overlapping slide')
                if j+1<len(b['notes']):
                    after=b['notes'][j+1]
                    check(isinstance(after,dict) and number(after.get('at_ms')) and after['at_ms']>=at+n['length_ms']+1,ref+' slide must finish before next attack')
                    check(after.get('slot')!=slot+1 or str(after.get('play',''))[:1]!=play[0],ref+' slide destination collides with the next fret')
                check(at+n['length_ms']+1<=end,ref+' slide crosses bar line')
            active[play[0]]=at+n['length_ms']
            active[pitch(play)]=at+n['length_ms']
            last=at
    check(bars[0]['notes'] and bars[0]['notes'][0]['slot']==0,'Start on a played downbeat')
    return d

