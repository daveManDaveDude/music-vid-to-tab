"""Concert pitch, written parts and General MIDI programs for low brass."""
import re

PROGRAMS = {'euphonium': 58, 'trombone': 57, 'tuba': 58}
PITCHES = range(40, 66)  # E2 to F4
TUBA_PITCHES = range(22, 59)  # Bb0 to Bb3
ALL_PITCHES = range(TUBA_PITCHES.start, PITCHES.stop)
NAMES = 'C Db D Eb E F Gb G Ab A Bb B'.split()


def number(name, pitches=PITCHES):
    if not isinstance(name, str) or not re.fullmatch('[A-G][b#]?[0-4]', name):
        raise ValueError('Use concert pitch names such as C3 or Bb3')
    key = (int(name[-1])+1)*12 + NAMES.index(name[0]) + name.count('#') - name.count('b')
    if key not in pitches:
        limits={TUBA_PITCHES:'Bb0 to Bb3', PITCHES:'E2 to F4', ALL_PITCHES:'Bb0 to F4'}[pitches]
        raise ValueError(f'{name} is outside the supported brass range {limits}')
    return key


def part(lesson, clef):
    """The shared engraving coordinates are relative to octave-up bass."""
    treble = clef == 'treble'
    tuning=lesson.get('tuba_key','Bb')
    semitones={'Bb':26,'Eb':21}[tuning] if lesson.get('instrument')=='tuba' else 14
    fifths = lesson['sharps'] - lesson['flats'] + ({'Bb':2,'Eb':3}[tuning] if treble else 0)
    if not -4 <= fifths <= 4:
        raise ValueError(f'{clef} part needs a key signature beyond four accidentals')
    return dict(lesson, treble=treble, offset=(semitones if treble else 0)-12,
                flats=max(0,-fifths), sharps=max(0,fifths),
                part_label=tuning[0]+'-flat treble clef' if treble else 'Concert bass clef')
