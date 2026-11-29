# ChronoGraphRAG: Hierarchical, Relational, Temporal, and Dual-State Code Retrieval for Token-Efficient Coding Agents

**ChronoGraphRAG** is an MCP-enabled retrieval layer built for coding agents (**Antigravity, Codex, Claude Code, Cursor**). It models Python codebases across four orthogonal axes:
1. **Hierarchy (`D1–D2`)**: `Repo → Package → Module → Class (skeleton + docstring) → Method / Function` via `tree-sitter-python`.
2. **Dependencies (`D3`)**: AST-extracted `CALLS`, `INHERITS`, and `IMPORTS` edges + PageRank centrality.
3. **Commit Time (`D4`)**: Normalized SHA-256 content-hash deduplication, SQLite `lineage` (`EVOLVES_TO`, `RENAMED_FROM`), and historical `CO_CHANGED_WITH` commit coupling.
4. **Dual State (`WORKING_TREE` vs. `COMMITTED_HISTORY`)**: Strictly isolates live uncommitted edits (`git status --porcelain`) from immutable committed git history, backed by a two-tier **Hot-Chunk LRU & SQLite Frequency Cache**.

All experimental artifacts live in [`results/`](results/) and the final report, written in the course template, is [`report/main.pdf`](report/main.pdf) (source `report/main.tex`). The older `GenAI_IIITDM2026.pdf` and `paper/` predate the audit and their numbers are superseded.

---

## Quick Start (Fresh Clone)

### 1. Environment Setup (Python 3.10+)
```bash
git clone https://github.com/vighnesh2005/GenAI-Project.git
cd GenAI-Project

python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# Linux / macOS:
# source .venv/bin/activate

pip install -r requirements.txt

# Reproducible option: install the exact versions that passed both tests
# (Python 3.12, Linux x86_64; includes CUDA 13 torch wheels):
# pip install -r requirements.lock
```

### 2. Verify Installation & Run Smoke Tests
```bash
# Self-contained unit test for Dual-State isolation & Hot-Chunk Cache (no prior index needed):
python -m tests.test_dual_state_and_cache

# End-to-end search + 6-tool MCP server test (auto-builds a quick click demo index on first run):
python -m tests.smoke_test
```

### 3. Attach to Antigravity / Codex / Claude Code (6-Tool MCP Server)
Add this server to your MCP client config (e.g., `mcp_config.json` / `.codex/config.toml`):
```json
{
  "mcpServers": {
    "chronographrag": {
      "command": "python",
      "args": ["-m", "src.retriever.mcp_server", "--mcp"],
      "cwd": "/path/to/GenAI-Project"
    }
  }
}
```
### Exposed Agentic MCP Tools
1. `repo_outline(repo, query="", budget=800, state="auto")` — Coarse-to-fine D1–D2 skeleton + PageRank hotspots + dirty working-tree files.
2. `search(query, budget=2000, mode="auto", repo=None, state="auto")` — 4-axis retrieval (`CURRENT`, `HISTORICAL`, `DIFF`, `DIFF_WORKING`) with hot-cache acceleration and exact line ranges.
3. `graph_neighborhood(symbol_id, budget=1500)` — 1-hop `CALLS`, `INHERITS`, `CONTAINS`, and `CO_CHANGED_WITH` neighbors.
4. `impact_analysis(symbol_id, budget=1500)` — Blast-radius analysis (reverse callers, subclasses, historically co-changed functions) before editing.
5. `symbol_history(symbol_id, limit=5, budget=1500)` — Chronological `EVOLVES_TO` diffs and commit rationale.
6. `session_stats()` — Live Hot-Chunk Cache hit rate, cumulative token savings vs. full-file reads, and `WORKING_TREE` dirty files.

---

## Key Verified Results

<!-- BEGIN GENERATED RESULTS (src/eval/export_readme_results.py; do not edit by hand) -->

All numbers below are generated from `results/` by `src/eval/export_paper_numbers.py` (same values and rounding as the report). Main budget 2,000 tokens; 95% bootstrap CIs; "paired" = paired bootstrap by question (1,000 resamples, seed 42), from `results/phase2_analysis.json`. Hardware: NVIDIA RTX 2000 Ada Generation (15.6 GiB), Xeon w5-2565X; `PYTHONHASHSEED=0`. Commit-derived tasks use the leakage-free **as-of** setting on the answerable subset (see Corrections). Full tables: [`results/RESULTS.md`](results/RESULTS.md), report: [`report/main.pdf`](report/main.pdf).

