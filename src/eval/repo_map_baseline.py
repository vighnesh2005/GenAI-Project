"""Aider-style AST PageRank Repo-Map baseline for equal-budget comparison."""

from __future__ import annotations

import sqlite3
import time
from pathlib import Path
from typing import Dict, List, Optional

from src.config import INDEX_DIR
from src.indexer.ast_chunker import count_tokens
from src.indexer.git_indexer import tokenize_code
from src.retriever.asof import get_asof_index
from src.retriever.search import RetrievedChunk, SearchResponse


class RepoMapBaseline:
    """AST PageRank Repo-Map baseline: ranks AST skeletons by PageRank + query lexical match."""

    name = "repo_map_pagerank"

    def __init__(self, index_dir: Path = INDEX_DIR) -> None:
        self.index_dir = Path(index_dir)
        self.db_path = self.index_dir / "versionrag.sqlite"
        self._entries: List[Dict[str, object]] = []
        self._load()

    @staticmethod
    def _entry(r: tuple) -> Dict[str, object]:
        """r = (node_id, node_type, repo, path, symbol_name, content_hash, skeleton, pagerank, start, end, commit_sha, text)"""
        return {
            "symbol_id": r[0],
            "chunk_type": r[1],
            "repo": r[2],
            "path": r[3],
            "symbol_name": r[4],
            "content_hash": r[5],
            "skeleton": r[6],
            "pagerank": float(r[7] or 0.0),
            "start_line": int(r[8]),
            "end_line": int(r[9]),
            "commit_sha": r[10],
            "text": r[11],
            "token_set": set(tokenize_code(f"{r[3]} {r[4]} {r[6]} {r[11][:400]}")),
        }

    def _asof_entries(self, repo: Optional[str], as_of: str) -> List[Dict[str, object]]:
        """Repo-map over the C^ graph view: C^ symbols, C^ skeletons and PageRank, C^ chunk text."""
        view = get_asof_index(self.index_dir).view(str(repo), as_of)

        def build() -> List[Dict[str, object]]:
            nodes = view.graph()["nodes"]
            out = []
            for nid, (ntype, repo_n, path, sname, chash, skel, pr) in nodes.items():  # type: ignore[union-attr]
                rec = view.live.get(nid)
                if ntype not in ("function", "method", "class") or rec is None:
                    continue
                out.append(self._entry((nid, ntype, repo_n, path, sname, chash, skel, pr, rec["start_line"], rec["end_line"], rec["commit_sha"], rec["text"])))
            return out

        return view.cached("repo_map_entries", build)  # type: ignore[return-value]

    def _load(self) -> None:
        if not self.db_path.exists():
            return
        with sqlite3.connect(self.db_path) as conn:
            rows = conn.execute(
                """
                SELECT gn.node_id, gn.node_type, gn.repo, gn.path, gn.symbol_name,
                       gn.content_hash, gn.skeleton_text, gn.pagerank,
                       o.start_line, o.end_line, o.commit_sha, c.text
                FROM graph_nodes gn
                JOIN chunk_occurrences o ON gn.node_id = o.symbol_id AND o.is_head = 1
                JOIN chunks c ON o.content_hash = c.content_hash
                WHERE gn.node_type IN ('function', 'method', 'class')
                """
            ).fetchall()
        for r in rows:
            self._entries.append(self._entry(r))

    def search(self, query: str, budget: int = 2000, repo: Optional[str] = None, as_of: Optional[str] = None, **_) -> SearchResponse:
        t0 = time.perf_counter()
        q_set = set(tokenize_code(query))
        entries = self._entries if as_of is None else self._asof_entries(repo, as_of)
        scored = []
        for e in entries:
            if repo and e["repo"] != repo:
                continue
            overlap = len(q_set & e["token_set"]) / max(1, len(q_set))  # type: ignore[operator]
            score = 0.70 * overlap + 0.30 * float(e["pagerank"])
            scored.append((score, e))
        scored.sort(key=lambda x: x[0], reverse=True)

        items: List[RetrievedChunk] = []
        blocks: List[str] = []
        tokens_used = 0
        for idx, (score, e) in enumerate(scored[:60]):
            # Pack full body for top-3 matched symbols and compact AST skeletons for the rest
            body = str(e["text"]) if idx < 3 else f"# [RepoMap skeleton] {e['skeleton']}"
            header = f"### [{e['repo']}] {e['path']}:{e['start_line']}-{e['end_line']} | {e['symbol_name']} | pr={e['pagerank']:.3f}"
            block = f"{header}\n{body}"
            btok = count_tokens(block)
            if items and tokens_used + btok > budget:
                continue
            if not items and btok > budget:
                block = block[: max(120, int(len(block) * (budget / max(1, btok))))]
                btok = min(budget, count_tokens(block))
            tokens_used += btok
            blocks.append(block)
            items.append(
                RetrievedChunk(
                    repo=str(e["repo"]),
                    path=str(e["path"]),
                    symbol_id=str(e["symbol_id"]),
                    symbol_name=str(e["symbol_name"]),
                    chunk_type=str(e["chunk_type"]),
                    content_hash=str(e["content_hash"]),
                    commit_sha=str(e["commit_sha"]),
                    start_line=int(e["start_line"]),
                    end_line=int(e["end_line"]),
                    context_start_line=int(e["start_line"]),
                    context_end_line=int(e["end_line"]),
                    commit_message="",
                    author="",
                    date="",
                    prev_path="",
                    score=float(score),
                    text=body,
                    token_count=btok,
                    is_head=as_of is None,
                )
            )
            if tokens_used >= budget:
                break

        return SearchResponse(
            query=query,
            route="CURRENT",
            route_reason="baseline_repo_map_pagerank",
            budget=budget,
            tokens_used=tokens_used,
            latency_ms=round((time.perf_counter() - t0) * 1000.0, 2),
            items=items,
            context_text="\n\n".join(blocks),
        )
