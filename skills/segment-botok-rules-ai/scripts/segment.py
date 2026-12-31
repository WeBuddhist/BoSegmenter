"""Cuts a Tibetan text into segments: Botok + rules + AI. It never changes the text.

    python3 segment.py TEXT.txt --work FOLDER --out SEGMENTS.json

The AI agent that runs the skill answers the questions; no API key is needed. If answers are missing, this says which
ones. Write them, and run the same command again.

Made by tools/build_skills.py in https://github.com/WeBuddhist/BoSegmenter: change it there, not here."""
import argparse
import functools
import json
import os
import re
import sys
import unicodedata
import warnings
from bisect import bisect_left
from collections import Counter
from collections import namedtuple

try:
    import botok_rs
except ImportError:
    sys.exit("error: botok_rs is not installed: see SKILL.md")

# -------------------- syllables --------------------
# Counting syllables and tidying spaces. A cut is stored as the number of syllables before it.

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


# -------------------- botok step --------------------
# Botok's cuts: where Botok (the Rust version, botok-rs) thinks a sentence ends.

PACK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "botok_pack")
PIECE = re.compile(r"[^\s\u0f0b-\u0f14]+|.", re.S)  # a syllable, or one punctuation mark or space


@functools.lru_cache(maxsize=None)
def _tokenizer():
    """Botok with the dictionary in botok_pack/, so nothing is downloaded and the cuts are the same everywhere."""
    return botok_rs.WordTokenizer("general", PACK)


def botok_cuts(text):
    """Only Botok's positions are used, never its text: it adds a tsek before some shads, and changes how some letters
    are stored (Unicode NFC). Botok also cuts long sentences where there is no punctuation; those cuts are left out."""
    nfc, at, end = [], {}, 0  # at: byte position in the NFC text -> position in `text`
    for m in PIECE.finditer(text):
        nfc.append(unicodedata.normalize("NFC", m.group()))
        end += len(nfc[-1].encode("utf-8"))
        at[end] = m.end()
    tokens = _tokenizer().tokenize("".join(nfc))
    starts = [tokens[s.start_idx].start for s in botok_rs.sentence_tokenize(tokens)]
    units_before = unit_counter(text)
    cuts = {units_before(at[b]) for b in starts if b in at}
    punctuation = {units_before(m.end()) for m in SHAD.finditer(text)}
    return cuts & punctuation - {0, len(UNIT.findall(text))}


# -------------------- rules --------------------
# Our rules: which of the pieces end a meaningful segment. They work on verse, prose and mixed texts, and find the
# verse by themselves, passage by passage.

LONG = 25  # syllables after which a chain of clauses may be cut
TOO_LONG, HALF = 70, 15  # (rails) a longer segment is divided, into parts of at least HALF syllables
SHORT, STEP = 6, 30  # (rails) commands this short are one step together, up to STEP syllables
LONG_VERSE = 12  # lines; in a verse passage this long the rules' stanzas are better than the AI's
E = r"་?[\s།༎༑༔༈༄༅ཿ]*$"  # what may follow the last word of a piece
NUM = {"གཉིས": 2, "གསུམ": 3, "བཞི": 4, "ལྔ": 5, "དྲུག": 6}
LIST = re.compile("(^|་)ལ་(" + "|".join(NUM) + ")" + E)
ORDINAL = "དང་པོ|གཉིས་པ|གསུམ་པ|བཞི་པ|ལྔ་པ|དྲུག་པ|བདུན་པ|བརྒྱད་པ|དགུ་པ|བཅུ་པ"
GOOD_WORDS = re.compile(r"སརྦ|མངྒ|མང་ག་ལཾ|ཤུ་བྷ|(^|\s)(དགེའོ|དགེ་འོ)|^[་།༔\s]*(དགེ་ལེགས|བཀྲ་ཤིས)")
CLAUSES = ("ཏེ|སྟེ|དེ", "ནས|པས|བས|ཕྱིར", "ཅིང|ཞིང|ཤིང|ཀྱང|ཡང", "དང|ལ|ན")  # where to divide, the best first
VERB = "ཡིན|ཡོད|མེད|མིན|གཟིགས|མཛད|གྱུར|གསོལ|བཞེས|བསམ|བསྒྱུར|བརླབ|གསན|བཞེངས|གནང|གསུངས"
VERB += ("|བཟླ|བཟླས|འབུལ|ཕུལ|བསྐྱེད|བསྒོམ|བརྗོད|བྱ|བྱས|བགྱི|གདབ|བཏབ|བཞག|བཅིང|བསྡུ|བསྟིམ|ཐིམ|བཤགས|དབྱུང|བསྔོ|གཏོར|"
         "བསྐོར|བཀྲམ|བཅའ|སྦྱང|བརྟག|བལྟ|བཟུང|གཞུག|བསྲེག")  # (rails) the steps of a practice
