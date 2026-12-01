# ChronoGraphRAG

**History- and co-change-aware code retrieval for token-budgeted coding agents.**

ChronoGraphRAG is a retrieval engine for Python repositories. It indexes every committed version of every function as deduplicated syntax-tree chunks and links them in a graph with hierarchy, dependency and temporal (evolution and co-change) edges. Results are packed into a fixed token budget and served to coding agents through six Model Context Protocol (MCP) tools.

Course project for **Gen AI, IIITDM Kurnool**.

| Author | Roll number | Email |
|---|---|---|
| N. Pranav | 123cs0004 | 123cs0004@iiitk.ac.in |
| M. Vighnesh Prasad | 123cs0052 | 123cs0052@iiitk.ac.in |
| G. V. Sai Sri Vardhan | 123cs0058 | 123cs0058@iiitk.ac.in |

---

## Contents

- [Motivation](#motivation)
- [How it works](#how-it-works)
- [Results](#results)
- [Installation](#installation)
- [Quick start](#quick-start)
- [Using it from a coding agent (MCP)](#using-it-from-a-coding-agent-mcp)
- [Reproducing the experiments](#reproducing-the-experiments)
- [Repository layout](#repository-layout)
- [Limitations](#limitations)
- [Author contributions](#author-contributions)
- [Acknowledgments](#acknowledgments)

---

## Motivation

Coding agents spend much of their prompt budget reading whole files. Retrievers that index only the current snapshot ignore two signals that version control already records:

- **How code evolved.** Questions such as *what did this function look like at commit X*, *when was this parameter added* or *why was it changed* have answers that are no longer in the current code.
- **Which functions change together.** A coupled change often needs functions that are neither called by the edited one nor textually similar, but that history shows are edited together.

ChronoGraphRAG returns, within a fixed token budget, the code an agent needs for current-code, history and coupled-change requests.

## How it works

```
 Git repos (pinned SHAs) ─► AST chunker + SHA-256 dedup ─► SQLite store (chunks, lineage) ─► FAISS dense + BM25 index
                                                                     │
                                                                     └─► D1–D4 graph + PageRank
 Working tree (dirty .py) ─┐
                           ▼
 Query ─► rule-based router (CURRENT / HISTORICAL / DIFF)
            ├─ current-code path: hybrid RRF ─► file stage ─► graph expansion
            └─ history path:      lineage + temporal (D4) expansion
                           ▼
          token-budget packer + Hot-Chunk Cache ─► six MCP tools ─► coding agent
```

**Indexing** (`src/indexer/`)
- Walks the last 200 first-parent commits that touch Python files.
- Parses changed files with Tree-sitter into module, class, method and function chunks.
- Hashes each chunk with SHA-256 and embeds only unseen hashes.
- A lineage table records every version of every symbol, with its introducing commit and message.
- Indexes the base commit as a full snapshot and excludes tests.
- Counts tokens with `cl100k_base`.
- Embeddings come from `jinaai/jina-embeddings-v2-base-code`.

**Graph** (`src/graph/graph_builder.py`)

| Axis | Edges |
|---|---|
| D1/D2 hierarchy | `CONTAINS` (repository → package → module → class → method) |
| D3 dependencies | `CALLS`, `IMPORTS` and `INHERITS`, resolved from the ASTs |
| D4 time | `EVOLVES_TO` (consecutive versions), `RENAMED_FROM` and `CO_CHANGED_WITH` (symbols modified in the same commit; large refactors are skipped) |

PageRank over these edges scores importance.

**Retrieval** (`src/router/`, `src/retriever/`, `src/graph/graph_retriever.py`)
- A rule-based router, with no LLM, sends each query to the CURRENT, HISTORICAL or DIFF strategy and extracts commit hashes and symbol hints.
- **Current-code path:**
  - Dense and BM25 rankings are fused with reciprocal rank fusion.
  - Large class chunks that have method chunks are pruned.
  - A two-stage hierarchy ranks files and boosts chunks in the top files.
  - Seeds are expanded one hop over `CONTAINS`, `CALLS`, `INHERITS` and `CO_CHANGED_WITH`.
- **History path:** expands the candidates' lineage, selects the version at the referenced commit, and attaches `EVOLVES_TO` diffs.
- Results are packed greedily into the token budget, with commit, date and message headers.

**Dual state and cache** (`src/graph/dual_state.py`, `src/graph/hot_cache.py`)
- Uncommitted Python files are chunked into separate tables and never enter committed history.
- A two-tier Hot-Chunk Cache keeps in-memory LRU maps plus per-chunk access counts in SQLite.

**As-of evaluation view** (`src/retriever/asof.py`)
- `search(as_of=C)` answers from the snapshot just before commit `C`, recomputing BM25 statistics, PageRank and graph edges from that snapshot.
- Every response is checked; anything that postdates `C` raises an error.
- Bug localization and coupling questions are derived from a commit, so they are evaluated this way. Otherwise a system could see the very fix it is asked to find.

## Results

All numbers are produced by the scripts in this repository from the raw files in [`results/`](results/). Full tables, every budget and the figures are in [`results/RESULTS.md`](results/RESULTS.md).

**Setup**

| Item | Value |
|---|---|
| Main token budget | 2,000 |
| Intervals | 95% bootstrap CIs |
| Paired differences | paired bootstrap by question (1,000 resamples, seed 42), from [`results/paired_analysis.json`](results/paired_analysis.json) |
| Localization and coupling | leakage-free *as-of* setting, on the answerable subset |
| Hardware | NVIDIA RTX 2000 Ada Generation (15.6 GiB), Xeon w5-2565X, `PYTHONHASHSEED=0` |

### Retrieval

| Task (n) | ChronoGraphRAG | VersionRAG (Flat) | Paired difference [95% CI] |
|---|---|---|---|
| HistoryQA exact-version (180) | **93.9%** [90.0, 97.2] | 85.0% | — |
| HistoryQA answer in context (180) | **94.4%** | 83.3% | — |
| SHA-free exact-version (80) | **87.5%** | 77.5% | — |
| Coupling cluster recall (43) | **70.6%** | 58.1% | +12.4 pp [+1.9, +23.0] |
| Coupling full-cluster hit (43) | **46.5%** | 30.2% | +16.3 pp [0.0, +30.2] |
| Bug localization symbol recall (45) | 33.3% | **51.1%** | −17.8 pp [−33.3, −2.2] |
| Bug localization MRR (45) | 0.183 | **0.424** | — |
| SWE-bench Lite file recall (30) | 73.3% | 60.0% | — |

VersionRAG (Flat) is our hybrid retriever with the router and lineage but no graph.

- **History questions.** Snapshot baselines (Full-File Grep, Grep with a sliding window, Dense Snapshot, BM25-Only, Repo-Map) reach at most 2.2% exact-version accuracy.
- **Coupling.** The gain comes from the co-change edges. Without temporal edges, cluster recall falls to 56.7% (paired difference +13.8 pp [+7.6, +20.8] in favour of the full system). Dependency edges (+1.3 pp [−5.0, +6.5]) and the MS-MARCO re-ranker are within noise.
- **Bug localization.** VersionRAG (Flat) is significantly better. The graph does not help localization:
  - Removing hierarchical pruning *raises* ChronoGraphRAG's recall to 46.7%.
  - Removing temporal edges changes none of the 45 answers.
- **SWE-bench Lite.** ChronoGraphRAG ties its Flat Graph variant at 2,000 tokens. At 4,000 tokens the +MS-MARCO re-ranking variant leads (86.7% vs 83.3% file recall). One issue is 3.3 pp, so these differences are not reliable.
- **Leakage.** On identical questions, moving from leaky to as-of changes ChronoGraphRAG's localization by −6.7 pp [−17.8, +2.2]. Only the Repo-Map baseline is significantly hurt (−11.1 pp).

### End-to-end answers with local LLMs

n = 40 HistoryQA questions per answerer, judged by `qwen3:14b` (never by the answerer itself), temperature 0, seed 42. Cells show deterministic / judged accuracy (%).

| Answerer | ChronoGraphRAG | VersionRAG (Flat) | Paired det. [CI] | Paired judged [CI] |
|---|---|---|---|---|
| `qwen3:4b` | 87.5 / 55.0 | 75.0 / 35.0 | +12.5 [+2.5, +25.0] | +20.0 [+7.5, +37.5] |
| `gemma3:4b` | 75.0 / 55.0 | 62.5 / 40.0 | +12.5 [0.0, +27.5] | +15.0 [+2.5, +27.5] |
| `qwen2.5-coder:3b` | 45.0 / 35.0 | 45.0 / 30.0 | ±0.0 [−12.5, +12.5] | +5.0 [−2.5, +15.0] |
| `gemma4:e4b` | 77.5 / 62.5 | 62.5 / 47.5 | +15.0 [+5.0, +27.5] | +15.0 [+5.0, +27.5] |

Paired tests favour ChronoGraphRAG for 3 of 4 answerers, but the marginal 95% CIs of the two systems overlap for every answerer. Naive baselines (Full-File Grep, Dense Snapshot) reach at most 27.5% deterministic and 2.5% judged accuracy.

### Index and cache

| | Value |
|---|---|
| Index | 5 pinned repositories (click, flask, httpx, requests, rich) |
| Commits indexed | 955 |
| Chunk occurrences → unique embedded chunks | 15,742 → 9,600 (39.0% deduplication) |
| Without AST chunking | 33,757 unique chunks (3.5×) |
| Graph | 3,256 nodes, 27,061 edges (6,636 co-change edges) |
| Hot-Chunk Cache | 163.3 ms cold → 3.04 ms warm (53.7×), 88.4% token savings vs full-file reads |

The hot-cache test runs 20 HistoryQA queries × 3 turns; the warm turns repeat the same queries. Cache timings are hardware-specific.

---

## Installation

Requires Python 3.10+; tested on Linux with Python 3.12. A CUDA GPU is optional for indexing and retrieval (the code falls back to CPU), and the reported runs used one.

```bash
git clone https://github.com/vighnesh2005/GenAI-Project.git
```
```bash
cd GenAI-Project
```
```bash
python3 -m venv .venv && source .venv/bin/activate
```
```bash
pip install -r requirements.txt
```

[`requirements.lock`](requirements.lock) pins the exact environment of the reported runs (Python 3.12, Linux x86_64, CUDA 13 PyTorch wheels):

```bash
pip install -r requirements.lock
```

`transformers` is pinned below 5 because the remote code of `jina-embeddings-v2-base-code` needs it. The end-to-end LLM evaluation additionally needs [Ollama](https://ollama.com) running locally.

## Quick start

Self-contained unit test of dual-state isolation and the Hot-Chunk Cache. It needs no index:

```bash
python -m tests.test_dual_state_and_cache
```

End-to-end search plus a check of all six MCP tools. On the first run it builds a small demo index of `click` in `data/smoke_index`:

```bash
python -m tests.smoke_test
```

Build the full index of the five pinned repositories, then ask a history question:

```bash
python -m src.indexer.cli --repos click flask httpx requests rich --commits 200
```
```bash
python -m src.retriever.mcp_server "What did Command.parse_args look like before the last change?" --repo click --budget 800
```

## Using it from a coding agent (MCP)

`src/retriever/mcp_server.py --mcp` runs a JSON-RPC MCP server over stdio. Add it to any MCP-compatible client:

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

| Tool | Purpose |
|---|---|
| `repo_outline(repo, query="", budget=800, state="auto")` | Hierarchical outline with PageRank hotspots and dirty working-tree files |
| `search(query, budget=2000, repo=None, state="auto")` | Routed retrieval over current code, history and diffs, packed to the budget |
| `graph_neighborhood(symbol_id, budget=1500)` | One-hop `CALLS`, `INHERITS`, `CONTAINS` and `CO_CHANGED_WITH` neighbours |
| `impact_analysis(symbol_id, budget=1500)` | Reverse callers, subclasses and historically co-changed symbols |
| `symbol_history(symbol_id, limit=5, budget=1500)` | Chronological `EVOLVES_TO` diffs with commit messages |
| `session_stats()` | Cache hit rate, cumulative token savings and dirty files |

## Reproducing the experiments

Linux, Python 3.12, NVIDIA GPU. The LLM judge needs about 10 GB of VRAM. The times below are from our run.

Before any of the steps below, fix the hash seed:

```bash
export PYTHONHASHSEED=0
```

PYTHONHASHSEED=0 is required because call-edge extraction iterates over sets.

**1. Main pipeline (about 41 minutes).** `run_all.py` runs these steps in order:
- Indexes the 5 pinned repositories (AST and no-AST).
- Builds the HistoryQA, localization and coupling benchmarks.
- Runs all baselines, ChronoGraphRAG and the ablations in three settings: leaky/all, as-of/answerable and leaky/answerable.
- Runs the SHA-free test and the hot-cache benchmark.
- Regenerates `results/RESULTS.md`, `results/figures/` and `results/tables/`.

```bash
python run_all.py
```

**2. SWE-bench Lite (about 10 minutes).** 30 instances, each indexed at its own base commit:

```bash
make swebench
```

**3. End-to-end LLM evaluation through Ollama (about 33 minutes for all four answerers).** First pull the models:

```bash
ollama pull qwen3:4b && ollama pull gemma3:4b && ollama pull qwen2.5-coder:3b && ollama pull gemma4:e4b && ollama pull qwen3:14b
```

Then run the evaluation:

```bash
make llm-eval
```

**4. Paired statistics, tables and figures.**

```bash
make analysis figures
```

**5. Integrity check.** Recompute every summary from its per-question raw file:

```bash
python -m tests.test_raw_results --verify results/experiment_summary*.json results/chronograph_summary*.json results/nosha_summary.json results/swebench_lite_summary.json results/llm_eval_{qwen3_4b,gemma3_4b,qwen25coder3b,gemma4_e4b}_summary.json
```

**6. Unit and smoke tests.**

```bash
make test
```

Upstream repositories are cloned at the fixed commits in `UPSTREAM_PINS` (`src/config.py`), and benchmark generation is seeded, so a fresh clone rebuilds the same commit window and the same questions. Every result summary records its hardware and package versions in an `environment` block.

## Repository layout

```
src/
  config.py              paths, pinned upstream commits, budgets, model and device settings
  indexer/               git history walker, Tree-sitter chunker, dedup, FAISS + BM25 index, CLI
  graph/                 D1–D4 graph builder, ChronoGraphRAG retriever, dual state, Hot-Chunk Cache
  retriever/             VersionRAG (Flat) hybrid retriever, as-of view, MCP server / CLI
  router/                rule-based CURRENT / HISTORICAL / DIFF router
  llm.py                 cached Ollama client used by the LLM evaluation
  eval/                  benchmark builders, baselines, evaluation runners, paired statistics,
                         table and figure generation
tests/                   unit, isolation, integrity and smoke tests
results/                 per-question raw files (*_raw.jsonl), summaries, RESULTS.md, figures/, tables/
run_all.py               end-to-end pipeline
Makefile                 individual pipeline stages and the test suite
```

`data/` holds the cloned repositories, indices, benchmarks and the LLM cache. The pipeline builds it and git ignores it.

## Limitations

- Localization and coupling questions are drawn only from commits whose ground-truth symbols survive to HEAD. That uses future information even in the as-of setting.
- Documentation files ending in `.py` are indexed.
- Timings are hardware-specific.
- Samples are small: one localization question is 2.2 pp and one SWE-bench Lite issue is 3.3 pp.
- SWE-bench Lite results of embedding-based systems shift by a few issues across hardware.
- Coupling has no router, lineage, hybrid or AST ablations.
- The judge is a single LLM without human calibration.
- Dual state is not evaluated.
- Only Python is supported.

## Author contributions

- **N. Pranav:** four-axis code graph; benchmark curation (HistoryQA, SHA-free, bug localization, coupling and SWE-bench Lite harnesses); baseline retrieval implementations; retrieval metrics (recall, MRR, cluster recall); result tables.
- **M. Vighnesh Prasad:** incremental git/AST deduplication indexer; dual-state isolation; Hot-Chunk Cache; the as-of protocol and answerable-subset evaluation of localization and coupling; local multi-LLM evaluation with an independent judge.
- **G. V. Sai Sri Vardhan:** MCP server; statistical analysis; evaluation integrity checks; manuscript and figures.

## Acknowledgments

We thank the maintainers of the open-source projects we build on: Tree-sitter, FAISS, Hugging Face, Sentence-Transformers, Ollama and SWE-bench. The benchmark repositories are click, flask, httpx, requests and rich; SWE-bench Lite instances come from requests, flask, seaborn, pylint and pytest.
