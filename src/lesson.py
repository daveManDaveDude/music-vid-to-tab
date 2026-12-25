"""Validate a lesson before reading media or writing any outputs."""
import json
import math
import re
from pathlib import Path
import euphonium
import trombone
import tuba
import piano
import guitar
from brass import PROGRAMS, ALL_PITCHES, number as concert_key, part

TUNING = dict(E=28, A=33, D=38, G=43)
MAX_FRET = 24
PITCHES = range(min(TUNING.values()),max(TUNING.values())+MAX_FRET+1)
TECH = {'F':'Fingerstyle','T':'Thumb slap','P':'Pop','K':'Pick','H':'Hammer-on','R':'Pull-off'}
ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT/'lessons/Fluorescent-Adolescent.json'

def pitch(play):
    return TUNING[play[0]] + int(play[1:])

def note_key(n):
    if 'pitch' not in n:return pitch(n['play'])
    # The instrument-specific validator has already checked the narrower range.
    return concert_key(n['pitch'],ALL_PITCHES)

def lesson_title(d,default_note=''):
    """Keep the song name separate from the description of this performance."""
    return ' — '.join(filter(None,(d['song'],d.get('title_note',default_note))))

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

def validate_piano(bar,loc,end,finish,active):
    """Each hand can rest, play a single note or strike a chord on its own clock."""
    start=bar['start_ms']
    unit=(end-start)/bar['slots']
    hands={'L':[], 'R':[]}
    last=start
    for i,n in enumerate(bar['notes']):
        ref=f'{loc} note {i+1}'
        fields(n,'slot hand pitches at_ms length_ms units','velocity staccato',ref)
        hand=n['hand']
        check(hand in ('L','R'),ref+' expected hand L or R')
        keys=piano.keys(n)
        check(type(n.get('staccato',False)) is bool,ref+' invalid staccato')
        check(type(n.setdefault('velocity',85)) is int and 1<=n['velocity']<=127,ref+' invalid velocity')
        slot,size,at,length=n['slot'],n['units'],n['at_ms'],n['length_ms']
        check(number(slot) and slot>=0 and slot%0.5==0 and number(size)
              and size in (.5,1,1.5,2,3,4,6,8) and slot+size<=bar['slots'],ref+' invalid rhythm')
        check(number(at) and last<=at<end and abs(at-start-slot*unit)<unit*.75,ref+' invalid onset')
        check(number(length) and length>=15 and at+length<=finish,ref+' invalid sounding length')
        for key in keys:
            check(at>=active.get(key,0),ref+' overlapping piano key')
            active[key]=at+length
        last=at
        hands[hand].append((slot,size))
    for hand,voice in hands.items():
        cursor=0
        for slot,size in voice:
            check(slot>=cursor,f'{loc} overlapping rhythm in hand {hand}')
            check((slot%1==0 and cursor%1==0 and (size!=1.5 or slot%2==0)) or
                  (slot%1==.5 and slot==cursor and size==.5),f'{loc} unpaired sixteenth in hand {hand}')
            cursor=slot+size
        check(cursor%1==0,f'{loc} unpaired sixteenth in hand {hand}')

