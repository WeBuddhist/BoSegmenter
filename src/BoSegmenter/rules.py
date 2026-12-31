"""Our rules: which of the pieces end a meaningful segment. They work on verse, prose and mixed texts, and find the
verse by themselves, passage by passage.

Rules marked (rails) are adapted from the skills in WeBuddhist-Data/Khyentse_Sungbum_rails (CC0): root-text-segment
(finding verse, titles in two languages, paragraphs), commentary-resegment (new topics) and loshimi-prose-segmentation
(the rest). Where they disagree, loshimi-prose-segmentation comes first.
"""
import re
from collections import Counter

from .pieces import make_pieces
from .syllables import UNIT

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
