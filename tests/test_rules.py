"""Verse and prose rules on made-up lines: only the shape matters, not the meaning."""
import itertools
import unittest

from BoSegmenter import rules
from BoSegmenter.pieces import make_pieces

W = ["ཀ", "ཁ", "ག", "ང", "ཅ", "ཆ", "ཇ", "ཉ", "ཏ", "ཐ", "པ", "ཕ", "བ", "མ", "ཙ"]


count = itertools.count()


def line(n, end=None, shad="། །"):
    """A new line each time, because lines that come back word for word are a refrain."""
    k = next(count)
    return "་".join([W[k % 15], W[k // 15 % 15], W[k // 225 % 15]] + W[:n - 4] + [end or "མ"]) + shad


def many(k, *a, **b):
    return [line(*a, **b) for _ in range(k)]


def segments(text):
    P = make_pieces(text, set())
    c, out, cur = rules.rule_cuts(P), [], ""
    for x, t, _ in P:
        cur += t
        if x in c:
            out.append(cur)
            cur = ""
    return out + [cur]


def lines(text):
    return [sum(len(rules.syl(p[1])) > 0 for p in make_pieces(s, set())) for s in segments(text)]


class Verse(unittest.TestCase):
    def test_every_common_metre_gives_four_line_stanzas(self):
        for n in (5, 7, 8, 9, 11, 13, 15):
            self.assertEqual(lines(" ".join(many(12, n))), [4, 4, 4], n)

    def test_terma_punctuation(self):
        self.assertEqual(lines(" ".join(many(8, 7, shad="༔"))), [4, 4])

    def test_six_line_stanzas_that_end_a_sentence(self):
        s = [x for _ in range(2) for x in many(5, 9, "དང") + [line(9, "ཤོག")]]
        self.assertEqual(lines(" ".join(s)), [6, 6])

    def test_one_line_is_not_left_alone(self):
        self.assertEqual(lines(" ".join(many(9, 7))), [4, 5])

    def test_a_new_metre_starts_a_new_segment(self):
        self.assertEqual(lines(" ".join(many(4, 7) + many(4, 11))), [4, 4])

    def test_one_text_with_prose_verse_and_prose(self):
        prose = "་".join(W * 2 + ["སོ"]) + "། "
        got = segments(prose + " ".join(many(8, 9)) + " " + prose)
        self.assertEqual([len(rules.syl(s)) for s in got], [31, 36, 36, 31])

    def test_an_opening_homage_line_does_not_shift_the_stanzas(self):
        self.assertEqual(lines(" ".join([line(9, "འཚལ་ལོ")] + many(12, 9))), [1, 4, 4, 4])

    def test_a_refrain_and_the_verses_between_stay_whole(self):
        refrain = many(8, 7)
        song = [x for size in (12, 6, 14) for x in many(size, 7) + refrain]
        self.assertEqual(lines(" ".join(song)), [12, 8, 6, 8, 14, 8])


class Prose(unittest.TestCase):
    def test_statements_are_not_verse(self):
        P = make_pieces(" ".join(many(6, 12, "སོ")), set())
        self.assertEqual(rules.verse_lines(P), set())

    def test_a_closing_note_starts_a_segment_but_a_quote_does_not(self):
        verse = " ".join(many(8, 9))
        self.assertEqual(len(segments(verse + " ཞེས་པའང་ཀ་ཁ་ག་གིས་སྦྱར་བའོ། །")), 3)
        self.assertEqual(len(segments(verse + " ཞེས་སོ། །")), 2)

    def test_homage_stands_alone(self):
        self.assertEqual(len(segments("ན་མོ་གུ་རུ། " + " ".join(many(4, 9)))), 2)


if __name__ == "__main__":
    unittest.main()
