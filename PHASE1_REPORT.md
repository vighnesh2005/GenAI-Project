# PHASE1_REPORT — code fixes on `fix/authenticity` (2026-11-29)

Scope: fix the code; **no full evals were run**. Only unit tests and 5-question sanity runs were executed, and every sanity output was written to a scratch directory, never to `results/`. Nothing in `results/` or `paper/` was hand-edited. The only `results/` change is `historyqa_generation_report.json`, which `build_historyqa` rewrote during the benchmark rebuild. Every command, with its runtime and outcome, is in [AUDIT_LOG.md](AUDIT_LOG.md) (entries 25–57).

## Commits

| Commit | Change |
|---|---|
| `89c4068` | housekeeping: STATUS.md, audit log, lockfile note in README |
| `9beeb2d` | **Fix 1**: pinned upstream SHAs, isolated smoke test, embedding device option + hardware in every summary |
| `3bac758` | **Indexer bug fix** (found during Fix 2): empty base snapshot (`git ls-tree` pathspec matched no `.py` files) |
| `e68ffec` | **Fix 2**: as-of (leakage-free) Localization and Coupling for every system |
| `0717953` | **Fix 3**: per-question raw outputs; summaries computed from raw files |
| `2bf3277` | **Fix 4**: graph ablations reported on Localization *and* Coupling, in every setting |
| `ce01d70` | **Fix 5**: LLM harness (versionrag_flat, judge ≠ answerer, seed/temperature, N=40) |

---

## Fix 1: Reproducibility

**What changed**
- `src/config.py`
  - `UPSTREAM_PINS`: the 5 repos' full SHAs, from STATUS.md.
  - Device handling: `EMBED_DEVICE` (`VERSIONRAG_DEVICE`, values auto/cuda/cpu), `set_embed_device()`, `resolve_device()`, and `_load_on_device()`, which falls back to CPU (logged) if a CUDA load fails.
  - `load_code_embedder(device=)` and a new `load_cross_encoder()`.
  - `ACTIVE_DEVICES` records where each model actually loaded.
- `src/indexer/cli.py: clone_repo()`: fetches exactly the pinned SHA (`git fetch --depth N origin <sha>` + detached checkout), moves an existing clone to the pin, and raises if the pin can't be fetched. New flags `--device` and `--repos-dir`. `index_report.json` gains an `environment` block.
- `src/runtime_env.py: runtime_env()`: requested and loaded device, CPU, cores, RAM, GPU name and VRAM, Python, platform, package versions, upstream pins. Every summary JSON now gets it as `"environment"` (experiment, chronograph, nosha, swebench, llm_eval, index and reembed reports).
- Rerankers in `src/graph/graph_retriever.py` and `src/eval/run_swebench_lite.py` now load through `load_cross_encoder`, so they use the same device setting.
- `tests/smoke_test.py`: uses only `data/smoke_index` and `data/smoke_repos`, and asserts that `data/index` is byte-unchanged (`[Isolation OK]`).

**Tests added**
- `tests/test_reproducibility.py` (5 tests): the pins cover all repos; a clone lands on the pin, not the branch tip; an existing clone gets moved to the pin; a bad pin raises; device resolution; `runtime_env` fields.

**Sanity output**
- **Smoke test:** passes in 36s. It clones click at pin `08b803c`, returns the same top hits as the CPU run, and leaves `data/index` md5-identical.
- **Pins:** all 5 real clones are already at their pin, so re-cloning was a no-op.
- **GPU vs CPU embedding:** on 300 real chunks, CPU embeds 11.9 chunks/s and CUDA 61.4 chunks/s (5.2×). Minimum cosine between the two is 1.000000 and the largest absolute difference 3.4e-7, so switching device doesn't change retrieval in practice.

## Indexer base-snapshot bug (fixed after asking you; you chose "Fix + rebuild")

**What changed**
- `VersionRAGIndexer._list_py_files_at_commit` ran `git ls-tree -r --name-only <sha> -- '*.py'`. `ls-tree` doesn't glob-match pathspecs, so it returned **0 files** in all 5 repos and the window's base snapshot was empty. Consequences:
  - files never touched inside the 200-commit window were missing from the index (click 10, rich 38, flask 1, requests 1);
  - every symbol's lineage began at its file's first in-window commit;
  - files first touched by a commit made all their symbols look "created together" in that commit, which produced spurious co-change groups.
