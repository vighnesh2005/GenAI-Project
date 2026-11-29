"""As-of (leakage-free) evaluation views over an existing VersionRAG / ChronoGraphRAG index.

A question derived from commit C (Localization, Coupling) must be answered only from what existed
*before* C. `AsOfIndex(index_dir).view(repo, C)` returns an `AsOfView` computed at query time from
the stored index (nothing is rebuilt or written):

* snapshot   - the code at C^ (the previous commit in the indexed first-parent window): for every
               symbol, the lineage version alive at C^ (first_commit < C <= last_commit), with the
               chunk text and line range recorded when that version was introduced.
* lineage    - only rows whose first_commit is strictly earlier than C (so C's own message and any
               later message are never retrievable).
* corpus     - the ranking corpus mirrors the leaky setting: leaky ranks over *all* indexed chunk
               versions and then keeps HEAD chunks; as-of ranks over the chunk versions visible before
               C (this repo; other repos unchanged) and then keeps C^ chunks. BM25 IDF / avgdl are
               recomputed on that corpus; dense scores are exact inner products restricted to it.
* graph      - the 4D graph recomputed (`compute_graph`) with this repo's C^ snapshot: CONTAINS from
               C^ symbols, CALLS / IMPORTS / INHERITS parsed from C^ file text, CO_CHANGED_WITH /
               EVOLVES_TO / RENAMED_FROM from lineage rows strictly before C, PageRank over the same
               5-repo node set as the stored graph so its normalisation matches the leaky setting.
* files      - full-file / sliding-window baselines read C^ blobs (`git cat-file`), not HEAD.

`audit_response()` checks a response against the view; evaluation runs call it on every as-of
response and raise on any item, edge-derived item or commit message from C or later.
"""

from __future__ import annotations

import math
import sqlite3
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Dict, Iterable, List, Optional, Sequence, Set, Tuple

import numpy as np

from src.indexer.git_indexer import GitBatchReader, tokenize_code

# A future commit message shorter than this is not used for the leak audit (too likely to occur
# by coincidence in code, e.g. "fix typo").
MIN_AUDIT_MSG_LEN = 20


class AsOfError(RuntimeError):
    """Raised when an as-of view cannot be built or a response leaks post-cutoff content."""


@dataclass
class _Occ:
    rowid: int
    repo: str
    path: str
    symbol_id: str
    symbol_name: str
    chunk_type: str
    content_hash: str
    commit_sha: str
    start_line: int
    end_line: int
    is_head: int
    order: Optional[int]  # None when commit_sha is not a row of `commits` (e.g. a HEAD with no .py change)


