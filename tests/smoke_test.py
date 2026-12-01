"""End-to-end smoke test for search and the ChronoGraphRAG 6-tool MCP server."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from src.config import DATA_DIR, INDEX_DIR, ensure_dirs
from src.graph.graph_retriever import ChronoGraphRetriever
from src.indexer.cli import DEFAULT_REPOS, clone_repo
from src.indexer.git_indexer import VersionRAGIndexer
from src.retriever.search import search


# The smoke test owns these directories and never reads or writes data/index or data/repos,
# so running it before (or after) the full pipeline cannot contaminate the real index.
SMOKE_INDEX_DIR = DATA_DIR / "smoke_index"
SMOKE_REPOS_DIR = DATA_DIR / "smoke_repos"


def _fingerprint(d: Path) -> dict:
    return {p.name: (p.stat().st_size, p.stat().st_mtime_ns) for p in sorted(d.glob("*")) if p.is_file()} if d.exists() else {}


def main() -> None:
    ensure_dirs()
    real_before = _fingerprint(INDEX_DIR)
    if not (SMOKE_INDEX_DIR / "versionrag.sqlite").exists():
        print(f"[Setup] Building quick click demo index (30 commits) in {SMOKE_INDEX_DIR} ...")
        repo_path = clone_repo("click", DEFAULT_REPOS["click"], SMOKE_REPOS_DIR, depth=80)
        idx = VersionRAGIndexer(index_dir=SMOKE_INDEX_DIR)
        idx.index_repo("click", repo_path, commit_limit=30)
        idx.build_vectors_and_bm25()

    queries = [
        "How does click.option parse multiple arguments?",
        "What did echo look like in earlier commits?",
        "What changed in Command.parse_args between versions?",
    ]
    for q in queries:
        res = search(q, budget=1200, index_dir=SMOKE_INDEX_DIR)
        assert res["tokens_used"] <= 1200
        assert len(res["items"]) > 0
        top = res["items"][0]
        print(
            f"[VersionRAG:{res['route']}] tokens={res['tokens_used']}/1200 "
            f"top={top['path']}:{top['context_start_line']}-{top['context_end_line']} sym={top['symbol_name']}"
        )

    cg = ChronoGraphRetriever(index_dir=SMOKE_INDEX_DIR)
    r1 = cg.search("How does Command.parse_args work?", budget=1200, repo="click")
    r2 = cg.search("How does Command.parse_args work?", budget=1200, repo="click")
    assert "cache_hit" in r2.route_reason, f"Expected cache hit, got {r2.route_reason}"
    print(f"[ChronoGraphRAG Cache OK] cold={r1.latency_ms}ms warm={r2.latency_ms}ms")

    # Verify MCP initialize, notification handling, and all 6 MCP tools over stdio
    reqs = [
        {"jsonrpc": "2.0", "id": 0, "method": "initialize"},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "repo_outline", "arguments": {"repo": "click", "budget": 500}}},
        {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "search", "arguments": {"query": "What changed in Command.parse_args?", "budget": 800}}},
        {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "graph_neighborhood", "arguments": {"symbol_id": "click::src/click/core.py::Command.parse_args", "budget": 800}}},
        {"jsonrpc": "2.0", "id": 5, "method": "tools/call", "params": {"name": "impact_analysis", "arguments": {"symbol_id": "click::src/click/core.py::Command.parse_args", "budget": 800}}},
        {"jsonrpc": "2.0", "id": 6, "method": "tools/call", "params": {"name": "symbol_history", "arguments": {"symbol_id": "click::src/click/core.py::Command.parse_args", "budget": 800}}},
        {"jsonrpc": "2.0", "id": 7, "method": "tools/call", "params": {"name": "session_stats", "arguments": {}}},
    ]
    proc = subprocess.run(
        [sys.executable, "-m", "src.retriever.mcp_server", "--mcp", "--index-dir", str(SMOKE_INDEX_DIR)],
        input="\n".join(json.dumps(r) for r in reqs) + "\n",
        capture_output=True,
        text=True,
        check=True,
    )
    lines = [json.loads(ln) for ln in proc.stdout.strip().splitlines()]
    assert len(lines) == 8, f"Expected 8 responses (ignoring notification), got {len(lines)}"
    assert all("error" not in ln and "result" in ln for ln in lines), f"Unexpected MCP error: {lines}"
    assert len(lines[1]["result"]["tools"]) == 6
    print("[MCP 6-Tool Suite OK] tools=", [t["name"] for t in lines[1]["result"]["tools"]])

    assert _fingerprint(INDEX_DIR) == real_before, f"smoke test modified {INDEX_DIR}"
    print(f"[Isolation OK] {INDEX_DIR} untouched; smoke index lives in {SMOKE_INDEX_DIR}")


if __name__ == "__main__":
    main()
