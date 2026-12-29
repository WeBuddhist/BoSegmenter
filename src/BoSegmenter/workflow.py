"""Tibetan text in, segments out. One setting, `steps`, says how far to go:

  "botok"            clean, then Botok's cuts
  "botok+rules"      the same, then our rules decide which of the places where the text can be cut end a segment
  "botok+rules+llm"  the same, then an LLM corrects the cuts; its settings are environment variables, see llm.py

Cleaning always runs. It only tidies the spaces in a working copy: the segments are cut from the original text, and
joined together they are that text again, character for character.
"""
from .botok_step import botok_cuts
from .llm_step import llm_cuts
from .pieces import make_pieces
from .restore import cut_original
from .rules import rule_cuts
from .syllables import UNIT, normalise

STEPS = ("botok", "botok+rules", "botok+rules+llm")


def segment(text, steps):
    """The segments of `text`, as a list of strings. Raises ValueError if `steps` is unknown or the text is not
    Tibetan, and RuntimeError if the LLM cannot be used (no key, a refused key, no answer)."""
    if steps not in STEPS:
        raise ValueError(f"steps must be one of: {', '.join(STEPS)}")
    if not UNIT.search(text):
        raise ValueError("no Tibetan text to cut")
    clean = normalise(text).strip()
    cuts = botok = botok_cuts(clean)
    if steps != "botok":
        cuts = rule_cuts(make_pieces(clean, botok))
    if steps == "botok+rules+llm":
        cuts = llm_cuts(clean, botok, cuts)
    return cut_original(text, cuts)