def validate_guitar(bar,loc,end,finish,active):
    """One written column can hold a rolled chord. Keep each string's own clock."""
    start=bar['start_ms']
    unit=(end-start)/bar['slots']
    cursor=0
    last=start
    for i,n in enumerate(bar['notes']):
        ref=f'{loc} stroke {i+1}'
        fields(n,'slot units strings','tech fermata',ref)
        slot,size=n['slot'],n['units']
        check(number(slot) and slot>=cursor and slot%0.5==0 and number(size)
              and size in (.5,1,1.5,2,3,4,6,8) and slot+size<=bar['slots'],
              ref+' overlapping or invalid guitar rhythm')
        check((slot%1==0 and cursor%1==0 and (size!=1.5 or slot%2==0)) or
              (slot%1==.5 and slot==cursor and size==.5),ref+' unpaired sixteenth')
        cursor=slot+size
        strings=n['strings']
        check(isinstance(strings,list) and 1<=len(strings)<=6,ref+' expected one to six strings')
        check(type(n.get('fermata',False)) is bool,ref+' invalid fermata')
        if n.get('fermata'):
            check(i==len(bar['notes'])-1 and end==finish and cursor==bar['slots'] and slot>0,
                  ref+' use a fermata on the final stroke after the downbeat')
        check(isinstance(n.setdefault('tech','F'),str) and n['tech'] in guitar.TECH,ref+' invalid technique')
        used=set()
        for j,s in enumerate(strings):
            fields(s,'string fret at_ms length_ms','velocity slide',ref)
            num=s['string']
            check(type(num) is int and 1<=num<=6 and num not in used,ref+' expected distinct strings 1–6')
            used.add(num)
            check(type(s['fret']) is int and 0<=s['fret']<=MAX_FRET,ref+' invalid guitar fret')
            check(type(s.setdefault('velocity',85)) is int and 1<=s['velocity']<=127,ref+' invalid velocity')
            at,length=s['at_ms'],s['length_ms']
            check(number(at) and last<=at<end and (j or n.get('fermata') or abs(at-start-slot*unit)<unit*.85),
                  ref+' invalid onset or out of order')
            check(number(length) and length>=15 and at+length<=finish,ref+' invalid sounding length')
            check(at>=active.get(num,0),ref+' same-string overlap')
            if 'slide' in s:
                slide=s['slide']
                fields(slide,'to start_ms end_ms','',ref+' slide')
                a,b=slide['start_ms'],slide['end_ms']
                check(size>=2 and type(slide['to']) is int
                      and 1<=slide['to']<=MAX_FRET and s['fret']>0 and 1<=abs(slide['to']-s['fret'])<=12
                      and number(a) and number(b) and at<=a<b<=at+length,ref+' invalid guitar slide')
            active[num]=at+length
            last=at
    if bar['notes'] and bar['notes'][-1].get('fermata'):
        n=bar['notes'][-1]
        a=n['strings'][0]['at_ms']
        check(60<=(a-start)/n['slot']<=1500 and 60<=(end-a)/n['units']<=8000,loc+' invalid fermata duration')
    check(cursor%1==0,loc+' unpaired sixteenth')

def first_bar(d):
    """A pickup is bar 0. The first full bar is always bar 1."""
    return 0 if d['instrument']!='bass' and d['bars'][0]['slots']<2*int(d['meter'][0]) else 1


def validate_sections(d):
    bars=d['bars']
    first=first_bar(d)
    last=first+len(bars)-1
    # Accept older tuba files, but give every downstream consumer one format.
    legacy=[i+first for i,b in enumerate(bars) if b.pop('cadenza',False)]
    if legacy:
        check(len(legacy)==1 and 'sections' not in d,'Replace the cadenza flag with a named section')
        d['sections']=[dict(name='Cadenza',start_bar=legacy[0])]
    sections=d.get('sections',[])
    check(isinstance(sections,list),'sections must be an array')
    next_bar=last+1
    for i in reversed(range(len(sections))):
        s=sections[i]
        loc=f'section {i+1}'
        fields(s,'name start_bar','end_bar',loc)
        name=s['name']
        check(isinstance(name,str) and name.isprintable() and name.strip(),loc+' needs a name')
        s['name']=name.strip()
        start=s['start_bar']
        check(type(start) is int and first<=start<next_bar,
              f'{loc} start_bar must be in score order, from {first} to {last}')
        end=s.setdefault('end_bar',next_bar-1)
        check(type(end) is int and start<=end<=last,f'{loc} end_bar must be from {start} to {last}')
        next_bar=start


def section_ranges(d):
    """Convert inclusive printed numbers to zero-based, half-open bar ranges."""
    first=first_bar(d)
    return [dict(name=s['name'],start=s['start_bar']-first,stop=s['end_bar']-first+1)
            for s in d.get('sections',[])]


