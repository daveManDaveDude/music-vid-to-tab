"""Piano chords use physical keys. The source piano's tuning never affects MIDI."""
import re

PROGRAM = 0  # General MIDI acoustic grand piano
NAMES = 'C Db D Eb E F Gb G Ab A Bb B'.split()


def number(name):
    if not isinstance(name,str) or not re.fullmatch('[A-G][b#]?[0-8]',name):
        raise ValueError('Name the piano key, e.g. C4 or Bb2')
    key=(int(name[-1])+1)*12+NAMES.index(name[0])+name.count('#')-name.count('b')
    if not 21<=key<=108:
        raise ValueError(f'{name} outside the piano range A0 to C8')
    return key


def keys(note):
    pitches=note['pitches']
    if not isinstance(pitches,list) or not 1<=len(pitches)<=5:
        raise ValueError('Enter one to five piano pitches per hand')
    result=[number(p) for p in pitches]
    if len(set(result))!=len(result):
        raise ValueError('Duplicate key in a piano chord')
    return sorted(result)


def candidates(x,sr,reference_hz=440):
    """List new harmonic series at each transient. Frames disambiguate the octaves."""
    import numpy as np
    size,hop=sr*30//1000,sr//200
    frames=np.lib.stride_tricks.sliding_window_view(np.pad(x,size//2),size)[::hop]
    flux=[]
    for i in range(0,len(frames),2000):
        chunk=frames[max(0,i-2):i+2000]
        energy=np.abs(np.fft.rfft(chunk*np.hanning(size)))**.65
        flux.extend(np.maximum(0,energy[2:]-energy[:-2]).sum(axis=1))
    flux=np.asarray(flux)
    threshold=max(np.median(flux)*2.15,np.percentile(flux,99)*.14)
    keys=np.arange(21,109)
    harmonics=np.arange(1,9)
    bins=np.rint(reference_hz*2**((keys[:,None]-69)/12)*harmonics).astype(int)
    bins[bins>=sr//2]=0
    def spectrum(signal):
        return np.abs(np.fft.rfft(signal*np.hanning(len(signal)),sr))
    last=-100
    for i in np.flatnonzero(flux>threshold):
        if i-last<21 or flux[i]<max(flux[max(0,i-12):i+13]):continue
        last=i
        at=max(0,(i-1)*hop)
        after=x[at+hop*3:at+hop*35]
        if len(after)<hop*10:continue
        s=spectrum(after)
        before=spectrum(x[max(0,at-hop*34):at])
        fresh=np.maximum(0,s-before*.75)**.65
        fresh[0]=0
        peaks=np.where((s[1:-1]>s[:-2])&(s[1:-1]>s[2:]))[0]+1
        peaks=peaks[(peaks>25)&(s[peaks]>.004*s.max())]
        peaks=peaks[np.argsort(-s[peaks])]
        if not len(peaks):continue
        # Only propose fundamentals at measured peaks. Retain weak low
        # fundamentals when a phone microphone strongly favours their octaves.
        distance=np.abs(bins[:,0,None]-peaks)
        possible=(distance.min(axis=1)<=np.maximum(2,bins[:,0]*.019))
        evidence=fresh[bins[:,0]]>=.018*fresh.max()
        possible&=evidence
        base=fresh.max()
        guesses=[]
        # Discount partials already explained by a louder key in the chord.
        for _ in range(6):
            scores=(fresh[bins]@(harmonics**-.25))*possible
            winner=scores.argmax()
            if scores[winner]<max(.001,base*.32):break
            k=keys[winner]
            guesses.append(NAMES[k%12]+str(k//12-1))
            possible[winner]=False
            for freq in bins[winner]:
                if freq:fresh[max(0,freq-6):freq+7]*=.38
        yield [round(1000*at/sr),round(20*np.log10(np.std(after)+1e-7),1),
               ' '.join(guesses),' '.join(map(str,peaks[:8]))]
