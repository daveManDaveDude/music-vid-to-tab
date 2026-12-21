"""B-flat euphonium. Source pitches and MIDI always use sounding pitch."""
import re

# Standard three-valve fingerings from concert E2 through F4. A fourth
# valve can replace 1+3. The take can specify an alternate per attack.
LOW = 40
FINGERINGS = (
    '123','13','23','12','1','2','',          # E2 to Bb2
    '123','13','23','12','1','2','',          # B2 to F3
    '23','12','1','2','',                     # Gb3 to Bb3
    '12','1','2','','1','2','',               # B3 to F4
)
PITCHES = range(LOW, LOW + len(FINGERINGS))
NAMES = 'C Db D Eb E F Gb G Ab A Bb B'.split()


def number(name):
    if not isinstance(name, str) or not re.fullmatch('[A-G][b#]?[234]', name):
        raise ValueError('Use concert pitch names such as C3 or Bb3')
    key = (int(name[-1])+1)*12 + NAMES.index(name[0]) + name.count('#') - name.count('b')
    if key not in PITCHES:
        raise ValueError(f'{name} is outside the supported euphonium range E2 to F4')
    return key


def fingering(key, count):
    digits = FINGERINGS[key-LOW]
    if count == 4:
        digits = {'13':'4', '123':'24'}.get(digits, digits)
    return [int(v) for v in digits]


def validate_note(n, count, loc):
    key = number(n['pitch'])
    valves = n.setdefault('valves', fingering(key, count))
    if not (isinstance(valves, list) and all(type(v) is int and 1 <= v <= count for v in valves)
            and len(set(valves)) == len(valves)):
        raise ValueError(f'{loc} needs a list of distinct valves from 1 to {count}')
    # Each pressed valve lowers an open partial by 2, 1, 3 or 5 semitones.
    partial = key + sum((2, 1, 3, 5)[v-1] for v in valves)
    if partial not in (46, 53, 58, 62, 65, 68, 70, 72, 74, 76, 77):
        raise ValueError(f"{loc} check valves for concert {n['pitch']}")
    return key


def part(lesson, clef):
    """The shared engraving coordinates are relative to octave-up bass."""
    treble = clef == 'treble'
    fifths = lesson['sharps'] - lesson['flats'] + (2 if treble else 0)
    if not -4 <= fifths <= 4:
        raise ValueError(f'{clef} part needs a key signature beyond four accidentals')
    return dict(lesson, treble=treble, offset=2 if treble else -12,
                flats=max(0,-fifths), sharps=max(0,fifths),
                part_label='B-flat treble clef' if treble else 'Concert bass clef')