| Task (n) | ChronoGraphRAG | VersionRAG (flat) | Paired difference [95% CI] | Verdict |
|---|---|---|---|---|
| HistoryQA exact-version (n=180) | 93.9% [90.0, 97.2] | 85.0% | — | ChronoGraphRAG ahead; snapshot baselines ≤ 2.2% |
| HistoryQA answer in context (n=180) | 94.4% | 83.3% | — | ChronoGraphRAG ahead |
| SHA-free exact-version (n=80) | 87.5% | 77.5% | — | ChronoGraphRAG ahead |
| Coupling cluster recall, as-of (n=43) | 70.6% | 58.1% | +12.4 pp [+1.9, +23.0] | ChronoGraphRAG significantly ahead |
| Coupling full-cluster hit, as-of (n=43) | 46.5% | 30.2% | +16.3 pp [0.0, +30.2] | borderline (CI touches 0) |
| Bug localization symbol recall, as-of (n=45) | 33.3% | 51.1% | −17.8 pp [−33.3, −2.2] | **VersionRAG significantly ahead** |
| Bug localization MRR, as-of (n=45) | 0.183 | 0.424 | — | VersionRAG ahead |
| SWE-bench Lite file recall @2,000 (n=30) | 73.3% | 60.0% | — | tie with ChronoGraph (Flat Graph) 73.3%; at 4,000 tokens +MS-MARCO leads (86.7% vs 83.3%) |

**Graph ablations** (as-of, paired; each value = full ChronoGraphRAG − ChronoGraphRAG without the component, so positive means the component helps):
- Temporal co-change edges (D4): +13.8 pp coupling recall [+7.6, +20.8] (significant); ±0.0 pp localization (identical results on all 45 questions).
- Dependency edges (D3): +1.3 pp coupling [−5.0, +6.5], +2.2 pp localization [−4.4, +11.1]; both n.s.
- Hierarchical pruning: −13.3 pp localization [−26.7, 0.0], i.e. the system does better without it.

**Leakage.** Moving from leaky to as-of changes ChronoGraphRAG localization by −6.7 pp [−17.8, +2.2]. Only Repo-Map is significantly hurt (−11.1 pp). VersionRAG already led under the leaky protocol (44.4% vs 40.0%).

**End-to-end local LLMs** (n=40 per answerer, judge `qwen3:14b` for all, temperature 0, seed 42). Deterministic / judged accuracy with ChronoGraphRAG vs VersionRAG context:

| Answerer | ChronoGraphRAG det / judge | VersionRAG det / judge | Paired det [CI] | Paired judge [CI] | Refusals (of 160) |
|---|---|---|---|---|---|
| `qwen3:4b` | 87.5 / 55.0 | 75.0 / 35.0 | +12.5 [+2.5, +25.0] | +20.0 [+7.5, +37.5] | 0 |
| `gemma3:4b` | 75.0 / 55.0 | 62.5 / 40.0 | +12.5 [0.0, +27.5] | +15.0 [+2.5, +27.5] | 12 |
| `qwen2.5-coder:3b` | 45.0 / 35.0 | 45.0 / 30.0 | ±0.0 [−12.5, +12.5] | +5.0 [−2.5, +15.0] | 117 |
| `gemma4:e4b` | 77.5 / 62.5 | 62.5 / 47.5 | +15.0 [+5.0, +27.5] | +15.0 [+5.0, +27.5] | 86 |

The paired tests favour ChronoGraphRAG for 3 of 4 answerers, but the marginal 95% CIs of the two systems overlap for every answerer. Naive baselines (Full-File Grep, Dense Snapshot) reach at most 27.5% deterministic / 2.5% judged.

**Hot-Chunk Cache** (20 HistoryQA queries × 3 turns, hardware-specific): 163.3 ms cold → 3.04 ms warm, 53.7× speedup, 88.4% cumulative token savings vs full-file reads. The warm turns repeat the same queries.

**Index** (5 pinned repos, 955 commits): 15,742 chunk occurrences → 9,600 unique embedded chunks (39.0% dedup); graph 3,256 nodes / 27,061 edges. Without AST chunking: 33,757 unique chunks (3.5×).

<!-- END GENERATED RESULTS -->

The numbers originally reported for this project, and why they changed, are in the report appendix and in [`PHASE2_REPORT.md`](PHASE2_REPORT.md) (claim-by-claim HOLDS / WEAKER / NO LONGER HOLDS).

---

## Corrections & Reproducibility

