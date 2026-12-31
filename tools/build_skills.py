"""Makes the script and the guide of each skill in skills/ from the code in src/BoSegmenter, so that a skill folder works
by itself and always cuts like the package. Run it after every change there:  python tools/build_skills.py

Each skill gets one script, with only the code that it uses. Only the SKILL.md files are written by hand."""
import ast
import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "src" / "BoSegmenter"
SKILLS = {  # skill: (its steps, the guide for the AI)
    "segment-botok-rules-ai": ("botok rules ai", "prompt.md"),
    "segment-rules-ai": ("rules ai", "prompt_rules_ai.md"),
    "segment-ai-only": ("ai", "prompt_ai.md"),
    "segment-botok-rules": ("botok rules", None),
}
FILES = (("syllables", None), ("pieces", None), ("botok_step", "botok"), ("rules", "rules"), ("llm_step", "ai"), ("restore", None))
ONLY_PACKAGE = {"ask_llm", "SHAPE"}  # what a skill does not need: it uses no API
ONLY_WITH_AI = {"LONG_VERSE", "_long_verse", "halves", "run_on", "verse_marks"}
USAGE = '''"""Cuts a Tibetan text into segments: %s. It never changes the text.

    python3 segment.py TEXT.txt%s --out SEGMENTS.json
%s
Made by tools/build_skills.py in https://github.com/WeBuddhist/BoSegmenter: change it there, not here."""'''
ASKS = '''
The AI agent that runs the skill answers the questions; no API key is needed. If answers are missing, this says which
ones. Write them, and run the same command again.
'''


def names(node):
    if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
        return {node.name}
    return {n.id for t in getattr(node, "targets", []) for n in ast.walk(t) if isinstance(n, ast.Name)}


def split(code, skip=frozenset()):
    """(the docstring, the import lines, the code without them and without the names in `skip`)"""
    tree, lines, imports = ast.parse(code), code.splitlines(), []
    for node in tree.body:
        mine = range(node.lineno - 1, node.end_lineno)
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            if not getattr(node, "level", 0):
                imports += [lines[i] for i in mine]
        elif not (names(node) & skip or node is tree.body[0] and ast.get_docstring(tree)):
            continue
        for i in mine:
            lines[i] = None
    return ast.get_docstring(tree), imports, "\n".join(x for x in lines if x is not None).strip("\n")


def for_steps(code, steps):
    """Keeps the lines of tools/skill_main.txt that belong to these steps."""
    out = []
    for line in code.splitlines():
        tag = re.search(r"  #((?:[+-](?:botok|rules|ai))+)$", line)
        if not tag or all((sign == "+") == (step in steps) for sign, step in re.findall(r"([+-])(\w+)", tag[1])):
            out.append(line[:tag.start()] if tag else line)
    return "\n".join(out)


def script(steps):
    parts, imports, seen = [], set(), set()
    skip = ONLY_PACKAGE | (set() if "ai" in steps else ONLY_WITH_AI) | (set() if "rules" in steps else {"paragraph_ends"})
    codes = [(name, (SOURCE / f"{name}.py").read_text("utf-8")) for name, step in FILES if not step or step in steps]
    codes.append(("the command", for_steps((ROOT / "tools" / "skill_main.txt").read_text("utf-8"), steps)))
    for name, code in codes:
        doc, found, body = split(code, skip)
        new = {n for node in ast.parse(body).body for n in names(node)}
        assert not new & seen, f"two parts of the script use the name {new & seen}"
        seen |= new
        imports |= set(found)
        about = "" if name == "the command" else "\n".join("# " + x if x else "#" for x in doc.split("\n\n")[0].splitlines()) + "\n"
        parts.append(f"# {'-' * 20} {name.replace('_', ' ')} {'-' * 20}\n{about}\n{body}")
    body = "\n\n\n".join(parts)
    used = [i for i in imports if re.search(rf"\b{i.split()[-1]}\b", body)]
    own = sorted((i for i in used if "botok_rs" not in i), key=lambda i: (i.startswith("from"), i))
    if "botok" in steps:
        own += ["", "try:", "    import botok_rs", "except ImportError:",
                '    sys.exit("error: botok_rs is not installed: see SKILL.md")']
    what = " + ".join({"botok": "Botok", "ai": "AI"}.get(s, s) for s in steps) if len(steps) > 1 else "AI only"
    top = USAGE % (what, " --work FOLDER" if "ai" in steps else "", ASKS if "ai" in steps else "")
    return re.sub(r"\n{4,}", "\n\n\n", top + "\n" + "\n".join(own) + "\n\n" + body) + "\n"


def build(to=ROOT / "skills"):
    for skill, (steps, guide) in SKILLS.items():
        scripts, references = to / skill / "scripts", to / skill / "references"
        for old in (scripts, references):
            if old.exists():
                shutil.rmtree(old)
        scripts.mkdir(parents=True)
        (scripts / "segment.py").write_text(script(steps.split()), encoding="utf-8")
        if "botok" in steps:
            shutil.copytree(SOURCE / "botok_pack", scripts / "botok_pack")
        if guide:
            references.mkdir()
            shutil.copyfile(SOURCE / guide, references / "guide.md")


if __name__ == "__main__":
    build()
