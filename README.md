# BoSegmenter

Cuts Tibetan texts into segments. The text itself is never changed: joined together, the segments are the original
text, character for character.

    text -> clean -> Botok -> our rules -> check -> segments

One setting, `steps`, says how far to go. Cleaning and the check always run.

| `steps` | What cuts the text |
|---|---|
| `botok` | Botok only, the Rust version ([botok-rs](https://github.com/WeBuddhist/botok-rs)) |
| `botok+rules` | Botok, then our rules: whole stanzas in verse, one statement or step per segment in prose |

Cleaning tidies the spaces in a working copy, so that they do not affect the cuts. The segments keep the original spaces
and line breaks.

## Install

    pip install git+https://github.com/WeBuddhist/BoSegmenter.git

botok-rs is built while it installs, so [Rust](https://rustup.rs) must be on the computer.

## Use

```python
from BoSegmenter.workflow import segment

segments = segment(text, steps="botok+rules")   # a list of strings
```

    python -m BoSegmenter FILE --steps botok+rules                    print the segments
    python -m BoSegmenter FILE --steps botok+rules --out FILE.json    save them

Botok's dictionary ([botok-data](https://github.com/Esukhia/botok-data)) is in `src/BoSegmenter/botok_pack/`, so nothing is downloaded when the program runs. Botok's cuts are
used only after punctuation (a shad, ༔, or ཿ before a space), so a segment never ends in the middle of a line.

`BoSegmenter.botok_tokenizer.get_segments`, the first version of this package, still works as before.
It uses the Python version of Botok.

The rules find the verse in a text by themselves, so verse, prose and mixed texts need no setting. They are in
`src/BoSegmenter/rules.py`, in the order in which they are tried.

## Tests

    pip install ".[dev]"
    PYTHONPATH=src pytest

## License

[MIT](LICENSE)
