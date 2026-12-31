import json
import os
import runpy
import subprocess
import sys
from pathlib import Path

import pytest

from BoSegmenter import segment

MODES = ("botok+rules", "rules", "botok")  # the modes with "ai" have no tests: they need a key and cost money
SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src")
TEXT = "༄༅། །བཀྲ་ཤིས་བདེ་ལེགས་ཡིན་ནོ།།  དེ་ནས་ལས་བྱེད་དགོས་སོ། །\n\nང་ཚོ་བོད་པ་ཡིན་ནོ། །\n"


def test_botok_only():
    assert segment(TEXT, "botok") == [
        "༄༅། །བཀྲ་ཤིས་བདེ་ལེགས་ཡིན་ནོ།།  ", "དེ་ནས་ལས་བྱེད་དགོས་སོ། །\n\n", "ང་ཚོ་བོད་པ་ཡིན་ནོ། །\n"]


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("text", [TEXT, "ཀ", "  ཀ་ཁ།\r\n\tག། 1. (ང) abc ཅ༔ ཆ༔ ", TEXT.replace(" ", ""), TEXT * 20])
def test_the_text_never_changes(mode, text):
    assert "".join(segment(text, mode)) == text


@pytest.mark.parametrize("mode", MODES)
def test_spaces_do_not_change_the_cuts(mode):
    text = TEXT.replace("\n\n", " ").replace("  ", " ")  # without the blank line, which is a paragraph
    a, b = segment(text, mode), segment(text.replace(" ", "\n"), mode)
    assert ["".join(s.split()) for s in a] == ["".join(s.split()) for s in b]


def test_botok_and_rules():
    verse = "ཀ་ཁ་ག་ང་ཅ་ཆ་ཇ། །" * 3 + "ཀ་ཁ་ག་ང་ཅ་ཆ་ཤོག། །"
    text = "དཔེ་ཆ་བཞུགས་སོ། །" + verse + "དང་པོ་ནི། ལས་བྱེད་པ་ཡིན། དེ་ནས་འགྲོ་དགོས། "
    for mode in ("botok+rules", "rules"):
        assert segment(text, mode) == [
            "དཔེ་ཆ་བཞུགས་སོ། །", verse, "དང་པོ་ནི། ", "ལས་བྱེད་པ་ཡིན། ", "དེ་ནས་འགྲོ་དགོས། "]


def test_it_cuts_only_after_punctuation():
    text = "བཀྲ་ཤིས་བདེ་ལེགས་ཡོད་ན་" * 12 + "ཡིན་ནོ། དེ་ནས་ལས་བྱེད་དགོས་སོ། །"  # Botok cuts such a long sentence by itself
    assert [len(s) for s in segment(text, "botok")] == [text.index("། ") + 2, len(text) - text.index("། ") - 2]


def test_letters_that_unicode_reorders():
    text = "ཙི༹་གུ༹་ཡིན་ནོ། །གྷ་ཱི་ཡིན་ནོ། །ང་ཚོ་བོད་པ་ཡིན་ནོ། །"
    got = segment(text, "botok")
    assert "".join(got) == text and got[-1] == "ང་ཚོ་བོད་པ་ཡིན་ནོ། །"


def test_nothing_is_downloaded(tmp_path):
    code = f"from BoSegmenter.workflow import segment; assert len(segment({TEXT!r}, 'botok')) == 3"
    paths = os.pathsep.join([SRC] + [p for p in sys.path if p])
    assert subprocess.run([sys.executable, "-c", code], env=dict(os.environ, HOME=str(tmp_path), PYTHONPATH=paths)).returncode == 0
    assert not (tmp_path / "Documents").exists()


@pytest.mark.parametrize("text, mode, why", [
    (TEXT, "nonsense", "mode must be"), (TEXT, None, "mode must be"), ("", "botok", "no Tibetan"),
    ("hello", "botok", "no Tibetan")])
def test_what_is_refused(text, mode, why):
    with pytest.raises(ValueError, match=why):
        segment(text, mode)


@pytest.mark.parametrize("mode", MODES)
def test_the_command(tmp_path, mode):
    (tmp_path / "a.txt").write_bytes(TEXT.encode("utf-8"))
    cmd = [sys.executable, "-m", "BoSegmenter", "a.txt", "--mode", mode, "--out", "a.json"]
    env = dict(os.environ, PYTHONPATH=SRC)
    assert subprocess.run(cmd, cwd=tmp_path, env=env).returncode == 0
    assert json.loads((tmp_path / "a.json").read_text("utf-8")) == segment(TEXT, mode)
    assert subprocess.run(cmd, cwd=tmp_path, env=env).returncode != 0  # it does not replace a file


VERSE = "ཀ་ཁ་ག་ང་ཅ་ཆ་ཇ། །" * 3 + "ཀ་ཁ་ག་ང་ཅ་ཆ་ཤོག། །"


