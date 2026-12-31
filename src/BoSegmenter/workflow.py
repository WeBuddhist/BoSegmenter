"""Tibetan text in, segments out. One setting, `mode`, names the steps that are used, in order:

  "botok+rules+ai"  Botok finds where sentences end, our rules correct its cuts, then an AI corrects them by meaning
  "rules+ai"        our rules make the cuts, then an AI corrects them; without Botok
  "ai"              an AI makes the cuts by itself
  "botok+rules"     Botok, then our rules; without AI
  "rules"           our rules alone
  "botok"           Botok alone, to compare with

Cleaning always runs first. It only tidies the spaces in a working copy; blank lines are remembered for our rules. The segments are cut from the original text, and
joined together they are that text again, character for character.
"""
from .llm import full_name
from .llm_step import ai_cuts, ask_llm
from .pieces import make_pieces
from .restore import cut_original
from .rules import rule_cuts, verse_marks
from .syllables import UNIT, normalise, paragraph_ends

MODES = ("botok+rules+ai", "rules+ai", "ai", "botok+rules", "rules", "botok")
PROMPTS = {"botok+rules+ai": "prompt.md", "rules+ai": "prompt_rules_ai.md", "ai": "prompt_ai.md"}  # each shows other marks


def run(text, mode, answer=None):
    """The segments of `text`. answer: who answers the AI's questions, see llm_step.py; only for the modes with "ai"."""
    if mode not in MODES:
        raise ValueError(f"mode must be one of: {', '.join(MODES)}")
    if not UNIT.search(text):
        raise ValueError("no Tibetan text to cut")
    steps, clean = mode.split("+"), normalise(text).strip()
    botok = rules = None
    marks = ()
    if "botok" in steps:
        from .botok_step import botok_cuts  # here, so that the other modes also work where Botok is not installed
        cuts = botok = botok_cuts(clean)
    if "rules" in steps:
        paragraphs = paragraph_ends(text)
        cuts = rules = rule_cuts(make_pieces(clean, botok or set()), paragraphs)
        marks = verse_marks(clean, botok or set(), rules, paragraphs)
    if "ai" in steps:
        cuts = ai_cuts(clean, botok, rules, answer, *marks)
    return cut_original(text, cuts)


def segment(text, mode, model=None):
    """The segments of `text`, as a list of strings. model: which LLM, only for the modes with "ai": "gemini", "claude",
    "chatgpt" or "company/model"; without it, the one in LLM_MODEL. Raises ValueError if `mode` or `model` is unknown or
    the text is not Tibetan, and RuntimeError if the LLM cannot be used (no key, a refused key, no answer)."""
    return run(text, mode, ask_llm(full_name(model), PROMPTS[mode]) if mode in PROMPTS else None)