class AsOfIndex:
    """Loads index metadata once and serves cached AsOfView objects per (repo, commit)."""

    def __init__(self, index_dir: Path) -> None:
        self.index_dir = Path(index_dir)
        self.db_path = self.index_dir / "versionrag.sqlite"
        if not self.db_path.exists():
            raise AsOfError(f"No index at {self.db_path}")
        with sqlite3.connect(self.db_path) as conn:
            self.repo_paths: Dict[str, str] = dict(conn.execute("SELECT repo, repo_path FROM repos").fetchall())
            self.head_sha: Dict[str, str] = dict(conn.execute("SELECT repo, head_sha FROM repos").fetchall())
            self.order: Dict[Tuple[str, str], int] = {}
            self.sha_at: Dict[Tuple[str, int], str] = {}
            self.commit_meta: Dict[Tuple[str, str], Tuple[str, str, str]] = {}
            for repo, sha, order, author, date, msg in conn.execute(
                "SELECT repo, commit_sha, commit_order, author, authored_date, message FROM commits"
            ):
                self.order[(repo, sha)] = int(order)
                self.sha_at[(repo, int(order))] = sha
                self.commit_meta[(repo, sha)] = (str(msg), str(author), str(date))
            self.chunks: Dict[str, Tuple[str, str, str, str, str, int]] = {
                r[0]: (r[1], r[2], r[3], r[4], r[5], int(r[6]))
                for r in conn.execute(
                    "SELECT content_hash, chunk_type, symbol_name, signature, docstring, text, token_count FROM chunks"
                )
            }
            self.occs: List[_Occ] = []
            for row in conn.execute(
                """SELECT id, repo, path, symbol_id, symbol_name, chunk_type, content_hash, commit_sha,
                          start_line, end_line, is_head FROM chunk_occurrences ORDER BY id"""
            ):
                self.occs.append(_Occ(*row[:11], order=self.order.get((row[1], row[7]))))
            # lineage: id, repo, symbol_id, canonical_path, symbol_name, content_hash, first, last, prev_path
            self.lineage = conn.execute(
                """SELECT id, repo, symbol_id, canonical_path, symbol_name, content_hash, first_commit,
                          last_commit, prev_path FROM lineage ORDER BY id"""
            ).fetchall()
            tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            self.has_graph = {"graph_nodes", "graph_edges"} <= tables

        self.occ_by_version: Dict[Tuple[str, str, str, str], _Occ] = {}
        for o in self.occs:
            self.occ_by_version.setdefault((o.repo, o.symbol_id, o.content_hash, o.commit_sha), o)

        self._views: Dict[Tuple[str, str], "AsOfView"] = {}
        self._readers: Dict[str, GitBatchReader] = {}
        self._blob_cache: Dict[Tuple[str, str, str], Optional[str]] = {}
        self._doc_cache: Dict[Tuple[str, str], Counter] = {}
        self._dense_matrix: Optional[np.ndarray] = None
        self._dense_hashes: Optional[List[str]] = None

    # ------------------------------------------------------------------ helpers
    def commit_order(self, repo: str, sha: str) -> int:
        if (repo, sha) not in self.order:
            raise AsOfError(f"Commit {sha} of {repo} is not in the indexed window")
        return self.order[(repo, sha)]

    def read_blob(self, repo: str, sha: str, path: str) -> Optional[str]:
        key = (repo, sha, path)
        if key not in self._blob_cache:
            reader = self._readers.get(repo)
            if reader is None:
                reader = self._readers[repo] = GitBatchReader(Path(self.repo_paths[repo]))
            self._blob_cache[key] = reader.read_file(sha, path)
        return self._blob_cache[key]

    def bm25_doc(self, content_hash: str, path: str) -> Counter:
        """Term frequencies for a chunk, tokenized exactly as the indexer builds its BM25 corpus."""
        key = (content_hash, path)
        doc = self._doc_cache.get(key)
        if doc is None:
            _, sym, _, doc_str, txt, _ = self.chunks[content_hash]
            doc = Counter(tokenize_code(f"{path} {sym} {doc_str} {txt}"))
            self._doc_cache[key] = doc
        return doc

    def dense_matrix(self) -> Tuple[np.ndarray, List[str]]:
        if self._dense_matrix is None:
            import faiss
            import json

            index = faiss.read_index(str(self.index_dir / "faiss.index"))
            self._dense_matrix = index.reconstruct_n(0, index.ntotal)
            self._dense_hashes = json.loads((self.index_dir / "faiss_hashes.json").read_text(encoding="utf-8"))
        return self._dense_matrix, self._dense_hashes  # type: ignore[return-value]

    def view(self, repo: str, commit_sha: str) -> "AsOfView":
        key = (repo, commit_sha)
        v = self._views.get(key)
        if v is None:
            v = self._views[key] = AsOfView(self, repo, commit_sha)
        return v

    def gt_presence(self, repo: str, commit_sha: str, gt_symbol_ids: Iterable[str]) -> Tuple[int, int]:
        """(number of GT symbols, number that exist in the C^ snapshot)."""
        live = self.view(repo, commit_sha).live
        gt = list(gt_symbol_ids)
        return len(gt), sum(1 for s in gt if s in live)


