"""Runs the real application and records output traces + terminal-style screenshots (PNG).
Usage: python scripts/generate_evidence.py   (re-creates outputs/traces and outputs/screenshots)"""
import shutil
import subprocess
import sys
import textwrap
import tempfile
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent.parent
TRACES, SHOTS = ROOT / "outputs" / "traces", ROOT / "outputs" / "screenshots"
TRACES.mkdir(parents=True, exist_ok=True); SHOTS.mkdir(parents=True, exist_ok=True)


def run(args, stdin=None):
    cmd = [sys.executable, str(ROOT / "main.py")] + args
    p = subprocess.run(cmd, capture_output=True, text=True, input=stdin, cwd=ROOT)
    shown = "$ python main.py " + " ".join(f'"{a}"' if " " in a else a for a in args)
    return shown + "\n" + p.stdout + (f"[stderr] {p.stderr}" if p.stderr else "") + f"[exit code {p.returncode}]\n"


def screenshot(name, text, max_lines=48):
    lines = []
    for ln in text.splitlines():
        lines += textwrap.wrap(ln, 110, replace_whitespace=False, drop_whitespace=False) or [""]
    lines = lines[:max_lines]
    h = 0.158 * len(lines) + 0.55
    fig = plt.figure(figsize=(11.5, h), facecolor="#1e1e1e")
    fig.text(0.015, 1 - 0.3 / h, "\n".join(lines), family="DejaVu Sans Mono", fontsize=8.6,
             color="#e6e6e6", va="top")
    fig.savefig(SHOTS / f"{name}.png", dpi=130, facecolor="#1e1e1e")
    plt.close(fig)


def record(name, text):
    (TRACES / f"{name}.txt").write_text(text, encoding="utf-8")
    screenshot(name, text)
    print("recorded", name)


work = Path(tempfile.mkdtemp()) / "tasks.csv"

# 1. demo: generate sample data + full analysis
record("01_demo_analysis", run(["demo"]).replace(str(ROOT) + "/", ""))
shutil.copy(ROOT / "data" / "tasks.csv", work)
F = ["--file", str(work)]

# 2. list + search + next-up
record("02_list_by_priority", "\n".join(run(F + ["list", "--sort", "priority"]).replace(str(work), "tasks.csv").splitlines()[:22]) + "\n...\n")
record("03_search", run(F + ["search", "python"]).replace(str(work), "tasks.csv") + "\n"
       + run(F + ["search", "--category", "Health", "--status", "Pending"]).replace(str(work), "tasks.csv"))
record("04_next_up", run(F + ["next"]).replace(str(work), "tasks.csv"))

# 3. CRUD flow on a working copy
crud = [["add", "Submit capstone report", "--category", "Study", "--priority", "Critical", "--due", "2026-12-12", "--est", "120"],
        ["search", "capstone"], ["update", "73", "priority", "High"], ["complete", "73", "--actual", "150"],
        ["search", "capstone"], ["delete", "73"], ["search", "capstone"]]
record("05_crud_flow", "\n".join(run(F + c).replace(str(work), "tasks.csv") for c in crud))

# 4. error handling
bad = [["add", "", "--category", "Work", "--due", "2026-12-12"],
       ["add", "Bad date", "--category", "Work", "--due", "31/12/2026"],
       ["add", "Bad cat", "--category", "Hobby", "--due", "2026-12-12"],
       ["add", "Bad minutes", "--category", "Work", "--due", "2026-12-12", "--est", "99999"],
       ["update", "9999", "title", "x"], ["delete", "abc"], ["update", "1", "colour", "red"]]
record("06_error_handling", "\n".join(run(F + c).replace(str(work), "tasks.csv") for c in bad))
menu_in = "banana\n1\n\nWork\nLow\nnot-a-date\n\n\n4\nabc\n0\n"
record("07_menu_bad_input", run(F + ["menu"], stdin=menu_in).replace(str(work), "tasks.csv"))

# 5. test suite
t = subprocess.run([sys.executable, "-m", "pytest", "-v", "--tb=short", "-p", "no:cacheprovider"],
                   capture_output=True, text=True, cwd=ROOT)
(TRACES / "08_pytest_full.txt").write_text(t.stdout, encoding="utf-8")
summary = t.stdout.splitlines()
record("08_pytest_summary", "$ python -m pytest -v\n" + "\n".join(summary[:3] + ["..."] + summary[-30:]))