The project was audited and re-run on branch `fix/authenticity`. Every step, with its command, runtime and outcome, is in [`AUDIT_LOG.md`](AUDIT_LOG.md). The changes that affect results:

- **Dependency pin.** `transformers>=5` breaks the remote code of `jina-embeddings-v2-base-code`. `requirements.txt` pins `transformers<5` and a matching `sentence-transformers<6`; [`requirements.lock`](requirements.lock) is the exact environment of the reported runs.
- **Pinned repositories.** The indexer clones each benchmark repository at a fixed commit (`UPSTREAM_PINS` in `src/config.py`) instead of the moving branch tip. The pins are recorded in every result's `environment` block.
- **Base-snapshot bug.** A `git ls-tree` pathspec matched no files, so each repository's base snapshot was empty: untouched code was missing, and first edits looked like new functions, which created spurious co-change groups. Fixed and re-indexed. `tests/test_index_coverage.py` checks the indexed file count at HEAD against `git ls-tree`. Old vs new index statistics are in the report (Table "Index and 4-axis graph statistics").
- **Benchmark leak.** Localization and coupling searched HEAD, which already contains the fixing commit. All systems now answer **as-of** the snapshot before that commit (`src/retriever/asof.py`; every response is audited for future content). Primary results use the answerable subset; leaky results on identical questions are reported alongside.
- **Smoke-test contamination.** The smoke test wrote into `data/index`. It now uses `data/smoke_index`, and the cache benchmark runs on a temporary index copy with an md5 check.
- **LLM judge.** The judge parser treated the string `"false"` as true and took the first match. It now strips `<think>` blocks, accepts only booleans, and takes the last verdict. The original evaluation was **self-judged for 3 of 4 answerers** (n=16). Every answerer is now judged by `qwen3:14b` on n=40.
- **Integrity.** Each evaluation writes per-question raw files, and `tests/test_raw_results.py --verify` recomputes every summary from them. `PYTHONHASHSEED=0` is required because call-edge extraction iterates over sets. Report numbers come from `src/eval/export_paper_numbers.py`, and `tests/test_report_numbers.py` fails if a number is typed into the report prose.
- **Not reproduced:** the original "RTX 3050 4 GB" and "CPU-friendly" claims (all reruns used the GPU listed above), and the original timings (hardware not recorded).

### Exact reproduction commands

Linux, Python 3.12, NVIDIA GPU. The LLM judge needs about 10 GB of VRAM. Times are from our run.

```bash
python3 -m venv .venv && source .venv/bin/activate
```
```bash
pip install -r requirements.lock
```
```bash
export PYTHONHASHSEED=0
```

Index the 5 pinned repos (AST and No-AST), build the benchmarks, then run HistoryQA, SHA-free, localization and coupling in the leaky/all, leaky/answerable and as-of/answerable settings, and the hot cache. About 41 min.
```bash
python run_all.py
```

SWE-bench Lite, 30 instances, each indexed at its base commit. About 10 min.
```bash
python -m src.eval.run_swebench_lite
```

End-to-end LLM evaluation through Ollama, with an independent judge. About 33 min for all four.
```bash
ollama pull qwen3:4b && ollama pull gemma3:4b && ollama pull qwen2.5-coder:3b && ollama pull gemma4:e4b && ollama pull qwen3:14b
```
```bash
for pair in qwen3:4b=qwen3_4b gemma3:4b=gemma3_4b qwen2.5-coder:3b=qwen25coder3b gemma4:e4b=gemma4_e4b; do python -m src.eval.run_llm_eval --provider ollama --model "${pair%%=*}" --judge-model qwen3:14b --per-type 10 --budget 2000 --temperature 0 --seed 42 --systems full_file_grep dense_snapshot versionrag_flat chronographrag --out-stem "llm_eval_${pair#*=}"; done
```

Paired statistics, then check every summary against its raw file.
```bash
python -m src.eval.analyze_phase2
```
```bash
python -m tests.test_raw_results --verify results/experiment_summary*.json results/chronograph_summary*.json results/nosha_summary.json results/swebench_lite_summary.json results/llm_eval_{qwen3_4b,gemma3_4b,qwen25coder3b,gemma4_e4b}_summary.json
```

Tables, figures, report numbers, README block and the PDF (`report/main.pdf`).
```bash
python -m src.eval.generate_figures_and_tables
```
```bash
make report PYTHON=python && python -m src.eval.export_readme_results
```

Unit tests (10 modules).
```bash
make test PYTHON=python
```
