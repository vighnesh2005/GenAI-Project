"""CLI for cloning permissive Python repos and building the VersionRAG index."""

from __future__ import annotations

import argparse
import json
import subprocess
import time
from pathlib import Path
from typing import Dict, Optional

from src.config import DEFAULT_COMMIT_LIMIT, INDEX_DIR, REPOS_DIR, UPSTREAM_PINS, ensure_dirs, set_embed_device
from src.graph.graph_builder import Graph4DBuilder
from src.indexer.git_indexer import VersionRAGIndexer
from src.runtime_env import runtime_env

DEFAULT_REPOS: Dict[str, str] = {
    "click": "https://github.com/pallets/click.git",
    "flask": "https://github.com/pallets/flask.git",
    "httpx": "https://github.com/encode/httpx.git",
    "requests": "https://github.com/psf/requests.git",
    "rich": "https://github.com/Textualize/rich.git",
}


def _git(dest: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(dest), *args], capture_output=True, text=True, check=False)


def _head_sha(dest: Path) -> str:
    return _git(dest, "rev-parse", "HEAD").stdout.strip()


def clone_repo(
    name: str,
    url: str,
    repos_dir: Path = REPOS_DIR,
    depth: int = 350,
    sha: Optional[str] = None,
) -> Path:
    """Shallow-clone `url` into repos_dir/name, checked out at the pinned commit.

    sha defaults to UPSTREAM_PINS[name]. With a pin, the clone fetches exactly that commit
    (`git fetch --depth N origin <sha>`) and checks it out detached, so the indexed commit window
    never moves when upstream advances. An existing clone at a different HEAD is moved to the pin.
    Pass sha="" to get the old behaviour (current branch tip).
    """
    pin = UPSTREAM_PINS.get(name) if sha is None else (sha or None)
    dest = repos_dir / name
    if dest.exists() and (dest / ".git").exists():
        if pin is None or _head_sha(dest) == pin:
            return dest
    else:
        repos_dir.mkdir(parents=True, exist_ok=True)
        if pin is None:
            res = subprocess.run(
                ["git", "clone", "--depth", str(depth), url, str(dest)],
                capture_output=True,
                text=True,
                check=False,
            )
            if res.returncode != 0:
                raise RuntimeError(f"Failed to clone {url}: {res.stderr}")
            return dest
        dest.mkdir(parents=True, exist_ok=True)
        for args in (("init", "-q"), ("remote", "add", "origin", url)):
            res = _git(dest, *args)
            if res.returncode != 0:
                raise RuntimeError(f"git {' '.join(args)} failed in {dest}: {res.stderr}")
    res = _git(dest, "fetch", "-q", "--depth", str(depth), "origin", pin)
    if res.returncode != 0:
        raise RuntimeError(f"Failed to fetch pinned commit {pin} of {url}: {res.stderr}")
    res = _git(dest, "checkout", "-q", "--detach", pin)
    if res.returncode != 0:
        raise RuntimeError(f"Failed to check out pinned commit {pin} in {dest}: {res.stderr}")
    got = _head_sha(dest)
    if got != pin:
        raise RuntimeError(f"{dest} is at {got}, expected pinned {pin}")
    return dest


def detect_license(repo_path: Path) -> str:
    for fname in ("LICENSE", "LICENSE.txt", "LICENSE.rst", "LICENSE.md"):
        p = repo_path / fname
        if p.exists():
            txt = p.read_text(encoding="utf-8", errors="replace")[:500].lower()
            if "bsd" in txt:
                return "BSD"
            if "mit" in txt:
                return "MIT"
            if "apache" in txt:
                return "Apache-2.0"
            return "Other"
    return "Unknown"


def main() -> None:
    parser = argparse.ArgumentParser(description="VersionRAG Phase 1 Indexer")
    parser.add_argument(
        "--repos",
        nargs="+",
        default=["click"],
        help="Repo names from defaults (click, flask, httpx, requests, rich)",
    )
    parser.add_argument("--commits", type=int, default=DEFAULT_COMMIT_LIMIT)
    parser.add_argument("--index-dir", type=Path, default=INDEX_DIR)
    parser.add_argument("--no-ast", action="store_true", help="Use sliding window instead of AST")
    parser.add_argument(
        "--reembed",
        action="store_true",
        help="Re-embed all existing SQLite chunks with the current embedding model without re-cloning",
    )
    parser.add_argument(
        "--device",
        choices=["auto", "cuda", "cpu"],
        default=None,
        help="Embedding device (default: $VERSIONRAG_DEVICE or auto = cuda if available, else cpu)",
    )
    parser.add_argument("--repos-dir", type=Path, default=REPOS_DIR, help="Where upstream repos are cloned")
    args = parser.parse_args()
    if args.device:
        set_embed_device(args.device)

    ensure_dirs()
    t0 = time.perf_counter()
    indexer = VersionRAGIndexer(index_dir=args.index_dir, use_ast=not args.no_ast)

    if args.reembed:
        stats = indexer.reembed_all()
        total_elapsed = round(time.perf_counter() - t0, 2)
        payload = {"mode": "reembed", "global_stats": stats.__dict__, "total_elapsed_sec": total_elapsed, "environment": runtime_env()}
        (args.index_dir / "reembed_report.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
        print("\n=== Re-embed Index Stats ===")
        print(json.dumps(payload, indent=2))
        return

    per_repo = {}
    for name in args.repos:
        if name not in DEFAULT_REPOS:
            raise ValueError(f"Unknown repo '{name}'. Choose from {list(DEFAULT_REPOS)}")
        rpath = clone_repo(name, DEFAULT_REPOS[name], repos_dir=args.repos_dir, depth=max(350, args.commits + 50))
        lic = detect_license(rpath)
        t_r = time.perf_counter()
        res = indexer.index_repo(name, rpath, commit_limit=args.commits)
        res["license"] = lic
        res["git_parse_time_sec"] = round(time.perf_counter() - t_r, 2)
        per_repo[name] = res
        print(f"[Indexed {name} ({lic})] {res}")

    stats = indexer.build_vectors_and_bm25()
    if not args.no_ast:
        Graph4DBuilder(args.index_dir).build()
    total_elapsed = round(time.perf_counter() - t0, 2)
    payload = {"per_repo": per_repo, "global_stats": stats.__dict__, "total_elapsed_sec": total_elapsed, "environment": runtime_env()}
    (args.index_dir / "index_report.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print("\n=== Phase 1 Index Stats ===")
    print(json.dumps(payload, indent=2))


if __name__ == "__main__":
    main()
