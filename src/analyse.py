"""Local evidence for the video reviewer. Candidates are not a transcription."""
import argparse
import csv
import re
import subprocess
from pathlib import Path
import imageio_ffmpeg
from lesson import ROOT, TUNING, PITCHES, MAX_FRET, check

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

def analyse(path,slug):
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
    args=parser.parse_args()
    analyse(args.video.expanduser(),args.id)

