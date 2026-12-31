---
name: segment-botok-rules
description: Cut a Tibetan text (prose, verse or both) into segments with the Botok + rules workflow of BoSegmenter, which uses no AI and is free. Use it when someone asks for this workflow by name, for a quick first draft, or to compare it with the other BoSegmenter workflows.
---

# Segment a Tibetan text: Botok + rules

Botok finds where sentences end, and our rules correct its cuts. No AI decides anything, you included.

## What is in this folder

| | |
|---|---|
| `scripts/segment.py` | The script: it tidies the spaces, asks Botok, applies our rules and cuts the text |
| `scripts/botok_pack/` | Botok's dictionary |

## Before you start

`SKILL` below is the folder of this file.

- This skill needs Botok (`botok_rs`), which is built with [Rust](https://rustup.rs) while it installs. Check it with
  `python3 -c "import botok_rs"`. If it is missing, ask the user before you install it:
  `pip install "botok-rs @ git+https://github.com/WeBuddhist/botok-rs.git@3997837fe56febf13a14a665a91f5a940e1a1cf9"`
- Work from a file with the untouched text (UTF-8). If the user pasted the text, save it exactly as it is.

## Steps

1. Run this:

       python3 SKILL/scripts/segment.py TEXT.txt --out SEGMENTS.json

2. Tell the user where `SEGMENTS.json` is and how many segments there are.

## Rules

- Do not correct the cuts yourself, even where you disagree: the result must be this workflow's own. You may say where you
  would cut differently.
- If the program reports an error, show it to the user. Do not work around it.
