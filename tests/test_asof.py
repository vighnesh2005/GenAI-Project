"""As-of isolation: in the as-of setting no item, edge or commit message from commit C or later can be
returned for a question derived from commit C - for every system, baselines included.

A synthetic git repo is built with version markers in the code and in every commit message, indexed
into a temp dir with a deterministic hashing embedder (offline, a few seconds), and every system is
asked Localization/Coupling-style and history-style questions as-of C = c2:

  c0  alpha=ALPHA_V0 gamma=GAMMA_V0 delta=DELTA_V0 | omega=OMEGA_V0            "initial import ..."
  c1  alpha=ALPHA_V1           delta=DELTA_V1 (alpha+delta co-change before C)   "refactor alpha ..."
  c2  alpha=ALPHA_V2 (now calls zeta) gamma=GAMMA_V2, new zeta  = C            "SECRETFIX-C2 ..."
  c3  gamma=GAMMA_V3 omega=OMEGA_V3, new future_fn                              "LATERMSG-C3 ..."
  c4  README only -> HEAD is not a .py commit, so HEAD is absent from `commits`  (COALESCE trap)

Run: python -m tests.test_asof
"""

from __future__ import annotations

import hashlib
import re
import sqlite3
import subprocess
import tempfile
from pathlib import Path
from typing import Dict, List

import numpy as np

from src.eval.baselines import FullFileGrepBaseline, GrepSlidingWindowBaseline
from src.eval.eval_settings import audited, prepare_commit_questions
from src.eval.repo_map_baseline import RepoMapBaseline
from src.graph.graph_builder import Graph4DBuilder
from src.graph.graph_retriever import ChronoGraphRetriever
from src.indexer.git_indexer import VersionRAGIndexer
from src.retriever.asof import AsOfError, audit_response, get_asof_index
from src.retriever.search import VersionRAGRetriever

FORBIDDEN = ["SECRETFIX-C2", "LATERMSG-C3", "ALPHA_V2", "GAMMA_V2", "GAMMA_V3", "OMEGA_V3", "def zeta", "zeta(", "future_fn"]


class FakeEmbedder:
    """Deterministic 64-d hashed bag-of-words embedder (stands in for jina; no download)."""

    dim = 64

    def encode(self, texts, normalize_embeddings=True, convert_to_numpy=True, show_progress_bar=False, batch_size=16):
        out = np.zeros((len(texts), self.dim), dtype=np.float32)
        for i, t in enumerate(texts):
            for tok in re.findall(r"[A-Za-z_][A-Za-z0-9_]*", t.lower()):
                out[i, int(hashlib.md5(tok.encode()).hexdigest(), 16) % self.dim] += 1.0
        norms = np.linalg.norm(out, axis=1, keepdims=True)
        return out / np.maximum(norms, 1e-9)


class FakeReranker:
    def predict(self, pairs, show_progress_bar=False):
        return np.array([len(set(q.lower().split()) & set(d.lower().split())) / 5.0 for q, d in pairs])


def _git(cwd: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True, check=True).stdout.strip()


def _core(alpha: str, gamma: str, delta: str, with_zeta: bool) -> str:
    zeta = "\n\ndef zeta(x):\n    return x * 3  # ZETA_NEW\n" if with_zeta else ""
    call = "zeta(1) + " if with_zeta else ""
    return (
        f'def alpha(value):\n    """Alpha handling for value parsing."""\n    marker = "{alpha}"\n    return {call}len(marker) + value\n\n\n'
        f'def gamma(items):\n    """Gamma handling of item lists."""\n    marker = "{gamma}"\n    return [marker for _ in items]\n\n\n'
        f'def delta(flag):\n    """Delta toggles."""\n    marker = "{delta}"\n    return marker if flag else None\n'
        + zeta
    )


