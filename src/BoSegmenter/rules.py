"""Our rules: which of the pieces end a meaningful segment. They work on verse, prose and mixed texts, and find the
verse by themselves, passage by passage.

Rules marked (rails) are adapted from the skills in WeBuddhist-Data/Khyentse_Sungbum_rails (CC0): root-text-segment
(finding verse) and loshimi-prose-segmentation (the rest).
"""
import re
from collections import Counter

from .syllables import UNIT

LONG = 25  # syllables after which a chain of clauses may be cut
E = r"་?[\s།༎༑༔༈༄༅ཿ]*$"  # what may follow the last word of a piece
NUM = {"གཉིས": 2, "གསུམ": 3, "བཞི": 4, "ལྔ": 5, "དྲུག": 6}
LIST = re.compile("(^|་)ལ་(" + "|".join(NUM) + ")" + E)
VERB = "ཡིན|ཡོད|མེད|མིན|གཟིགས|མཛད|གྱུར|གསོལ|བཞེས|བསམ|བསྒྱུར|བརླབ|གསན|བཞེངས|གནང|གསུངས"
DOUBLE = re.compile(r"([།༎][་\s]*[།༎]|[ཀགཤ]\s*།|༔)[\s།༎༔༈༄༅]*$")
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


def stanza_ends(P, verse):
    """The indexes of the last line of each stanza: the best split of each passage, where 4 lines is normal and a
    stanza should not end in the middle of a sentence."""
    out, i, n = set(), 0, [len(syl(p[1])) for p in P]
    edge = {x for pair in refrains(P, verse) for x in pair}
    while i < len(P):
        if i not in verse:
            i += 1
            continue
        j = i + 1
        while j in verse and j not in edge:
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
    def done(i):
        return final(P[i][1]) or ends(VERB, P[i][1])
    out, a = set(), 0
    for i in range(len(P)):
        if i not in verse:
            a = i + 1
        elif P[i][0] in cuts or i + 1 not in verse:
            if i - a == 3 and done(a + 1) and done(i):
                out.add(a + 1)
            a = i + 1
    return out


def rule_cuts(P):
    """The cut positions, for the pieces of pieces.make_pieces. The first rule that fits a piece decides."""
    verse = verse_lines(P)
    stanza = stanza_ends(P, verse)
    total = sum(len(syl(p[1])) for p in P)
    out, cur, seen, items = set(), 0, 0, 0  # cur: syllables since the last cut; items: list items still to come
    for i, (position, t, botok) in enumerate(P[:-1]):
        n, following = len(syl(t)), P[i + 1][1]
        cur, seen = cur + n, seen + n
        announced = LIST.search(t.strip())
        if starts("(ཞེས|ཅེས)་(པའང|པ་འདི|པ་ཡང|བྱ་བ་འདི|པ་འདིའང)", following) and seen >= 0.6 * total:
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
        elif starts("དང་པོ|གཉིས་པ|གསུམ་པ|བཞི་པ|ལྔ་པ|དེ་ནས|དགུང་ལོ", following):
            cut = True  # a new point or step follows
        elif starts("གཞན་ཡང|ཡང་ན|ཁ་ཅིག|འོ་ན|དེ་ཡང|དེའང", following) and cur >= 10:
            cut = True  # a new topic follows
        elif ends("ནི", t):
            cut = True  # a heading
        elif ends("ལས|ན་རེ|ཞེ་ན|ཅེ་ན|སྙམ་ན", t):
            cut = False  # (rails) "from the ...:" stays with its quote, a question with its answer
        elif ends("ཕྱིར", t):
            cut = True  # (rails) the reason closes the statement
        elif ends("སྟེ|ཏེ|དེ|ནས|ན|ལ", t):
            cut = botok and cur >= 15  # the sentence goes on
        else:
            cut = bool(final_o(t) or ends(VERB, t)) or botok or cur >= LONG
        if cut:
            out.add(position)
            cur = 0
    return out
