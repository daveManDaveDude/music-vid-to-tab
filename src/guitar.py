"""Six-string guitar. Strings are numbered from the treble side, as in tab."""
import piano

PROGRAM = 27  # GM electric guitar (clean)
STANDARD = ['E2', 'A2', 'D3', 'G3', 'B3', 'E4']
TECH = {'F':'Picked', 'H':'Hammer-on', 'R':'Pull-off'}


def open_keys(tuning):
    """Read pitches low to high. Repeated letter names are unambiguous."""
    if not isinstance(tuning, list) or len(tuning) != 6:
        raise ValueError('Guitar tuning needs six pitches, low to high, e.g. E2 A2 D3 G3 B3 E4')
    try:
        keys = [piano.number(name) for name in tuning]
    except ValueError as exc:
        raise ValueError('Name each guitar string with a pitch and octave, e.g. F#3') from exc
    if keys[0] < 35 or keys[-1] > 69 or any(a >= b for a, b in zip(keys, keys[1:])):
        raise ValueError('Guitar tuning must ascend within B1 to A4')
    return keys


def labels(tuning):
    return [s[:-1].replace('#', '♯').replace('b', '♭') for s in tuning]


def key(tuning, note):
    return tuning[-note['string']] + note['fret']


def candidates(x, sr, tuning):
    """Give playable alternatives for every pitch in a polyphonic onset."""
    opens = open_keys(tuning)
    for at, db, guesses, peaks in piano.candidates(x, sr):
        positions = []
        for name in guesses.split():
            frets = [f'{6-i}/{piano.number(name)-k}' for i,k in enumerate(opens)
                     if 0 <= piano.number(name)-k <= 24]
            if frets:
                positions.append(name + ' ' + ','.join(frets))
        yield [at, db, ' | '.join(positions), peaks]