DOUBLE = re.compile(r"([།༎][་\s]*[།༎]|[ཀགཤ]\s*།|༔)[\s།༎༔༈༄༅]*$")
QUESTION = "ཞེ་ན|ཅེ་ན|སྙམ་ན"
NEW_TOPIC = ("གཞན་ཡང|ཡང་ན|ཁ་ཅིག|གཞན་དག|འོ་ན|དེ་ཡང|དེའང|དཔེར་ན|ཇི་སྐད་དུ|དེ་སྐད་དུ|"
             "(སྦས|ངེས|ཟབ|མཐར་ཐུག་གི)་དོན་(ནི|ལ)|ངེས་པའི་དོན་དུ")
GOES_ON = "དང|ཞིང|ཅིང|ཤིང|ནས|ཏེ|སྟེ|དེ|ལ|ན|ནི|ཀྱང|ཡང|ཀྱི|གྱི|གི|ཡི|ཀྱིས|གྱིས|གིས|ཡིས|པས|བས|ལས|[^་།༔\\s]+འི"
SIZE = {1: 4, 2: 1.5, 3: 2, 4: 0, 5: 1.5, 6: 1, 7: 2.5, 8: 1.5}  # how unusual a stanza of so many lines is


def syl(t):
    return UNIT.findall(t)


def ends(words, t):
    return re.search("(^|་)(" + words + ")" + E, t.strip())


def starts(words, t):
    return re.match(r"[༄༅༈།༔\s]*(" + words + r")(་|།|༔|\s|$)", t)


def final_o(t):
    """A closing particle: འོ, སོ, ནོ ..."""
    return re.search(r"(འོ|(^|་)[སནཏདགརལངབམ]ོ)" + E, t.strip()) and not ends("དང་པོ", t)


def final(t):
    return final_o(t) or ends("ཤོག|ཅིག|ཤིག|ཞིག", t)


def done(t):
    """The sentence ends here: a closing particle, a command, or a bare verb."""
    return final(t) or ends(VERB, t)


def closing(t):
    """(rails) Closing words of good fortune."""
    return len(syl(t)) <= 12 and GOOD_WORDS.search(t)


