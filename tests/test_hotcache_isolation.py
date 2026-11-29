"""Step 0b: the hot-cache benchmark must never mutate data/index.

HotChunkCache writes chunk_access_stats (and DualStateManager working-tree tables) into the
versionrag.sqlite it is given, so run_chronograph_eval runs that section on scratch_index_copy() and
compares index_fingerprint() before/after. This test proves the copy isolates writes.

Run: python -m tests.test_hotcache_isolation
"""

from __future__ import annotations

import sqlite3
import tempfile
from pathlib import Path

from src.eval.run_chronograph_eval import index_fingerprint, scratch_index_copy
from src.graph.dual_state import DualStateManager
from src.graph.hot_cache import HotChunkCache


def test_writes_go_to_copy_only() -> None:
    with tempfile.TemporaryDirectory() as td:
        src = Path(td) / "index"
        src.mkdir()
        with sqlite3.connect(src / "versionrag.sqlite") as conn:
            conn.execute("CREATE TABLE repos (repo TEXT, repo_path TEXT)")
        (src / "faiss.index").write_bytes(b"\x00" * 64)
        before = index_fingerprint(src)
        copy = scratch_index_copy(src, Path(td) / "copy")
        assert (copy / "faiss.index").is_symlink() and not (copy / "versionrag.sqlite").is_symlink()
        cache = HotChunkCache(copy / "versionrag.sqlite")
        cache.get_chunk("abc")
        cache.put_chunk("abc", {"content_hash": "abc", "symbol_name": "f", "text": "x", "token_count": 1})
        cache.get_chunk("abc")
        cache.flush_stats()
        DualStateManager(copy / "versionrag.sqlite")
        with sqlite3.connect(copy / "versionrag.sqlite") as conn:
            tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        assert "chunk_access_stats" in tables, "the copy should receive the cache's writes"
        assert index_fingerprint(src) == before, "source index must be byte-identical"
        with sqlite3.connect(src / "versionrag.sqlite") as conn:
            src_tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        assert src_tables == {"repos"}


def main() -> None:
    test_writes_go_to_copy_only()
    print("[PASS] test_writes_go_to_copy_only")
    print("[PASS] test_hotcache_isolation")


if __name__ == "__main__":
    main()
