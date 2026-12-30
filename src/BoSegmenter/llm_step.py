"""The LLM corrects the cuts of Botok and our rules. It sees the text as numbered pieces and answers only with piece
numbers, so it cannot change the text. The instructions it gets are in prompt.md."""
import json
import os
import warnings
from concurrent.futures import ThreadPoolExecutor

from .llm import ask, check_settings
from .pieces import make_pieces
from .rules import halves, syl, verse_lines

SIZE, CONTEXT = 40, 5  # pieces decided per question; pieces shown before and after them
LONG_VERSE = 12  # lines; in a verse passage this long the rules' stanzas are better than the LLM's
FIELDS = ("segments_end_after", "unsure_after", "damaged")
SHAPE = {"type": "object", "properties": {f: {"type": "array", "items": {"type": "integer"}} for f in FIELDS},
         "required": list(FIELDS), "additionalProperties": False}


def _mark(position, botok, rules):
    """Who cuts here; prompt.md explains the marks."""
    if position in rules:
        return " <CUT>" if position in botok else " <CUT?>"
    return " <BOTOK>" if position in botok else ""


def _long_verse(verse):
    """The indexes inside long verse passages, where the rules decide. Not the last line of a passage: where the verse
    ends is for the LLM to decide."""
    out, a = set(), 0
    for i in range(max(verse, default=-1) + 2):
        if i not in verse:
            if i - a >= LONG_VERSE:
                out.update(range(a, i - 1))
            a = i + 1
    return out


def _read(answer, first, last, shown):
    """The pieces from `first` to `last` after which a segment ends. Raises ValueError if the answer breaks a rule."""
    d = json.loads(answer)
    if not isinstance(d, dict) or set(d) != set(FIELDS):
        raise ValueError("wrong fields")
    for field in FIELDS:
        if not isinstance(d[field], list) or any(type(k) is not int for k in d[field]):
            raise ValueError(f"{field}: not a list of numbers")
        wrong = [k for k in d[field] if k not in shown]
        if wrong:
            raise ValueError(f"{field}: there is no piece {wrong[0]}")
    ends = {k for k in d["segments_end_after"] if first <= k <= last}  # the others are decided in another question
    if not ends and last - first >= 14:
        raise ValueError("no segment ends at all")
    return ends


def llm_cuts(text, botok, rules, model):
    """The corrected cuts. botok, rules: the cuts of the two steps before. model: as "company/model".
    Raises RuntimeError if the LLM cannot be reached. Where it gives no usable answer, the rules' cuts stay,
    with a warning."""
    pieces = make_pieces(text, botok)
    in_verse = {pieces[i][0] for i in verse_lines(pieces)}
    pieces = make_pieces(text, botok, visarga=True)
    verse = {i for i, p in enumerate(pieces) if p[0] in in_verse}
    fixed = _long_verse(verse) - halves(pieces, verse, rules)
    lines = [f"[{i}] ({len(syl(t))}){' [VERSE]' if i - 1 in verse else ''} {t.strip()}{_mark(position, botok, rules)}"
             for i, (position, t, _) in enumerate(pieces, 1)]
    end = len(pieces) - 1  # the text ends after the last piece: nothing to decide there
    parts = [(a + 1, min(a + SIZE, end)) for a in range(0, end, SIZE)]
    parts = [(a, b) for a, b in parts if any(k - 1 not in fixed for k in range(a, b + 1))]
    if not parts:
        return set(rules)
    check_settings(model)
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "prompt.md"), encoding="utf-8") as f:
        prompt = f.read()

    def decide(part):
        first, last = part
        shown = range(max(1, first - CONTEXT), min(len(pieces), last + CONTEXT) + 1)
        question = (f"Decide the cuts after pieces {first} to {last}. Any other pieces are shown only for context.\n\n"
                    + "\n".join(lines[k - 1] for k in shown))
        for _ in range(2):
            try:
                return _read(ask(model, prompt, question, SHAPE), first, last, shown)
            except ValueError as e:
                question += f"\n\nYour previous answer was invalid ({e}). Answer again."
        return None

    cuts, pool = set(rules), ThreadPoolExecutor(2)
    try:
        for (first, last), ends in zip(parts, pool.map(decide, parts)):
            if ends is None:
                warnings.warn(f"no usable answer for pieces {first} to {last}: the rules' cuts were kept")
                continue
            for k in range(first, last + 1):
                if k - 1 not in fixed:
                    (cuts.add if k in ends else cuts.discard)(pieces[k - 1][0])
    finally:
        pool.shutdown(cancel_futures=True)  # after an error, ask nothing more
    return cuts