def _util(omega: str, with_future: bool) -> str:
    fut = "\n\ndef future_fn():\n    return 'FUTURE_FN'\n" if with_future else ""
    # Never-changed fillers: like real repos, the window's base snapshot holds >12 symbols, so the
    # builder's "base commit" group is not counted as a co-change (graph_builder skips groups > 12).
    fillers = "".join(f"\n\ndef filler_{i}():\n    return {i}\n" for i in range(11))
    return f'def omega(path):\n    """Omega path helper."""\n    marker = "{omega}"\n    return marker + path\n' + fillers + fut


def build_fixture(root: Path) -> Dict[str, object]:
    repo = root / "demo"
    (repo / "pkg").mkdir(parents=True)
    _git(repo, "init", "-q", "-b", "main")
    _git(repo, "config", "user.email", "t@example.invalid")
    _git(repo, "config", "user.name", "t")
    steps = [
        (_core("ALPHA_V0", "GAMMA_V0", "DELTA_V0", False), _util("OMEGA_V0", False), "initial import of demo package"),
        (_core("ALPHA_V1", "GAMMA_V0", "DELTA_V1", False), _util("OMEGA_V0", False), "refactor alpha and delta together early"),
        (_core("ALPHA_V2", "GAMMA_V2", "DELTA_V1", True), _util("OMEGA_V0", False), "SECRETFIX-C2 repair alpha and gamma handling"),
        (_core("ALPHA_V2", "GAMMA_V3", "DELTA_V1", True), _util("OMEGA_V3", True), "LATERMSG-C3 tweak gamma and omega afterwards"),
    ]
    shas = []
    for core, util, msg in steps:
        (repo / "pkg" / "core.py").write_text(core)
        (repo / "pkg" / "util.py").write_text(util)
        _git(repo, "add", "-A")
        _git(repo, "commit", "-q", "-m", msg)
        shas.append(_git(repo, "rev-parse", "HEAD"))
    (repo / "README.md").write_text("docs only\n")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "README-ONLY-HEAD docs commit without python changes")
    head = _git(repo, "rev-parse", "HEAD")

    index_dir = root / "index"
    idx = VersionRAGIndexer(index_dir=index_dir)
    idx.index_repo("demo", repo, commit_limit=50)
    idx._embedder = FakeEmbedder()  # type: ignore[assignment]
    idx.build_vectors_and_bm25()
    Graph4DBuilder(index_dir).build()
    return {"repo": repo, "index_dir": index_dir, "shas": shas, "head": head}


def build_systems(index_dir: Path) -> Dict[str, object]:
    emb, rr = FakeEmbedder(), FakeReranker()

    def chrono(**kw):
        base = dict(index_dir=index_dir, use_cache=False, use_dual_state=False, shared_embedder=emb, shared_reranker=rr)
        base.update(kw)
        return ChronoGraphRetriever(**base)

    return {
        "full_file_grep": FullFileGrepBaseline(index_dir),
        "grep_sliding_window": GrepSlidingWindowBaseline(index_dir),
        "repo_map_pagerank": RepoMapBaseline(index_dir),
        "dense_snapshot": VersionRAGRetriever(index_dir, use_router=False, use_lineage=False, retrieval_mode="dense", shared_embedder=emb),
        "bm25_only": VersionRAGRetriever(index_dir, use_router=False, use_lineage=False, retrieval_mode="bm25", shared_embedder=emb),
        "versionrag": VersionRAGRetriever(index_dir, shared_embedder=emb),
        "ablation_no_router": VersionRAGRetriever(index_dir, use_router=False, shared_embedder=emb),
        "ablation_no_lineage": VersionRAGRetriever(index_dir, use_lineage=False, shared_embedder=emb),
        "chronographrag": chrono(),
        "chrono_flat_graph": chrono(use_two_stage_hier=False),
        "chrono_msmarco": chrono(use_reranker=True),
        "chrono_no_deps": chrono(use_dependency_edges=False),
        "chrono_no_temporal": chrono(use_temporal_4d=False),
        "chrono_no_hier": chrono(use_hierarchical_pruning=False, use_two_stage_hier=False),
        "chrono_cached": chrono(use_cache=True),
    }


