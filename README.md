# BoSegmenter

Cuts a Tibetan text into meaningful segments. It never changes the text: joined together, the segments are the original,
character for character.

```python
from BoSegmenter.workflow import segment

segments = segment(text, mode="rules")   # a list of strings
```

## Parameters

| Parameter | What it is | Needed? |
|---|---|---|
| `text` | The Tibetan text: prose, verse or both | yes |
| `mode` | How the text is cut | yes |
| `model` | Which LLM to use, only for `rules+ai` | no |

### `mode`

| `mode` | What it does | API key |
|---|---|---|
| `"rules"` | [Botok](https://github.com/WeBuddhist/botok-rs) finds where sentences end, and our rules correct its cuts: whole stanzas in verse, one statement per segment in prose | no |
| `"rules+ai"` | The same, and then an LLM corrects the cuts by meaning | yes |

To compare, `"botok"` gives Botok's cuts alone.

The spaces are always tidied first, in a working copy, so that they do not affect the cuts. The segments keep the original
spaces and line breaks.

### `model`

| `model` | The LLM | Its API key |
|---|---|---|
| `"gemini"` | Gemini 3.8 Flash | `GEMINI_API_KEY` |
| `"claude"` | Claude Sonnet 5.6 | `ANTHROPIC_API_KEY` |
| `"chatgpt"` | GPT-5.6 Terra | `OPENAI_API_KEY` |

```python
segments = segment(text, mode="rules+ai", model="claude")
```

Without `model`, Gemini is used. Any other model that [LiteLLM](https://docs.litellm.ai/docs/providers) knows can be given
as `"company/model"`. So far only Gemini's cuts have been compared with segments made by people.

## Install

You need [Rust](https://rustup.rs), because Botok is built while it installs.

    pip install git+https://github.com/WeBuddhist/BoSegmenter.git

To use the LLM as well (Python 3.10 or newer):

    pip install "BoSegmenter[llm] @ git+https://github.com/WeBuddhist/BoSegmenter.git"

## From the command line

Print the segments:

    python -m BoSegmenter FILE --mode rules

Save them in a new JSON file:

    python -m BoSegmenter FILE --mode rules --out FILE.json

Use an LLM:

    python -m BoSegmenter FILE --mode rules+ai --model claude

## In the backend of a web page

A web page cannot use this package by itself: it runs in the browser. Its backend installs the package and gives the page
an endpoint. For example, with [FastAPI](https://fastapi.tiangolo.com):

```python
from typing import Literal

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from BoSegmenter.workflow import segment

app = FastAPI()


class Request(BaseModel):
    text: str
    mode: Literal["rules", "rules+ai"] = "rules"
    model: Literal["gemini", "claude", "chatgpt"] = "gemini"


@app.post("/segment")
def cut(request: Request):
    try:
        return {"segments": segment(request.text, mode=request.mode, model=request.model)}
    except ValueError as error:  # for example, no Tibetan in the text
        raise HTTPException(400, str(error))
```

The API key stays in the backend. The login, and how much each user may use, are also for the backend to decide.

## API keys

Set your key as an environment variable, on the computer or server where BoSegmenter runs:

    export GEMINI_API_KEY=...

The command line also reads a file named `.env` in the current folder: copy `.env.example` to `.env` and fill it in. Python
code does not read that file by itself.

These are optional:

| Variable | What it is |
|---|---|
| `LLM_MODEL` | The model to use when `model` is not given |
| `LLM_API_BASE` | Another address than the company's own, for every model |
| `LLM_CACHE` | The folder for saved answers, normally `~/.cache/bosegmenter` |

## Good to know about the LLM

- **The text is sent to the company of the model**, which charges your key. The other modes send nothing.
- It answers only with numbers that say where to cut, so it cannot change the text.
- Its answers are saved, so the same text with the same model is not paid for twice.
- If the key is missing or refused, there is an error and no segments. If one part of the text gets no usable answer, that
  part keeps the cuts of the rules, with a warning.
- It can take a while on a long text, so on a web page run it in the background.
- On a web page, let users choose only from models that you list yourself, because you pay for every answer.

## Where things are

| | |
|---|---|
| `src/BoSegmenter/rules.py` | Our rules. They find the verse in a text by themselves |
| `src/BoSegmenter/prompt.md` | The instructions for the LLM |
| `src/BoSegmenter/botok_pack/` | Botok's dictionary ([botok-data](https://github.com/Esukhia/botok-data)) |
| `src/BoSegmenter/botok_tokenizer.py` | `get_segments`, the first version of this package. It still works, with the Python version of Botok |

Run the tests:

    pip install ".[dev]"
    PYTHONPATH=src pytest

## License

[MIT](LICENSE)
