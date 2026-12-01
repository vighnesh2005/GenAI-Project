"""Baseline retrievers evaluated under the same token budgets as ChronoGraphRAG."""

from __future__ import annotations

import re
import sqlite3
import time
from pathlib import Path
from typing import Dict, List, Optional

from src.config import INDEX_DIR
from src.indexer.ast_chunker import chunk_python_sliding_window, count_tokens
from src.indexer.git_indexer import tokenize_code
from src.retriever.asof import get_asof_index
from src.retriever.search import RetrievedChunk, SearchResponse


class FullFileGrepBaseline:
    """Baseline 1: Grep/filename match over HEAD Python files, reading whole files up to budget B."""

    name = "full_file_grep"

    def __init__(self, index_dir: Path = INDEX_DIR) -> None:
        self.index_dir = Path(index_dir)
        self.db_path = self.index_dir / "versionrag.sqlite"
        self._files: List[Dict[str, object]] = []
        self._load_head_files()

    @staticmethod
    def _file_entry(repo: str, rel_path: str, text: str, sha: str) -> Dict[str, object]:
        return {
            "repo": repo,
            "path": rel_path,
            "head_sha": sha,
            "text": text,
            "token_set": set(tokenize_code(f"{rel_path} {text}")),
            "token_count": count_tokens(text),
            "lines": len(text.splitlines()),
        }

    def _asof_files(self, repo: Optional[str], as_of: str) -> List[Dict[str, object]]:
        """Files of the snapshot before commit `as_of`, read at C^ (never HEAD)."""
        view = get_asof_index(self.index_dir).view(str(repo), as_of)
        return view.cached(  # type: ignore[return-value]
            "full_file_entries",
            lambda: [self._file_entry(view.repo, p, t, view.parent_sha) for p, t in view.parent_files()],
        )

    def _load_head_files(self) -> None:
        with sqlite3.connect(self.db_path) as conn:
            repo_paths = dict(conn.execute("SELECT repo, repo_path FROM repos").fetchall())
            head_shas = dict(conn.execute("SELECT repo, head_sha FROM repos").fetchall())
            rows = conn.execute(
                """
                SELECT DISTINCT o.repo, o.path, r.head_sha
                FROM chunk_occurrences o
                JOIN repos r ON o.repo = r.repo
                WHERE o.is_head = 1
                ORDER BY o.repo, o.path
                """
            ).fetchall()

        for repo, rel_path, head_sha in rows:
            fpath = Path(repo_paths[repo]) / rel_path
            if not fpath.exists():
                continue
            text = fpath.read_text(encoding="utf-8", errors="replace")
            self._files.append(self._file_entry(repo, rel_path, text, head_shas.get(repo, head_sha)))

    def search(self, query: str, budget: int = 2000, repo: Optional[str] = None, as_of: Optional[str] = None, **_) -> SearchResponse:
        t0 = time.perf_counter()
        q_tokens = tokenize_code(query)
        q_set = set(q_tokens)
        files = self._files if as_of is None else self._asof_files(repo, as_of)

        scored = []
        for f in files:
            if repo and f["repo"] != repo:
                continue
            path_low = str(f["path"]).lower()
            hits = len(q_set & f["token_set"])  # type: ignore[operator]
            path_bonus = sum(2 for qt in q_set if len(qt) > 2 and qt in path_low)
            score = hits + path_bonus
            if score > 0:
                scored.append((score, f))
        scored.sort(key=lambda x: x[0], reverse=True)

        items: List[RetrievedChunk] = []
        blocks: List[str] = []
        tokens_used = 0
        for score, f in scored[:15]:
            header = f"### [{f['repo']}] {f['path']}:1-{f['lines']} | FULL_FILE | commit={str(f['head_sha'])[:8]}"
            block = f"{header}\n{f['text']}"
            btok = count_tokens(block)
            if items and tokens_used + btok > budget:
                continue
            if not items and btok > budget:
                ratio = max(0.05, (budget - 40) / max(1, btok))
                char_cap = max(120, int(len(block) * ratio))
                block = block[:char_cap] + "\n... [truncated]"
                btok = min(budget, count_tokens(block))
            tokens_used += btok
            blocks.append(block)
            items.append(
                RetrievedChunk(
                    repo=str(f["repo"]),
                    path=str(f["path"]),
                    symbol_id=f"{f['repo']}::{f['path']}::<full_file>",
                    symbol_name="<full_file>",
                    chunk_type="file",
                    content_hash="",
                    commit_sha=str(f["head_sha"]),
                    start_line=1,
                    end_line=int(f["lines"]),
                    context_start_line=1,
                    context_end_line=int(f["lines"]),
                    commit_message="",
                    author="",
                    date="",
                    prev_path="",
                    score=float(score),
                    text=str(f["text"]),
                    token_count=btok,
                    is_head=as_of is None,
                )
            )
            if tokens_used >= budget:
                break

        return SearchResponse(
            query=query,
            route="CURRENT",
            route_reason="baseline_full_file",
            budget=budget,
            tokens_used=tokens_used,
            latency_ms=round((time.perf_counter() - t0) * 1000.0, 2),
            items=items,
            context_text="\n\n".join(blocks),
        )