class AsOfView:
    """Everything a system may see for a question derived from commit `commit_sha` of `repo`."""

    def __init__(self, idx: AsOfIndex, repo: str, commit_sha: str) -> None:
        self.idx = idx
        self.repo = repo
        self.commit_sha = commit_sha
        self.cutoff = idx.commit_order(repo, commit_sha)
        if self.cutoff == 0:
            raise AsOfError(f"{repo}@{commit_sha[:8]} is the first indexed commit: no parent snapshot")
        self.parent_sha = idx.sha_at[(repo, self.cutoff - 1)]
        self.key = ("asof", repo, commit_sha)
        self.visible_commits: Set[str] = {s for (r, s), o in idx.order.items() if r == repo and o < self.cutoff}

        # ---- lineage visible before C, and the snapshot alive at C^
        self.visible_versions: Set[Tuple[str, str]] = set()
        live_rows: Dict[str, Tuple] = {}
        for lid, r, sid, cpath, sname, chash, first, last, prev in idx.lineage:
            if r != repo:
                continue
            fo = idx.order.get((r, first))
            if fo is None or fo >= self.cutoff:
                continue
            self.visible_versions.add((sid, chash))
            lo = idx.order.get((r, last))
            if lo is not None and self.cutoff <= lo:
                prior = live_rows.get(sid)
                if prior is None or fo > prior[0]:
                    live_rows[sid] = (fo, lid, sid, cpath, sname, chash, first, prev)

        self.live: Dict[str, Dict[str, object]] = {}
        for fo, lid, sid, cpath, sname, chash, first, prev in live_rows.values():
            occ = idx.occ_by_version.get((repo, sid, chash, first))
            ctype, _, _, _, text, tok = idx.chunks[chash]
            msg, author, date = idx.commit_meta[(repo, first)]
            self.live[sid] = {
                "content_hash": chash,
                "chunk_type": ctype,
                "symbol_name": sname,
                "text": text,
                "token_count": tok,
                "repo": repo,
                "path": cpath,
                "symbol_id": sid,
                "commit_sha": first,
                "start_line": occ.start_line if occ else 1,
                "end_line": occ.end_line if occ else 1,
                "is_head": False,
                "commit_message": msg,
                "author": author,
                "date": date,
                "prev_path": "",
                "_order": fo,
                "_rowid": occ.rowid if occ else 10**12 + lid,
            }
        # One record per hash, latest version first (mirrors ORDER BY is_head DESC, commit_order DESC).
        self.live_by_hash: Dict[str, Dict[str, object]] = {}
        for rec in sorted(self.live.values(), key=lambda r: (-int(r["_order"]), int(r["_rowid"]))):
            self.live_by_hash.setdefault(str(rec["content_hash"]), rec)
        other_head = {o.content_hash for o in idx.occs if o.is_head and o.repo != repo}
        self.headlike_hashes: Set[str] = set(self.live_by_hash) | other_head

        # ---- commit messages from C onward (for the leak audit)
        earlier_msgs = {idx.commit_meta[(repo, s)][0] for s in self.visible_commits}
        self.future_messages: List[str] = sorted(
            {
                m
                for (r, s), o in idx.order.items()
                if r == repo and o >= self.cutoff
                for m in [idx.commit_meta[(r, s)][0].strip()]
                if len(m) >= MIN_AUDIT_MSG_LEN and m not in earlier_msgs
            }
        )
        self.question_message = idx.commit_meta[(repo, commit_sha)][0]

        # ---- ranking corpus: chunk versions visible before C (other repos unchanged)
        vis_path: Dict[str, str] = {}
        for o in idx.occs:
            visible = o.repo != repo or (not o.is_head and o.order is not None and o.order < self.cutoff)
            # BM25 docs use MAX(path) over occurrences, as in VersionRAGIndexer.build_vectors_and_bm25
            if visible and (o.content_hash not in vis_path or o.path > vis_path[o.content_hash]):
                vis_path[o.content_hash] = o.path
        self.corpus_paths = vis_path
        self._bm25: Optional[Tuple[List[str], List[Counter], np.ndarray, float, Dict[str, float], float]] = None
        self._dense_mask: Optional[np.ndarray] = None
        self._graph: Optional[Dict[str, object]] = None
        self._cache: Dict[str, object] = {}

    # ------------------------------------------------------------------ ranking
    def dense_rank(self, qvec: np.ndarray, top_k: int) -> List[Tuple[str, float]]:
        mat, hashes = self.idx.dense_matrix()
        if self._dense_mask is None:
            self._dense_mask = np.array([h in self.corpus_paths for h in hashes], dtype=bool)
        cand = np.nonzero(self._dense_mask)[0]
        if cand.size == 0:
            return []
        scores = mat[cand] @ np.asarray(qvec, dtype=np.float32).reshape(-1)
        k = min(top_k, cand.size)
        top = np.argsort(-scores, kind="stable")[:k]
        return [(hashes[int(cand[i])], float(scores[i])) for i in top]

    def _bm25_state(self):
        if self._bm25 is None:
            hashes = sorted(self.corpus_paths)
            docs = [self.idx.bm25_doc(h, self.corpus_paths[h]) for h in hashes]
            doc_len = np.array([sum(d.values()) for d in docs], dtype=np.float64)
            n = len(docs)
            avgdl = float(doc_len.sum() / n) if n else 0.0
            nd: Counter = Counter()
            for d in docs:
                nd.update(d.keys())
            # Same IDF as rank_bm25.BM25Okapi (epsilon floor for negative IDF).
            idf: Dict[str, float] = {}
            idf_sum = 0.0
            negative = []
            for word, freq in nd.items():
                val = math.log(n - freq + 0.5) - math.log(freq + 0.5)
                idf[word] = val
                idf_sum += val
                if val < 0:
                    negative.append(word)
            avg_idf = idf_sum / len(idf) if idf else 0.0
            for word in negative:
                idf[word] = 0.25 * avg_idf
            self._bm25 = (hashes, docs, doc_len, avgdl, idf, avg_idf)
        return self._bm25

    def bm25_scores(self, tokens: Sequence[str]) -> Tuple[List[str], np.ndarray]:
        """BM25Okapi(k1=1.5, b=0.75, epsilon=0.25) scores over the as-of corpus (rank_bm25 formula)."""
        hashes, docs, doc_len, avgdl, idf, _ = self._bm25_state()
        k1, b = 1.5, 0.75
        score = np.zeros(len(docs))
        for q in tokens:
            q_freq = np.array([d.get(q, 0) for d in docs], dtype=np.float64)
            score += (idf.get(q) or 0) * (q_freq * (k1 + 1) / (q_freq + k1 * (1 - b + b * doc_len / avgdl)))
        return hashes, score

    def bm25_rank(self, tokens: Sequence[str], top_k: int) -> List[Tuple[str, float]]:
        if not tokens:
            return []
        hashes, scores = self.bm25_scores(tokens)
        top_idx = np.argsort(scores)[::-1][:top_k]
        return [(hashes[i], float(scores[i])) for i in top_idx if scores[i] > 0]

    # ------------------------------------------------------------------ chunk rows
    def _check_repo(self, repo_filter: Optional[str]) -> None:
        if repo_filter != self.repo:
            raise AsOfError(f"as-of view for {self.repo} used with repo filter {repo_filter!r}")

    @staticmethod
    def _public(rec: Dict[str, object]) -> Dict[str, object]:
        return {k: v for k, v in rec.items() if not k.startswith("_")}

    def fetch_rows(self, hashes: Sequence[str], repo_filter: Optional[str], head_only: bool) -> Dict[str, Dict[str, object]]:
        """As-of counterpart of VersionRAGRetriever._fetch_chunk_rows."""
        self._check_repo(repo_filter)
        out: Dict[str, Dict[str, object]] = {}
        for h in hashes:
            rec = self.live_by_hash.get(h)
            if rec is not None:
                out[h] = self._public(rec)
        if head_only:
            return out
        # Historical candidates: latest occurrence strictly before C (never a HEAD row).
        missing = set(hashes) - set(out)
        best: Dict[str, _Occ] = {}
        for o in self.idx.occs:
            if o.content_hash in missing and o.repo == self.repo and not o.is_head and o.order is not None and o.order < self.cutoff:
                cur = best.get(o.content_hash)
                if cur is None or o.order > cur.order:  # type: ignore[operator]
                    best[o.content_hash] = o
        for h, o in best.items():
            ctype, _, _, _, text, tok = self.idx.chunks[h]
            msg, author, date = self.idx.commit_meta[(self.repo, o.commit_sha)]
            out[h] = {
                "content_hash": h,
                "chunk_type": ctype,
                "symbol_name": self.idx.chunks[h][1],
                "text": text,
                "token_count": tok,
                "repo": o.repo,
                "path": o.path,
                "symbol_id": o.symbol_id,
                "commit_sha": o.commit_sha,
                "start_line": o.start_line,
                "end_line": o.end_line,
                "is_head": False,
                "commit_message": msg,
                "author": author,
                "date": date,
                "prev_path": "",
            }
        return out

    def live_rows_for_symbols(self, symbol_ids: Sequence[str], repo_filter: Optional[str]) -> List[Tuple]:
        """As-of counterpart of the HEAD-occurrence lookup in ChronoGraphRetriever._expand_4d_graph_neighbors."""
        self._check_repo(repo_filter)
        recs = [self.live[s] for s in symbol_ids if s in self.live]
        recs.sort(key=lambda r: int(r["_rowid"]))
        return [
            (
                r["content_hash"], r["chunk_type"], r["symbol_name"], r["text"], r["token_count"], r["repo"],
                r["path"], r["symbol_id"], r["commit_sha"], r["start_line"], r["end_line"], 0,
                r["commit_message"], r["author"], r["date"],
            )
            for r in recs
        ]

    # ------------------------------------------------------------------ files at C^
    def parent_files(self) -> List[Tuple[str, str]]:
        """(path, text) of every indexed file in the C^ snapshot, sorted by path."""
        if "files" not in self._cache:
            paths = sorted({str(r["path"]) for r in self.live.values()})
            files = []
            for p in paths:
                txt = self.idx.read_blob(self.repo, self.parent_sha, p)
                if txt is not None:
                    files.append((p, txt))
            self._cache["files"] = files
        return self._cache["files"]  # type: ignore[return-value]

    def parent_file_text(self, path: str) -> Optional[str]:
        return self.idx.read_blob(self.repo, self.parent_sha, path)

    def cached(self, key: str, build: Callable[[], object]) -> object:
        if key not in self._cache:
            self._cache[key] = build()
        return self._cache[key]

    # ------------------------------------------------------------------ graph at C^
    def graph(self) -> Dict[str, object]:
        if self._graph is None:
            self._graph = self._build_graph()
        return self._graph

    def _build_graph(self) -> Dict[str, object]:
        from src.graph.graph_builder import _read_working_tree, compute_graph

        if not self.idx.has_graph:
            raise AsOfError(f"Index {self.idx.index_dir} has no 4D graph")
        idx = self.idx
        repos = list(idx.repo_paths.items())  # same order as SELECT repo, repo_path FROM repos
        head_occs: List[Tuple] = []
        for o in idx.occs:
            if o.is_head and o.repo != self.repo:
                _, _, sig, doc, _, _ = idx.chunks[o.content_hash]
                head_occs.append((o.repo, o.path, o.symbol_id, o.symbol_name, o.chunk_type, o.content_hash, sig, doc))
        for rec in sorted(self.live.values(), key=lambda r: int(r["_rowid"])):
            _, _, sig, doc, _, _ = idx.chunks[str(rec["content_hash"])]
            head_occs.append(
                (self.repo, rec["path"], rec["symbol_id"], rec["symbol_name"], rec["chunk_type"], rec["content_hash"], sig, doc)
            )
        lin_rows: List[Tuple] = []
        for lid, r, sid, cpath, sname, chash, first, last, prev in idx.lineage:
            fo = idx.order.get((r, first))
            if r == self.repo and (fo is None or fo >= self.cutoff):
                continue
            lin_rows.append((lid, (r, sid, cpath, sname, chash, first, last, prev, fo if fo is not None else 0)))
        lin_rows.sort(key=lambda t: (t[1][0], t[1][1], t[1][8], t[0]))

        def read_source(repo: str, repo_path: Path, rel_path: str) -> Optional[str]:
            if repo == self.repo:
                return self.parent_file_text(rel_path)
            return _read_working_tree(repo, repo_path, rel_path)

        nodes, edges, pr = compute_graph(repos, head_occs, [row for _, row in lin_rows], read_source)

        # Keep only this repo, in the shapes ChronoGraphRetriever._load_graph_metadata builds.
        pagerank: Dict[str, float] = {}
        skeletons: Dict[str, str] = {}
        module_pr: Dict[Tuple[str, str], float] = {}
        node_repo_path: Dict[str, Tuple[str, str]] = {}
        node_info: Dict[str, Tuple] = {}
        for nid, (ntype, repo_n, fpath, sname, chash, skel) in nodes.items():
            if repo_n != self.repo:
                continue
            pr_val = float(pr.get(nid, 0.0))
            pagerank[nid] = pr_val
            skeletons[nid] = str(skel or "")
            node_info[nid] = (ntype, repo_n, fpath, sname, chash, skel, pr_val)
            if fpath:
                node_repo_path[nid] = (repo_n, fpath)
                if ntype == "module" or pr_val > module_pr.get((repo_n, fpath), 0.0):
                    module_pr[(repo_n, fpath)] = max(module_pr.get((repo_n, fpath), 0.0), pr_val)
        class_has_methods: Set[str] = set()
        file_imports: Dict[Tuple[str, str], List[Tuple[str, str]]] = defaultdict(list)
        out_edges: Dict[str, List[Tuple[str, str, float]]] = defaultdict(list)
        in_edges: Dict[str, List[Tuple[str, str, float]]] = defaultdict(list)
        co_change: List[Tuple[str, str, float, str]] = []
        for repo_e, src, dst, etype, dim, w, meta in edges:
            if repo_e != self.repo:
                continue
            out_edges[src].append((dst, etype, float(w)))
            in_edges[dst].append((src, etype, float(w)))
            if etype == "CONTAINS" and dim == "D2_HIER" and "::" in src and not src.startswith("mod::"):
                class_has_methods.add(src)
            if etype == "IMPORTS":
                s_rp, d_rp = node_repo_path.get(src), node_repo_path.get(dst)
                if s_rp and d_rp and s_rp != d_rp:
                    file_imports[s_rp].append(d_rp)
                    file_imports[d_rp].append(s_rp)
            if etype == "CO_CHANGED_WITH":
                co_change.append((src, dst, float(w), str(meta)))
        return {
            "pagerank": pagerank,
            "skeletons": skeletons,
            "module_pr": module_pr,
            "file_imports": file_imports,
            "class_has_methods": class_has_methods,
            "out_edges": out_edges,
            "in_edges": in_edges,
            "nodes": node_info,
            "co_change": co_change,
            "edges": [e for e in edges if e[0] == self.repo],
        }

    def neighbor_edges(self, sid: str, allowed: Sequence[str]) -> List[Tuple[str, str, float]]:
        """As-of counterpart of the graph_edges UNION ALL query in _expand_4d_graph_neighbors."""
        g = self.graph()
        allowed_s = set(allowed)
        out = [(d, t, w) for d, t, w in g["out_edges"].get(sid, []) if t in allowed_s]  # type: ignore[union-attr]
        inn = [(s, t, w) for s, t, w in g["in_edges"].get(sid, []) if t in allowed_s]  # type: ignore[union-attr]
        return out + inn


