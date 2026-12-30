"""The text as pieces, for the rules and the LLM. A piece ends at every shad and at every Botok cut."""
from .syllables import SHAD, UNIT, unit_counter


def make_pieces(text, botok, visarga=False):
    """visarga: a piece also ends at ཿ before a space, which can close a mantra.
    [(cut position after the piece, piece text, did Botok cut here)]; the piece texts join to `text`."""
    starts = [m.start() for m in UNIT.finditer(text)]
    n, units_before = len(starts), unit_counter(text)
    shads = {units_before(m.end()) for m in SHAD.finditer(text) if visarga or m.group() != "ཿ"} - {0, n}
    out, a = [], 0
    for c in sorted(shads | botok) + [n]:
        b = starts[c] if c < n else len(text)
        out.append((c, text[a:b], c in botok))
        a = b
    return out
