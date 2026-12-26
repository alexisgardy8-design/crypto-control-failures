"""Compile paper/main.pdf.

python -m src.build_paper           draft, review marks allowed
python -m src.build_paper --final   fails while one review mark is left
"""

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

from src.load import ROOT

PAPER = ROOT / "paper"
MARK = "[AUTHOR TO REVIEW]"
MIKTEX = Path(os.environ.get("LOCALAPPDATA", "")) / "Programs/MiKTeX/miktex/bin/x64"


def review_marks(folder=PAPER):
    """Lines that still hold a review mark, as 'file:line'."""
    return [f"{path.name}:{number}" for path in sorted(folder.glob("*.tex"))
            for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1) if MARK in line]


def problems(log):
    """Undefined references or citations, and LaTeX errors, found in a log."""
    log = log.replace("\n", " ")
    return re.findall(r"(?:Reference|Citation) `[^']+'[^.]*undefined|! [A-Z][^.]+\.", log)


def main(final=False):
    marks = review_marks()
    if final and marks:
        sys.exit(f"Final build refused: {len(marks)} passages to review: {', '.join(marks)}")
    search = os.pathsep.join([str(MIKTEX), os.environ.get("PATH", "")])
    engine = shutil.which("latexmk", path=search) or shutil.which("tectonic", path=search)
    if not engine:
        sys.exit("latexmk or tectonic is needed to compile the paper.")
    command = [engine, "main.tex"] if "tectonic" in engine.lower() else [
        engine, "-pdf", "-interaction=nonstopmode", "-halt-on-error", "main.tex"]
    run = subprocess.run(command, cwd=PAPER, env=os.environ | {"PATH": search},
                         capture_output=True, text=True, encoding="utf-8", errors="replace")
    log = PAPER / "main.log"
    found = problems(log.read_text(encoding="utf-8", errors="replace")) if log.exists() else []
    if run.returncode or found:
        sys.exit("The paper did not compile.\n" + "\n".join(found or [run.stdout[-2500:]]))
    print(f"Written: paper/main.pdf. Passages left to review: {len(marks)}.")


if __name__ == "__main__":
    main("--final" in sys.argv[1:])
