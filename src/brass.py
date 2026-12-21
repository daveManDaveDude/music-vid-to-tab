"""Concert pitch, written parts and General MIDI programs for B-flat brass."""
import re

PROGRAMS = {'euphonium': 58, 'trombone': 57}
PITCHES = range(40, 66)  # E2 to F4
NAMES = 'C Db D Eb E F Gb G Ab A Bb B'.split()


def number(name):
    if not isinstance(name, str) or not re.fullmatch('[A-G][b#]?[234]', name):
        raise ValueError('Use concert pitch names such as C3 or Bb3')
    key = (int(name[-1])+1)*12 + NAMES.index(name[0]) + name.count('#') - name.count('b')
    if key not in PITCHES:
        raise ValueError(f'{name} is outside the supported brass range E2 to F4')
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