- The fix lists every path and filters `.py` in Python, and raises on a git error. The file filter is now `VersionRAGIndexer.is_indexable_path`, shared with the new test.

**Tests added**
- `tests/test_index_coverage.py`:
  - synthetic case: a nested file that is never touched in the window is indexed from the base commit;
  - real-index case: for each repo, the `.py` files indexed at HEAD must equal `git ls-tree -r <head>` filtered by the indexer's own rule (`.py`, not vendored, not a test file) and non-empty.
- The existing filter excludes test files but **not** `docs/`. That's unchanged; `docs/*.py` files are indexed, as they always were.
- On the old index the real-index test **failed** (click missing `examples/…`). On the rebuilt index it passes: click 30, flask 35, httpx 23, requests 22, rich 144 files.

**Rebuild:** the old artifacts are archived as `data/index_v0` and `data/benchmarks_v0`, for the appendix rerun. The new index was built on GPU in 196s. The benchmarks were rebuilt with the same `RANDOM_SEED=42` and unchanged builder logic, so only the bug fix changed the questions.

### Index statistics: old (v0, buggy) vs new (v1, fixed)

The paper's index numbers should be regenerated from the v1 column (`data/index/index_report.json`, `data/index/graph4d_stats.json`).

| Metric | v0 (README / 2026-11-28 rebuild) | v1 (fixed) | Δ |
|---|---:|---:|---:|
| Commits scanned | 955 | 955 | 0 |
| Chunk occurrences | 14,824 | **15,742** | +918 |
| Unique embedded chunks | 8,933 | **9,600** | +667 |
| Dedup | 39.74% | **39.02%** | −0.72 pp |
| HEAD chunks | 3,017 | **3,207** | +190 |
| Lineage rows | 11,737 | **12,469** | +732 |
| Index size | 86.16 MB (README: 82.37 MB) | **91.39 MB** | +5.23 MB |
| Embed time | 729.71 s (CPU) / README 129.25 s | **176.23 s (CUDA, RTX 2000 Ada)** | hardware-dependent |
| Graph nodes | 3,056 | **3,256** | +200 |
| Graph edges (total) | 26,162 | **27,061** | +899 |
| CONTAINS | 3,051 | 3,251 | +200 |
| CALLS | 6,925 | 7,289 | +364 |
| IMPORTS | 592 | 692 | +100 |
| INHERITS | 198 | 209 | +11 |
| EVOLVES_TO | 8,112 | 8,630 | +518 |
| CO_CHANGED_WITH | 6,930 | **6,636** | **−294** (spurious "first in-window touch" groups removed) |
| RENAMED_FROM | 354 | 354 | 0 |

### Benchmarks: v0 vs v1 (same seed, same builders)

| Benchmark | Count v0 → v1 | Same question in v0 | Notes |
|---|---|---:|---|
| HistoryQA | 200 / 180 eval / 20 sanity → same | 20 / 180 | pools 5330/189/5330/3241 → 5606/209/5606/3363, so the seeded sample differs |
| Localization | 50 → 50 | 34 / 50 | 93 → 99 eligible commits |
| Coupling | 50 → 50 | 44 / 50 | 106 → 107 eligible commits |
| SWE-bench Lite | 30 → 30 | **30 / 30, byte-identical** | see below |

**SWE-bench is unaffected.** `run_swebench_lite.py` checks out its own repos at each instance's `base_commit`, lists files with its own `git ls-tree -r` without a pathspec (`run_swebench_lite.py:173`), and never calls `VersionRAGIndexer`. The refetched instance list is byte-identical to v0. It only shares graph_builder's AST helper functions, which the refactor left unchanged.

## Fix 2: As-of evaluation (the leakage fix)

**What changed**
- `src/retriever/asof.py` (new).
  - **`AsOfIndex`** loads index metadata once and serves cached **`AsOfView`** objects per (repo, C).
  - **`AsOfView`**, everything visible before C:
    - **Snapshot:** for each symbol, the lineage version alive at C^, i.e. `first_commit < C ≤ last_commit`.
    - **Visible lineage:** rows whose `first_commit` is before C, so C's own message and any later message are excluded.
    - **Ranking corpus:** the dense matrix, with BM25 IDF/avgdl recomputed on it (same formula as rank_bm25).
    - **C^ files:** read via `git cat-file`.
    - **C^ graph:** built by `compute_graph` from C^ file text (CALLS/IMPORTS/INHERITS), C^ symbols (CONTAINS), and lineage before C (CO_CHANGED_WITH, EVOLVES_TO, RENAMED_FROM). PageRank runs over the same 5-repo node set as the stored graph.
  - **`audit_response()`** returns every item whose (symbol, version) wasn't introduced before C, every item from a commit ≥ C, every file/window item not read at C^, and every message from C or later that appears in the context.
