"""Unit tests for Fix 1: pinned upstream clones, device resolution, and run-environment metadata.

Self-contained (uses temporary local git repos, no network). Run: python -m tests.test_reproducibility
"""

from __future__ import annotations

import re
import subprocess
import tempfile
from pathlib import Path

import src.config as cfg
from src.indexer.cli import DEFAULT_REPOS, clone_repo
from src.runtime_env import runtime_env


def _git(cwd: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True, check=True).stdout.strip()


def _make_upstream(root: Path) -> tuple[Path, list[str]]:
    """Create a source repo with 3 commits; return (path, [sha1, sha2, sha3])."""
    src = root / "upstream"
    src.mkdir()
    _git(src, "init", "-q", "-b", "main")
    _git(src, "config", "user.email", "t@example.invalid")
    _git(src, "config", "user.name", "t")
    _git(src, "config", "uploadpack.allowAnySHA1InWant", "true")
    shas = []
    for i in range(3):
        (src / "m.py").write_text(f"def f():\n    return {i}\n")
        _git(src, "add", "m.py")
        _git(src, "commit", "-q", "-m", f"c{i}")
        shas.append(_git(src, "rev-parse", "HEAD"))
    return src, shas


def test_pins_cover_default_repos() -> None:
    assert set(cfg.UPSTREAM_PINS) == set(DEFAULT_REPOS), "every default repo must have a pinned SHA"
    for name, sha in cfg.UPSTREAM_PINS.items():
        assert re.fullmatch(r"[0-9a-f]{40}", sha), f"{name}: pin must be a full 40-hex SHA"


def test_clone_checks_out_pin_not_tip() -> None:
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        src, shas = _make_upstream(root)
        dest = clone_repo("demo", f"file://{src}", root / "repos", depth=5, sha=shas[1])
        assert _git(dest, "rev-parse", "HEAD") == shas[1], "clone must be at the pin, not the branch tip"
        assert (dest / "m.py").read_text().strip().endswith("return 1")

        # Existing clone at another commit is moved to the pin; a clone already at the pin is a no-op.
        _git(dest, "fetch", "-q", "origin", shas[2])
        _git(dest, "checkout", "-q", "--detach", shas[2])
        dest2 = clone_repo("demo", f"file://{src}", root / "repos", depth=5, sha=shas[0])
        assert dest2 == dest and _git(dest, "rev-parse", "HEAD") == shas[0]
        assert clone_repo("demo", f"file://{src}", root / "repos", depth=5, sha=shas[0]) == dest


def test_clone_bad_pin_raises() -> None:
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        src, _ = _make_upstream(root)
        try:
            clone_repo("demo", f"file://{src}", root / "repos", depth=5, sha="0" * 40)
        except RuntimeError:
            return
        raise AssertionError("a pin that does not exist upstream must raise, not silently use the tip")


def test_resolve_device() -> None:
    import torch

    assert cfg.resolve_device("cpu") == "cpu"
    assert cfg.resolve_device("auto") == ("cuda" if torch.cuda.is_available() else "cpu")
    try:
        cfg.resolve_device("tpu")
    except ValueError:
        pass
    else:
        raise AssertionError("unknown device must raise")
    if not torch.cuda.is_available():
        try:
            cfg.resolve_device("cuda")
        except RuntimeError:
            pass
        else:
            raise AssertionError("explicit cuda without a GPU must raise")


def test_runtime_env_fields() -> None:
    env = runtime_env()
    for key in ("device_preference", "device_resolved", "devices_loaded", "cpu", "cpu_logical_cores", "ram_gib", "gpu", "python", "packages", "upstream_pins"):
        assert key in env, f"runtime_env() missing {key}"
    assert env["upstream_pins"] == cfg.UPSTREAM_PINS
    assert "cuda_available" in env["gpu"]


def main() -> None:
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
        print(f"[PASS] {t.__name__}")
    print(f"[PASS] test_reproducibility: {len(tests)} tests")


if __name__ == "__main__":
    main()
