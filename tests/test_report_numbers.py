"""Phase 3: no result number is typed by hand into the report.

Checks:
1. report/numbers.tex, report/tables_compact/*.tex and the README block are fresh: regenerating them from results/ with
   src/eval/export_paper_numbers.py and src/eval/generate_figures_and_tables.py --paper gives identical files.
2. The report prose (report/main.tex body plus any non-table file it \\input's) contains no digit
   sequence outside the allowed places: macros from numbers.tex, \\input'd tables, citations, labels and
   references, URLs, \\texttt{...} (code identifiers and model names such as qwen3:4b), years
   (2005-2027), the axis labels D1-D4, and the named models / tools in ALLOWED_NAMES below.
3. Every macro the prose uses that looks like a number macro is defined in numbers.tex.

Run: python -m tests.test_report_numbers
"""

from __future__ import annotations

import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPORT = ROOT / "report"
MAIN = REPORT / "main.tex"

# Named things whose names contain digits (not results). Matched case-sensitively, before the digit scan.
ALLOWED_NAMES = [
    r"Claude Opus 5\.5",
    r"Claude Code",
    r"jina-embeddings-v2-base-code",
    r"ms-marco-MiniLM-L-12-v2",
    r"MiniLM-L-12-v2",
    r"cl100k\\?_base",
    r"cl100k",
    r"SHA-256",
    r"SHA-1",
    r"GPT-4o?",
    r"GPT-3\.5",
    r"LLMLingua-2",
    r"Qwen3",
    r"Qwen2\.5-Coder",
    r"Gemma 3",
    r"Gemma 4",
    r"BM25",
    r"PyTorch 2",
    r"Python 3",
    r"UniXcoder",
    r"top-\$?k\$?",
    r"Graph-R1",
    r"Jina Embeddings~?\s?2",
    r"\bF1\b",
    r"\bv[01]\b",  # index versions (v0 = with the base-snapshot bug, v1 = fixed)
    r"95\\%",  # confidence level of every interval
    r"\b\d{3}cs\d{4}\b",  # author roll numbers (and their e-mail user names)
]
YEAR_RE = re.compile(r"(?<![\d.,])(200[5-9]|201\d|202[0-7])(?![\d.,])")
AXIS_RE = re.compile(r"\bD[1-4]\b")
DIGIT_RE = re.compile(r"\d+")


def strip_balanced(text: str, cmd: str) -> str:
    r"""Remove \cmd[opt]{arg} (one braced argument, balanced, optional [..] first)."""
    out, i = [], 0
    pat = re.compile(r"\\" + cmd + r"\*?(\[[^\]]*\])?\{")
    while True:
        m = pat.search(text, i)
        if not m:
            out.append(text[i:])
            break
        out.append(text[i : m.start()])
        depth, j = 1, m.end()
        while j < len(text) and depth:
            depth += {"{": 1, "}": -1}.get(text[j], 0)
            j += 1
        i = j
    return "".join(out)


def prose_of(tex: str) -> str:
    """Text of the document body with every allowed construct removed."""
    tex = re.sub(r"(?<!\\)%.*", "", tex)  # comments
    if "\\begin{document}" in tex:
        tex = tex.split("\\begin{document}", 1)[1]
    tex = tex.split("\\end{document}", 1)[0]
    for cmd in ("input", "include", "includegraphics", "cite", "citep", "citet", "citeauthor", "citeyear", "ref", "autoref", "eqref", "label", "url", "href", "texttt", "bibliography", "bibliographystyle", "setlength", "vspace", "hspace", "resizebox", "Description"):
        tex = strip_balanced(tex, cmd)
    tex = tex.replace("\\\\", " ")  # line breaks, so "\\\\SHA-256" is not read as a macro
    tex = re.sub(r"\[[^\]]*=[^\]]*\]", " ", tex)  # key=value option lists (TikZ, graphics)
    tex = re.sub(r"\d+(\.\d+)?(mm|pt|cm|em|ex)\b", " ", tex)  # layout dimensions
    tex = re.sub(r"\\begin\{(tabular\*?|tikzpicture|figure\*?|table\*?)\}(\[[^\]]*\])?(\{[^}]*\})*", " ", tex)
    tex = re.sub(r"\\[A-Za-z]+", " ", tex)  # remaining macro names (letters only, so no digits)
    for name in ALLOWED_NAMES:
        tex = re.sub(name, " ", tex)
    tex = YEAR_RE.sub(" ", tex)
    tex = AXIS_RE.sub(" ", tex)
    return tex