- `src/graph/graph_builder.py`: `compute_graph()` extracted from `Graph4DBuilder.build()`. Under a fixed `PYTHONHASHSEED`, old and new code give identical output, row order included.
- `search(..., as_of=<sha>)` added to all retrievers and baselines:
  - `VersionRAGRetriever`: dense, BM25, HEAD filter, `_fetch_chunk_rows` and every lineage query.
  - `ChronoGraphRetriever`: PageRank, skeletons, module PR, file imports and class→method map swapped to the C^ graph view; graph-neighbor edges and rows; temporal lineage queries; the hot-cache key includes the as-of commit; the working tree is never read.
  - Baselines: `FullFileGrepBaseline`, `GrepSlidingWindowBaseline` and `RepoMapBaseline` read C^ blobs or the C^ graph. In as-of mode `is_head` is always False.
- `src/eval/eval_settings.py` (new):
  - flags `--setting asof|leaky` (CLI default asof), `--questions answerable|all`, `--sections`, `--limit` and `--out-dir`;
  - `prepare_commit_questions()` adds `n_gt`, `n_gt_pre` and `answerable_asof` to each question, and recomputes the coupling token-savings denominator from C^ files (the HEAD value is kept as `gt_full_files_tokens_head`);
  - `audited()` raises `AsOfError` on any leak in an as-of response.
- `run_experiments.py` and `run_chronograph_eval.py` take these flags. Output files carry a suffix such as `_asof_answerable`. The original configuration (leaky, all, every section) keeps the original filenames.

**Tests added**
- `tests/test_asof.py` (5 tests). It builds a synthetic git repo with version markers in the code and in every commit message:
  - c1: alpha and delta co-change, before C;
  - C (c2): changes alpha and gamma, adds `zeta`, and makes alpha call zeta;
  - c3: a later change;
  - c4: a HEAD commit with no `.py` change (see the HEAD trap below).

  It indexes the repo with a deterministic fake embedder and checks:
  1. The C^ snapshot has only pre-C versions. HEAD isn't an indexed commit, and the test covers this.
  2. The graph view has no co-change that happens only in C, no CALLS edge added by C, and no node created in C or later. As a control, the stored HEAD graph does have them.
  3. As-of BM25 equals `rank_bm25` on the same corpus, and dense scores equal exact inner products.
  4. Subset selection works, and `audited()` raises on a leaky response.
  5. **315 as-of responses** (15 system variants × 7 queries × 3 budgets) contain no item, edge-derived item, code or message from C or later. As a control, all 315 leaky counterparts do leak.

**Sanity output**
- **Leaky mode is unchanged:** **336/336** responses identical between the pre-Fix-2 code and the new code (12 systems × 5 localization + 5 coupling + 4 HistoryQA questions × 2 budgets; latency excluded).
- **5-question runs:** `run_experiments --sections localization` in both settings and `run_chronograph_eval --sections localization coupling --setting asof` both complete, with 0 audit violations.

### Design decisions

