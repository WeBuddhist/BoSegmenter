"""Put the final cuts back into the original, untouched text."""
import re

from .syllables import UNIT, normalise

# What closes a segment: tsheg, shads, ༔, closing brackets and spaces or line breaks. Anything else between two
# syllables (༄༅, ༈, an opening bracket, a number like "1.") opens the next segment, as in the human segments.
CLOSING = re.compile(r"[\s\u0f0b-\u0f14\u0f3b\u0f3d)\]}»”’.,;:!?]*")


def cut_original(raw, cuts):
    """raw: the text exactly as given. cuts: syllable counts, as correct() returns them. Returns the segments;
    joined together they are `raw`, character for character. Raises ValueError if anything does not fit."""
    units = [m.span() for m in UNIT.finditer(raw)]
    n = len(units)
    if n != len(UNIT.findall(normalise(raw))):
        raise ValueError("the original and the cleaned text do not have the same number of syllables")
    bad = [c for c in cuts if type(c) is not int or not 0 < c < n]
    if bad:
        raise ValueError(f"cuts outside the text (1 to {n - 1}): {bad[:5]}")
    at = [0]
    for c in sorted(set(cuts)):
        end, following = units[c - 1][1], units[c][0]
        at.append(CLOSING.match(raw, end, following).end())
    at.append(len(raw))
    out = [raw[a:b] for a, b in zip(at, at[1:])]
    if "".join(out) != raw or [len(UNIT.findall(s)) for s in out] != [b - a for a, b in zip([0, *sorted(set(cuts))], [*sorted(set(cuts)), n])]:
        raise ValueError("the segments do not rebuild the original text")
    return out
