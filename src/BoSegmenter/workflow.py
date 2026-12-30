"""Tibetan text in, segments out. One setting, `mode`, says how to cut it:

  "rules"     clean, find Botok's cuts, then our rules decide which of the places where the text can be cut end a segment
  "rules+ai"  the same, then an LLM corrects the cuts; `model` says which one, see llm.py
  "botok"     Botok's cuts alone, to compare with

Cleaning always runs. It only tidies the spaces in a working copy: the segments are cut from the original text, and
joined together they are that text again, character for character.
"""
from .botok_step import botok_cuts
from .llm import full_name
from .llm_step import llm_cuts
from .pieces import make_pieces
from .restore import cut_original
from .rules import rule_cuts
from .syllables import UNIT, normalise

MODES = ("rules", "rules+ai", "botok")


def segment(text, mode, model=None):
    """The segments of `text`, as a list of strings. model: which LLM, for "rules+ai" only: "gemini", "claude", "chatgpt"
    or "company/model"; without it, the one in LLM_MODEL. Raises ValueError if `mode` or `model` is unknown or the text is
    not Tibetan, and RuntimeError if the LLM cannot be used (no key, a refused key, no answer)."""
    if mode not in MODES:
        raise ValueError(f"mode must be one of: {', '.join(MODES)}")
    if mode == "rules+ai":
        model = full_name(model)
    if not UNIT.search(text):
        raise ValueError("no Tibetan text to cut")
    clean = normalise(text).strip()
    cuts = botok = botok_cuts(clean)
    if mode != "botok":
        cuts = rule_cuts(make_pieces(clean, botok))
    if mode == "rules+ai":
        cuts = llm_cuts(clean, botok, cuts, model)
    return cut_original(text, cuts)