1. **Answerability (your call):** primary tables use the answerable subset in **both** settings. On the rebuilt benchmarks that is **45/50 localization** questions (72/78 GT symbols exist at C^) and **43/50 coupling** questions (152/160). The earlier 44/41 were measured on the buggy v0 index. Every raw row carries `n_gt`, `n_gt_pre` and `answerable_asof`. The appendix is leaky on all 50 questions, written under the original filenames.
2. **C^ is the previous commit in the indexed first-parent, `.py`-touching window.** For `.py` content that is identical to C's first parent.
3. **As-of mirrors leaky step for step.** Leaky ranks over all indexed versions and then keeps HEAD chunks; as-of ranks over versions visible before C and then keeps C^ chunks. The only difference between the settings is the time cutoff. Other repos' chunks stay in the ranking corpus, as in leaky; questions are repo-filtered anyway.
4. **BM25 IDF is recomputed per cutoff.** A global IDF would count chunk versions from after C. Document text follows the indexer exactly (`MAX(path)` over the occurrences visible before C).
5. **The graph is recomputed per question commit, at query time.** It takes about 0.6s per distinct commit and is cached. The stored index is never rebuilt or written. PageRank keeps all 5 repos so its max-normalisation matches leaky.
6. **The HEAD trap.** In httpx and requests the HEAD commit doesn't touch `.py`, so it isn't in `commits`, and the original SQL's `COALESCE(commit_order, 0)` makes those HEAD rows look like order 0. The as-of filters require a real commit row and never use `is_head` rows.
7. **The audit runs on every as-of response** and raises instead of scoring a leak. Messages of commits ≥ C shorter than 20 characters, or also used by an earlier commit, are left out of the message check to avoid false alarms.
8. **The benchmark builders still pick commits whose GT symbols survive to HEAD.** This is a selection bias that uses the future, not a retrieval leak, and it's unchanged so the questions stay builder-generated. Raw files let you re-slice if you want it reported.

## Fix 3: Per-question raw outputs

**What changed**
- `src/eval/raw_results.py` (new): `RawWriter`, `read_raw`, `ci_block`, `summarize_by_system_budget`.
- `run_chronograph_eval.py` writes one row per question × system × budget, and the summary is built by reading those files back. Every block has `n`, and the summary lists its raw files. Files:
  - `chronograph_historyqa_raw.jsonl`
  - `chronograph_nosha_raw.jsonl`
  - `chronograph_localization_raw{sfx}.jsonl`
  - `chronograph_coupling_raw{sfx}.jsonl`
  - `chronograph_hotcache_raw.jsonl` (one row per query × turn)
- Hot cache: cold/warm latency and speedup are now derived from the raw rows. The chunk-level counters live inside the cache, so they're kept separately as `cache_internal_stats`.
- `run_nosha_eval.py` writes `nosha_raw.jsonl` and builds its summary from it.

**Tests added**
- `tests/test_raw_results.py`: helper round-trip, and summary equal to `bootstrap_ci`. With `--verify <summary>` it recomputes every block from the raw files and checks that there are no duplicate rows and that `n` equals the number of questions.

**Sanity output**
- The full chronograph run (all 5 sections, as-of, limit 5) and nosha (limit 5) both complete.
- Localization and coupling numbers are identical to the Fix 2 sanity run, so the restructure didn't change scoring.
- `--verify` passes. Raw row counts: HistoryQA 25, nosha 10, localization 180, coupling 70; nosha eval 25.

## Fix 4: Ablations always reported

**What changed**
- `chrono_no_deps`, `chrono_no_temporal` and `chrono_no_hier` now also run on **Coupling**; they were localization-only. They use the same retriever objects and flags, so the computation is unchanged.
- `REQUIRED_ABLATIONS` guard: the run raises if either section's summary lacks them, and the summary records `ablations_reported`.
- `run_all.py` and the Makefile `eval`/`chronograph` targets run three configurations:
  - appendix: leaky, all 50 questions, original filenames;
  - primary: as-of, answerable;
  - primary: leaky, answerable.

**Sanity output**
- Localization + coupling, limit 5, in both settings: all 3 ablations are present at every budget (localization 500/1000/2000/4000, coupling 2000/4000).
- `test_raw_results --verify` passes.

## Fix 5: LLM eval harness (code only, nothing run against a model)

**What changed**
- `src/llm.py: CachedLLMClient(temperature, seed)`:
  - forwarded to Ollama (`options.temperature`, `options.seed`), OpenCode (`temperature`, `seed`) and Anthropic (`temperature` only; the API has no seed);
  - both become part of the cache key only when non-default, so historical keys are unchanged.
- `src/eval/run_llm_eval.py`:
  - **`versionrag_flat`** system, using the same configuration and call as in the chronograph HistoryQA/SHA-free parts;
  - **judge defaults to a different model** (`JUDGE_CANDIDATES`; Ollama answerer qwen3:4b → judge gemma3:4b, every other answerer → qwen3:4b). A judge equal to the answerer is refused unless `--allow-same-judge` is passed. `--judge-provider` is also available;
  - `--per-type` is validated against the pool, so 10 gives N=40;
  - `--temperature`, `--seed` (default 42), `--limit` and `--out-dir`;
  - the summary records answerer, judge, `same_as_answerer`, temperature, seed, per_type and qids.

