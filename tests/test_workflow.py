import json
import os
import subprocess
import sys

import pytest

from BoSegmenter.workflow import segment

STEPS = ("botok", "botok+rules")  # the LLM step has no tests: it needs a key and costs money
SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src")
TEXT = "༄༅། །བཀྲ་ཤིས་བདེ་ལེགས་ཡིན་ནོ།།  དེ་ནས་ལས་བྱེད་དགོས་སོ། །\n\nང་ཚོ་བོད་པ་ཡིན་ནོ། །\n"


def test_botok_only():
    assert segment(TEXT, "botok") == [
        "༄༅། །བཀྲ་ཤིས་བདེ་ལེགས་ཡིན་ནོ།།  ", "དེ་ནས་ལས་བྱེད་དགོས་སོ། །\n\n", "ང་ཚོ་བོད་པ་ཡིན་ནོ། །\n"]


@pytest.mark.parametrize("steps", STEPS)
@pytest.mark.parametrize("text", [TEXT, "ཀ", "  ཀ་ཁ།\r\n\tག། 1. (ང) abc ཅ༔ ཆ༔ ", TEXT.replace(" ", ""), TEXT * 20])
def test_the_text_never_changes(steps, text):
    assert "".join(segment(text, steps)) == text


@pytest.mark.parametrize("steps", STEPS)
def test_spaces_do_not_change_the_cuts(steps):
    a, b = segment(TEXT, steps), segment(TEXT.replace("\n\n", " ").replace("  ", " "), steps)
    assert ["".join(s.split()) for s in a] == ["".join(s.split()) for s in b]


def test_botok_and_rules():
    verse = "ཀ་ཁ་ག་ང་ཅ་ཆ་ཇ། །" * 3 + "ཀ་ཁ་ག་ང་ཅ་ཆ་ཤོག། །"
    text = "དཔེ་ཆ་བཞུགས་སོ། །" + verse + "དང་པོ་ནི། ལས་བྱེད་པ་ཡིན། དེ་ནས་འགྲོ་དགོས། "
    assert segment(text, "botok+rules") == [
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


@pytest.mark.parametrize("text, steps, why", [
    (TEXT, "nonsense", "steps must be"), (TEXT, None, "steps must be"), ("", "botok", "no Tibetan"),
    ("hello", "botok", "no Tibetan")])
def test_what_is_refused(text, steps, why):
    with pytest.raises(ValueError, match=why):
        segment(text, steps)


@pytest.mark.parametrize("steps", STEPS)
def test_the_command(tmp_path, steps):
    (tmp_path / "a.txt").write_bytes(TEXT.encode("utf-8"))
    cmd = [sys.executable, "-m", "BoSegmenter", "a.txt", "--steps", steps, "--out", "a.json"]
    env = dict(os.environ, PYTHONPATH=SRC)
    assert subprocess.run(cmd, cwd=tmp_path, env=env).returncode == 0
    assert json.loads((tmp_path / "a.json").read_text("utf-8")) == segment(TEXT, steps)
    assert subprocess.run(cmd, cwd=tmp_path, env=env).returncode != 0  # it does not replace a file