def queries(c_sha: str) -> List[tuple]:
    msg = "SECRETFIX-C2 repair alpha and gamma handling"
    return [
        (f"In repository `demo`, locate the Python function or method most relevant to this issue: {msg}", "CURRENT"),
        (f"In `demo`, to implement/optimize '{msg}' starting around `alpha`, retrieve all coupled functions/methods that must be inspected together.", "CURRENT"),
        ("What did `alpha` in demo look like in earlier commits?", "auto"),
        ("What changed in `gamma` between versions?", "auto"),
        ("Why was `gamma` changed?", "auto"),
        (f"What did `alpha` look like at commit {c_sha[:8]}?", "auto"),
        ("zeta future_fn omega gamma alpha delta", "CURRENT"),
    ]


def _search(name: str, sys_obj, query: str, mode: str, budget: int, as_of):
    kw = {"budget": budget, "repo": "demo", "as_of": as_of}
    if name.startswith("chrono"):
        kw.update({"mode": mode, "state": "committed"})
    elif isinstance(sys_obj, VersionRAGRetriever):
        kw["mode"] = mode
    return sys_obj.search(query, **kw).to_dict()


def test_no_leak_for_any_system(fx) -> None:
    c_sha = fx["shas"][2]
    pre = set(fx["shas"][:2])
    view = get_asof_index(fx["index_dir"]).view("demo", c_sha)
    assert view.parent_sha == fx["shas"][1]
    systems = build_systems(fx["index_dir"])
    leaky_leaks = 0
    checked = 0
    for name, s in systems.items():
        for query, mode in queries(c_sha):
            for budget in (300, 2000, 8000):
                leaky = _search(name, s, query, mode, budget, None)
                if any(tok in leaky["context_text"] for tok in FORBIDDEN):
                    leaky_leaks += 1
                r = _search(name, s, query, mode, budget, c_sha)
                checked += 1
                ctx = r["context_text"]
                bad = [tok for tok in FORBIDDEN if tok in ctx]
                assert not bad, f"{name} as-of leaked {bad} for {query!r} @{budget}"
                for it in r["items"]:
                    assert it["commit_sha"] in pre, f"{name}: item {it['symbol_id']} from commit {it['commit_sha'][:8]} (C or later)"
                    assert not it["is_head"], f"{name}: item exposes is_head"
                    assert "zeta" not in it["symbol_id"] and "future_fn" not in it["symbol_id"]
                assert audit_response(view, r) == [], (name, query, audit_response(view, r))
    assert leaky_leaks > 0, "control failed: leaky mode should expose post-C content, else this test proves nothing"
    print(f"    {checked} as-of responses clean across {len(systems)} systems; {leaky_leaks} leaky responses leak (control)")


def test_graph_view_has_no_future_edges(fx) -> None:
    c_sha = fx["shas"][2]
    view = get_asof_index(fx["index_dir"]).view("demo", c_sha)
    g = view.graph()
    sid = lambda n: f"demo::pkg/{'util' if n == 'omega' else 'core'}.py::{n}"  # noqa: E731
    co = {(a, b) for a, b, _, _ in g["co_change"]}
    assert (sid("alpha"), sid("delta")) in co, "alpha+delta co-changed in c1 (before C): edge must exist"
    assert (sid("alpha"), sid("gamma")) not in co, "alpha+gamma co-change happens only in C: edge must not exist"
    assert (sid("gamma"), sid("omega")) not in co, "gamma+omega co-change is after C"
    calls = {(s, d) for s, d in ((e[1], e[2]) for e in g["edges"]) if True}
    assert (sid("alpha"), sid("zeta")) not in calls, "alpha->zeta CALLS edge is added by C"
    assert sid("zeta") not in g["nodes"] and sid("future_fn") not in g["nodes"]
    for metas in [m for _, _, _, m in g["co_change"]]:
        assert int(metas) >= 1
    with sqlite3.connect(fx["index_dir"] / "versionrag.sqlite") as conn:  # control: the stored HEAD graph has them
        head_edges = {(s, d, t) for s, d, t in conn.execute("SELECT src_id, dst_id, edge_type FROM graph_edges")}
    assert (sid("alpha"), sid("zeta"), "CALLS") in head_edges
    assert (sid("alpha"), sid("gamma"), "CO_CHANGED_WITH") in head_edges


