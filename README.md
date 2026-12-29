# BoSegmenter

Cuts Tibetan texts into segments. The text itself is never changed: joined together, the segments are the original
text, character for character.

    text -> clean -> Botok -> check -> segments

One setting, `steps`, says how far to go. Cleaning and the check always run.

| `steps` | What cuts the text |
|---|---|
| `botok` | Botok only, the Rust version ([botok-rs](https://github.com/WeBuddhist/botok-rs)) |

Cleaning tidies the spaces in a working copy, so that they do not affect the cuts. The segments keep the original spaces
and line breaks.

## Install

    pip install git+https://github.com/WeBuddhist/BoSegmenter.git

botok-rs is built while it installs, so [Rust](https://rustup.rs) must be on the computer.

## Use

```python
from BoSegmenter.workflow import segment

segments = segment(text, steps="botok")   # a list of strings
```

    python -m BoSegmenter FILE --steps botok                    print the segments
    python -m BoSegmenter FILE --steps botok --out FILE.json    save them

Botok's dictionary ([botok-data](https://github.com/Esukhia/botok-data)) is in `src/BoSegmenter/botok_pack/`, so nothing is downloaded when the program runs. Botok's cuts are
used only after punctuation (a shad, ༔, or ཿ before a space), so a segment never ends in the middle of a line.

`BoSegmenter.botok_tokenizer.get_segments`, the first version of this package, still works as before.
It uses the Python version of Botok.

## Tests

    pip install ".[dev]"
    PYTHONPATH=src pytest

## License

[MIT](LICENSE)
