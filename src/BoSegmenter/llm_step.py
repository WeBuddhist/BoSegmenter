"""The AI corrects the cuts of the steps before it, or, without them, makes the cuts by itself. It sees the text as
numbered pieces and answers only with piece numbers, so it cannot change the text.

Who answers is a separate function: an LLM through its API (`ask_llm`, below), or, in the skills, the AI agent itself.
Both get the same questions, and the same instructions: prompt.md and the other prompt files."""
import json
import os
import warnings
from collections import namedtuple
from concurrent.futures import ThreadPoolExecutor

from .llm import ask, check_settings
from .pieces import make_pieces
from .syllables import UNIT

PIECES, CONTEXT = 40, 5  # pieces decided per question; pieces shown before and after them
FIELDS = ("segments_end_after", "unsure_after", "damaged")
SHAPE = {"type": "object", "properties": {f: {"type": "array", "items": {"type": "integer"}} for f in FIELDS},
         "required": list(FIELDS), "additionalProperties": False}

Question = namedtuple("Question", "first last shown text")  # decide the pieces first to last; `shown` are all it shows


def _mark(position, botok, rules):
    """Who cuts here; the instructions explain the marks."""
    if rules is None:
        return ""
    if botok is None:
        return " <CUT>" if position in rules else ""
    if position in rules:
        return " <CUT>" if position in botok else " <CUT?>"
    return " <BOTOK>" if position in botok else ""


def read_answer(answer, question):
    """The pieces after which a segment ends. Raises ValueError if the answer breaks a rule."""
    d = json.loads(answer)
    if not isinstance(d, dict) or set(d) != set(FIELDS):
        raise ValueError("wrong fields")
    for field in FIELDS:
        if not isinstance(d[field], list) or any(type(k) is not int for k in d[field]):
            raise ValueError(f"{field}: not a list of numbers")
        wrong = [k for k in d[field] if k not in question.shown]
        if wrong:
            raise ValueError(f"{field}: there is no piece {wrong[0]}")
    # the pieces shown for context are decided in another question
    ends = {k for k in d["segments_end_after"] if question.first <= k <= question.last}
    if not ends and question.last - question.first >= 14:
        raise ValueError("no segment ends at all")
    return ends


def ask_llm(model, prompt):
    """Answers the questions with an LLM. model: as "company/model". prompt: the file with the instructions."""
    def answer(questions):
        check_settings(model)
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), prompt), encoding="utf-8") as f:
            told = f.read()

        def one(question):
            text = question.text
            for _ in range(2):
                try:
                    return read_answer(ask(model, told, text, SHAPE), question)
                except ValueError as e:
                    text += f"\n\nYour previous answer was invalid ({e}). Answer again."
            return None

        pool = ThreadPoolExecutor(2)
        try:
            return list(pool.map(one, questions))
        finally:
            pool.shutdown(cancel_futures=True)  # after an error, ask nothing more
    return answer


def ai_cuts(text, botok, rules, answer, verse=(), fixed=()):
    """The AI's cuts. botok, rules: the cuts of the steps before, or None for a step that is not used.
    verse, fixed: from rules.verse_marks. answer(questions) gives, for each question, the pieces after which a segment
    ends, or None if there is no usable answer: there the rules' cuts stay, with a warning."""
    pieces = make_pieces(text, botok or set(), visarga=True)
    lines = [f"[{i}] ({len(UNIT.findall(t))}){' [VERSE]' if i - 1 in verse else ''} {t.strip()}{_mark(position, botok, rules)}"
             for i, (position, t, _) in enumerate(pieces, 1)]
    end = len(pieces) - 1  # the text ends after the last piece: nothing to decide there
    questions = []
    for first in range(1, end + 1, PIECES):
        last = min(first + PIECES - 1, end)
        if any(k - 1 not in fixed for k in range(first, last + 1)):
            shown = range(max(1, first - CONTEXT), min(len(pieces), last + CONTEXT) + 1)
            questions.append(Question(first, last, shown, (
                f"Decide the cuts after pieces {first} to {last}. Any other pieces are shown only for context.\n\n"
                + "\n".join(lines[k - 1] for k in shown))))
    cuts = set(rules or ())
    if not questions:
        return cuts
    for q, ends in zip(questions, answer(questions)):
        if ends is None:
            kept = "there are no cuts there" if rules is None else "the rules' cuts were kept"
            warnings.warn(f"no usable answer for pieces {q.first} to {q.last}: {kept}")
            continue
        for k in range(q.first, q.last + 1):
            if k - 1 not in fixed:
                (cuts.add if k in ends else cuts.discard)(pieces[k - 1][0])
    return cuts
