"""B-flat tenor trombone with optional F attachment."""
from brass import number

# First-position sounding MIDI keys for partials 2 through 8. Omit the
# very flat seventh partial. The F attachment lowers the series a fourth.
PARTIALS = {2: 46, 3: 53, 4: 58, 5: 62, 6: 65, 8: 70}


def positions(key, trigger=False):
    """Return nominal position -> partial, with the usual position first."""
    result = {}
    for partial, base in PARTIALS.items():
        position = base - (5 if trigger else 0) - key + 1
        if 1 <= position <= (6 if trigger else 7):
            result[position] = partial
    return result


def validate_note(note, loc):
    key = number(note['pitch'])
    trigger = note.setdefault('trigger', False)
    if type(trigger) is not bool:
        raise ValueError(f'{loc} trigger must be true or false')
    choices = positions(key, trigger)
    position = note.setdefault('position', next(iter(choices), None))
    if type(position) is not int or position not in choices:
        setup = 'with F trigger' if trigger else 'without trigger'
        raise ValueError(f"{loc} check position for {note['pitch']} {setup}, expected {list(choices)}")
    return key


def guide(note):
    """The slide and partial are independent of the displayed clef."""
    position, trigger = note['position'], note['trigger']
    partial = positions(number(note['pitch']), trigger)[position]
    return dict(position=position, trigger=trigger, partial=partial)
