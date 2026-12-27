"""The copy of the app that the phone keeps (docs/sw.js): every file is in it, and its number changes with them.
usage: python3 tests/offline_test.py [fix]   (fix: writes the right number)"""
import hashlib, re, sys
from pathlib import Path

DOCS = Path(__file__).resolve().parent.parent / "docs"
if len(sys.argv) < 2 and (Path.cwd() / "docs/sw.js").exists():
    DOCS = Path.cwd() / "docs"
sw = (DOCS / "sw.js").read_text(encoding="utf-8")
files = re.findall(r'"([^"]+)"', re.search(r"const SHELL = \[(.*?)\];", sw, re.S)[1])
right = "astra-" + hashlib.sha256(b"".join(name.encode() + (DOCS / name).read_bytes() for name in files)).hexdigest()[:8]
now, bad = re.search(r'const VERSION = "([^"]+)"', sw)[1], 0


def check(what: str, ok, detail="") -> None:
    global bad
    bad += not ok
    print("PASS" if ok else "FAIL", what, "" if ok else detail)


if sys.argv[1:] == ["fix"] and now != right:
    (DOCS / "sw.js").write_text(sw.replace(f'"{now}"', f'"{right}"'), encoding="utf-8")
    print(f"docs/sw.js: {now} -> {right}")
    now = right
check("the number of the copy changes with the files", now == right, f"{now}, should be {right}: python3 tests/offline_test.py fix")
modules = {f"js/{p.name}" for p in (DOCS / "js").glob("*.js")}
check("every module is in the copy", modules <= set(files), sorted(modules - set(files)))
page = (DOCS / "status.html").read_text(encoding="utf-8")
used = {x for x in re.findall(r'(?:src|href)="([^"#:]+)"', page)}
check("everything the page asks for is in the copy", used <= set(files), sorted(used - set(files)))
imports = {f"js/{x}" for p in (DOCS / "js").glob("*.js") for x in re.findall(r'(?:from|import)\s*\(?"\./([\w.-]+)"', p.read_text(encoding="utf-8"))}
check("every import exists", imports <= modules, sorted(imports - modules))
print(f"{4 - bad} passed, {bad} failed")
sys.exit(bad > 0)
