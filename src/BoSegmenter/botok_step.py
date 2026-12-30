"""Botok's cuts: where Botok (the Rust version, botok-rs) thinks a sentence ends."""
import functools
import os
import re
import unicodedata

import botok_rs

from .syllables import SHAD, UNIT, unit_counter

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
