"""python -m BoSegmenter FILE --mode MODE [--model MODEL] [--out SEGMENTS.json]"""
import argparse
import json
import os

from .workflow import MODES, PROMPTS, segment


def load_env():
    """The settings for the LLM may also be in a file named .env in the current folder. Real environment variables win."""
    try:
        from dotenv import load_dotenv  # installed with LiteLLM
    except ImportError:
        return
    load_dotenv(".env")


def main():
    ap = argparse.ArgumentParser(prog="BoSegmenter", description="Cut a Tibetan text into segments.")
    ap.add_argument("file")
    ap.add_argument("--mode", required=True, choices=MODES, help="the steps to use")
    ap.add_argument("--model", help="which LLM: gemini, claude, chatgpt or company/model")
    ap.add_argument("--out", help="a new JSON file for the segments; without it they are printed")
    a = ap.parse_args()
    if a.mode in PROMPTS:  # the modes with ai
        load_env()
    with open(a.file, encoding="utf-8", newline="") as f:  # newline="": keep the line breaks as they are
        text = f.read()
    try:
        segments = segment(text, a.mode, a.model)
        if a.out:
            os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
            with open(a.out, "x", encoding="utf-8") as f:
                json.dump(segments, f, ensure_ascii=False, indent=1)
    except (ValueError, RuntimeError, FileExistsError) as e:
        ap.error(str(e))
    if not a.out:
        for i, s in enumerate(segments, 1):
            print(f"[{i}] {' '.join(s.split())}")


if __name__ == "__main__":
    main()