def verse_lines(P):
    """(rails) The indexes of the verse lines: lines of one metre in a row, closed by a double shad. Any metre from 5
    to 25 syllables: exact up to 9, one syllable off up to 12, two off above. A run of statements is not verse."""
    n, N = [len(syl(p[1])) for p in P], len(P)
    dbl = [bool(DOUBLE.search(p[1])) and not starts("ཞེས|ཅེས", p[1]) for p in P]
    fin = [bool(final(p[1])) for p in P]
    out, i = set(), 0
    while i < N:
        j = i
        while j < N and 5 <= n[i] <= 25 and dbl[j]:
            ref = sorted(n[i:j])[(j - i - 1) // 2] if j > i else n[i]
            if abs(n[j] - ref) > (1 if "༔" in P[j][1] else 0 if ref <= 9 else 1 if ref <= 12 else 2):
                break
            j += 1
        if j < N and j > i and not dbl[j] and n[j] == n[i] and n[i] >= 7:  # the last line may have one shad
            j += 1
        praise = sum(bool(re.search("ཕྱག་འཚལ|བསྟོད|འདུད", P[k][1])) for k in range(i, j)) * 2 >= sum(fin[i:j])
        terma = all("༔" in P[k][1] for k in range(i, j))
        need = 4 if terma or not 7 <= n[i] <= 11 else 2
        statements = n[i] > 9 and not praise and sum(fin[i:j]) * 3 > j - i
        if j - i >= need and not statements:
            out.update(range(i, j))
        i = max(j, i + 1)
    for k in range(1, N - 1):  # a damaged line inside a stanza, or a line one syllable short
        if k not in out and dbl[k] and k - 1 in out and (k + 1 in out or abs(n[k] - n[k - 1]) == 1):
            out.add(k)
    return out


def refrains(P, verse):
    """(rails) Groups of 4 or more lines that come back at least 3 times, word for word: [(first, after the last)]."""
    key = [tuple(syl(p[1])) for p in P]
    count = Counter(key[i] for i in verse)
    out, i = [], 0
    while i < len(P):
        j = i
        while j in verse and count[key[j]] >= 3:
            j += 1
        if j - i >= 4:
            out.append((i, j))
        i = max(j, i + 1)
    return out


def titles(P):
    """(rails) (first, last) index of the titles in two languages at the opening, if a line of homage follows them."""
    label = next((i for i in range(min(3, len(P))) if starts("(རྒྱ་གར|རྒྱའི|བོད)་སྐད་དུ", P[i][1])), None)
    if label is not None:
        for i in range(label + 1, min(label + 10, len(P))):
            if ends("འཚལ་ལོ", P[i][1]):
                return label, i - 1
    return None


def stanza_ends(P, verse, paragraphs):
    """The indexes of the last line of each stanza: the best split of each passage, where 4 lines is normal and a
    stanza should not end in the middle of a sentence. A stanza never runs across a paragraph."""
    out, i, n = set(), 0, [len(syl(p[1])) for p in P]
    edge = {x for pair in refrains(P, verse) for x in pair}
    while i < len(P):
        if i not in verse:
            i += 1
            continue
        j = i + 1
        while j in verse and j not in edge and P[j - 1][0] not in paragraphs:
            j += 1
        if i not in edge and j not in edge or j - i > 16:  # a refrain, or a verse beside it, stays whole
            best = {i: (0, None)}
            for e in range(i + 1, j + 1):
                t = P[e - 1][1]
                end = 0 if e == j or final(t) or abs(n[e] - n[e - 1]) >= 2 else 1.5 if ends(GOES_ON, t) else 0.5
                homage = ends("འཚལ་ལོ", t)  # one opening line of homage may stand alone
                best[e] = min((best[b][0] + end + (0 if e - b == 1 and b == 0 and homage else SIZE[e - b]), b)
                              for b in range(max(i, e - 8), e))
            e = j
            while e != i:
                out.add(e - 1)
                e = best[e][1]
        out.add(j - 1)
        i = j
    return out


def halves(P, verse, cuts):
    """The index of the second line of each 4-line stanza whose halves both end a sentence, so that it could be cut in
    two. Whether it should be is a question of meaning: the rules leave it whole, the LLM may cut it."""
    out, a = set(), 0
    for i in range(len(P)):
        if i not in verse:
            a = i + 1
        elif P[i][0] in cuts or i + 1 not in verse:
            if i - a == 3 and done(P[a + 1][1]) and done(P[i][1]):
                out.add(a + 1)
            a = i + 1
    return out


def outline(P, i):
    """(rails) How many pieces belong to the list that a heading like "དང་པོ་ལ།" announces: "... དང་། ... གཉིས།"."""
    for k in range(i + 1, min(i + 9, len(P))):
        t = P[k][1]
        if ends("|".join(NUM), t) and len(syl(t)) <= 15:
            return k - i
        if len(syl(t)) > 15 or done(t) or starts(ORDINAL, t):
            break
    return 0


def parts(P, cuts):
    """The segments as (first, last) indexes."""
    last = [i for i, p in enumerate(P[:-1]) if p[0] in cuts] + [len(P) - 1]
    return list(zip([0] + [i + 1 for i in last], last))


def group_short(P, verse, cuts, loose):
    """(rails) A run of very short commands is one step. loose: the cuts that only a sentence end made."""
    size = 0
    for a, b in parts(P, cuts):
        n = sum(len(syl(p[1])) for p in P[a:b + 1])
        if n > SHORT or b in verse or not done(P[b][1]):
            size = 0
            continue
        if size and size + n <= STEP and P[a - 1][0] in loose:
            cuts.discard(P[a - 1][0])
            size += n
        else:
            size = n


def split_long(P, verse, cuts):
    """(rails) Divides each segment that is too long, at its best place near the middle."""
    todo = parts(P, cuts)
    while todo:
        a, b = todo.pop()
        n = [len(syl(p[1])) for p in P[a:b + 1]]
        if sum(n) <= TOO_LONG or any(i in verse for i in range(a, b + 1)):
            continue
        best = None
        for i in range(a, b):
            left, t = sum(n[:i - a + 1]), P[i][1]
            kind = -1 if done(t) else next((k for k, words in enumerate(CLAUSES) if ends(words, t)), None)
            if kind is not None and HALF <= left <= sum(n) - HALF:
                best = min(best or (9,), (kind, abs(sum(n) / 2 - left), i))
        if best:
            cuts.add(P[best[2]][0])
            todo += [(a, best[2]), (best[2] + 1, b)]


def sure_paragraphs(P, paragraphs):
    """(rails) The blank lines that end a segment: not where the sentence goes on, as at the end of a page, and none at
    all in a text with a blank line after almost every line."""
    out = {p[0] for p in P if p[0] in paragraphs and not ends(GOES_ON, p[1])}
    return out if len(P) >= 2 * len(paragraphs) else set()


def rule_cuts(P, paragraphs=()):
    """The cut positions, for the pieces of pieces.make_pieces. paragraphs: the cuts at the blank lines of the original
    text, from syllables.paragraph_ends. The first rule that fits a piece decides."""
    verse, front = verse_lines(P), titles(P)
    paragraphs = sure_paragraphs(P, paragraphs)
    stanza = stanza_ends(P, verse, paragraphs)
    total = sum(len(syl(p[1])) for p in P)
    out, loose = set(), set()  # loose: the cuts that only a sentence end made
    cur, seen, items = 0, 0, 0  # cur: syllables since the last cut; items: list items still to come
    for i, (position, t, botok) in enumerate(P[:-1]):
        n, following = len(syl(t)), P[i + 1][1]
        cur, seen = cur + n, seen + n
        announced = LIST.search(t.strip())
        if position in paragraphs:
            cut, items = True, 0
        elif front and front[0] <= i <= front[1]:
            cut = i == front[1]  # the titles stay together, and the homage follows
        elif starts("(ཞེས|ཅེས)་(པའང|པ་འདི|པ་ཡང|བྱ་བ་འདི|པ་འདིའང)", following) and seen >= 0.6 * total:
            cut = True  # the colophon follows
        elif starts("ཞེས|ཅེས", following):
            cut = False  # "thus ..." stays with what it closes
        elif ends("བཞུགས་སོ|བཞུགས", t) or starts("ན་མོ|ནཱ་མོ|ན་མཿ|ན་མཿཤྲཱི", t) and cur == n:
            cut = True  # (rails) title, homage
        elif items:
            items -= 1
            cut = items == 0  # an announced list stays together
        elif announced:
            items, cut = NUM[announced.group(2)], False
        elif i in verse:
            cut = i in stanza
        elif seen >= 0.6 * total and (closing(t) or closing(following)):
            cut = bool(closing(t)) != bool(closing(following))  # (rails) closing words stand alone
        elif starts(ORDINAL, t) and ends("ལ", t) and n <= 30:
            items = outline(P, i)
            cut = items == 0  # (rails) a heading, or an outline with its list
        elif starts("དང་པོ|གཉིས་པ|གསུམ་པ|བཞི་པ|ལྔ་པ|དེ་ནས|དགུང་ལོ", following):
            cut = True  # a new point or step follows
        elif ends(QUESTION, t):
            cut = False  # (rails) a question or objection stays with its answer
        elif starts(NEW_TOPIC, following) and cur >= 10:
            cut = True  # a new topic follows
        elif ends("ནི", t):
            cut = True  # a heading
        elif ends("ལས|ན་རེ", t):
            cut = False  # (rails) "from the ...:" stays with its quote
        elif ends("ཕྱིར", t):
            cut = True  # (rails) the reason closes the statement
        elif ends("སྟེ|ཏེ|དེ|ནས|ན|ལ", t):
            cut = botok and cur >= 15  # the sentence goes on
        else:
            cut = bool(done(t)) or botok or cur >= LONG
            loose.add(position)
        if cut:
            out.add(position)
            cur = 0
    group_short(P, verse, out, loose)
    split_long(P, verse, out)
    return out


def _long_verse(verse):
    """The indexes inside long verse passages, where the rules decide. Not the last line of a passage: where the verse
    ends is for the AI to decide."""
    out, a = set(), 0
    for i in range(max(verse, default=-1) + 2):
        if i not in verse:
            if i - a >= LONG_VERSE:
                out.update(range(a, i - 1))
            a = i + 1
    return out


def run_on(P, verse, cuts):
    """The indexes where a stanza of the rules ends although its sentence goes on, and of the sentence ends in the next
    stanza, where it may end instead. (rails) A stanza is a unit of sense, so here the AI decides."""
    out, a = set(), None  # a: we are in the stanza after such an end
    for i, (position, t, _) in enumerate(P):
        if i not in verse:
            a = None
            continue
        if a is not None and final(t):
            out.add(i)
        if position in cuts:
            a = i if i + 1 in verse and ends(GOES_ON, t) else None
            if a is not None:
                out.add(i)
    return out


def verse_marks(text, botok, cuts, paragraphs=()):
    """For the AI step: the indexes of the verse lines, and of the places where the rules' cuts are final: in long verse,
    and at the blank lines. They count the pieces of make_pieces(text, botok, visarga=True)."""
    pieces = make_pieces(text, botok)
    in_verse, sure = {pieces[i][0] for i in verse_lines(pieces)}, sure_paragraphs(pieces, paragraphs)
    pieces = make_pieces(text, botok, visarga=True)
    verse = {i for i, p in enumerate(pieces) if p[0] in in_verse}
    fixed = _long_verse(verse) - halves(pieces, verse, cuts) - run_on(pieces, verse, cuts)
    return verse, fixed | {i for i, p in enumerate(pieces) if p[0] in sure}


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
    botok = botok_cuts(clean)
    paragraphs = paragraph_ends(text)
    cuts = rule_cuts(make_pieces(clean, botok), paragraphs)
    verse, fixed = verse_marks(clean, botok, cuts, paragraphs)
    cuts = ai_cuts(clean, botok, cuts, ask_agent(work), verse, fixed)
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