**Tests added**
- `tests/test_llm_eval_harness.py` (4 tests): judge defaults; per_type 10 gives 40 (10 per type); provider payload and cache key; a 5-question sanity run over all 4 systems with **stubbed** answerer and judge and a temp cache. No model is called, and `data/llm_cache.sqlite` is not created.

---

## Pre-existing issues noticed and left as they were (not part of the requested fixes)

- **CALLS edge row order is nondeterministic across runs**: `_collect_calls_and_refs` returns a `set`, and string hashing is randomized per process. The edge multiset is identical. Ties in graph expansion could resolve differently between index builds; `PYTHONHASHSEED=0` makes it deterministic.
- **The hot-cache benchmark writes `chunk_access_stats` into `data/index/versionrag.sqlite`** (`HotChunkCache.flush_stats`), so that section mutates the index DB. The query cache itself is in-memory, so "cold" runs really are cold.
- **The graph builder treats the window's base commit as one co-change group.** That's harmless in real repos, where the group has more than 12 symbols and is skipped.
- **`generate_figures_and_tables.py` still reads `experiment_summary.json` / `chronograph_summary.json`**, which is the appendix configuration (leaky, all 50). `run_all.py` prints a warning about this.
- **Stale numbers:** README, STATUS.md and the paper still show v0 index numbers and the original results.

## Blockers for Phase 2

1. **Figures and tables:** wire the primary files (`*_asof_answerable*`, `*_leaky_answerable*`) into `generate_figures_and_tables.py` and put **n in every table caption** (each summary block now carries `n`). Keep the original full-50 leaky numbers in a clearly labelled appendix table.
2. **Ollama is not installed**, and the 4 models (qwen3:4b, gemma3:4b, gemma4:e4b, qwen2.5-coder:3b) aren't pulled. You need to install it; I didn't.
3. **No-AST index (`data/index_no_ast`) is not built yet.** Without it, `ablation_no_ast` is skipped.
4. **Regenerate paper and README index numbers** from the v1 column above.
5. **The appendix on the exact original questions** needs `data/index_v0` + `data/benchmarks_v0`. There's no `--index-dir`/`--benchmark-dir` plumbing for that rerun yet. Otherwise use the v1 leaky/all run, labelled as the "original protocol" on the rebuilt index.

## Estimated runtime for the full Phase-2 rerun (this machine, GPU)

The estimates come from per-search latencies in the sanity raw files plus measured fixed costs (index 196s, about 10s of model load per eval process, about 0.6s per as-of graph view).

| Step | Basis | Estimate |
|---|---|---|
| 1. AST index | measured (CUDA) | 3–4 min |
| 2. No-AST index | ~33k+ windows at ~61 chunks/s | 10–15 min |
| 3–5. Benchmark builders + SWE-bench list fetch | measured | <15 s |
| 6a. run_experiments HistoryQA + localization (leaky, all) | 8 systems ≈ 377 ms per question-budget × 180 × 5, plus localization, plus No-AST ablation | 8–12 min |
| 6b/6c. run_experiments localization as-of / leaky (answerable) | 0.63 s / 0.28 s per question-budget × 45 × 4 | 2–3 min + 1–2 min |
| 7a. run_chronograph_eval all sections (leaky, all) | HistoryQA 170 ms × 900; localization/coupling ~0.5 s per question-budget; hot cache 60 searches | 5–7 min |
| 7b. chronograph localization + coupling as-of | ~1 s per question-budget × 45×4 + 43×2, plus ~88 graph views | 5–7 min |
| 7c. chronograph localization + coupling leaky (answerable) | | 2–3 min |
| 8. SHA-free | 5 systems × 80 | <1 min |
| 9. Figures | | <1 min |
| **`run_all.py` total** | | **≈ 40–55 min** |
| SWE-bench Lite eval (separate) | authors 703s on CPU; GPU embedding about 5× faster, plus 5 clones | 5–12 min |
| LLM evals, N=40 (per-type 10), 4 systems, answer + judge | 320 calls per answerer model at ~3–10 s each on the 16 GB GPU (answerer and judge both stay loaded) | 20–45 min per model; **≈ 1.5–3 h** for 4 answerer models, plus model downloads |

**Total GPU rerun:** about 1 hour for retrieval, with SWE-bench included. Add about 1.5–3 hours for the LLM evals once Ollama is installed.
