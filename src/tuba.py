"""Brass band basses. Derive the partial from concert pitch and the actual valves."""
from brass import number, TUBA_PITCHES

FUNDAMENTALS = {'Eb':27, 'Bb':22}
# Intervals from the open pedal. Avoid the flat seventh partial by default.
PARTIALS = (0, 12, 19, 24, 28, 31, 34, 36, 38, 40, 42, 43)
LOWERING = (2, 1, 3, 5)


def partial(key, tuning, valves):
    interval = key - FUNDAMENTALS[tuning] + sum(LOWERING[v-1] for v in valves)
    return PARTIALS.index(interval)+1 if interval in PARTIALS else None


def fingering(key, tuning, count):
    """Prefer the closest usable open partial, with 4 in place of 1+3."""
    choices = ('', '2', '1', '12', '23', '13', '123')
    if count == 4:
        choices = choices[:5] + ('4','24','14','124','234','134','1234')
    for digits in choices:
        valves = [int(v) for v in digits]
        if partial(key, tuning, valves) not in (None, 7):
            return valves
    return None


def validate_note(n, tuning, count, loc):
    key = number(n['pitch'], TUBA_PITCHES)
    valves = n.setdefault('valves', fingering(key, tuning, count))
    if valves is None:
        raise ValueError(f"{loc} no supported fingering for {n['pitch']} on this tuba")
    if not (isinstance(valves, list) and all(type(v) is int and 1 <= v <= count for v in valves)
            and len(set(valves)) == len(valves)):
        raise ValueError(f'{loc} needs a list of distinct valves from 1 to {count}')
    if not partial(key, tuning, valves):
        raise ValueError(f"{loc} check valves for concert {n['pitch']} on {tuning} tuba")
    return key
