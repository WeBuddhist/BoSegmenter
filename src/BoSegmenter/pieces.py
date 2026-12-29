"""The text as pieces, for the rules. A piece ends at every shad and at every Botok cut."""
from .syllables import SHAD, UNIT, units_before


def make_pieces(text, botok):
    """[(cut position after the piece, piece text, did Botok cut here)]; the piece texts join to `text`."""
    starts = [m.start() for m in UNIT.finditer(text)]
    n = len(starts)
    shads = {units_before(text, m.end()) for m in SHAD.finditer(text) if m.group() != "ཿ"} - {0, n}
    out, a = [], 0
    for c in sorted(shads | botok) + [n]:
        b = starts[c] if c < n else len(text)
        out.append((c, text[a:b], c in botok))
        a = b
    return out
