# BoSegmenter

Cuts Tibetan texts into segments. The text itself is never changed: joined together, the segments are the original
text, character for character.

    text -> clean -> Botok -> our rules -> LLM -> check -> segments

One setting, `steps`, says how far to go. Cleaning and the check always run.

| `steps` | What cuts the text |
|---|---|
| `botok` | Botok only, the Rust version ([botok-rs](https://github.com/WeBuddhist/botok-rs)) |
| `botok+rules` | Botok, then our rules: whole stanzas in verse, one statement or step per segment in prose |
| `botok+rules+llm` | Botok, then our rules, then an LLM corrects the cuts by meaning. It needs an API key, see below |

Cleaning tidies the spaces in a working copy, so that they do not affect the cuts. The segments keep the original spaces
and line breaks.

## Install

    pip install git+https://github.com/WeBuddhist/BoSegmenter.git

botok-rs is built while it installs, so [Rust](https://rustup.rs) must be on the computer.

For the LLM step, install it with LiteLLM, which connects to the models of all companies (Python 3.10 or newer):

    pip install "BoSegmenter[llm] @ git+https://github.com/WeBuddhist/BoSegmenter.git"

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

## The LLM: your own API key

The LLM step is set up with environment variables. Nothing is typed into the program, and no key is saved or shown.

| Variable | What it is |
|---|---|
| `LLM_MODEL` | The model, as `company/model`. Without it: `gemini/gemini-3.8-flash` |
| `GEMINI_API_KEY`, `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, ... | Your key. Only the one of the company you use is needed |
| `LLM_API_BASE` | Only to use another address than the company's own |
| `LLM_CACHE` | The folder for saved answers. Without it: `~/.cache/bosegmenter` |

For example, to use Claude:

    export LLM_MODEL=anthropic/claude-sonnet-5-6
    export ANTHROPIC_API_KEY=...
    python -m BoSegmenter FILE --steps botok+rules+llm

The command also reads these settings from a file named `.env` in the current folder: copy `.env.example` to `.env` and
fill it in. From Python, set the environment variables before calling `segment`.

- **The text is sent to that company**, and the company charges your key. The other two settings of `steps` send nothing.
- The LLM only answers with numbers that say where to cut, so it cannot change the text.
- Answers are saved, so the same text with the same model is not paid for twice.
- Without a key, or if the key is refused, there is an error and no segments. If only one part of the text gets no usable
  answer, the cuts of the rules stay there, with a warning.
- The instructions for the LLM are in `src/BoSegmenter/prompt.md`.

## Tests

    pip install ".[dev]"
    PYTHONPATH=src pytest

## License

[MIT](LICENSE)