# ---------------------------------------------------------------------- registry & audit
_REGISTRY: Dict[Path, AsOfIndex] = {}


def get_asof_index(index_dir: Path) -> AsOfIndex:
    key = Path(index_dir).resolve()
    if key not in _REGISTRY:
        _REGISTRY[key] = AsOfIndex(key)
    return _REGISTRY[key]


def audit_response(view: AsOfView, resp: Dict[str, object]) -> List[str]:
    """Return every way `resp` exposes content from commit C or later (empty list = clean)."""
    problems: List[str] = []
    for i, it in enumerate(resp.get("items", [])):  # type: ignore[union-attr]
        ctype = str(it.get("chunk_type", ""))
        sha = str(it.get("commit_sha", ""))
        where = f"item {i} {it.get('symbol_id')}@{sha[:8]}"
        if it.get("repo") != view.repo:
            problems.append(f"{where}: repo {it.get('repo')} != {view.repo}")
            continue
        sid_s = str(it.get("symbol_id", ""))
        if sid_s.endswith("::<full_file>") or sid_s.endswith("::<window>"):
            # full-file / grep-window baseline items are read straight from the C^ blob
            parent = view.parent_file_text(str(it["path"]))
            if sha != view.parent_sha:
                problems.append(f"{where}: {ctype} item not read at C^ ({view.parent_sha[:8]})")
            elif parent is None or str(it.get("text", "")) not in parent:
                problems.append(f"{where}: {ctype} text is not part of {it['path']} at C^")
            continue
        if sha not in view.visible_commits:
            problems.append(f"{where}: commit is C or later (or not an indexed commit)")
        if (str(it.get("symbol_id")), str(it.get("content_hash"))) not in view.visible_versions:
            problems.append(f"{where}: chunk version was not introduced before C")
    ctx = str(resp.get("context_text", ""))
    for msg in view.future_messages:
        if msg in ctx:
            problems.append(f"context contains message of commit C or later: {msg[:80]!r}")
    return problems
