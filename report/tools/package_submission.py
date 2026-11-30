"""Build submission/GenAI_IIITDM2026_source.zip and copy the PDF.

The zip's numbers.tex keeps only the macros that main.tex (or an \\input table) uses, copied verbatim
from the generated report/numbers.tex; nothing else in any file is changed.

Usage (from the repository root, after building report/main.pdf):
    python3 -I report/tools/package_submission.py
"""
import re
import shutil
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REPORT = ROOT / "report"
OUT = ROOT / "submission"
FILES = ["main.tex", "references.bib", "acmart.cls", "ACM-Reference-Format.bst",
         *sorted(str(p.relative_to(REPORT)) for p in (REPORT / "tables_compact").glob("*.tex")),
         *sorted(str(p.relative_to(REPORT)) for p in (REPORT / "figures_compact").glob("*.png"))]


def used_numbers() -> str:
    text = "".join((REPORT / f).read_text() for f in FILES if f.endswith(".tex"))
    used = set(re.findall(r"\\([A-Za-z]+)", text))
    keep = []
    for line in (REPORT / "numbers.tex").read_text().splitlines(keepends=True):
        m = re.match(r"\\newcommand\{\\([A-Za-z]+)\}", line)
        if m is None or m.group(1) in used:
            keep.append(line)
    return "".join(keep)


def main() -> None:
    OUT.mkdir(exist_ok=True)
    zpath = OUT / "GenAI_IIITDM2026_source.zip"
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
        for f in FILES:
            z.write(REPORT / f, f)
        z.writestr("numbers.tex", used_numbers())
    shutil.copyfile(REPORT / "main.pdf", OUT / "GenAI_IIITDM2026.pdf")
    with zipfile.ZipFile(zpath) as z:
        print(f"{zpath.relative_to(ROOT)}: {len(z.namelist())} files, {zpath.stat().st_size // 1024} KB")
    sys.exit(0)


if __name__ == "__main__":
    main()
