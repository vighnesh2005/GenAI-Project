"""Describe the hardware/software a run executed on, so every summary JSON labels its timings."""

from __future__ import annotations

import os
import platform
import sys
from importlib import metadata
from typing import Dict


def _cpu_model() -> str:
    try:
        with open("/proc/cpuinfo", encoding="utf-8") as f:
            for line in f:
                if line.lower().startswith("model name"):
                    return line.split(":", 1)[1].strip()
    except OSError:
        pass
    return platform.processor() or platform.machine()


def _ram_gib() -> float | None:
    try:
        return round(os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 2**30, 1)
    except (ValueError, OSError, AttributeError):
        return None


def _pkg(name: str) -> str | None:
    try:
        return metadata.version(name)
    except metadata.PackageNotFoundError:
        return None


def runtime_env() -> Dict[str, object]:
    """Return device + hardware + key package versions for the current process."""
    from src.config import ACTIVE_DEVICES, EMBED_DEVICE, EMBEDDING_MODEL, UPSTREAM_PINS, resolve_device

    gpu: Dict[str, object] = {"cuda_available": False}
    try:
        import torch

        if torch.cuda.is_available():
            props = torch.cuda.get_device_properties(0)
            gpu = {
                "cuda_available": True,
                "name": props.name,
                "vram_gib": round(props.total_memory / 2**30, 1),
                "count": torch.cuda.device_count(),
                "torch_cuda": torch.version.cuda,
            }
    except Exception as exc:  # pragma: no cover - torch import problems are reported, not fatal
        gpu = {"cuda_available": False, "error": f"{type(exc).__name__}: {exc}"}

    return {
        "device_preference": EMBED_DEVICE,
        "device_resolved": resolve_device(),
        "devices_loaded": dict(ACTIVE_DEVICES),
        "embedding_model": EMBEDDING_MODEL,
        "cpu": _cpu_model(),
        "cpu_logical_cores": os.cpu_count(),
        "ram_gib": _ram_gib(),
        "gpu": gpu,
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "packages": {
            p: _pkg(p)
            for p in ("torch", "transformers", "sentence-transformers", "faiss-cpu", "numpy", "rank-bm25", "tree-sitter")
        },
        "upstream_pins": dict(UPSTREAM_PINS),
    }
