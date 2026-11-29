"""Per-question raw result files and summaries computed from them.

Every evaluation writes one JSON row per (question, system, budget) to a *_raw.jsonl file, then
builds its summary by reading that file back, so any number in a summary can be recomputed (or
re-sliced, e.g. by answerability) from the raw file alone.
"""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path
from typing import Dict, Iterable, List, Sequence

from src.eval.run_experiments import bootstrap_ci


class RawWriter:
    """Append rows to a raw jsonl file (truncated on open), flushing each row."""

    def __init__(self, path: Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._fh = self.path.open("w", encoding="utf-8")
        self.count = 0

    def write(self, row: Dict[str, object]) -> Dict[str, object]:
        self._fh.write(json.dumps(row, ensure_ascii=False) + "\n")
        self._fh.flush()
        self.count += 1
        return row

    def close(self) -> None:
        self._fh.close()

    def __enter__(self) -> "RawWriter":
        return self

    def __exit__(self, *exc) -> None:
        self.close()


def read_raw(path: Path) -> List[Dict[str, object]]:
    with Path(path).open("r", encoding="utf-8") as f:
        return [json.loads(ln) for ln in f if ln.strip()]


def ci_block(rows: Sequence[Dict[str, object]], metrics: Iterable[str]) -> Dict[str, object]:
    """{'n': len(rows), metric: bootstrap_ci(...)} for each metric."""
    out: Dict[str, object] = {"n": len(rows)}
    for m in metrics:
        out[m] = bootstrap_ci([float(r[m]) for r in rows])  # type: ignore[arg-type]
    return out


def summarize_by_system_budget(rows: Sequence[Dict[str, object]], metrics: Sequence[str]) -> Dict[str, Dict[str, object]]:
    """{system: {str(budget): ci_block}} preserving first-seen system/budget order."""
    grouped: Dict[str, Dict[str, List[Dict[str, object]]]] = defaultdict(lambda: defaultdict(list))
    for r in rows:
        grouped[str(r["system"])][str(r["budget"])].append(r)
    return {s: {b: ci_block(rs, metrics) for b, rs in by_b.items()} for s, by_b in grouped.items()}