def load_lesson(path):
    d=json.loads(Path(path).read_text('utf-8-sig'))
    check(isinstance(d,dict),'lesson must be an object')
    instrument=d.setdefault('instrument','bass')
    check(instrument in ('bass','guitar','piano',*PROGRAMS),'Unknown instrument')
    brass=instrument in PROGRAMS
    extra={'bass':'','guitar':' tuning','piano':'','euphonium':' valve_count notation','trombone':' notation',
           'tuba':' valve_count notation tuba_key'}
    fields(d,'version instrument id song artist performer video crop meter end_ms bars'+(' bassist tuning' if instrument=='bass' else ''),
           'gain_db style sharps flats review download_stem previous_id title_note sections badly_tuned'+extra[instrument],'lesson')
    check(d['version']==1,'Unknown lesson version')
    check(type(d.get('badly_tuned',False)) is bool,'badly_tuned must be true or false')
    if instrument!='bass':
        check(d['meter'] in ('2/4','3/4','4/4'),'Choose 2/4, 3/4 or 4/4')
    if brass:
        check(d.setdefault('notation','treble') in ('treble','bass'),'Choose treble or bass notation')
        if instrument=='tuba':
            check(isinstance(d.get('tuba_key'),str) and d['tuba_key'] in tuba.FUNDAMENTALS,'Choose tuba_key Eb or Bb')
        if instrument in ('euphonium','tuba'):
            check(d.setdefault('valve_count',4) in (3,4) and type(d['valve_count']) is int,'Choose 3 or 4 valves')
    elif instrument=='bass':
        check(d['meter']=='4/4' and d['tuning']=='EADG','Bass requires 4/4 and four-string EADG tuning')
    elif instrument=='guitar':
        guitar.open_keys(d.setdefault('tuning',guitar.STANDARD.copy()))
    full_slots=int(d['meter'][0])*2
    d.setdefault('style','Electric bass' if instrument=='bass' else instrument.title())
    d.setdefault('gain_db',1)
    d.setdefault('sharps',0)
    d.setdefault('flats',0)
    if 'title_note' in d:
        note=d['title_note']
        check(isinstance(note,str) and note.isprintable() and note.strip(),'Invalid title_note')
    for key in ('id','song','artist','performer','style','video') + (('bassist',) if instrument=='bass' else ()):
        v=d[key]
        check(isinstance(v,str) and v.isprintable() and (v.strip() or key in ('artist','bassist','performer')),f'Invalid {key}')
    for field in ('id','download_stem','previous_id'):
        if field in d:
            check(isinstance(d[field],str) and re.fullmatch('[A-Za-z0-9][A-Za-z0-9_-]{0,79}',d[field]),
                  f'Use a filename-safe {field}')
    check(type(d['sharps']) is int and 0<=d['sharps']<=4,'sharps must be 0 through 4')
    check(type(d['flats']) is int and 0<=d['flats']<=4 and not (d['flats'] and d['sharps']),
          'Use either 0–4 flats or 0–4 sharps')
    if brass:part(d,'treble')
    check(number(d['gain_db']) and -12<=d['gain_db']<=12,'Invalid gain_db')
    check(isinstance(d['crop'],list) and len(d['crop'])==4 and all(type(v) is int and v>=0 and v%2==0 for v in d['crop']) and min(d['crop'][2:])>=32,'crop needs even x, y, width, height in pixels')
    check(isinstance(d.get('review',[]),list) and not d.get('review'), f"Resolve the review items first: {d.get('review')}")
    bars=d['bars']
    check(isinstance(bars,list) and len(bars)>0,'Provide bars')
    for i,b in enumerate(bars):
        fields(b,'start_ms notes','slots cadenza' if instrument=='tuba' else 'slots',f'bar {i+1}')
        if 'cadenza' in b:
            check(type(b['cadenza']) is bool,f'bar {i+1} invalid cadenza flag')
        check(number(b['start_ms']) and b['start_ms']>=0, f'Invalid bar {i+1} start_ms')
        slots=b.setdefault('slots',full_slots)
        partial=(instrument!='bass' and i==0) or i==len(bars)-1
        check(type(slots) is int and (slots==full_slots or (partial and 0<slots<full_slots and (instrument!='bass' or slots%2==0))),
              f'bar {i+1} invalid length for {d["meter"]}')
        check(isinstance(b['notes'],list),f'bar {i+1} needs a notes array')
    validate_sections(d)
    check(number(d['end_ms']),'end_ms is required in milliseconds')
    active={}
    last=-1
    for i,b in enumerate(bars):
        loc=f'bar {i+1}'
        start=b['start_ms']
        end=bars[i+1]['start_ms'] if i+1<len(bars) else d['end_ms']
        unit=(end-start)/b['slots']
        check(60<=unit<=1500,f'{loc} invalid timing, check bar boundaries in ms')
        if instrument=='piano':
            validate_piano(b,loc,end,d['end_ms'],active)
            continue
        if instrument=='guitar':
            validate_guitar(b,loc,end,d['end_ms'],active)
            continue
        prev=bars[i-1]['notes'] if i else []
        next_slot=prev[-1].get('tie_units',0) if prev else 0
        for j,n in enumerate(b['notes']):
            ref=f'{loc} note {j+1}'
            if brass:
                controls='position trigger' if instrument=='trombone' else 'valves'
                if instrument=='tuba':controls+=' staccato'
                fields(n,'slot pitch at_ms length_ms units','velocity tie_units '+controls,ref)
                check(type(n.get('staccato',False)) is bool,ref+' invalid staccato')
            else:
                fields(n,'slot play at_ms length_ms units','tech velocity slide_to tie_units fall_ms',ref)
                n.setdefault('tech','F')
            n.setdefault('velocity',95)
            slot=n['slot']
            check(number(slot) and slot>=next_slot and number(n['units']) and n['units'] in ((.5,1,2,3,4,6,8) if brass else (.5,1,2,3,4,8))
                  and slot+n['units']<=b['slots'],ref+' overlapping or invalid written rhythm')
            # A pair occupies one eighth, with no implied sixteenth rests.
            if n['units']==.5:
                if type(slot) is int:
                    after=b['notes'][j+1] if j+1<len(b['notes']) else None
                    check(isinstance(after,dict) and after.get('slot')==slot+.5 and after.get('units')==.5,
                          ref+' expected a pair of sixteenths')
                else:
                    check(slot%1==.5 and j>0 and b['notes'][j-1]['slot']==slot-.5 and b['notes'][j-1]['units']==.5,
                          ref+' missing first sixteenth')
            else:
                check(type(slot) is int,ref+' expected whole slot')
            next_slot=slot+n['units']
            if brass:
                if instrument=='trombone':key=trombone.validate_note(n,ref)
                elif instrument=='tuba':key=tuba.validate_note(n,d['tuba_key'],d['valve_count'],ref)
                else:key=euphonium.validate_note(n,d['valve_count'],ref)
                voice='brass'
            else:
                play=n['play']
                check(isinstance(play,str) and re.fullmatch('[EADG](0|[1-9][0-9]?)',play) and int(play[1:])<=MAX_FRET,
                      ref+f' expected string + fret 0–{MAX_FRET}')
                check(isinstance(n['tech'],str) and n['tech'] in TECH,ref+' invalid technique')
                key,voice=pitch(play),play[0]
            check(type(n['velocity']) is int and 1<=n['velocity']<=127,ref+' invalid velocity')
            at=n['at_ms']
            check(number(at) and start<=at<end and at>last and abs(at-start-slot*unit)<unit*.75,ref+' onset outside its slot or out of order')
            check(number(n['length_ms']) and 15<=n['length_ms'] and at+n['length_ms']<=d['end_ms'],ref+' invalid sounding length')
            check(at>=active.get(voice,0),ref+(' overlapping brass notes' if brass else ' same-string overlap'))
            check(at>=active.get(key,0),ref+' overlapping MIDI pitch')
            if 'tie_units' in n:
                tied=n['tie_units']
                check(type(tied) is int and tied in ((1,2,3,4,6,8) if brass else (1,2,3,4,8)) and next_slot==b['slots'] and i+1<len(bars)
                      and tied<=bars[i+1]['slots'] and at+n['length_ms']>end
                      and 'slide_to' not in n and 'fall_ms' not in n,ref+' invalid tie into following bar')
            if 'fall_ms' in n:
                check('slide_to' not in n and int(play[1:])>0 and number(n['fall_ms'])
                      and 50<=n['fall_ms']<=n['length_ms'] and n['units']>=2,ref+' invalid falling release')
            if 'slide_to' in n:
                target=n['slide_to']
                check(type(target) is int and 0<=target<=MAX_FRET and abs(target-int(play[1:])) in (1,2) and slot+1<b['slots'] and n['length_ms']>=115 and n['units']>=1,ref+' unsupported slide')
            if 'slide_to' in n or 'fall_ms' in n:
                check(all(stop<=at for stop in active.values()),ref+' overlapping slide')
                if j+1<len(b['notes']):
                    after=b['notes'][j+1]
                    check(isinstance(after,dict) and number(after.get('at_ms')) and after['at_ms']>=at+n['length_ms']+1,ref+' slide must finish before next attack')
                    check(after.get('slot')!=slot+1 or str(after.get('play',''))[:1]!=play[0],ref+' slide destination collides with the next fret')
                check(at+n['length_ms']+1<=end,ref+' slide crosses bar line')
            active[voice]=at+n['length_ms']
            active[key]=at+n['length_ms']
            last=at
    check(bars[0]['notes'] and bars[0]['notes'][0]['slot']==0,'Start on a played downbeat')
    return d

