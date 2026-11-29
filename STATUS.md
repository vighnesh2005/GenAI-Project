# STATUS — reproduction check (branch `fix/authenticity`, 2026-11-28)

Goal of this session: set up and reproduce, not improve. No logic was changed, and nothing in `results/` or `paper/` was hand-edited. Every command and its timing is in [AUDIT_LOG.md](AUDIT_LOG.md).

## Environment

| Item | Value |
|---|---|
| OS | Linux 6.17 (x86_64) |
| Python | 3.12.3 (`.venv`) |
| CPU | Intel Xeon w5-2565X, 18 cores / 36 threads |
| RAM | 62 GiB |
| GPU | NVIDIA RTX 2000 Ada, 16 GiB VRAM (driver 580). **Not used:** `src/config.py:load_code_embedder` forces `device="cpu"` |
| Ollama | **Not installed**, so no models |
| Key packages | torch 2.15.0, transformers **4.57.6**, sentence-transformers **5.7.0**, numpy 2.5.5, faiss-cpu 1.16.0, tree-sitter 0.27.0 / tree-sitter-python 0.25.0, tiktoken 0.14.0. Full list in `requirements.lock` |

**Dependency fix (commit `da42d11`):** with the original `>=`-only requirements, pip installed transformers 5.24.1. The jina-v2 model's remote code imports `find_pruneable_heads_and_indices`, which transformers 5 removed, so every stage that embeds failed. `requirements.txt` now caps `transformers<5` and `sentence-transformers<6` (6.x requires transformers 5). numpy didn't need a pin, because faiss, rank_bm25 and tree-sitter all work on 2.5.5.

## What ran

| Step | Result | Runtime |
|---|---|---|
| `pip install -r requirements.txt` (pinned) | OK, `pip check` clean | 196s (first install) |
| `python -m tests.test_dual_state_and_cache` | **PASS** | 6s |
| `python -m tests.smoke_test` | **PASS** (6 MCP tools, cache cold 2504 ms → warm 3 ms) | 67s |
| `results/` → `results_original/` (gitignored) | identical copy | <1s |
| run_all stage 1: AST index (5 repos × 200 commits) | OK | 758s |
| run_all stage 2: No-AST ablation index | **not run** (estimated ~80 min) | — |
| run_all stage 3: `build_historyqa --per-type 50 --sanity 20` | OK | 0.7s |
| run_all stage 4: `build_localization --n 50` | OK | 0.1s |
| run_all stage 5: `build_coupling_bench --n 50` | OK | 0.4s |
| `fetch_swebench_30()` (SWE-bench instance list only) | OK | 6.1s |
| Stages 6–9, `run_swebench_lite` eval, LLM evals | **not run** (out of scope) | — |

## What matches

**Index** (compared with README / CHRONOGRAPHRAG_PLAN numbers):
- 955 commits, 14,824 chunk occurrences, 8,933 unique chunks, 39.74% dedup: **identical**.
- 4-axis graph: 3,056 nodes and 26,162 edges. CONTAINS 3,051, CALLS 6,925, IMPORTS 592, INHERITS 198, EVOLVES_TO 8,112, CO_CHANGED_WITH 6,930, RENAMED_FROM 354: **identical**.

**Benchmarks** (compared with what `results_original/` references):

| Benchmark | Count | Compared against | Result |
|---|---|---|---|
| HistoryQA eval | 180 ✔ | `historyqa_raw.jsonl` qid → (type, repo) | 180/180 identical; per-type 45×4 and per-repo split identical |
| HistoryQA sanity | 20 ✔ | `historyqa_generation_report.json` qid → (type, repo, symbol, **question text**, gt_commit) | 20/20 identical |
| HistoryQA pools | — | generation report pool sizes | 5330 / 189 / 5330 / 3241: identical; regenerated report is **byte-identical** |
| LLM-eval subsets | 16 per model | `llm_eval*_raw.jsonl` qid → (type, repo) | 16/16 present in new eval set, for all 4 files |
| Localization | 50 ✔ | `localization_raw.jsonl` qid → repo | 50/50 identical |
| Coupling | 50 ✔ | count only | matches |
| SWE-bench Lite | 30 ✔ | `swebench_lite_raw.jsonl` instance_id → repo | 30/30 identical |

