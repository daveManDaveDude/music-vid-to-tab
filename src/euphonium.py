"""B-flat euphonium. Source pitches and MIDI always use sounding pitch."""
from brass import number, part

# Standard three-valve fingerings from concert E2 through F4. A fourth
# valve can replace 1+3. The take can specify an alternate per attack.
LOW = 40
FINGERINGS = (
    '123','13','23','12','1','2','',          # E2 to Bb2
    '123','13','23','12','1','2','',          # B2 to F3
    '23','12','1','2','',                     # Gb3 to Bb3
    '12','1','2','','1','2','',               # B3 to F4
)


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
