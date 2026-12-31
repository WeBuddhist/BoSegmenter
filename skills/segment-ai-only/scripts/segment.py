"""Cuts a Tibetan text into segments: AI only. It never changes the text.

    python3 segment.py TEXT.txt --work FOLDER --out SEGMENTS.json

The AI agent that runs the skill answers the questions; no API key is needed. If answers are missing, this says which
ones. Write them, and run the same command again.

Made by tools/build_skills.py in https://github.com/WeBuddhist/BoSegmenter: change it there, not here."""
import argparse
import json
import os
import re
import sys
import warnings
from bisect import bisect_left
from collections import namedtuple

# -------------------- syllables --------------------
# Counting syllables and tidying spaces. A cut is stored as the number of syllables before it.

UNIT = re.compile(r"[\u0f20-\u0f33\u0f40-\u0fbc]+")  # a syllable or a number
SHAD = re.compile(r"[།༎༏༐༑༔]|ཿ(?=\s)")  # punctuation after which a text may be cut; ཿ can close a mantra


def normalise(s):
    """One spacing everywhere, so whitespace cannot give away where a human cut."""
    s = re.sub(r"\s+", " ", s)
    s = re.sub(r"([།༎༏༐༑༔]) ?(?=[^\s།༎༏༐༑༔])", r"\1 ", s)
    return s


def unit_counter(text):
    """A function: how many syllables of `text` start before a place in it. It counts them only once."""
    starts = [m.start() for m in UNIT.finditer(text)]
    return lambda offset: bisect_left(starts, offset)


# -------------------- pieces --------------------
# The text as pieces, for the rules and the LLM. A piece ends at every shad and at every Botok cut.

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


# -------------------- llm step --------------------
# The AI corrects the cuts of the steps before it, or, without them, makes the cuts by itself. It sees the text as
# numbered pieces and answers only with piece numbers, so it cannot change the text.

PIECES, CONTEXT = 40, 5  # pieces decided per question; pieces shown before and after them
FIELDS = ("segments_end_after", "unsure_after", "damaged")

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


# -------------------- restore --------------------
# Put the final cuts back into the original, untouched text.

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


# -------------------- the command --------------------

class AnswersNeeded(Exception):
    """Some answers are missing or break a rule; the message says which."""


def _write_once(path, text):
    if os.path.exists(path):
        with open(path, encoding="utf-8", newline="") as f:
            if f.read() != text:
                raise ValueError(f"{path} is from another text: use a new folder")
    else:
        with open(path, "x", encoding="utf-8", newline="") as f:
            f.write(text)


def ask_agent(folder):
    """The questions go in `folder`, and the agent writes its answers beside them. Raises AnswersNeeded until every
    answer is there and correct."""
    def answer(questions):
        os.makedirs(folder, exist_ok=True)
        out, problems = [], []
        for i, q in enumerate(questions, 1):
            _write_once(os.path.join(folder, f"question-{i}.md"), q.text)
            name = f"answer-{i}.json"
            try:
                with open(os.path.join(folder, name), encoding="utf-8") as f:
                    out.append(read_answer(f.read(), q))
            except FileNotFoundError:
                problems.append(f"{name}: missing")
            except ValueError as e:
                problems.append(f"{name}: {e}")
        if problems:
            raise AnswersNeeded(f"{len(problems)} of {len(questions)} answers needed in {folder}\n" + "\n".join(problems))
        return out
    return answer


def segment(text, work):
    """The segments of `text`: joined together they are the text again, character for character."""
    if not UNIT.search(text):
        raise ValueError("no Tibetan text to cut")
    clean = normalise(text).strip()
    cuts = ai_cuts(clean, None, None, ask_agent(work))
    return cut_original(text, cuts)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("text", help="a UTF-8 file with the untouched text")
    ap.add_argument("--work", required=True, help="a folder for the questions and answers of this text")
    ap.add_argument("--out", required=True, help="a new JSON file for the segments")
    a = ap.parse_args()
    try:
        with open(a.text, encoding="utf-8", newline="") as f:  # newline="": keep the line breaks as they are
            segments = segment(f.read(), a.work)
        os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
        with open(a.out, "x", encoding="utf-8") as f:
            json.dump(segments, f, ensure_ascii=False, indent=1)
    except AnswersNeeded as e:
        print(e)
        sys.exit(3)  # not an error: write the answers and run the same command again
    except (ValueError, OSError) as e:
        sys.exit(f"error: {e}")
    print(f"{len(segments)} segments in {a.out}")


if __name__ == "__main__":
    main()
