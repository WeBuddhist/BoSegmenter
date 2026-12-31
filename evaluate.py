"""Compares the workflows with segments made by people: how many cuts would a person have to add or remove?

    python evaluate.py HUMAN                              score the modes without AI; count the questions of the others
    python evaluate.py HUMAN --modes ai rules+ai --send   also ask the LLM (this sends the texts and costs money)
    python evaluate.py HUMAN --texts FOLDER               write the texts without the human cuts, to run a skill on
    python evaluate.py HUMAN --results skill=FOLDER       also score saved segments, for example made with a skill

HUMAN is a folder with one file per text: a .json file with a list of segments (or of {"text": segment}), or a .txt file with an empty line between
two segments. In a FOLDER of results, each file has the same name as the human one, ending in .json.
"""
import argparse
import json
import re
import warnings
from pathlib import Path

from BoSegmenter import segment
from BoSegmenter.syllables import UNIT, normalise
from BoSegmenter.workflow import MODES, run


def read_segments(path):
    text = path.read_bytes().decode("utf-8-sig")
    try:
        segments = json.loads(text) if path.suffix == ".json" else re.findall(r".+?(?:\n\s*\n|\Z)", text.replace("\r\n", "\n"), re.S)
    except json.JSONDecodeError as error:
        raise SystemExit(f"{path}: not correct JSON: {error}")
    if isinstance(segments, list) and segments and all(isinstance(s, dict) and type(s.get("text")) is str for s in segments):
        segments = [s["text"] + " " for s in segments]  # without the space, the last word could run into the next one
    if not isinstance(segments, list) or any(type(s) is not str for s in segments):
        raise SystemExit(f"{path}: not a list of segments")
    return segments


def plain(segments):
    """The text to cut. Its spaces and line breaks are all made the same, so that they do not show the human cuts."""
    return normalise("".join(segments)).strip()


def cuts(segments):
    """Where the segments end, as the number of syllables before each cut."""
    out, n = set(), 0
    for s in segments:
        n += len(UNIT.findall(s))
        out.add(n)
    return out - {0, n}


def syllables(segments):
    return UNIT.findall("".join(segments))


def count_questions(text, mode):
    asked = []
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        run(text, mode, lambda questions: asked.extend(questions) or [None] * len(questions))
    return len(asked)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("human", type=Path)
    ap.add_argument("--modes", nargs="+", choices=MODES, default=MODES, metavar="MODE", help=", ".join(MODES))
    ap.add_argument("--model", help="which LLM, for the modes with ai")
    ap.add_argument("--send", action="store_true", help="really ask the LLM")
    ap.add_argument("--results", nargs="+", default=[], metavar="NAME=FOLDER", help="saved segments to score")
    ap.add_argument("--texts", type=Path, metavar="FOLDER", help="only write the texts, without the human cuts")
    a = ap.parse_args()
    human = {p.stem: read_segments(p) for p in sorted(a.human.iterdir()) if p.suffix in (".json", ".txt")}
    if not human:
        raise SystemExit(f"no .json or .txt files in {a.human}")
    if a.texts:
        a.texts.mkdir(parents=True, exist_ok=True)
        for name, s in human.items():
            with open(a.texts / f"{name}.txt", "x", encoding="utf-8") as f:
                f.write(plain(s))
        return
    rows = {}  # name: the corrections in each text
    for mode in a.modes:
        if "ai" in mode.split("+") and not a.send:
            print(f"{mode}: not run; it would ask {sum(count_questions(plain(s), mode) for s in human.values())} questions")
            continue
        rows[mode] = [len(cuts(s) ^ cuts(segment(plain(s), mode, a.model))) for s in human.values()]
    for result in a.results:
        name, _, folder = result.partition("=")
        rows[name] = []
        for text, s in human.items():
            made = read_segments(Path(folder) / f"{text}.json")
            if syllables(made) != syllables(s):
                raise SystemExit(f"{folder}/{text}.json is not the same text as the human one")
            rows[name].append(len(cuts(s) ^ cuts(made)))
    print("\nCuts to add or remove (lower is better)\n")
    print("\t".join(["workflow", *human, "all"]))
    print("\t".join(["(human cuts)", *(str(len(cuts(s))) for s in human.values()), str(sum(len(cuts(s)) for s in human.values()))]))
    for name, wrong in sorted(rows.items(), key=lambda row: sum(row[1])):
        print("\t".join([name, *map(str, wrong), str(sum(wrong))]))


if __name__ == "__main__":
    main()
