"""Central configuration for VersionRAG."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env", override=False)

DATA_DIR = PROJECT_ROOT / "data"
REPOS_DIR = DATA_DIR / "repos"
INDEX_DIR = DATA_DIR / "index"
BENCHMARK_DIR = DATA_DIR / "benchmarks"

# Dedicated results folder for VersionRAG (kept strictly separate from analysis/results)
RESULTS_DIR = PROJECT_ROOT / "results"
FIGURES_DIR = RESULTS_DIR / "figures"
PAPER_DIR = PROJECT_ROOT / "paper"
CACHE_DB_PATH = DATA_DIR / "llm_cache.sqlite"

EMBEDDING_MODEL = os.getenv("VERSIONRAG_EMBED_MODEL", "jinaai/jina-embeddings-v2-base-code")
DEFAULT_COMMIT_LIMIT = int(os.getenv("VERSIONRAG_COMMIT_LIMIT", "200"))

# Upstream commits the 5-repo index is built from. Cloning checks out exactly these SHAs
# (not the moving branch tip), so a fresh clone always rebuilds the identical commit window
# (955 commits / 14,824 occurrences / 8,933 unique chunks, verified 2026-11-28).
UPSTREAM_PINS = {
    "click": "08b803cf32ceb2ae6a772c62d5da42757a897d44",
    "flask": "49943b5a94413a530761350f04e896f76e8d620e",
    "httpx": "e347fb5e93b91f7cf63a575f595f33db8d90fe20",
    "requests": "3c7baaa05ab4aa49cc819ce3a819d260de19c157",
    "rich": "3a109ccdffe5b2d0e30684a304fbd388e99ce57b",
}

# Embedding / cross-encoder device: "auto" (cuda if available, else cpu), "cuda", or "cpu".
EMBED_DEVICE = os.getenv("VERSIONRAG_DEVICE", "auto")
# Devices the models were actually loaded on in this process (after any fallback); read by
# src.runtime_env so every summary JSON records the hardware its timings came from.
ACTIVE_DEVICES: dict = {}

LLM_PROVIDER = os.getenv("VERSIONRAG_LLM_PROVIDER", "opencode")
OPENCODE_BASE_URL = os.getenv("OPENCODE_BASE_URL", "https://opencode.ai/zen/v1")
OPENCODE_API_KEY = os.getenv("OPENCODE_API_KEY", "")
LLM_MODEL = os.getenv("VERSIONRAG_LLM_MODEL", "deepseek-v4.1-flash-free")
FREE_FALLBACK_MODELS = [
    "deepseek-v4.1-flash-free",
    "mimo-v2.6-flash-free",
    "big-pickle",
    "flint-40b-free",
    "beam-free",
]

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")

RANDOM_SEED = 42
TOKEN_BUDGETS = [500, 1000, 2000, 4000, 8000]


def ensure_dirs() -> None:
    """Create required project directories if missing."""
    for d in [DATA_DIR, REPOS_DIR, INDEX_DIR, BENCHMARK_DIR, RESULTS_DIR, FIGURES_DIR, PAPER_DIR]:
        d.mkdir(parents=True, exist_ok=True)


def set_embed_device(device: str) -> None:
    """Override the device preference for this process (used by --device CLI flags)."""
    global EMBED_DEVICE
    if device not in ("auto", "cuda", "cpu"):
        raise ValueError(f"Unknown device '{device}' (expected auto, cuda or cpu)")
    EMBED_DEVICE = device
    os.environ["VERSIONRAG_DEVICE"] = device


def resolve_device(preference: str | None = None) -> str:
    """Map a device preference (auto/cuda/cpu) to a concrete torch device string."""
    pref = (preference or EMBED_DEVICE or "auto").lower()
    if pref not in ("auto", "cuda", "cpu"):
        raise ValueError(f"Unknown device '{pref}' (expected auto, cuda or cpu)")
    if pref == "cpu":
        return "cpu"
    try:
        import torch

        if torch.cuda.is_available():
            return "cuda"
    except Exception:
        pass
    if pref == "cuda":
        raise RuntimeError("Device 'cuda' requested but torch.cuda.is_available() is False")
    return "cpu"


def _load_on_device(kind: str, loader, device: str | None):
    """Call loader(device) on the resolved device; if a CUDA load fails, fall back to CPU (logged)."""
    dev = resolve_device(device)
    try:
        model = loader(dev)
    except Exception as exc:
        if dev != "cuda":
            raise
        print(f"[device] {kind}: CUDA load failed ({type(exc).__name__}: {exc}); falling back to CPU", flush=True)
        dev = "cpu"
        model = loader(dev)
    ACTIVE_DEVICES[kind] = dev
    return model


def load_code_embedder(model_name: str = EMBEDDING_MODEL, max_seq_length: int = 512, device: str | None = None):
    """Load the SentenceTransformer code embedder with bounded sequence length to prevent OOM on long code chunks."""
    from sentence_transformers import SentenceTransformer

    def _load(dev: str):
        try:
            return SentenceTransformer(model_name, device=dev, local_files_only=True, trust_remote_code=True)
        except Exception:
            return SentenceTransformer(model_name, device=dev, trust_remote_code=True)

    embedder = _load_on_device("embedder", _load, device)
    cur_len = getattr(embedder, "max_seq_length", max_seq_length) or max_seq_length
    embedder.max_seq_length = min(cur_len, max_seq_length)
    return embedder


def load_cross_encoder(model_name: str, device: str | None = None):
    """Load a sentence-transformers CrossEncoder on the configured device (CPU fallback)."""
    from sentence_transformers import CrossEncoder

    def _load(dev: str):
        try:
            return CrossEncoder(model_name, device=dev, local_files_only=True)
        except Exception:
            return CrossEncoder(model_name, device=dev)

    return _load_on_device("reranker", _load, device)
