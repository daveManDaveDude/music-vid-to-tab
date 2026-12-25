"""Local evidence for the video reviewer. Candidates are not a transcription."""
import argparse
import csv
import re
import subprocess
from pathlib import Path
import imageio_ffmpeg
from lesson import ROOT, TUNING, PITCHES, MAX_FRET, check
import euphonium
import brass
import trombone
import tuba
import piano
import guitar

def probe(path):
    check(path.is_file(),f'No local media at {path}')
    ff=imageio_ffmpeg.get_ffmpeg_exe()
    result=subprocess.run([ff,'-hide_banner','-i',str(path.resolve()),'-map','0:v:0','-map','0:a:0',
                           '-t','0.1','-f','null','-'],capture_output=True)
    log=result.stderr.decode(errors='replace')
    check(result.returncode==0,'Need a decodable video with audio')
    match=re.search(r'Duration: (\d+):(\d+):(\d+\.\d+)',log)
    check(match,'Cannot measure clip duration')
    h,m,s=map(float,match.groups())
    sizes=re.findall(r'Video: .*? (\d+)x(\d+)[, ]',log)
    check(sizes,'Cannot determine displayed video size')
    w,height=map(int,sizes[-1])
    return w,height,round((h*3600+m*60+s)*1000)

def brass_candidates(x, sr, count=4, instrument='euphonium', tuba_key='Eb'):
    """Track the harmonic series through slurs, then find re-tongued notes."""
    import numpy as np
    bass=instrument=='tuba'
    size,hop=sr*(112 if bass else 80)//1000,sr//100
    frames=np.lib.stride_tricks.sliding_window_view(np.pad(x,size//2),size)[::hop]
    # A phone may barely capture a pedal's fundamental. Fit its upper
    # harmonics together, allowing for small deviations from equal temperament.
    keys=np.array(brass.TUBA_PITCHES if bass else brass.PITCHES)
    if bass:keys=(keys[:,None]+np.arange(-4,5)*.1).ravel()
    harmonics=np.arange(1,15 if bass else 8)
    bins=np.rint(440*2**((keys[:,None]-69)/12)*harmonics*8192/sr).astype(int)
    pitch=[]
    for i in range(0,len(frames),250):
        spectrum=np.abs(np.fft.rfft(frames[i:i+250]*np.hanning(size),8192))
        score=spectrum[:,bins]**(.72 if bass else .65) @ (harmonics**-.35)
        pitch.extend(np.rint(keys[score.argmax(axis=1)]).astype(int))
    pitch=np.array(pitch)
    db=20*np.log10(np.std(frames[:,size//2-180:size//2+180],axis=1)+1e-7)
    pitch[db<np.percentile(db,95)-(29 if bass else 21)]=0
    # Ignore brief unstable partials. A dip between two sustained notes
    # of the same pitch is evidence for another attack, even without a rest.
    edges=np.r_[0,np.flatnonzero(np.diff(pitch))+1,len(pitch)]
    regions=[]
    for a,b in zip(edges,edges[1:]):
        key=pitch[a]
        if not key or b-a<(8 if bass else 12):continue
        if regions and regions[-1][2]==key and a-regions[-1][1]<12:
            a=regions.pop()[0]
        cuts=[a]
        for t in range(a+13,b-12):
            if t-cuts[-1]<14 or db[t]!=min(db[t-7:t+8]):continue
            shoulders=(np.median(db[t-12:t-4])+np.median(db[t+4:t+12]))/2
            if shoulders-db[t]>4.5:
                cuts.append(t)
        regions.extend((i,j,key) for i,j in zip(cuts,cuts[1:]+[b]))
    for a,b,key in regions:
        if instrument=='trombone':
            options=[str(p) for p in trombone.positions(key)]
            options.extend('V'+str(p) for p in trombone.positions(key,True))
            suggestion='/'.join(options)
        elif bass:
            valves=tuba.fingering(key,tuba_key,count)
            if valves is None:
                suggestion='check range'
            else:
                suggestion='+'.join(map(str,valves)) or 'open'
            harmonic=tuba.partial(key,tuba_key,valves) if valves is not None else ''
        else:
            suggestion='+'.join(map(str,euphonium.fingering(key,count))) or 'open'
        yield [a*10,b*10,brass.NAMES[key%12]+str(key//12-1),
               suggestion,round(float(np.median(db[a:b])),1),*([harmonic] if bass else [])]


def analyse(path,slug,instrument='bass',valve_count=4,reference_hz=440,tuba_key='Eb',tuning=None):
    import numpy as np
    check(re.fullmatch('[a-zA-Z0-9_-]+',slug),'Invalid identifier')
    w,h,duration=probe(path)
    folder=ROOT/'.work'/slug
    folder.mkdir(parents=True,exist_ok=True)
    ff=imageio_ffmpeg.get_ffmpeg_exe()
    source=[ff,'-v','error','-i',str(path.resolve())]
    sr=12000
    pcm=subprocess.check_output(source+['-map','0:a:0','-vn','-ac','1','-ar',str(sr),'-f','s16le','-'])
    x=np.frombuffer(pcm,dtype='<i2').astype(float)/32768
    check(len(x)>sr//2 and np.max(np.abs(x))>.0001,'No usable audio')
    if instrument=='guitar':
        tuning=tuning or guitar.STANDARD
        guitar.open_keys(tuning)
        with (folder/'attacks.csv').open('w',newline='',encoding='utf8') as f:
            writer=csv.writer(f)
            writer.writerow(['source_ms','rms_db','pitch_and_string/fret','strong_peaks_hz'])
            writer.writerows(guitar.candidates(x,sr,tuning))
        print(f'{w} x {h} displayed pixels, {duration} ms. {folder}/attacks.csv')
        print('Guitar tuning:',*tuning,'· Check slides, ringing strings and rolled chords against the video.')
        return
    if instrument=='piano':
        check(350<=reference_hz<=500,'Use the measured A4 equivalent in Hz')
        with (folder/'attacks.csv').open('w',newline='',encoding='utf8') as f:
            writer=csv.writer(f)
            writer.writerow(['source_ms','rms_db','key_candidates','strong_peaks_hz'])
            writer.writerows(piano.candidates(x,sr,reference_hz))
        print(f'{w} x {h} displayed pixels, {duration} ms. {folder}/attacks.csv')
        print(f'Analysis reference A4 = {reference_hz:g} Hz. Check both hands, octaves and repeated notes. MIDI uses standard tuning.')
        return
    if instrument in brass.PROGRAMS:
        field='slide_positions' if instrument=='trombone' else 'suggested_valves'
        with (folder/'attacks.csv').open('w',newline='',encoding='utf8') as f:
            writer=csv.writer(f)
            writer.writerow(['source_ms','end_ms','concert_pitch',field,'rms_db']+
                            (['partial'] if instrument=='tuba' else []))
            writer.writerows(brass_candidates(x,sr,valve_count,instrument,tuba_key))
        print(f'{w} x {h} displayed pixels, {duration} ms. {folder}/attacks.csv')
        controls='slide and trigger (V)' if instrument=='trombone' else 'valve choices'
        print(f'Check repeated articulations, partial changes and actual {controls} against the video.')
        return
    # 20 ms spectral windows, 5 ms hops. Limit working memory on long takes.
    frames=np.lib.stride_tricks.sliding_window_view(x,240)[::60]
    flux=[]
    for start in range(0,len(frames),3000):
        a=frames[max(0,start-2):start+3000]
        v=np.abs(np.fft.rfft(a*np.hanning(240)))**.65
        flux.extend(np.maximum(0,v[2:]-v[:-2]).sum(axis=1))
    flux=np.asarray(flux)
    threshold=max(np.median(flux)*2.5,np.percentile(flux,99)*.12)
    candidates=[]
    for i in np.argsort(-flux):
        if flux[i]<threshold:break
        if flux[i]==max(flux[max(0,i-12):i+13]):candidates.append((i+3)*5)
    keys=np.array(PITCHES)
    harmonics=np.arange(1,10)
    indexes=np.rint(440*2**((keys[:,None]-69)/12)*harmonics).astype(int)
    def label(k):
        name='C C# D D# E F F# G G# A A# B'.split()[k%12]+str(k//12-1)
        return name+' '+'/'.join(f'{s}{k-p}' for s,p in TUNING.items() if 0<=k-p<=MAX_FRET)
    with (folder/'attacks.csv').open('w',newline='',encoding='utf8') as f:
        writer=csv.writer(f)
        writer.writerow(['source_ms','rms_db','first_guess','second_guess','third_guess'])
        for ms in sorted(candidates):
            a=x[(ms+24)*12:(ms+154)*12]
            if len(a)<480:continue
            spec=np.abs(np.fft.rfft(a*np.hanning(len(a)),sr))
            score=spec[indexes]**.65 @ (harmonics**-.42)
            writer.writerow([ms,round(20*np.log10(1e-7+np.std(a)),1),*[label(k) for k in keys[np.argsort(-score)[:3]]]])
    print(f'{w} x {h} displayed pixels, {duration} ms. {folder}/attacks.csv')
    print('Candidate onsets only. Check ignored notes, octave, fret and percussive noise against the take.')

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('video',type=Path)
    parser.add_argument('id')
    parser.add_argument('--instrument',choices=['bass','guitar','piano',*brass.PROGRAMS],default='bass')
    parser.add_argument('--tuning',nargs=6,help='Guitar pitches, low to high, e.g. E2 A2 D3 G3 B3 E4')
    parser.add_argument('--reference-hz',type=float,default=440,help='Measured A4 for piano analysis only')
    parser.add_argument('--valve-count',choices=[3,4],type=int,default=4)
    parser.add_argument('--tuba-key',choices=list(tuba.FUNDAMENTALS),default='Eb')
    args=parser.parse_args()
    analyse(args.video.expanduser(),args.id,args.instrument,args.valve_count,args.reference_hz,args.tuba_key,args.tuning)