def hardcoded_numbers(tex: str) -> list[str]:
    lines = []
    for ln_no, line in enumerate(prose_of(tex).splitlines(), 1):
        if DIGIT_RE.search(line):
            hits = [line[max(0, m.start() - 25) : m.end() + 15].strip() for m in DIGIT_RE.finditer(line)]
            lines.append(" | ".join(hits))
    return lines


def test_scanner_self_check() -> None:
    bad = "\\begin{document}Recall was 33.3\\% on $n=45$ questions.\\end{document}"
    good = (
        "\\begin{document}Recall was \\LocRecAsofChrono\\% ($n=\\NLocAns$) with \\texttt{qwen3:4b} "
        "and Claude Opus 5.5, see Table~\\ref{tab:loc2} and \\cite{jimenez2024swebench}, in 2024; axis D4. "
        "\\input{tables/localization} % 12.5 in a comment\n\\end{document}"
    )
    assert hardcoded_numbers(bad), "scanner must flag hard-coded numbers"
    assert not hardcoded_numbers(good), f"scanner flagged allowed constructs: {hardcoded_numbers(good)}"
    assert hardcoded_numbers("\\begin{document}budget of 2000 tokens\\end{document}"), "2000 is not an allowed year"


def _run(args: list[str]) -> None:
    subprocess.run([sys.executable, "-m", *args], cwd=ROOT, check=True, stdout=subprocess.DEVNULL)


def test_generated_files_fresh() -> None:
    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        _run(["src.eval.export_paper_numbers", "--out", str(t / "numbers.tex")])
        assert (t / "numbers.tex").read_text() == (REPORT / "numbers.tex").read_text(), "report/numbers.tex is stale: rerun src.eval.export_paper_numbers"
        assert (t / "numbers.json").read_text() == (REPORT / "numbers.json").read_text(), "report/numbers.json is stale"
        _run(["src.eval.generate_figures_and_tables", "--paper", "--tables-dir", str(t / "tables_compact"), "--figures-dir", str(t / "figures_compact")])
        for f in sorted((t / "tables_compact").glob("*.tex")):
            assert f.read_text() == (REPORT / "tables_compact" / f.name).read_text(), f"report/tables_compact/{f.name} is stale"
        assert {p.name for p in (t / "tables_compact").glob("*.tex")} == {p.name for p in (REPORT / "tables_compact").glob("*.tex")}
        assert {p.name for p in (t / "figures_compact").glob("*.png")} == {p.name for p in (REPORT / "figures_compact").glob("*.png")}
    r = subprocess.run([sys.executable, "-m", "src.eval.export_readme_results", "--check"], cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 0, "README results block is stale: rerun src.eval.export_readme_results"
    print(f"    numbers.tex, numbers.json, README block and {len(list((REPORT / 'tables_compact').glob('*.tex')))} compact tables match a fresh regeneration")


def _prose_files() -> list[Path]:
    files, seen = [MAIN], set()
    i = 0
    while i < len(files):
        f = files[i]
        i += 1
        for inc in re.findall(r"\\input\{([^}]+)\}", re.sub(r"(?<!\\)%.*", "", f.read_text())):
            p = (REPORT / inc).with_suffix(".tex") if not inc.endswith(".tex") else REPORT / inc
            if "#" in inc or p.parent.name in ("tables", "tables_compact") or p.name == "numbers.tex" or p in seen:
                continue
            seen.add(p)
            files.append(p)
    return files


def test_report_prose() -> None:
    if not MAIN.exists():
        print("    SKIP: report/main.tex not written yet")
        return
    defined = set(re.findall(r"\\newcommand\{\\([A-Za-z]+)\}", (REPORT / "numbers.tex").read_text()))
    problems = []
    for f in _prose_files():
        text = f.read_text()
        body = text if f != MAIN else text
        for line in hardcoded_numbers(body if f == MAIN else "\\begin{document}" + body + "\\end{document}"):
            problems.append(f"{f.relative_to(ROOT)}: {line[:140]}")
        used = set(re.findall(r"\\((?:N|Loc|Cpl|HQA|NoSHA|SWE|LLM|Hot|Idx|Orig|Leak|Budget)[A-Za-z]*)", text))
        undefined = sorted(u for u in used if u not in defined)
        if undefined:
            problems.append(f"{f.relative_to(ROOT)}: undefined number macros {undefined}")
    assert not problems, "hard-coded numbers in report prose:\n  " + "\n  ".join(problems)
    print(f"    prose files checked: {[str(p.relative_to(ROOT)) for p in _prose_files()]}; {len(defined)} macros defined")


def main() -> None:
    for t in (test_scanner_self_check, test_generated_files_fresh, test_report_prose):
        t()
        print(f"[PASS] {t.__name__}")
    print("[PASS] test_report_numbers")


if __name__ == "__main__":
    main()
