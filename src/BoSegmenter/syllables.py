"""Counting syllables and tidying spaces. A cut is stored as the number of syllables before it."""
import re

UNIT = re.compile(r"[\u0f20-\u0f33\u0f40-\u0fbc]+")  # a syllable or a number
SHAD = re.compile(r"[།༎༏༐༑༔]|ཿ(?=\s)")  # punctuation after which a text may be cut; ཿ can close a mantra


def normalise(s):
    """One spacing everywhere, so whitespace cannot give away where a human cut."""
    s = re.sub(r"\s+", " ", s)
    s = re.sub(r"([།༎༏༐༑༔]) ?(?=[^\s།༎༏༐༑༔])", r"\1 ", s)
    return s


def units_before(text, offset):
    return sum(m.start() < offset for m in UNIT.finditer(text))
