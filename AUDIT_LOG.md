# AUDIT_LOG — fix/authenticity (reproduction session)

Every command run in this session, its wall-clock runtime, and its outcome. Times are local (2026-11-28).

| # | Command | Runtime | Outcome |
|---|---------|---------|---------|
| 1 | `git checkout -b fix/authenticity` | <1s | OK, branch created from `main` @ 6fa8bb9 (clean tree) |
| 2 | read README.md, CHRONOGRAPHRAG_PLAN.md, run_all.py, src/config.py, requirements.txt, Makefile | — | OK |
| 3 | `python3 --version`, `lscpu`, `free -h`, `nvidia-smi`, `which ollama`, `ollama list` | <2s | Python 3.12.3; Xeon w5-2565X 18C/36T; 62 GiB RAM; RTX 2000 Ada 16 GiB; **Ollama not installed** |
| 4 | `ls data` | <1s | **data/ does not exist** (gitignored; not in repo) |
| 5 | `python3 -m venv .venv && .venv/bin/pip install -r requirements.txt` | 196s | OK, `pip check`: no broken requirements. **All reqs are `>=` only, so the latest versions were resolved**: torch 2.15.0 (CUDA 13 wheels), transformers 5.24.1, sentence-transformers 6.3.0, numpy 2.5.5, faiss-cpu 1.16.0, tree-sitter 0.27.0, tree-sitter-python 0.25.0, tiktoken 0.14.0 |
| 6 | `.venv/bin/python -m tests.test_dual_state_and_cache` | 13s | **FAIL (exit 1)**. Loading `jinaai/jina-embeddings-v2-base-code` downloads its remote code `jinaai/jina-bert-v2-qk-post-norm/modeling_bert.py`, which does `from transformers.pytorch_utils import find_pruneable_heads_and_indices`. That function no longer exists in transformers 5.24.1 → `ImportError`. (The `LocalEntryNotFoundError` earlier in the trace is just the expected `local_files_only=True` first attempt in `src/config.py:load_code_embedder`.) **Stopped here per rules; smoke_test not run.** |

## Dependency pin (user decision: pin in requirements.txt)

| # | Command | Runtime | Outcome |
|---|---------|---------|---------|
| 7 | `pip install "transformers>=4.44,<5" sentence-transformers` | 8s | Resolved transformers 4.57.6 (newest 4.x), sentence-transformers 5.7.0, tokenizers 0.22.2. ST 6.x was rejected because its metadata requires `transformers>=5.0.0`. `pip check` OK |
| 8 | probe script: `load_code_embedder()` + encode 2 snippets; faiss `IndexFlatIP`, `BM25Okapi`, tree-sitter parse on numpy 2.5.5 | 23s | OK: jina-v2-base-code loads, 768-d vectors; faiss / rank_bm25 / tree-sitter all work on numpy 2.5.5, so **numpy not pinned** |
| 9 | edit `requirements.txt`: `transformers>=4.44.0,<5`, `sentence-transformers>=3.0.0,<6` (one comment line each) | — | Only these two upper bounds; torch / numpy unchanged |
| 10 | `pip install -r requirements.txt && pip check` | ~3s | No changes needed, no broken requirements |
| 11 | `python -m tests.test_dual_state_and_cache` | 6s | **PASS** (`[PASS] Dual-State isolation, diff_working, and HotChunkCache verified!`) |
| 12 | `python -m tests.smoke_test` | 67s | **PASS**. It built a demo index itself: cloned click `--depth 80` into `data/repos/click`, indexed 30 commits into `data/index`. CURRENT/HISTORICAL/DIFF searches within the 1200-token budget; cache cold 2503.56ms → warm 3.02ms; MCP lists 6 tools |
| 13 | `pip freeze > requirements.lock` (+2 header comment lines) | <1s | 83 pinned packages; README Quick Start now mentions `pip install -r requirements.lock` |

**Side effect of #12:** the smoke test writes into the same `data/index` and `data/repos/click` that the real pipeline uses. `clone_repo()` skips cloning if the dir exists, so a full run afterwards would see only an 80-commit shallow clone of click (needs 200), and `chunks` rows from the demo would remain (`INSERT OR IGNORE`). The smoke-test `data/` must be moved aside before real indexing (see below).
