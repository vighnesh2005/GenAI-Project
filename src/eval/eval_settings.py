"""Shared evaluation settings: leaky vs as-of, question subset, output location, sanity limits.

Localization and Coupling questions are derived from a commit C (the question text is C's message,
the ground truth is the set of functions C touched).

--setting leaky   original behaviour: systems search HEAD, which already contains C and later commits.
--setting asof    every system (baselines included) answers from the snapshot before C; see
                  src/retriever/asof.py. Every response is audited and a leak raises AsOfError.
--questions answerable   (primary) only questions whose ground-truth symbols all exist at C^, so both
                         settings are scored on identical questions.
--questions all          every question (the original 50); used for the appendix (leaky, all).
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Dict, List, Optional, Sequence

from src.config import RESULTS_DIR
from src.indexer.ast_chunker import count_tokens
from src.retriever.asof import AsOfError, audit_response, get_asof_index

SETTINGS = ("asof", "leaky")
QUESTION_SETS = ("answerable", "all")


def add_eval_args(parser: argparse.ArgumentParser, sections: Sequence[str]) -> None:
    parser.add_argument("--setting", choices=SETTINGS, default="asof", help="Localization/Coupling setting (default asof)")
    parser.add_argument("--questions", choices=QUESTION_SETS, default="answerable", help="Localization/Coupling question subset")
    parser.add_argument("--sections", nargs="+", choices=list(sections), default=list(sections), help="Parts of the eval to run")
    parser.add_argument("--limit", type=int, default=None, help="Use only the first N questions of each section (sanity runs)")
    parser.add_argument("--out-dir", type=Path, default=RESULTS_DIR, help="Where raw + summary files are written")


def result_suffix(setting: str, questions: str) -> str:
    """'' for the original configuration (leaky, all questions), else e.g. '_asof_answerable'."""
    return "" if (setting, questions) == ("leaky", "all") else f"_{setting}_{questions}"


def sections_tag(selected: Sequence[str], all_sections: Sequence[str]) -> str:
    return "" if list(selected) == list(all_sections) else "_" + "-".join(selected)


def prepare_commit_questions(
    rows: List[Dict[str, object]],
    index_dir: Path,
    setting: str,
    questions: str,
    limit: Optional[int] = None,
) -> List[Dict[str, object]]:
    """Annotate Localization/Coupling questions with C^ answerability and select the subset.

    Adds n_gt, n_gt_pre (GT symbols existing at C^), answerable_asof. In the as-of setting the
    coupling token-savings denominator (gt_full_files_tokens) is recomputed from the C^ files; the
    builder's HEAD-based value is kept as gt_full_files_tokens_head.
    """
    if setting not in SETTINGS or questions not in QUESTION_SETS:
        raise ValueError(f"bad setting/questions: {setting}/{questions}")
    asof_idx = get_asof_index(index_dir)
    out = []
    for q in rows:
        q2 = dict(q)
        n_gt, n_pre = asof_idx.gt_presence(str(q["repo"]), str(q["commit_sha"]), q["gt_symbol_ids"])  # type: ignore[arg-type]
        q2.update({"n_gt": n_gt, "n_gt_pre": n_pre, "answerable_asof": n_pre == n_gt, "setting": setting})
        if setting == "asof" and "gt_full_files_tokens" in q:
            view = asof_idx.view(str(q["repo"]), str(q["commit_sha"]))
            q2["gt_full_files_tokens_head"] = q["gt_full_files_tokens"]
            q2["gt_full_files_tokens"] = sum(
                count_tokens(t) for t in (view.parent_file_text(str(p)) for p in q["gt_paths"]) if t is not None  # type: ignore[union-attr]
            )
        if questions == "answerable" and not q2["answerable_asof"]:
            continue
        out.append(q2)
    return out[:limit] if limit else out


def as_of_commit(q: Dict[str, object], setting: str) -> Optional[str]:
    return str(q["commit_sha"]) if setting == "asof" else None


def audited(resp: Dict[str, object], q: Dict[str, object], setting: str, index_dir: Path, system: str) -> Dict[str, object]:
    """In the as-of setting, raise if a response contains anything from commit C or later."""
    if setting == "asof":
        view = get_asof_index(index_dir).view(str(q["repo"]), str(q["commit_sha"]))
        problems = audit_response(view, resp)
        if problems:
            raise AsOfError(f"LEAK {system} on {q['qid']}: " + "; ".join(problems[:5]))
    return resp
