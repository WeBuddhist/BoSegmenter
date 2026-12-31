"""Counting syllables and tidying spaces. A cut is stored as the number of syllables before it."""
import re
from bisect import bisect_left

UNIT = re.compile(r"[\u0f20-\u0f33\u0f40-\u0fbc]+")  # a syllable or a number
SHAD = re.compile(r"[།༎༏༐༑༔]|ཿ(?=\s)")  # punctuation after which a text may be cut; ཿ can close a mantra


def normalise(s):
    """One spacing everywhere, so whitespace cannot give away where a human cut."""
    s = re.sub(r"\s+", " ", s)
    s = re.sub(r"([།༎༏༐༑༔]) ?(?=[^\s།༎༏༐༑༔])", r"\1 ", s)
    return s


def paragraph_ends(text):
    """The cuts at the blank lines of the original text, where there is punctuation before the blank line."""
    units = [m.span() for m in UNIT.finditer(text)]
    gaps = (text[a[1]:b[0]] for a, b in zip(units, units[1:]))
    return {i for i, gap in enumerate(gaps, 1) if re.search(r"\n[^\S\n]*\n", gap) and SHAD.search(gap)}


def unit_counter(text):
    """A function: how many syllables of `text` start before a place in it. It counts them only once."""
    starts = [m.start() for m in UNIT.finditer(text)]
    return lambda offset: bisect_left(starts, offset)