class GrepSlidingWindowBaseline:
    """Baseline 2: Grep / keyword match over HEAD sliding-line-window chunks (no AST)."""

    name = "grep_sliding_window"

    def __init__(self, index_dir: Path = INDEX_DIR) -> None:
        self.index_dir = Path(index_dir)
        self.db_path = self.index_dir / "versionrag.sqlite"
        self._windows: List[Dict[str, object]] = []
        self._load_windows()

    @staticmethod
    def _windows_for_file(repo: str, rel_path: str, src: str, sha: str) -> List[Dict[str, object]]:
        return [
            {
                "repo": repo,
                "path": rel_path,
                "head_sha": sha,
                "start_line": ch.start_line,
                "end_line": ch.end_line,
                "text": ch.text,
                "content_hash": ch.content_hash,
                "token_set": set(tokenize_code(f"{rel_path} {ch.text}")),
            }
            for ch in chunk_python_sliding_window(repo, rel_path, src, window_lines=40, stride_lines=20)
        ]

    def _asof_windows(self, repo: Optional[str], as_of: str) -> List[Dict[str, object]]:
        view = get_asof_index(self.index_dir).view(str(repo), as_of)
        return view.cached(  # type: ignore[return-value]
            "window_entries",
            lambda: [w for p, t in view.parent_files() for w in self._windows_for_file(view.repo, p, t, view.parent_sha)],
        )

    def _load_windows(self) -> None:
        with sqlite3.connect(self.db_path) as conn:
            repo_paths = dict(conn.execute("SELECT repo, repo_path FROM repos").fetchall())
            head_shas = dict(conn.execute("SELECT repo, head_sha FROM repos").fetchall())
            rows = conn.execute(
                "SELECT DISTINCT repo, path FROM chunk_occurrences WHERE is_head = 1"
            ).fetchall()

        for repo, rel_path in rows:
            fpath = Path(repo_paths[repo]) / rel_path
            if not fpath.exists():
                continue
            src = fpath.read_text(encoding="utf-8", errors="replace")
            self._windows.extend(self._windows_for_file(repo, rel_path, src, head_shas.get(repo, "")))

    def search(self, query: str, budget: int = 2000, repo: Optional[str] = None, as_of: Optional[str] = None, **_) -> SearchResponse:
        t0 = time.perf_counter()
        q_set = set(tokenize_code(query))
        windows = self._windows if as_of is None else self._asof_windows(repo, as_of)
        scored = []
        for w in windows:
            if repo and w["repo"] != repo:
                continue
            hits = len(q_set & w["token_set"])  # type: ignore[operator]
            if hits > 0:
                scored.append((hits, w))
        scored.sort(key=lambda x: x[0], reverse=True)

        items: List[RetrievedChunk] = []
        blocks: List[str] = []
        tokens_used = 0
        for score, w in scored[:30]:
            header = f"### [{w['repo']}] {w['path']}:{w['start_line']}-{w['end_line']} | WINDOW | commit={str(w['head_sha'])[:8]}"
            block = f"{header}\n{w['text']}"
            btok = count_tokens(block)
            if items and tokens_used + btok > budget:
                continue
            if not items and btok > budget:
                ratio = max(0.1, (budget - 40) / max(1, btok))
                block = block[: max(120, int(len(block) * ratio))] + "\n... [truncated]"
                btok = min(budget, count_tokens(block))
            tokens_used += btok
            blocks.append(block)
            items.append(
                RetrievedChunk(
                    repo=str(w["repo"]),
                    path=str(w["path"]),
                    symbol_id=f"{w['repo']}::{w['path']}::<window>",
                    symbol_name=f"<window:{w['start_line']}-{w['end_line']}>",
                    chunk_type="window",
                    content_hash=str(w["content_hash"]),
                    commit_sha=str(w["head_sha"]),
                    start_line=int(w["start_line"]),
                    end_line=int(w["end_line"]),
                    context_start_line=int(w["start_line"]),
                    context_end_line=int(w["end_line"]),
                    commit_message="",
                    author="",
                    date="",
                    prev_path="",
                    score=float(score),
                    text=str(w["text"]),
                    token_count=btok,
                    is_head=as_of is None,
                )
            )
            if tokens_used >= budget:
                break

        return SearchResponse(
            query=query,
            route="CURRENT",
            route_reason="baseline_grep_window",
            budget=budget,
            tokens_used=tokens_used,
            latency_ms=round((time.perf_counter() - t0) * 1000.0, 2),
            items=items,
            context_text="\n\n".join(blocks),
        )
