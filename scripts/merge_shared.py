"""GitHub side, before pushing: merge history and planned posts with what the PC (or another
run) pushed meanwhile, so nothing posted on either side is lost. Run after `git fetch`."""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from bot.pcsync import merge_history, merge_planned  # noqa: E402

for path, merge, tail in (("data/history.json", merge_history, ""), ("data/planned.json", merge_planned, "\n")):
    f = ROOT / path
    r = subprocess.run(["git", "show", f"origin/main:{path}"], cwd=ROOT, capture_output=True, text=True)
    if r.returncode != 0 or not f.exists():
        continue
    merged = merge(json.loads(r.stdout), json.loads(f.read_text(encoding="utf-8")))
    f.write_text(json.dumps(merged, indent=2, ensure_ascii=False) + tail, encoding="utf-8")
    print(f"merged {path}")
