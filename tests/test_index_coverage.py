"""Indexer base-snapshot regression tests.

1. Synthetic: files in sub-directories that exist at the window's first commit but are never touched
   inside the window must still be indexed, with lineage starting at that first commit.
2. Real index (skipped if data/index is absent): for every repo, the .py files indexed at HEAD equal
   the .py files in `git ls-tree -r <head>` that pass the indexer's own filter
   (VersionRAGIndexer.is_indexable_path: .py, not vendored, not a test file) and are non-empty
   (empty files produce no chunk by design).

Run: python -m tests.test_index_coverage
"""

from __future__ import annotations

import sqlite3
import subprocess
import tempfile
from pathlib import Path

from src.config import INDEX_DIR
from src.indexer.git_indexer import GitBatchReader, VersionRAGIndexer


def _git(cwd: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True, check=True).stdout.strip()


def test_base_snapshot_includes_nested_untouched_files() -> None:
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        repo = root / "r"
        (repo / "pkg" / "sub").mkdir(parents=True)
        _git(repo, "init", "-q", "-b", "main")
        _git(repo, "config", "user.email", "t@example.invalid")
        _git(repo, "config", "user.name", "t")
        (repo / "pkg" / "a.py").write_text("def a():\n    return 1\n")
        (repo / "pkg" / "sub" / "untouched.py").write_text("def never_changed():\n    return 2\n")
        (repo / "top.py").write_text("def top():\n    return 3\n")
        _git(repo, "add", "-A")
        _git(repo, "commit", "-q", "-m", "c0 base")
        base = _git(repo, "rev-parse", "HEAD")
        (repo / "pkg" / "a.py").write_text("def a():\n    return 10\n")
        _git(repo, "commit", "-qam", "c1 change a")

        idx = VersionRAGIndexer(index_dir=root / "index")
        idx.index_repo("r", repo, commit_limit=10)
        with sqlite3.connect(root / "index" / "versionrag.sqlite") as conn:
            head_files = {p for (p,) in conn.execute("SELECT DISTINCT path FROM chunk_occurrences WHERE is_head = 1")}
            base_syms = {s for (s,) in conn.execute("SELECT symbol_id FROM lineage WHERE first_commit = ?", (base,))}
        assert head_files == {"pkg/a.py", "pkg/sub/untouched.py", "top.py"}, head_files
        assert "r::pkg/sub/untouched.py::never_changed" in base_syms, "nested untouched file must start at the base commit"
        assert "r::pkg/a.py::a" in base_syms


def test_real_index_head_coverage() -> None:
    db = INDEX_DIR / "versionrag.sqlite"
    if not db.exists():
        print("    (skipped: no data/index)")
        return
    with sqlite3.connect(db) as conn:
        repos = conn.execute("SELECT repo, repo_path, head_sha FROM repos").fetchall()
        for repo, path, head in repos:
            listed = _git(Path(path), "ls-tree", "-r", "--name-only", head).splitlines()
            reader = GitBatchReader(Path(path))
            try:
                expected = {
                    p for p in listed
                    if VersionRAGIndexer.is_indexable_path(p) and (reader.read_file(head, p) or "").strip()
                }
            finally:
                reader.close()
            indexed = {p for (p,) in conn.execute("SELECT DISTINCT path FROM chunk_occurrences WHERE repo = ? AND is_head = 1", (repo,))}
            assert indexed == expected, f"{repo}: missing {sorted(expected - indexed)[:5]} extra {sorted(indexed - expected)[:5]}"
            print(f"    {repo}: {len(indexed)} .py files indexed at HEAD == git ls-tree ({len(listed)} paths listed)")


def main() -> None:
    for t in (test_base_snapshot_includes_nested_untouched_files, test_real_index_head_coverage):
        t()
        print(f"[PASS] {t.__name__}")
    print("[PASS] test_index_coverage: 2 tests")


if __name__ == "__main__":
    main()