`diff -rq results results_original` shows no difference after the run.

## What differs / caveats

1. **Embedding time:** 729.7s here vs. 101–129s reported (5.6–7×). Embedding is hard-coded to CPU even though a 16 GiB GPU is present. Chunk counts are identical, but timing-based claims in the paper (129.25s / 856.67s, "6.6× slower") won't reproduce on this machine.
2. **Index size:** 86.16 MB vs. 82.37 MB (README) / 73.08 MB (plan). Small difference, probably from library or format versions.
3. **What the comparison couldn't check:** question text is only stored for the 20 sanity samples. For the other 180 HistoryQA questions and the 50 localization items, only id, type and repo could be compared. Coupling results are aggregate-only, so only the count could be checked.
4. **Embedding vectors were not compared.** No original index exists in the repo.

## Blockers / risks

1. **No pinned upstream commits.** `clone_repo` takes `git clone --depth N` of each repo's *current* HEAD, and the indexer takes the last 200 `.py`-touching commits. The exact match today only means upstream hasn't changed those commits yet. Once click, flask, httpx, requests or rich gets a new commit that touches a `.py` file, the commit window shifts and the benchmark questions will drift. To keep this reproducible, record the HEAD SHAs in the repo (this is a logic/config change, so not done here):
   click `08b803cf32ce`, flask `49943b5a9441`, httpx `e347fb5e93b9`, requests `3c7baaa05ab4`, rich `3a109ccdffe5`.
2. **The smoke test contaminates `data/`.** With no index present, it shallow-clones click (`--depth 80`) and builds a 30-commit index in `data/index`. A later `run_all.py` would then reuse the 80-commit clone (`clone_repo` skips existing dirs) and keep orphan chunks. Here the demo `data/` was moved aside before indexing. The README order ("smoke test first, then `run_all.py`") hits this.
3. **Ollama is not installed**, so the LLM evals (README §5) can't run yet. They also need roughly 4 GB VRAM per model; the 16 GiB GPU is enough.
4. **`run_swebench_lite` is not in `run_all.py` or the Makefile.** It has to be run separately, and it clones 5 more repos from GitHub.
5. **Not committed:** README Quick Start mention of `requirements.lock`, and the `.gitignore` entry for `results_original/`.

## Estimated runtime for the full rerun (this machine)

Measured where possible. The rest is the authors' recorded `elapsed_sec` scaled by 1×–5.6×, the range spanning "same speed" to "as slow as our embedding was".

| Stage | Basis | Estimate |
|---|---|---|
| 1. AST index | measured | 13 min |
| 2. No-AST index | 6.6× of our AST embed | ~80 min |
| 3–5. Benchmark builders | measured | <5 s |
| 6. `run_experiments` | authors 1,990s | 35 min – 3 h |
| 7. `run_chronograph_eval` | authors 623s | 10 – 60 min |
| 8. `run_nosha_eval` | not recorded | unknown (guess 10–30 min) |
| 9. figures/tables | — | <1 min |
| `run_swebench_lite` (separate) | authors 703s | 12 min – 1 h |
| **`run_all.py` total** (stages 1–9) | | **≈ 2.5 – 6 h** |
| LLM evals (4 models, needs Ollama) | authors 2,025s per model | +2 – 3 h |

`run_all.py` always re-runs stage 1. Cloning is skipped because `data/repos/*` exists, but indexing and embedding are redone, adding ~13 min. Running stages 2 and 6–9 individually (the Makefile targets) avoids that. Stage 2 alone would confirm the No-AST numbers (40,892 / 32,104 / 21.49%).

## GitHub

`origin` is `vighnesh2005/GENAI-Project` (not your account). Nothing has been pushed. To publish, add your own remote (fork or new repo), e.g. `git remote add mine <your-repo-url>`, and push `fix/authenticity` there. Local git identity is `Vardhan`; check that it's the author you want before pushing.