@pytest.mark.parametrize("why, segments", [
    ("titles in two languages, then the homage", ["རྒྱ་གར་སྐད་དུ། ཀ་ཁ། བོད་སྐད་དུ། ག་ང་། ", "འཇམ་དཔལ་ལ་ཕྱག་འཚལ་ལོ། །", VERSE]),
    ("a question with its answer", ["ཀ་ཁ་ག་ང་ཅ་ཆ་ཇ་ཉ་ཏ་ཐ་ཞེ་ན། འོ་ན་ཀ་ཁ་ཡིན། ", "ག་ང་ཅ་ཆ་ཡིན་ནོ། །"]),
    ("a new topic", ["ཀ་ཁ་ག་ང་ཅ་ཆ་ཇ་ཉ་ཏ་ཐ་ད། ", "དཔེར་ན་ཀ་ཁ་ག་ང་བཞིན་ནོ། །"]),
    ("a paragraph", ["ཀ་ཁ་ག་ང་།\n\n", "ཅ་ཆ་ཇ་ཉ་ཡིན་ནོ། །"]),
    ("a page that ends in the middle of a sentence", ["ཀ་ཁ་ག་ང་ནས།\n\nཅ་ཆ་ཇ་ཉ་ཡིན་ནོ། །"]),
    ("a line under each other line is no paragraph", ["ཀ་ཁ་ག།\n\nཅ་ཆ་ཇ།\n\nཏ་ཐ་ད་ཡིན་ནོ། །"]),
    ("a stanza ends at a blank line", ["ཀ་ཁ་ག་ང་ཅ་ཆ་ཇ། །" * 2 + "\n\n", "ཀ་ཁ་ག་ང་ཅ་ཆ་ཇ། །ཀ་ཁ་ག་ང་ཅ་ཆ་ཤོག། །"]),
    ("short commands are one step", ["མཆོད་པ་བཤམས་ལ་བཞག །གཏོར་མ་འབུལ། བགེགས་ཕྱིར་བསྐོར། ", "ཀ་ཁ་ག་ང་ཅ་ཆ་ཇ་ཉ་ཡིན་ནོ། །"]),
    ("a heading, and an outline with its list", ["གཉིས་པ་ཀ་ཁ་ལ། ", "ག་ང་ཅ་ཆ་ཇ་ཉ་ཏ་ཡིན་ནོ། ", "དང་པོ་ལ། ཀ་ཁ་དང་། ག་ང་གཉིས། ", "ཅ་ཆ་ཇ་ཉ་ཏ་ཐ་ད་ཡིན་ནོ། །"]),
    ("closing words", ["ཀ་ཁ་ག་ང་ཅ་ཆ་ཇ་ཉ་ཏ་ཐ་ད་ན་ཡིན་ནོ། །", "སརྦ་མངྒ་ལཾ། དགེའོ། །"]),
    ("a sentence that is too long", ["ཀ་ཁ་ག་ང་ཅ་ཆ་ཇ་ཉ་ཏ་" * 4 + "ནས། ", "ཀ་ཁ་ག་ང་ཅ་ཆ་ཇ་ཉ་ཏ་" * 4 + "ཡིན་ནོ། །"]),
])
def test_rules_from_the_skills(why, segments):
    assert segment("".join(segments), "rules") == segments


def test_the_ai_may_move_the_end_of_a_stanza_that_runs_on():
    from BoSegmenter.rules import rule_cuts, verse_marks
    from BoSegmenter.pieces import make_pieces
    line, on, end = "ཀ་ཁ་ག་ང་ཅ་ཆ་ཇ། །", "ཀ་ཁ་ག་ང་ཅ་ཆ་ནས། །", "ཀ་ཁ་ག་ང་ཅ་ཆ་ཤོག། །"
    text = (line * 3 + end) * 2 + line * 3 + on + line + end + line + end + (line * 3 + end)
    cuts = rule_cuts(make_pieces(text, set()))
    _, fixed = verse_marks(text, set(), cuts)
    assert {3, 7} <= fixed  # the stanzas before are whole: the rules decide
    assert any(i not in fixed for i in range(10, 16))


def test_without_botok_installed():
    code = f"import sys; sys.modules['botok_rs'] = None; from BoSegmenter import segment; assert segment({TEXT!r}, 'rules')"
    paths = os.pathsep.join([SRC] + [p for p in sys.path if p])
    assert subprocess.run([sys.executable, "-c", code], env=dict(os.environ, PYTHONPATH=paths)).returncode == 0


def test_the_skills_have_the_newest_code(tmp_path):
    root = Path(SRC).parent
    tool = runpy.run_path(str(root / "tools" / "build_skills.py"))
    tool["build"](tmp_path)

    def files(folder):
        return {p.relative_to(folder): p.read_bytes() for p in folder.rglob("*") if p.is_file() and p.name != "SKILL.md"}

    assert files(tmp_path) == files(root / "skills"), "run: python tools/build_skills.py"