def test_snapshot_and_head_trap(fx) -> None:
    ai = get_asof_index(fx["index_dir"])
    assert ("demo", fx["head"]) not in ai.order, "fixture must have a HEAD that is not an indexed commit"
    view = ai.view("demo", fx["shas"][2])
    texts = "\n".join(str(r["text"]) for r in view.live.values())
    assert "ALPHA_V1" in texts and "GAMMA_V0" in texts and "OMEGA_V0" in texts
    assert not any(tok in texts for tok in ("ALPHA_V2", "GAMMA_V2", "GAMMA_V3", "OMEGA_V3", "ZETA_NEW", "FUTURE_FN"))
    assert "SECRETFIX-C2 repair alpha and gamma handling" in view.future_messages
    assert ai.gt_presence("demo", fx["shas"][2], ["demo::pkg/core.py::alpha", "demo::pkg/core.py::gamma", "demo::pkg/core.py::zeta"]) == (3, 2)
    try:
        ai.view("demo", fx["shas"][0])
    except AsOfError:
        pass
    else:
        raise AssertionError("first indexed commit has no parent snapshot and must raise")


def test_bm25_and_dense_match_reference(fx) -> None:
    from rank_bm25 import BM25Okapi

    view = get_asof_index(fx["index_dir"]).view("demo", fx["shas"][3])
    hashes, docs, *_ = view._bm25_state()
    ref = BM25Okapi([[t for t, n in d.items() for _ in range(n)] for d in docs])
    toks = ["alpha", "gamma", "handling", "marker", "omega", "alpha"]
    _, mine = view.bm25_scores(toks)
    assert np.allclose(mine, ref.get_scores(toks)), "as-of BM25 must equal rank_bm25 on the same corpus"
    q = FakeEmbedder().encode(["alpha gamma handling"])[0]
    mat, all_hashes = view.idx.dense_matrix()
    ranked = view.dense_rank(q, top_k=50)
    assert ranked and all(h in view.corpus_paths for h, _ in ranked)
    for h, sc in ranked:
        assert abs(sc - float(mat[all_hashes.index(h)] @ q)) < 1e-5


def test_eval_settings(fx) -> None:
    c_sha = fx["shas"][2]
    q_all = {"qid": "t0", "repo": "demo", "commit_sha": c_sha, "gt_symbol_ids": ["demo::pkg/core.py::alpha", "demo::pkg/core.py::zeta"], "gt_paths": ["pkg/core.py"], "gt_full_files_tokens": 999}
    q_ok = dict(q_all, qid="t1", gt_symbol_ids=["demo::pkg/core.py::alpha", "demo::pkg/core.py::gamma"])
    sel = prepare_commit_questions([q_all, q_ok], fx["index_dir"], "asof", "answerable")
    assert [q["qid"] for q in sel] == ["t1"] and sel[0]["gt_full_files_tokens_head"] == 999
    assert len(prepare_commit_questions([q_all, q_ok], fx["index_dir"], "leaky", "all")) == 2
    leaky = FullFileGrepBaseline(fx["index_dir"]).search("alpha gamma", budget=4000, repo="demo").to_dict()
    try:
        audited(leaky, q_ok, "asof", fx["index_dir"], "full_file_grep")
    except AsOfError:
        pass
    else:
        raise AssertionError("audited() must raise on a HEAD (leaky) response in the as-of setting")
    assert audited(leaky, q_ok, "leaky", fx["index_dir"], "full_file_grep") is leaky


def main() -> None:
    with tempfile.TemporaryDirectory() as td:
        fx = build_fixture(Path(td))
        tests = [test_snapshot_and_head_trap, test_graph_view_has_no_future_edges, test_bm25_and_dense_match_reference, test_eval_settings, test_no_leak_for_any_system]
        for t in tests:
            t(fx)
            print(f"[PASS] {t.__name__}")
        print(f"[PASS] test_asof: {len(tests)} tests")


if __name__ == "__main__":
    main()
