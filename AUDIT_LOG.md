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

## Commit da42d11, then Prompt 1 steps 4–7

| # | Command | Runtime | Outcome |
|---|---------|---------|---------|
| 14 | `git add requirements.txt requirements.lock AUDIT_LOG.md && git commit -m "Pin deps for reproducibility (transformers<5 for jina-v2)"` | <1s | OK → `da42d11` on `fix/authenticity`. README Quick Start edit left **uncommitted** (commit was limited to the 3 files) |
| 15 | read `src/indexer/cli.py`, `git_indexer.py`, `build_*.py`, `run_swebench_lite.py` | — | No builder calls an LLM. SWE-bench list is fetched by `fetch_swebench_30()` from the HF datasets-server (not part of `run_all.py`). `build_historyqa` also writes `results/historyqa_generation_report.json`. Repos are shallow-cloned from **current upstream HEAD, no pinned SHA** |
| 16 | `ls data/` | <1s | Only the smoke-test demo (11 MB); no real index or benchmarks |
| 17 | `cp -a results results_original && diff -r results results_original`; add `results_original/` to `.gitignore` | <1s | Backup identical; `git check-ignore` confirms ignored |
| 18 | `mv data <scratchpad>/data_smoke_test` | <1s | Smoke-test demo index/clone moved out so it can't contaminate the real index (see #12) |
| 19 | `python -m src.indexer.cli --repos click flask httpx requests rich --commits 200` (run_all stage 1) | **758s** | exit 0. 955 commits, 14,824 occurrences → 8,933 unique (39.74% dedup), 86.16 MB, embed 729.71s (CPU). Graph: 3,056 nodes / 26,162 edges, per-type counts identical to README. HEADs: click 08b803c (2026-11-16), flask 49943b5 (2026-10-30), httpx e347fb5 (2026-11-26), requests 3c7baaa (2026-10-26), rich 3a109cc (2026-11-07) |
| — | run_all stage 2 (No-AST index) | **not run** | Estimated ~80 min (authors' No-AST/AST embed ratio 6.6× × our 730s). Over the 15-min threshold and not needed for benchmarks |
| 20 | `python -m src.eval.build_historyqa --per-type 50 --sanity 20` | 0.7s | exit 0. 200 total / 180 eval / 20 sanity; pools 5330/189/5330/3241. Rewrote `results/historyqa_generation_report.json`, **byte-identical** to the original |
| 21 | `python -m src.eval.build_localization --n 50` | 0.1s | exit 0. 93 eligible → 50 |
| 22 | `python -m src.eval.build_coupling_bench --n 50` | 0.4s | exit 0. 106 eligible → 50 |
| 23 | `python -c "from src.eval.run_swebench_lite import fetch_swebench_30; fetch_swebench_30()"` | 6.1s | exit 0. 30 instances (network fetch only; no eval run) |
| 24 | scratchpad `compare_benchmarks.py` (read-only) + `diff -rq results results_original` | <1s | All counts match; every id set and field compared is identical (details in STATUS.md); `results/` unchanged vs backup |

## Phase 1 — Fix 1: reproducibility (2026-11-29)

| # | Command | Runtime | Outcome |
|---|---------|---------|---------|
| 25 | `git commit` STATUS.md, AUDIT_LOG.md, README.md, .gitignore | <1s | `89c4068` housekeeping, so each fix commit holds only its fix |
| 26 | edit `src/config.py` (UPSTREAM_PINS, EMBED_DEVICE, set_embed_device, resolve_device, load_code_embedder(device), load_cross_encoder), new `src/runtime_env.py`, `src/indexer/cli.py` (pinned `clone_repo`, `--device`, `--repos-dir`), rerankers in `graph_retriever.py` / `run_swebench_lite.py` via `load_cross_encoder`, `"environment"` block in every summary writer, `tests/smoke_test.py` isolated to `data/smoke_index` + `data/smoke_repos`, new `tests/test_reproducibility.py`, Makefile `test` target | — | — |
| 27 | `python -m tests.test_reproducibility` | 5s | **PASS** 5/5 (pins cover all repos; clone checks out pin not tip, moves an existing clone to the pin, bad pin raises; device resolution; runtime_env fields) |
| 28 | `python -m tests.test_dual_state_and_cache` | 17s | **PASS** (slower than 6s because models now load on CUDA by default) |
| 29 | `python -m tests.smoke_test` (md5 of `data/index/*` before/after) | 36s | **PASS**. Built its own index in `data/smoke_index`, cloned click at pin `08b803c` into `data/smoke_repos` (GitHub fetch-by-SHA works). Same top hits as the CPU run on 2026-11-28. `data/index` md5 unchanged; new in-test `[Isolation OK]` assertion passed |
| 30 | scratchpad `device_check.py`: `clone_repo()` on the 5 real clones; embed 300 real chunks on cpu and cuda | ~45s | All 5 clones already at pin (no-op). cpu 11.9 chunks/s vs cuda 61.4 chunks/s (5.2×). cpu-vs-cuda cosine min 1.000000, max abs diff 3.4e-7 |

## Phase 1 — indexer base-snapshot bug (found while building Fix 2; user decision: fix + rebuild)

| # | Command | Runtime | Outcome |
|---|---------|---------|---------|
| 31 | scratchpad `asof_answerability.py` on v0 benchmarks | <1s | Loc: 7/80 GT symbols created in C (3 qs fully, 3 partly unanswerable as-of); Coupling: 12/164 (9 partly). User chose **answerable subset, both settings on identical questions**, full-50 leaky kept as labelled appendix |
| 32 | `git ls-tree -r --name-only HEAD -- '*.py'` in data/repos/click | <1s | **0 files** (vs 91 real .py): ls-tree does not glob-match pathspecs. `VersionRAGIndexer._list_py_files_at_commit` used this, so the window's **base snapshot was empty** in all 5 repos (0 lineage rows at commit_order 0). Files untouched in the window were missing (click 10, rich 38, flask 1, requests 1); every symbol's lineage started at its file's first in-window touch |
| 33 | scratchpad check of v0 as-of snapshots | ~20s | v0 C^ snapshots missed on average 28.9% (loc) / 21.9% (coupling) of the real .py files; 2/12 coupling "created-in-C" GT symbols actually existed at C^. User chose **fix + rebuild, archive v0** |
| 34 | fix `_list_py_files_at_commit` (list all paths, filter `.py` in Python; raise on git error); extract `VersionRAGIndexer.is_indexable_path`; new `tests/test_index_coverage.py` | — | — |
| 35 | `python -m tests.test_index_coverage` on the **v0** index | 4s | synthetic test PASS; real-index test **FAIL as expected** (click missing `examples/...`) — the test detects the bug |
| 36 | `mv data/index data/index_v0; mv data/benchmarks data/benchmarks_v0; rm -rf data/smoke_index data/smoke_repos` | <1s | v0 artifacts kept for the appendix rerun |
| 37 | `python -m src.indexer.cli --repos click flask httpx requests rich --commits 200 --device auto` | **196s** (GPU) | exit 0. 955 commits, 15,742 occurrences → 9,600 unique (39.02% dedup), 91.39 MB, embed 176.23s on cuda. Graph 3,256 nodes / 27,061 edges |
| 38 | `build_historyqa --per-type 50 --sanity 20`, `build_localization --n 50`, `build_coupling_bench --n 50` (same RANDOM_SEED=42, builders unchanged) | 0.7s / 0.1s / 0.4s | 200/180/20, 50 (99 eligible), 50 (107 eligible). Pools 5606/209/5606/3363 (v0 5330/189/5330/3241). Same question as v0: HQA 20/180, loc 34/50, coupling 44/50 |
| 39 | `fetch_swebench_30()` | 8.0s | 30; `cmp` with v0 file: **identical**. SWE-bench eval uses its own checkouts at each instance's base_commit and its own `git ls-tree -r` without a pathspec (`run_swebench_lite.py:173`), never VersionRAGIndexer → unaffected by the bug |
| 40 | as-of answerability on v1 benchmarks | ~10s | **loc 45/50 answerable** (72/78 GT at C^), **coupling 43/50** (152/160) — replaces 44/41 from v0 |
| 41 | unit tests: test_reproducibility, test_index_coverage, test_dual_state_and_cache, test_asof, smoke_test | 5s / 4s / 20s / 4s / 35s | all **PASS**; coverage test: click 30, flask 35, httpx 23, requests 22, rich 144 indexed .py files at HEAD == git ls-tree (filtered, non-empty) |

## Phase 1 — Fix 2: as-of (leakage-free) Localization / Coupling

| # | Command | Runtime | Outcome |
|---|---------|---------|---------|
| 42 | new `src/retriever/asof.py` (AsOfIndex / AsOfView / audit_response), `src/eval/eval_settings.py`; `as_of=` in VersionRAGRetriever, ChronoGraphRetriever, FullFileGrep, GrepSlidingWindow, RepoMap; `compute_graph()` extracted from `Graph4DBuilder.build`; `--setting/--questions/--sections/--limit/--out-dir` in run_experiments + run_chronograph_eval; new `tests/test_asof.py` | — | — |
| 43 | graph refactor check: rebuild graph of a v0 index copy with old vs new code, `PYTHONHASHSEED=0` both | ~3s each | nodes and edges **identical incl. row order**. (Without a fixed seed even the original code reorders CALLS edges run-to-run: `_collect_calls_and_refs` returns a `set`; edge multiset is identical. Pre-existing, not changed.) |
| 44 | scratchpad `asof_probe.py`: 6 systems × {leaky, asof} on cpl_0000 (v0 index) | ~10s | as-of audit 0 violations for all; leaky responses flagged (HEAD items) as expected. View build <0.01s, C^ graph 0.62s, first as-of BM25 corpus tokenization ~4s then ~80ms/query |
| 45 | `python -m tests.test_asof` | 4–5s | **PASS 5/5**: C^ snapshot + HEAD-not-in-commits trap; graph view (no C-only co-change, no C-added CALLS, no C/later nodes; control: stored HEAD graph has them); as-of BM25 == rank_bm25 on the same corpus, dense == exact inner products; eval_settings subset + audited() raises on leaky response; **315 as-of responses (15 system variants × 7 queries × 3 budgets) contain no item/edge-derived item/message from C or later**, while all 315 leaky counterparts leak (control). Fixture fix during development: base snapshot given >12 never-changed symbols (as in real repos) so graph_builder's base-commit group is not a co-change; baselines' `is_head=True` now `is_head=(as_of is None)` |
| 46 | scratchpad `dump_leaky.py` with pre-Fix-2 code (worktree @3bac758, data symlinked) vs new code, `PYTHONHASHSEED=0` | ~60s each | **leaky mode unchanged: 336/336 responses identical** (12 systems × 5 loc + 5 cpl + 4 HQA × budgets 500/2000; latency excluded) |
| 47 | `run_experiments --sections localization --setting {asof,leaky} --limit 5 --out-dir <scratchpad>` | 22s / 15s | exit 0, all 8 systems, no audit violation; summaries + `localization_raw_{setting}_answerable.jsonl` in scratchpad; `results/` untouched |
| 48 | `run_chronograph_eval --sections localization coupling --setting asof --limit 5 --out-dir <scratchpad>` | 39s | exit 0, 9 loc + 7 coupling systems, no audit violation |

## Phase 1 — Fix 3: per-question raw outputs

| # | Command | Runtime | Outcome |
|---|---------|---------|---------|
| 49 | new `src/eval/raw_results.py` (RawWriter, read_raw, ci_block, summarize_by_system_budget); `run_chronograph_eval.py` writes `chronograph_{historyqa,nosha,hotcache}_raw.jsonl` and `chronograph_{localization,coupling}_raw{sfx}.jsonl` (one row per question × system × budget; hot-cache: per query × turn) and computes the summary by reading them back; `run_nosha_eval.py` writes `nosha_raw.jsonl` + `--limit/--out-dir`; new `tests/test_raw_results.py` | — | — |
| 50 | `run_chronograph_eval --setting asof --limit 5 --out-dir <scratchpad>` (all 5 sections) | 47s | exit 0; loc/coupling numbers identical to the Fix 2 sanity run (#48) → restructure did not change scoring; hot cache cold 264.5 ms → warm 2.76 ms (GPU) |
| 51 | `run_nosha_eval --limit 5 --out-dir <scratchpad>` | 10s | exit 0 |
| 52 | `python -m tests.test_raw_results --verify <both summaries>` | ~3s | **PASS**: every block == recomputation from raw; no duplicate (qid, system, budget) rows; n == #questions (historyqa 25 rows, nosha 10, localization 180, coupling 70, nosha eval 25) |

## Phase 1 — Fix 4: ablations always reported

| # | Command | Runtime | Outcome |
|---|---------|---------|---------|
| 53 | `run_chronograph_eval.py`: chrono_no_deps / chrono_no_temporal / chrono_no_hier added to Coupling (were Localization-only), same retriever objects and flags (computation unchanged); `REQUIRED_ABLATIONS` guard raises if either section's summary lacks them; `ablations_reported` recorded in summary. `run_all.py` + Makefile `eval`/`chronograph` run 3 configurations: appendix (leaky, all — original file names), primary (asof, answerable), primary (leaky, answerable). Verifier in `tests/test_raw_results.py` checks ablations at every budget | — | — |
| 54 | `run_chronograph_eval --sections localization coupling --setting {asof,leaky} --limit 5 --out-dir <scratchpad>` | 43s / 27s | exit 0; 3 ablations present in both sections, both settings; coupling now 10 systems |
| 55 | `python -m tests.test_raw_results --verify <both summaries>` | ~3s | **PASS** (ablations at loc 500/1000/2000/4000 and coupling 2000/4000; summary == raw) |

## Phase 1 — Fix 5: LLM eval harness (code only; no LLM run)

| # | Command | Runtime | Outcome |
|---|---------|---------|---------|
| 56 | `src/llm.py`: `CachedLLMClient(temperature=0.0, seed=None)` forwarded to Ollama (`options.temperature/seed`), OpenCode (`temperature`, `seed`), Anthropic (`temperature`; API has no seed); both enter the cache key only when non-default (historical keys unchanged). `src/eval/run_llm_eval.py`: `versionrag_flat` system (same config/call as in run_chronograph_eval HQA/SHA-free); judge defaults to the first `JUDGE_CANDIDATES[provider]` model ≠ answerer (ollama: qwen3:4b → judge gemma3:4b, others → qwen3:4b), judge == answerer refused unless `--allow-same-judge`; `--judge-provider`; `--per-type` validated against the pool (10 → N=40); `--temperature`, `--seed` (default RANDOM_SEED=42), `--limit`, `--out-dir`; summary records answerer, judge, same_as_answerer, temperature, seed, per_type, qids, n per system; raw rows carry answerer/judge | — | — |
| 57 | `python -m tests.test_llm_eval_harness` | 11s | **PASS 4/4** (judge defaults; per_type 10 → 40 = 10 × 4 types; payload + cache key; 5-question sanity run over all 4 systems with stubbed answerer/judge and a temp cache — no model called, `data/llm_cache.sqlite` not created) |

## Phase 1 — wrap-up

| # | Command | Runtime | Outcome |
|---|---------|---------|---------|
| 58 | `run_experiments --sections historyqa --setting leaky --questions all --limit 5 --out-dir <scratchpad>` (timing probe for the estimate) | 19s | exit 0; per-search latencies 3.5–115 ms (GPU) |
| 59 | full unit suite at HEAD `ce01d70`: test_reproducibility, test_index_coverage, test_asof, test_raw_results, test_llm_eval_harness, test_dual_state_and_cache, smoke_test | 5/4/5/4/10/20/15 s | **all PASS**, tree clean |
| 60 | write PHASE1_REPORT.md | — | changes per fix, tests, sanity outputs, design decisions, v0 vs v1 index stats, SWE-bench note, Phase-2 GPU runtime estimate (~40–55 min run_all + 5–12 min SWE-bench + 1.5–3 h LLM evals) |

## Phase 2 — Step 0a: archive authors' original outputs (PYTHONHASHSEED=0 exported for every run from here on)

| # | Command | Runtime | Outcome |
|---|---------|---------|---------|
| 61 | `git diff --quiet 6fa8bb9 -- results/ ':!results/historyqa_generation_report.json'`; `cmp results_original/historyqa_generation_report.json <(git show 6fa8bb9:...)` | <1s | results_original/ == results/ at 6fa8bb9 (byte-identical, incl. the one file the v1 builder later rewrote) |
| 62 | `cp -a results_original results/archive_original` + README.md | <1s | 18 files + figures/, original names; README: "Authors' original outputs, v0 index (base-snapshot bug), leaky protocol, unmodified" |

## Phase 2 — Step 0b: hot-cache section on a temporary index copy

| # | Command | Runtime | Outcome |
|---|---------|---------|---------|
| 63 | read-only inspection of `data/index/versionrag.sqlite` | <1s | **Found**: mtime 12:23 vs index build 12:14; tables `chunk_access_stats` (1,241 rows) + `working_chunks`/`working_state_meta` were written by the Phase-1 sanity run #50 (chronograph all sections incl. hot_cache, `use_cache=True, use_dual_state=True`). Scored retrieval never reads these tables (evals use `use_cache=False, use_dual_state=False`), so no result is affected, but the index is not pristine → **run_all step 1 will rebuild data/index from scratch** |
| 64 | `run_chronograph_eval.py`: `index_fingerprint()` (md5 of index files, excl. SQLite `-wal`/`-shm` runtime files), `scratch_index_copy()` (copy versionrag.sqlite, symlink the rest); hot_cache section runs on the copy, flushes, deletes it, raises if the fingerprint changed, records `index_md5_unchanged`; new `tests/test_hotcache_isolation.py`; Makefile test target | — | — |
| 65 | `run_chronograph_eval --sections hot_cache --limit 5 --out-dir <scratchpad>` ×2 (with external md5 before/after) | 15s each | exit 0; `versionrag.sqlite` md5 unchanged; summary `index_md5_unchanged: true`. (First external diff showed only SQLite's transient `-shm`/empty `-wal` from my read-only probe → excluded from the fingerprint) |
| 66 | `python -m tests.test_hotcache_isolation` | ~3s | **PASS** (cache + dual-state writes land in the copy; source fingerprint and tables unchanged) |

## Phase 2 — Step 0c/0d: Ollama + judge check

| # | Command | Runtime | Outcome |
|---|---------|---------|---------|
| 67 | `ollama --version`; `GET /api/tags` | <1s | Ollama 0.40.19 running; **all 5 models present**: qwen3:4b 2.5 GB, gemma3:4b 3.35 GB, qwen2.5-coder:3b 1.93 GB, gemma4:e4b 6.58 GB, qwen3:14b 9.28 GB |
| 68 | scratchpad `judge_probe.py`: qwen3:14b via `judge_with_llm` on 3 known-correct (GT itself) + 3 known-wrong (GT of another same-type question) stubs; raw `/api/chat` with `think` false/true | ~90s (63s first-load) | 6/6 verdicts correct; 0.3–0.4 s/call warm. `think:false` → content `{"correct": false}`; `think:true` → reasoning goes to the separate `message.thinking` field (1,644 chars, 20.9 s), content stays JSON. qwen3:14b uses 9.66 GB VRAM loaded |
| 69 | parser review of `judge_with_llm` | — | **Bugs**: `bool(parsed.get("correct"))` turns `{"correct": "false"}` into True; regex fallback takes the FIRST `"correct": …`, which inside a `<think>` block can be the wrong one |
| 70 | `parse_judge_verdict()`: strip `<think>…</think>` (unterminated `<think>` drops the rest), ignore ``` fences, strict string booleans, last JSON object / last regex hit wins, None if no verdict; `judge_with_llm_detail()` returns (score, parsed, raw); raw rows record `judge_parsed`, `judge_raw[:200]`; summary `judge_unparsed`; new `tests/test_judge_live.py`; 13 parser cases in `tests/test_llm_eval_harness.py` | — | — |
| 71 | `python -m tests.test_llm_eval_harness` | ~10s | **PASS 5/5** (incl. parser cases) |
| 72 | `python -m tests.test_judge_live` (qwen3:14b, temp cache) | 6s | **PASS**: 3 correct accepted, 3 wrong rejected, all replies parsed |
| 73 | scratchpad: alternate 3+3 tiny calls between answerer and judge via `/api/chat` | ~90s | qwen3:4b + qwen3:14b both resident (3.2 + 9.7 GB): 0.1 s/call. **gemma4:e4b + qwen3:14b do not fit together: 3.4–4.1 s per call (model swap)** ≈ 20 min overhead over 320 calls |
| 74 | `run_llm_eval.py`: Phase A all answers, Phase B all judgements (same prompts/calls, no per-question swap); summary computed from the raw file (RawWriter/read_raw), adds `judge_det_agreement` | — | — |
| 75 | `python -m tests.test_llm_eval_harness` | ~10s | **PASS 5/5** |

## Phase 2 — Step 1: long runs (sequential chain, PYTHONHASHSEED=0; scratchpad runs/chain.sh)

| # | Command | Runtime | Outcome |
|---|---------|---------|---------|
| 76 | `mv data/index <scratchpad>/index_phase1` (its SQLite carried the Phase-1 hot-cache/dual-state tables) | <1s | run_all step 1 rebuilds from scratch |
| 77 | chain started 12:45: `run_all.py` → `run_swebench_lite` → `run_llm_eval` × 4 answerers (`--provider ollama --judge-model qwen3:14b --per-type 10 --budget 2000 --temperature 0 --seed 42 --systems full_file_grep dense_snapshot versionrag_flat chronographrag`, out-stems `llm_eval_{qwen3_4b,gemma3_4b,qwen25coder3b,gemma4_e4b}`); stops at first failure. Estimate given: 1.8–3 h | — | — |
| 78 | `python run_all.py` | **2,457s** | exit 0. Stages: AST index 200.0s, No-AST index 888.6s (estimate 10–15 min was low), builders <1s, 6a 571.5s, 6b 133.2s, 6c 71.9s, 7a 241.6s, 7b 214.2s, 7c 108.2s, SHA-free 26.0s, figures 1.2s (old script). AST index + graph **identical** to the Phase-1 build (15,742 / 9,600 / 39.02%; 3,256 nodes / 27,061 edges); benchmarks byte-identical (generation report unchanged). No-AST index: 42,995 occurrences → 33,757 unique (21.49%), 231.65 MB, 869.9s embed on CUDA |

## Phase 2 — Step 2: wire outputs

| # | Command | Runtime | Outcome |
|---|---------|---------|---------|
| 79 | rewrite `src/eval/generate_figures_and_tables.py` (developed in the scratchpad, installed after run_all step 9 so the running pipeline never saw a partial file): main tables/figures from as-of/answerable files with leaky/answerable alongside where settings are compared; appendix from `results/archive_original/` ("as originally reported, v0 index") and leaky/all ("original protocol, fixed index"); 14 LaTeX tables → `paper/tables/*.tex` (index v0/v1, HistoryQA+SHA-free, HistoryQA budgets, localization, coupling, leaky vs as-of, SWE-bench, LLM eval, hot cache + 5 appendix); auto-bold best per column within row groups; every caption states n, budget, setting; 8 figures with the dataviz reference palette (fixed per-system hues); RESULTS.md with inputs found/missing. New `tests/test_tables_latex.py`; run_all warning removed | — | — |
| 80 | generator on Phase-1 sanity outputs (stand-in results dir; archive files standing in for SWE-bench/LLM; Phase-1 index as v1) + `tests.test_tables_latex --tables-dir <test>` | ~5s | 14 tables + 8 figures, no skips; structure valid. Fixed during testing: duplicate "VersionRAG (Flat)" label for two different invocations (now "auto-routed" vs "CURRENT"), captions without n (hot cache, index, appendix LLM), "None per type". **No pdflatex and no node on this machine** → LaTeX checked structurally only; palette validator not run (reference palette used unchanged, pre-validated order) |
| 81 | `python -m src.eval.run_swebench_lite` (chain) | **606s** | exit 0; n=30; lexical systems (Full-File, Grep+Window, Repo-Map, BM25) identical to the original; embedding/reranker systems moved 3–13 pp (CUDA vs CPU float + fixed PYTHONHASHSEED tie order, likely; not isolated) |
| 82 | `run_llm_eval --model qwen3:4b …` | 1,265s | exit 0; 160 rows, 0 refusals, 0 judge-unparsed |
| 83 | `run_llm_eval --model gemma3:4b …` | 428s | exit 0; 12 refusals |
| 84 | `run_llm_eval --model qwen2.5-coder:3b …` | 132s | exit 0; fast because **117/160 answers are `INSUFFICIENT_CONTEXT`** (mean 27 output tokens) — model behaviour, not an error |
| 85 | `run_llm_eval --model gemma4:e4b …` | 167s | exit 0; 86/160 refusals. **Chain done 14:09:20 (1 h 24 min total)** |

## Phase 2 — Step 3: verify, generate, report

| # | Command | Runtime | Outcome |
|---|---------|---------|---------|
| 86 | `tests/test_raw_results.py`: `verify_experiment`, `verify_llm`, `verify_swebench` added; `--verify` on all 12 summaries (3 experiment, 3 chronograph, nosha, swebench, 4 llm_eval) | ~5s | **all PASS**: every summary block == recomputation from its raw file; n per block = #questions (HQA 180, SHA-free 80, loc 50/45/45, coupling 50/43/43, SWE 30, LLM 40); 3 graph ablations present in every loc/coupling summary |
| 87 | full unit suite (10 modules incl. `test_judge_live`, `test_tables_latex`) with md5 of data/index before/after | ~70s | **all PASS**; data/index unchanged |
| 88 | `python -m src.eval.generate_figures_and_tables` + `tests.test_tables_latex` | 2s | 14 tables → paper/tables, 8 figures, RESULTS.md; 0 missing inputs; structure valid. Fix: "Agreement" column no longer bolded (highest agreement belongs to systems at 0%/0%) |
| 89 | new `src/eval/analyze_phase2.py` → `results/phase2_analysis.json` (paired bootstrap by qid, 1,000 resamples, seed 42) | ~3s | ChronoGraphRAG − VersionRAG: as-of loc −17.8 pp [−33.3, −2.2]; as-of coupling +12.4 pp [+1.9, +23.0]; w/o-temporal identical on loc, −13.8 pp on coupling; LLM paired det/judge differences significant for qwen3:4b, gemma4:e4b (both) and gemma3:4b (judge); marginal CIs overlap for all answerers. Found: original LLM evals were self-judged for 3/4 answerers |
| 90 | write PHASE2_REPORT.md | — | headline tables, 25-claim HOLDS/WEAKER/NO LONGER HOLDS check, ablations, LLM agreement, limitations. main.tex and README not edited |

## Phase 3 — Step 0: template intake

| # | Command | Runtime | Outcome |
|---|---|---|---|
| 91 | `mkdir report && cd report && unzip -q ../GenAI_IIITDM2026.zip` | <1s | 19 files: acmart.cls v2.19, ACM-Reference-Format.bst, biblatex acm styles, GenAI_IIITDM2026.tex (course template), stock sigconf samples, sample bibs/figures, acmguide.pdf. No figure folder |
| 92 | `which pdflatex latexmk bibtex` | <1s | TeX Live 2023 (pdfTeX 1.40.25), latexmk 4.83, bibtex, biber all present |
| 93 | `latexmk -pdf -interaction=nonstopmode GenAI_IIITDM2026.tex` on a scratch copy of the untouched template | 4s | **compiles**, 2 pages, 0 errors, 0 overfull boxes |
| 94 | write `report/TEMPLATE_NOTES.md` | — | class `[sigconf,authordraft]{acmart}`; 9 mandatory sections in fixed order; ≥20 related papers; no page limit stated; topic→section mapping recorded. `paper/main.tex` and `paper/GenAI_IIITDM2026.tex` (identical apart from the header comments) treated as untrusted prose references only |

## Phase 3 — Step 1: single source of truth for numbers

| # | Command | Runtime | Outcome |
|---|---|---|---|
| 95 | new `src/eval/export_paper_numbers.py`; `PYTHONHASHSEED=0 python -m src.eval.export_paper_numbers` | 0.5s | 274 `\newcommand` macros → `report/numbers.tex`, sidecar `report/numbers.json` (value + source file/key per macro). Reads results/*.json, phase2_analysis.json, archive_original/, data/index*/index_report.json, src/config.py; reuses the table generator's helpers so rounding matches the tables (% 1 dp, MRR 3 dp, paired deltas signed 1 dp). Spot-checked against PHASE2_REPORT: identical |
| 96 | `python -m src.eval.generate_figures_and_tables --tables-dir report/tables --figures-dir report/figures --markdown <scratch>/RESULTS_report.md` | 2.6s | 14 tables + 8 figures into report/; `diff -r paper/tables report/tables` empty; RESULTS.md identical; md5 of results/*.json unchanged before/after. Template uses acmart (booktabs, caption above table), which the generated tables already follow, so no style adaptation needed |
| 97 | new `tests/test_report_numbers.py`; `python -m tests.test_report_numbers` | 3s | PASS: scanner self-check; numbers.tex/json + 14 tables match a fresh regeneration; prose check skipped (main.tex not written yet) |

## Phase 3 — Step 2: report text in the template

| # | Command | Runtime | Outcome |
|---|---|---|---|
| 98 | arXiv API `id_list=` (34 IDs), Crossref `/works/<doi>` (5 DOIs + title search for 13 venue checks), Semantic Scholar `/paper/batch` (31 IDs), `curl -I` on 7 software URLs | ~2 min | every entry found. Venue corrections vs old bib: Graph-R1 is ICML 2026; TeaRAG is ACM TOIS 2026; cAST is Findings EMNLP 2025; Agentless has no confirmed venue (arXiv); BM25 volume/pages conflict, so cited by DOI only. DBLP returned a bot-check page and was not used. Details in report/TEMPLATE_NOTES.md |
| 99 | scratchpad `make_bib.py` → `report/references.bib` | ~5s | 42 entries (39 papers + MCP spec, Aider repo map, Tree-sitter); authors and titles taken from arXiv/Crossref metadata; all 42 cited |
| 100 | write `report/main.tex` (copy of the template, section order and names unchanged; class `[sigconf,authordraft]{acmart}`; template author placeholders kept) | — | Methodologies text checked against src/ (indexer, graph_builder, graph_retriever, router, dual_state, hot_cache, mcp_server, asof); TikZ block diagram; 9 main + 5 appendix generated tables `\input` unchanged; 4 generated figures. No numbers copied from paper/*.tex |
| 101 | `latexmk -pdf main.tex` (iterated on layout) | ~6s/build | final: 0 errors, 0 undefined refs/cites, 13 pages, 1 overfull hbox (generated historyqa_budgets table, 6.8pt). Layout-only fixes: `\inputwide` for 5 too-wide single-column tables, `figure*` for 2 wide figures, `\sloppy`, final `\clearpage` (the last appendix float was otherwise not shipped), two TikZ arrows rerouted after visual check |
| 102 | `python -m tests.test_report_numbers` | 3s | PASS after rewording 2 versions ("transformers 5", "jina-v2") into `\texttt{}`; allowlist extended for F1, Graph-R1, Jina Embeddings 2, v0/v1, "95\%", template author placeholders, TikZ option lists and dimensions |

## Phase 3 — Step 3: build and check

| # | Command | Runtime | Outcome |
|---|---|---|---|
| 103 | `cd report && latexmk -pdf -interaction=nonstopmode main.tex` | ~6s | **0 errors, 0 undefined references/citations, no "??" in the PDF text; 13 pages** (no page limit in the template). 1 overfull hbox: generated `tables/historyqa_budgets.tex`, 6.8pt, left unedited. Nothing cut |
| 104 | `make test` (adds `tests.test_report_numbers`; 10 modules) with md5 of data/index and results/*.json before/after | 68s | **all PASS**; data/index and results unchanged |
| 105 | Makefile: new `report` target (export numbers → regenerate report tables/figures → latexmk) | — | — |
| 106 | write `report/CLAIM_AUDIT.md` | — | 13 abstract and 5 conclusion claims mapped to macros, tables and result files. Marginal-CI overlap for Chrono vs VersionRAG rechecked from the 4 LLM summaries: overlap for all 4 answerers × 2 scores. Wording tightened: SWE-bench sentence states the tie and the MS-MARCO @4k lead; "clearly helps" → "helps most" |

## Phase 3 — Step 4: README

| # | Command | Runtime | Outcome |
|---|---|---|---|
| 107 | new `src/eval/export_readme_results.py`; `python -m src.eval.export_readme_results` | <1s | "Key Verified Results" replaced by a block generated from `report/numbers.json` (same values as the report) between markers; `--check` mode added to `tests/test_report_numbers.py` |
| 108 | README edits by hand (no numbers): "Corrections & Reproducibility" section, exact reproduction commands (requirements.lock, PYTHONHASHSEED=0, run_all.py, SWE-bench, 4 LLM evals with the qwen3:14b judge, analysis, verify, report); "CPU-friendly" dropped from the intro; report link → report/main.pdf; old "One-Command Full Reproduction" (self-judged gemma4 command) removed | — | the LLM loop's out-stems checked by shell expansion; the `--verify` command run as written: all PASS |
| 109 | `python -m tests.test_report_numbers` | 4s | PASS (numbers, tables, README block fresh; prose has no hard-coded numbers) |

## Phase 3b — Step 1: authors

| # | Command | Runtime | Outcome |
|---|---|---|---|
| 110 | `report/main.tex`: the template's `\author{}` + `\affiliation{}` + `\email{}` block for N. Pranav, M. Vighnesh Prasad, G. V. Sai Sri Vardhan (in that order). Roll numbers go in `\department{Roll No. ...}`, affiliation IIITDM Kurnool, Kurnool, India; `\shortauthors` updated; Author Specific Contribution filled with the supplied lines ("4-axis" spelled "four-axis" so the digit check holds). All "Author 1/2" placeholders gone | — | builds; `tests.test_report_numbers` PASS (roll-number pattern allowlisted) |

## Phase 3b — Step 2: fit 6 pages

| # | Command | Runtime | Outcome |
|---|---|---|---|
| 111 | `generate_figures_and_tables.py`: new `--paper` mode with 4 compact tables (`tc_historyqa`, `tc_loc_cpl`, `tc_swebench`, `tc_llm`) + 1 single-column figure (`fc_graph_ablations`) → `report/tables_compact/`, `report/figures_compact/`. Same helpers and rounding as the full tables; LLM "Paired sig." column read from phase2_analysis.json with the sign of each significant difference | 2s | full mode unchanged (temp regeneration: tables identical to paper/tables; RESULTS.md differs only in the temp figure-folder paths) |
| 112 | `report/main.tex` rewritten to the 6-page target; `report/tables/` and `report/figures/` removed from the report (the full tables remain in paper/tables, results/RESULTS.md, results/figures); `make report` uses `--paper`; test_report_numbers checks tables_compact | — | **Cut:** the appendix (5 "as originally reported" tables, replaced by one sentence pointing to results/RESULTS.md and results/archive_original/); 9 full tables → 4 compact; the index-statistics, HistoryQA-by-budget, leaky-vs-as-of and hot-cache tables (the leaky values became a column of the localization+coupling table, the hot cache one sentence, index stats two macros in Corrections); 3 of 4 figures (HistoryQA-vs-budget, wide graph ablations, LLM bars) → 1 single-column ablation figure; Related Works rewritten as one paragraph per family (all 42 references still cited); Methodologies, Experiments, Corrections and Use of AI shortened. Pipeline diagram kept at column width |
| 113 | front matter: `[sigconf,authordraft]` → `[sigconf]` (drops the "Unpublished working draft" watermark and line numbers; the template's own comment names plain `sigconf` for final versions). `\setcopyright{none}`, `\settopmatter{printacmref=false, printfolios=true}`, permission footnote emptied, `\pagestyle{plain}` after `\maketitle` (otherwise acmart prints its sample "Conference'17, Washington, DC" header) | — | — |
| 114 | `latexmk -pdf main.tex` | ~6s | 6 pages total; **References start on page 5 (right column, y≈163 pt)**; body = pages 1–5 top-right, about 4.6 pages. Without `\sloppy`, 10 overfull lines appeared (long `\texttt` identifiers in narrow columns): fixed with `\emergencystretch=1.5em` (third line-breaking pass only; no font, margin or vertical-space change) plus two rewordings. 0 overfull boxes |
| 115 | `python -m tests.test_report_numbers` | 4s | PASS |

## Phase 3b — Step 3: proofread and complete

| # | Command | Runtime | Outcome |
|---|---|---|---|
| 116 | `grep -i "lorem\|TODO\|TITLE}\|Do Not Use\|textcolor\|Marks\|larst\|Author 1"` on main.tex | <1s | no template placeholder, instruction text or sample content left. Filled/removed list in report/TEMPLATE_NOTES.md ("Front matter") |
| 117 | `aspell --lang=en_US --mode=tex list` on main.tex and tables_compact/*.tex (codespell not installed; nothing downloaded) | <1s | only names and technical terms flagged; fixed 2 British spellings (summarise→summarize, favour→favor) |
| 118 | consistency edits | — | acronyms defined at first use (LLM, AST, MCP, RAG, RRF, MRR, CI, SHA, pp); "SWE-bench Lite" used consistently; sentence starting with a numeral reworded; "(n=45, n=43)" now says which n belongs to which task; abstract deltas carry their unit |
| 119 | tone grep (`prove|decisive|confirms? necessity|outperform|clearly`) on main.tex + compact tables | <1s | none |
| 120 | `pdftoppm -r 100` on all 6 pages, each read | — | no overflow or orphan headings; tables legible; references sorted (ACM numeric, alphabetical), 42 keys, no duplicates, all cited; repository URL present in §5.1. Bib fix: `{Condorcet}` capitalised in the Cormack title (Crossref had lower case) |
| 121 | `latexmk`; `tests.test_report_numbers` | ~6s | 0 errors / undefined / overfull; PASS |

## Phase 3b — Step 4: verify and package

| # | Command | Runtime | Outcome |
|---|---|---|---|
| 122 | `latexmk -C && latexmk -pdf main.tex` (clean build) | ~6s | 0 errors, 0 undefined refs/cites, 0 overfull boxes; **6 pages; References heading on page 5, right column (y≈163 pt)**. Body ≈ 4.6 pages; about 165 lines (≈1.4 pages) of the 6-page allowance unused (49 lines left on p.5 right column + 116 on p.6, line pitch 10.93 pt) |
| 123 | `pdffonts main.pdf` | <1s | 9 fonts (Libertine, Biolinum, LibertineMath, txfonts, Inconsolata), all Type 1, all embedded and subset |
| 124 | `make test` (10 modules) with md5 of data/index and results/*.json before/after | 68s | **all PASS**; data/index and results unchanged |
| 125 | `report/CLAIM_AUDIT.md` rewritten for the 6-page text | — | 12 abstract and 5 conclusion claims → macros, compact tables, result files |
| 126 | `submission/GenAI_IIITDM2026.pdf` (copy of report/main.pdf); `submission/GenAI_IIITDM2026_source.zip` (main.tex, numbers.tex, references.bib, acmart.cls, ACM-Reference-Format.bst, tables_compact/*.tex, figures_compact/*.png; 10 files, 361 KB) | <1s | unzipped into an empty scratch dir and built with latexmk: 0 errors / undefined / overfull, 6 pages; `pdftotext` output identical to the submission PDF |

## Phase 3c — Step 1: line numbers and watermark

| # | Command / action | Runtime | Outcome |
|---|---|---|---|
| 127 | `report/main.tex`: `\documentclass[sigconf]` → `[sigconf,authordraft]` (template's exact options); removed `\setcopyright{none}`, `\settopmatter{printacmref=false}`, `\settopmatter{printfolios=true}`, empty `\footnotetextcopyrightpermission`, `\pagestyle{plain}`, `\thispagestyle{plain}`, `\emergencystretch=1.5em`; restored the template's empty `\appendix` | — | preamble now differs from the template only by xspace, tikz, `\input{numbers}`, three shorthand macros, title, author blocks (with `\department{Roll No.}`), keywords, bibliography file (table in TEMPLATE_NOTES.md) |
| 128 | `latexmk -C && latexmk -pdf main.tex` without `\emergencystretch` | ~6s | 7 overfull boxes (Related Works agents sentence, CO\_CHANGED\_WITH, MCP tool names, answerer list, `transformers<5`, Benchmark leak item, Use of AI file names) |
| 129 | Reworded those 7 sentences (MCP tools described in words; answerer list reordered; lock file sentence; file names dropped from Use of AI), `\allowbreak` after `CO\_CHANGED\_` | ~20s (3 builds) | 0 errors, 0 undefined refs/cites, 0 overfull; 6 pages; References on page 5, right column. Rendered PNGs: line numbers in both margins and the "Unpublished working draft" watermark on every page; acmart now prints the template's sample permission block, "Conference'17" header and ACM Reference Format box (placeholder DOI), as the untouched template does |
| 130 | Diffed preamble/front matter vs `GenAI_IIITDM2026.tex` from the zip (comments stripped); TEMPLATE_NOTES.md: deviations table, reverted list, build notes | — | every remaining deviation justified |

## Phase 3c — Step 2: format adherence

| # | Command / action | Runtime | Outcome |
|---|---|---|---|
| 131 | `grep` of `\section`, `\subsection`, `\cite*`, caption/tabular order in `main.tex` and `tables_compact/*.tex`; page renders | <1s | sections, order, names, captions (tables above, figures below), `\cite` only, ACM-Reference-Format all match. One gap: Use of AI does not name sections per tool → fixed in step 4. Checklist added to `report/TEMPLATE_NOTES.md` |

## Phase 3c — Step 3: originality check

| # | Command / action | Runtime | Outcome |
|---|---|---|---|
| 132 | `curl https://export.arxiv.org/api/query?id_list=<34 cited IDs>`; `curl https://api.openalex.org/works/https://doi.org/<DOI>` for the 5 DOI-only papers (Semantic Scholar returned their abstracts elided) | ~5s | 38 of 39 abstracts fetched into the scratchpad (not committed); Brin & Page has no abstract in either service |
| 133 | `python3 -I report/tools/originality_overlap.py <abstracts> report/main.tex` (new script: longest shared word run per paragraph against every abstract + sentence-level difflib/trigram paraphrase screen) | ~10s | 27 paragraphs; longest shared run 5 words ("in the middle of long", Liu et al.); no run of 8 or more words; no paraphrase flag |
| 134 | Same 8-word scan against `paper/main.tex` and `GenAI_IIITDM2026.tex` (the project's earlier paper) | <1s | one shared run: the authors' own contribution line (wording supplied by the authors) |
| 135 | Manual check of every claim about another paper against its abstract | — | 6 inaccurate/overstated descriptions rewritten in Related Works (LLMLingua family, token-efficient/graph RAG group, Jina Embeddings 2, CodeSearchNet, CrossCodeEval/RepoBench as benchmarks, Gall vs Zimmermann); OpenHands called a platform. Citations unchanged |
| 136 | 8 exact-phrase web searches of distinctive report sentences | ~1 min | no page contains any of them |
| 137 | `latexmk -pdf main.tex`; `.venv/bin/python -m tests.test_report_numbers` | ~10s | 0 errors/undefined/overfull, 6 pages, References on page 5 right column; test PASS. `report/ORIGINALITY_CHECK.md` written |

## Phase 3c — Step 4: Use of AI rewritten

| # | Command / action | Runtime | Outcome |
|---|---|---|---|
| 138 | Evidence for each statement: `git log` (initial system + paper commit by vighnesh2005, 2026-11-28; every later commit on this branch made by Claude Code under the authors' git user names, trailers only from Phase 3c); session transcripts (all three sessions ran `claude-opus-5-5`); the authors' phase prompts and recorded answers | <1s | Decisions made by the authors: dependency pin ("Pin in requirements.txt. That is the honest fix."); as-of protocol (Phase 1, Fix 2); answerable subset (answer recorded in #31); fix and rebuild of the index (answer recorded in the Phase 1 base-snapshot section); independent judge (Fix 5; Phase 2 used `qwen3:14b` for all answerers); negative localization result as the headline (Phase 3 prompt). Found by Claude Code: the dependency break (setup), the base-snapshot bug (#32). Leak named by the authors in the Phase 1 prompt. Antigravity statement: from the original project paper (not verifiable from the repository) |
| 139 | `report/main.tex` Use of AI replaced (148 words); "the authors reviewed every code change and result" **left out**: no log or commit records it | — | build: 0 errors/undefined/overfull, 6 pages, References on page 5 right column; `test_report_numbers` PASS |

## Phase 3c — Step 5: verify and package

| # | Command / action | Runtime | Outcome |
|---|---|---|---|
| 140 | `latexmk -C && latexmk -pdf main.tex` (clean build) | ~4s | 0 errors, 0 undefined refs/cites, 0 overfull boxes, no "??"; **6 pages; References heading on page 5, right column (y≈498 pt)**; line numbers and "Unpublished working draft" watermark visible (page renders) |
| 141 | `pdffonts main.pdf` | <1s | 11 font objects (Libertine, Biolinum, LibertineMath, txfonts, Inconsolata), all Type 1, embedded, subset |
| 142 | `make test PYTHON=.venv/bin/python` with `PYTHONHASHSEED=0`; md5 of data/index and results/*.json before/after | 69s | **all PASS** (incl. test_report_numbers: generated files fresh, no hard-coded numbers); data/index and results unchanged |
| 143 | Tone grep (proves, confirms necessity, decisively, outperforms, clearly, CPU-friendly, RTX 3050, 4 GB) over main.tex and compact tables | <1s | no hits |
| 144 | `report/CLAIM_AUDIT.md`: Phase 3c section (abstract and conclusion unchanged; changed passages and what they rely on) | — | — |
| 145 | `submission/GenAI_IIITDM2026.pdf` (copy of report/main.pdf); `submission/GenAI_IIITDM2026_source.zip` (same 10 files as Phase 3b; 361 KB); unzipped into an empty scratch dir and built with latexmk | ~4s | standalone: 0 errors / undefined / overfull, 6 pages; `pdftotext` identical to the submission PDF except the build timestamp that `authordraft` prints in each page footer |

## Phase 3d — final completeness check, contributions, final package

| # | Command / action | Runtime | Outcome |
|---|---|---|---|
| 146 | Inventory: PHASE2_REPORT §1–5 and `results/` against `report/main.tex` and the 4 compact tables; the 158 macros in `numbers.tex` that `main.tex` does not use, each checked against the table cells | — | Missing from the PDF: the index and dedup statistics (the evidence for the AST-deduplication design), the AST vs sliding-window comparison, and the original-vs-new outcome of each original claim. Also missing, smaller: the localization gap at 4,000 tokens, the temporal-edge full-hit ablation, the coupling tie at 4,000 tokens, the judge–scorer agreement rate. Checklist in `report/FINAL_CHECK.md` |
| 147 | `report/main.tex`: §5 "Index" paragraph; four result sentences; §5.1 "Original claims" bullet; old co-change edge count; all values via existing macros. Sliding-window description checked against `chunk_python_sliding_window` (40-line windows, stride 20) | — | `test_report_numbers` PASS |
| 148 | Author Specific Contribution rebalanced at the user's request, redistributing items already listed rather than inventing new ones. Pranav gains the SHA-free and localization harnesses, the as-of protocol and answerable-subset evaluation (from Vardhan's line) and the result tables. Vighnesh gains the base-snapshot indexer fix (from Vardhan's "indexer fix"). Vardhan keeps the LLM evaluation and judge fix, statistics, the reproducibility audit, and the manuscript and figures. "precision/recall/F1" replaced by the metrics the report uses (recall, MRR, cluster recall) | — | co-authors should confirm the wording |
| 149 | Overfull vbox experiments: filler text of +1…+30 lines in a scratch copy | ~1 min | a 1.15 pt overfull vbox from acmart's `balance` package on the last references page appears at almost every body length once References starts in a left column; not caused by report content. Documented in TEMPLATE_NOTES |
| 150 | `latexmk -C && latexmk -pdf main.tex`; `pdffonts`; `make test PYTHON=.venv/bin/python` (PYTHONHASHSEED=0); md5 of data/index and results/*.json; tone grep | ~75s | 0 errors, 0 undefined, 0 overfull hbox, 1 overfull vbox (1.15 pt, see #149); 7 pages: body ends on page 5, References run from the top of page 6 into page 7; all fonts Type 1, embedded; 33 PASS lines, 0 FAIL; data unchanged; no banned words |
| 151 | `submission/GenAI_IIITDM2026.pdf` and `submission/GenAI_IIITDM2026_source.zip` (10 files, 363 KB); unzipped into an empty scratch dir and built | ~5s | standalone: 0 errors / undefined / overfull hbox, 7 pages, text identical to the submission PDF except the footer timestamp |
| 152 | User request: remove the "Reproducibility and Corrections" section and every mention of it, so the report presents one project. `report/main.tex`: §5.1 deleted; title suffix "with a Leakage-Free Re-Evaluation" dropped; abstract, introduction, §4 leaky/as-of definition, §5 "Effect of leakage", conclusion and limitations (iii), (v) reworded without "original"/"re-evaluation"/"corrections"; code and results link kept as §5 "Availability" | — | `pdftotext` of the PDF has no "original", "re-evaluation", "correction", "reproducib", "base-snapshot" or "archive" except "originality checks" in Use of AI |
| 153 | Use of AI rewritten (132 words) without the re-evaluation framing. It still states that Claude Code found and fixed an indexing bug, implemented the as-of evaluation with tests, ran every experiment, wrote the generators and drafted every section (AUDIT_LOG #138), so AI use is not understated. Contributions: "and its base-snapshot fix" dropped; "judge fix" → "with an independent judge"; "reproducibility audit" → "evaluation integrity checks" | — | co-authors should confirm |
| 154 | `latexmk -pdf main.tex`; `pdffonts`; `make test PYTHON=.venv/bin/python` (PYTHONHASHSEED=0); tone grep | ~2 min | 0 errors, 0 undefined, 0 overfull hbox or vbox; 6 pages, body ends and References start on page 5; fonts Type 1, embedded; 33 PASS, 0 FAIL; no banned words. FINAL_CHECK, CLAIM_AUDIT, TEMPLATE_NOTES updated |
| 155 | New `report/tools/package_submission.py`: builds `submission/GenAI_IIITDM2026_source.zip` (10 files, 124 KB) and copies the PDF. The zip's `numbers.tex` keeps only the 126 macros the report uses, copied verbatim from the generated file, so the unused `\Orig*`/`\Idx*Old` macros and their `archive_original`/`index_v0` paths are not shipped. Unzipped into an empty scratch dir and built | ~5s | standalone: 0 errors / undefined / overfull, 6 pages, text identical to the submission PDF except the footer timestamp |
