# PHASE2_REPORT: full rerun on the fixed pipeline (branch `fix/authenticity`, 2026-11-29)

Every number below was read from a file written by a script in this run, or from `results/archive_original/` (the authors' outputs, unmodified). Paired statistics come from `src/eval/analyze_phase2.py` → `results/phase2_analysis.json`. Commands, timings and outcomes are in [AUDIT_LOG.md](AUDIT_LOG.md) (entries 61–90). `main.tex` and README are **not** edited yet.

**Setup.**
- **Hardware:** NVIDIA RTX 2000 Ada (16 GiB), Xeon w5-2565X; embedder and reranker on CUDA. `PYTHONHASHSEED=0` for every run.
- **Index and benchmarks:** v1 index, 5 pinned repos, 955 commits. The rebuild is identical to the Phase-1 build, and the benchmarks are byte-identical.
- **Judge:** qwen3:14b for every LLM answerer; temperature 0; seed 42.
- **Settings:**
  - *leaky/all* is the original protocol (search HEAD) on all 50 questions;
  - *leaky/answerable* and *as-of/answerable* use the 45 localization and 43 coupling questions whose ground truth exists before the fixing commit.
- **Checks:** all 12 result summaries match a recomputation from their raw files (`tests.test_raw_results --verify`), and all 10 unit-test modules pass.

---

## 1. Headline tables: originally reported → new leaky/all → new leaky/answerable → new as-of/answerable

"Originally reported" is the authors' v0 index (base-snapshot bug, leaky protocol). History questions, SHA-free, SWE-bench and LLM are not commit-derived, so the as-of protocol doesn't apply to them (–).

### HistoryQA at 2k (exact-version / answer correctness, %)

| System | Orig. (v0, n=180) | New (v1, n=180) | leaky/ans | as-of/ans |
|---|---|---|---|---|
| ChronoGraphRAG | 91.1 / 93.3 | 93.9 [90.0, 97.2] / 94.4 [91.1, 97.2] | – | – |
| VersionRAG (Flat) | 80.6 / 75.6 | 85.0 / 83.3 | – | – |
| BM25-Only | 1.7 / 16.1 | 1.7 / 17.8 | – | – |
| Dense Snapshot | 1.7 / 11.7 | 2.2 / 12.2 | – | – |
| Full-File Grep | 0.0 / 8.9 | 0.0 / 4.4 | – | – |

SHA-free (n=80), exact / answer:
- ChronoGraphRAG: 73.8 / 72.5 → **87.5 / 82.5**
- VersionRAG: 61.3 / 57.5 → 77.5 / 71.2
- Baselines: 0.0–2.5 exact.

ChronoGraphRAG answer accuracy across budgets 500 → 8k: 85.6, 90.0, 94.4, 96.7, 98.3 (originally 81.7, 88.9, 93.3, 96.1, 96.7).

### Bug-commit localization at 2k (symbol recall % / MRR)

| System | Orig. (n=50) | leaky/all (n=50) | leaky/ans (n=45) | as-of/ans (n=45) |
|---|---|---|---|---|
| ChronoGraphRAG | 42.0 / 0.299 | 40.0 / 0.245 | 40.0 / 0.250 | 33.3 / 0.183 |
| VersionRAG (Flat, auto-routed) | 36.0 / 0.303 | 44.0 / 0.390 | 44.4 / 0.400 | 51.1 / 0.424 |
| ChronoGraph (Flat Graph) | 38.0 / 0.184 | 46.0 / 0.209 | 48.9 / 0.226 | 44.4 / 0.208 |
| ChronoGraph (+MS-MARCO) | 44.0 / 0.292 | 44.0 / 0.262 | 44.4 / 0.269 | 33.3 / 0.194 |
| Dense Snapshot | 34.0 / 0.206 | 36.0 / 0.241 | 35.6 / 0.250 | 37.8 / 0.256 |
| BM25-Only | 36.0 / 0.282 | 34.0 / 0.252 | 35.6 / 0.257 | 33.3 / 0.253 |
| Repo-Map (PageRank) | 36.0 / 0.194 | 30.0 / 0.140 | 31.1 / 0.133 | 20.0 / 0.069 |
| Grep + Window | 28.0 / 0.162 | 32.0 / 0.186 | 28.9 / 0.167 | 28.9 / 0.133 |
| Full-File Grep | 24.0 / 0.240 | 24.0 / 0.240 | 26.7 / 0.267 | 26.7 / 0.267 |

**As-of, paired by question:** ChronoGraphRAG − VersionRAG = **−17.8 pp [−33.3, −2.2]**, significant; VersionRAG wins 10 questions, ChronoGraphRAG wins 2, 33 ties.

### Multi-function coupling at 2k (cluster recall % / full-cluster hit %)

| System | Orig. (n=50) | leaky/all (n=50) | leaky/ans (n=43) | as-of/ans (n=43) |
|---|---|---|---|---|
| ChronoGraphRAG | 71.5 / 48.0 | 73.9 / 54.0 | 70.8 / 48.8 | 70.6 / 46.5 |
| ChronoGraph (+MS-MARCO) | 70.1 / 42.0 | 73.9 / 52.0 | 70.8 / 46.5 | 69.4 / 48.8 |
| ChronoGraph (Flat Graph) | 65.6 / 38.0 | 72.8 / 50.0 | 72.2 / 51.2 | 67.9 / 44.2 |
| VersionRAG (Flat, CURRENT) | 62.2 / 34.0 | 60.7 / 36.0 | 56.4 / 30.2 | 58.1 / 30.2 |
| Dense Snapshot | 46.5 / 26.0 | 42.2 / 28.0 | 40.1 / 25.6 | 40.5 / 16.3 |
| Repo-Map (PageRank) | 45.7 / 18.0 | 46.9 / 16.0 | 43.5 / 14.0 | 33.4 / 9.3 |
| Full-File Grep | 33.6 / 30.0 | 34.3 / 30.0 | 32.9 / 27.9 | 40.0 / 34.9 |

- **ChronoGraphRAG token savings:** 66.8 → 66.9 / 68.7 / 65.8%.
- **ChronoGraphRAG cluster recall @4k:** 78.6 → 80.1 (as-of), tied with +MS-MARCO.
- **As-of, paired:** ChronoGraphRAG − VersionRAG = **+12.4 pp [+1.9, +23.0]** cluster recall (significant) and +16.3 pp [+0.0, +30.2] full hit (borderline).
- **Highest full hit as-of:** the *w/o Dependency Edges* ablation, 51.2.

### SWE-bench Lite (n=30; own checkout at each base commit, so as-of is inherent). File recall @2k / symbol recall @2k / file recall @4k / symbol recall @4k

| System | Orig. | Rerun |
|---|---|---|
| ChronoGraphRAG | 73.3 / 46.7 / 83.3 / 63.3 | 73.3 / 53.3 / 83.3 / 56.7 |
| ChronoGraph (Flat Graph) | 70.0 / 50.0 / 80.0 / 56.7 | 73.3 / 46.7 / 73.3 / 50.0 |
| ChronoGraph (+MS-MARCO) | 56.7 / 36.7 / 80.0 / 53.3 | 70.0 / 43.3 / 86.7 / 63.3 |
| VersionRAG (Flat) | 63.3 / 43.3 / 70.0 / 56.7 | 60.0 / 40.0 / 73.3 / 60.0 |
| Dense Snapshot | 66.7 / 46.7 / 70.0 / 56.7 | 63.3 / 43.3 / 66.7 / 56.7 |
| BM25 / Grep / Grep+Window / Repo-Map | – | identical to orig. |

The SWE-bench code didn't change apart from running on GPU. The lexical systems reproduce exactly; the embedding and reranker systems moved by 3–13 points. The likely causes are CPU-vs-CUDA floating-point differences (about 3e-7 on the vectors) flipping near-tied ranks, together with the now-fixed `PYTHONHASHSEED` changing tie order in the graph's set-based CALLS extraction. Neither cause has been isolated. **With n=30, one instance equals 3.3 pp.**

### End-to-end local LLMs at 2k: ChronoGraphRAG deterministic / judged %

| Answerer | Orig. (n=16, judge) | New (n=40, judge qwen3:14b) | New VersionRAG (Flat) | New best naive baseline (det / judge) |
|---|---|---|---|---|
| qwen3:4b | 75.0 / 50.0 (judge = itself) | 87.5 [75.0, 95.0] / 55.0 [40.0, 70.0] | 75.0 / 35.0 | 5.0 / 0.0 |
| gemma3:4b | 56.2 / 62.5 (judge = itself) | 75.0 [60.0, 87.5] / 55.0 [37.5, 67.5] | 62.5 / 40.0 | 27.5 / 2.5 |
| qwen2.5-coder:3b | 43.8 / 31.2 (judge qwen3:4b) | 45.0 [30.0, 60.0] / 35.0 [20.0, 50.0] | 45.0 / 30.0 | 0.0 / 0.0 |
| gemma4:e4b | 62.5 / 62.5 (judge = itself) | 77.5 [62.5, 87.5] / 62.5 [47.5, 77.5] | 62.5 / 47.5 | 0.0 / 0.0 |

### Hot-Chunk Cache (20 queries × 3 turns)

| | Orig. | New |
|---|---|---|
| Cold → warm latency | 1,938.7 ms → 40.56 ms | 163.3 ms → 3.04 ms (CUDA; hardware-dependent) |
| Speedup | 47.79× | 53.73× |
| Overall hit rate | 49.86% | 67.02% |
| Token savings | 87.93% (859,368 / 977,364) | 88.41% (905,661 / 1,024,413) |

The new run used a temporary index copy; `data/index` was confirmed md5-unchanged. The query-level hit rate is 66.7%, which is 40/60 by construction (the two warm turns repeat the same queries).

---

## 2. Claim-by-claim check: paper abstract and README "Key Verified Results"

**HOLDS** = same conclusion, value within noise or better. **WEAKER** = direction holds but the margin or ranking is worse, or the claim needs a caveat. **NO LONGER HOLDS** = contradicted by the new data.

| # | Claim (abstract / README) | New value | Verdict |
|---|---|---|---|
| 1 | AST index: 14,824 occurrences → 8,933 unique chunks, 39.74% dedup, 82.37 MB | 15,742 → 9,600, 39.02%, 91.39 MB (v0 numbers came from the empty base-snapshot bug) | **NO LONGER HOLDS** (numbers change; the dedup finding itself is similar) |
| 2 | AST embed 129.25 s | 179.3 s on CUDA (729.7 s on this CPU for v0) | **NO LONGER HOLDS** as stated; hardware-dependent, the hardware wasn't recorded |
| 3 | No-AST: 40,892 → 32,104 (21.49%), 173.43 MB | 42,995 → 33,757 (21.49%), 231.65 MB | **NO LONGER HOLDS** (counts); dedup % holds |
| 4 | "3.6× more chunks, 6.6× slower embedding" | 3.52× more chunks; 4.85× slower on CUDA | chunks **HOLDS**; slowdown **WEAKER** (hardware-dependent) |
| 5 | Graph: 3,056 nodes / 26,162 edges (CO_CHANGED 6,930 …), 1.05 s build | 3,256 / 27,061 (CO_CHANGED 6,636; the bug created spurious co-change groups), 0.65 s | **NO LONGER HOLDS** |
| 6 | HistoryQA @2k: ChronoGraphRAG 91.1% exact, 93.3% answer; 96.1 / 68.1 / 75.8 rec/prec/F1 | 93.9% / 94.4%; 98.3 / 68.1 / 75.9 | **HOLDS** |
| 7 | Snapshot baselines 0.0–1.7% exact-version | 0.0–2.2% | **HOLDS** |
| 8 | VersionRAG (Flat) 80.6 / 75.6; ChronoGraphRAG beats it on HistoryQA | 85.0 / 83.3; ChronoGraphRAG still ahead (+8.9 / +11.1) | **HOLDS** |
| 9 | Budget scaling 81.7 → 88.9 → 93.3 → 96.1 → 96.7 (answer) | 85.6 → 90.0 → 94.4 → 96.7 → 98.3 | **HOLDS** |
| 10 | SHA-free: 73.8% exact / 72.5% answer (VersionRAG 61.3 / 57.5) | 87.5 / 82.5 (VersionRAG 77.5 / 71.2) | **HOLDS** |
| 11 | Localization: ChronoGraphRAG has the best symbol recall, **42.0%** @2k | leaky/all 40.0% (VersionRAG 44.0, Flat Graph 46.0); as-of **33.3%** vs VersionRAG **51.1%** (−17.8 pp, significant) | **NO LONGER HOLDS**: worse than the flat VersionRAG baseline, significantly so in the leakage-free setting |
| 12 | Localization MRR 0.299 (VersionRAG best 0.303) | as-of 0.183 vs VersionRAG 0.424 | **NO LONGER HOLDS** (the gap is now large) |
| 13 | Coupling: ChronoGraphRAG best cluster recall 71.5% @2k | as-of 70.6%, still the highest; +12.4 pp vs VersionRAG (significant); +1.2 pp vs +MS-MARCO (n.s.) | **HOLDS** (as best system; not separable from its MS-MARCO and Flat-Graph variants) |
| 14 | Full-cluster hit 48.0%; "raises full hit from 34.0% to 48.0%" | as-of 46.5% vs VersionRAG 30.2% (+16.3 pp, CI [0.0, 30.2]); +MS-MARCO 48.8 and w/o-Deps 51.2 are higher | **WEAKER** |
| 15 | Coupling token savings 66.8% | 65.8% as-of | **HOLDS** (every system saves 65–68%, so it isn't a differentiator) |
| 16 | Coupling @4k: +MS-MARCO best 80.3% | as-of: ChronoGraphRAG and +MS-MARCO tied at 80.1% | **HOLDS** (tie) |
| 17 | SWE-bench: ChronoGraphRAG **leads** file recall @2k at 73.3% | 73.3%, **tied** with Flat Graph | **WEAKER** |
| 18 | SWE-bench @4k: 83.3% file / 63.3% symbol recall | 83.3 / **56.7**; +MS-MARCO now 86.7 / 63.3 | **NO LONGER HOLDS** (symbol @4k and the lead) |
| 19 | "outperforming the English cross-encoder ms-marco across every metric" | +MS-MARCO beats ChronoGraphRAG on file @4k (86.7 vs 83.3) and symbol @4k (63.3 vs 56.7) | **NO LONGER HOLDS** |
| 20 | Hot cache: 47.79× speedup, 87.93% cumulative token savings | 53.73×, 88.41% | **HOLDS** (absolute latencies are ~12× lower here; any "×" figure must name its hardware) |
| 21 | "lifts local 3B–4.5B LLMs from 0.0–31.3% (baselines) to 43.8–75.0% det / 31.3–62.5% judged" | naive baselines 0.0–27.5% det / 0.0–2.5% judged → ChronoGraphRAG 45.0–87.5% det / 35.0–62.5% judged (n=40, independent judge) | **HOLDS** against naive baselines. But the original judged numbers were self-judged for 3 of 4 models, and the stronger baseline, VersionRAG, reaches 45.0–75.0% det |
| 22 | "ablations confirm each module's necessity" | localization as-of: no graph component helps (w/o hier +13.3 pp better, n.s.; w/o temporal identical); core: router and lineage make no difference on localization (they matter a lot on HistoryQA) | **NO LONGER HOLDS** as a blanket claim (see §3) |
| 23 | "small local SLMs, not retrieval, are the remaining bottleneck" | not tested: no oracle-context condition. qwen2.5-coder refuses 117/160 and gemma4 86/160 even with ChronoGraphRAG context | **UNVERIFIED** (consistent with the data, but no experiment isolates it) |
| 24 | Setup: "4 GB GPU, RTX 3050" | reruns on RTX 2000 Ada 16 GB; the qwen3:14b judge needs ~10 GB | **NOT REPRODUCED** on the stated hardware |
| 25 | "CPU-friendly" | CPU embedding is 5.2× slower than CUDA here (11.9 vs 61.4 chunks/s on 300 chunks, Phase 1); not benchmarked end to end | **UNVERIFIED** |

**Blunt summary.** The history-oriented claims (HistoryQA, SHA-free, cache) hold or get stronger on the fixed index. The **localization claim fails**: once the benchmark stops letting systems search code that already contains the fix, ChronoGraphRAG is **significantly worse than flat VersionRAG** (33.3% vs 51.1%). It was never the best system on the fixed index, even under the leaky protocol. Coupling still favours the graph, because of co-change edges. SWE-bench "leads / beats MS-MARCO everywhere" no longer holds. The LLM lift over naive baselines is real. The originally reported judged accuracies, though, were mostly self-judged, and ChronoGraphRAG's advantage over VersionRAG has overlapping marginal CIs for every answerer.

## 3. Graph ablations in the as-of setting (paired, ChronoGraphRAG − ablation)

| Component removed | Localization sym-rec @2k (n=45) | Coupling cluster-rec @2k (n=43) | Coupling full-hit @2k |
|---|---|---|---|
| Temporal edges (D4, `CO_CHANGED_WITH`) | **±0.0** (identical on every question, in both settings) | **+13.8 pp [+7.6, +20.8]** ✱ | **+23.3 pp [+11.6, +34.9]** ✱ |
| Dependency edges (D3) | +2.2 [−4.4, +11.1] | +1.3 [−5.0, +6.5] | −4.7 [−11.6, 0.0] |
| Hierarchical pruning | **−13.3 [−26.7, 0.0]** (removing it *helps*) | +1.9 [−7.9, +11.5] | +4.7 [−9.3, +18.6] |
| Two-stage hierarchy (= Flat Graph) | −11.1 [−24.4, +2.2] (removing it helps) | +2.7 [−6.7, +11.9] | – |

✱ = 95% CI excludes 0.

- **Helps:** temporal co-change edges, on coupling only, strongly and significantly in both settings.
- **Hurts:** hierarchical pruning and the two-stage hierarchy on localization. Both point the wrong way, though neither CI fully excludes 0.
- **Does nothing measurable:** dependency edges, on both tasks; and temporal edges on localization, where results are bit-identical per question.
- **Core VersionRAG ablations:** router and lineage are inert on localization (`w/o Router`, `w/o Lineage` and full VersionRAG all score 51.1% as-of), but essential on HistoryQA: w/o router 1.7% exact vs 85.0%, w/o lineage 58.9% vs 85.0%. w/o AST chunking drops HistoryQA exact to 16.7%.

**Leakage effect itself** (as-of − leaky, same system, same question): ChronoGraphRAG localization −6.7 pp [−17.8, +2.2] and coupling −0.2 pp, both n.s. Only Repo-Map is significantly hurt (−11.1 localization, −10.1 coupling), because its PageRank and skeletons used to come from HEAD. **The original localization ranking was driven by the v0 index bug at least as much as by the leak.**

## 4. LLM eval: judge vs deterministic, and ChronoGraphRAG vs VersionRAG (Flat)

| Answerer | Agreement (all 160) | Agreement (2 RAG systems) | det ✓ / judge ✗ | det ✗ / judge ✓ | Refusals | Judge unparsed | Chrono − VersionRAG, det (paired) | Chrono − VersionRAG, judge (paired) | Marginal CIs overlap? |
|---|---|---|---|---|---|---|---|---|---|
| qwen3:4b | 80.0% | 63.8% | 32 | 0 | 0 | 0 | +12.5 [+2.5, +25.0] ✱ | +20.0 [+7.5, +37.5] ✱ | yes (both) |
| gemma3:4b | 81.3% | 78.8% | 30 | 0 | 12 | 0 | +12.5 [0.0, +27.5] | +15.0 [+2.5, +27.5] ✱ | yes (both) |
| qwen2.5-coder:3b | 93.8% | 87.5% | 10 | 0 | 117 | 0 | 0.0 [−12.5, +12.5] | +5.0 [−2.5, +15.0] | yes (both) |
| gemma4:e4b | 92.5% | 85.0% | 12 | 0 | 86 | 0 | +15.0 [+5.0, +27.5] ✱ | +15.0 [+5.0, +27.5] ✱ | yes (both) |

- **Does ChronoGraphRAG beat VersionRAG (Flat) with non-overlapping CIs?** **No, not for any answerer.** The marginal 95% CIs overlap everywhere. A paired bootstrap over the same 40 questions is the appropriate test, and it does find ChronoGraphRAG ahead for qwen3:4b (det and judge), gemma3:4b (judge only) and gemma4:e4b (det and judge), with no difference for qwen2.5-coder.
- **The judge is strictly harsher than the deterministic scorer.** It never accepts an answer the deterministic scorer rejects (0 cases), and rejects 10–32 that the scorer accepts. Most disagreement is on the RAG systems; for example qwen3:4b scores 87.5% deterministic vs 55.0% judged. The deterministic thresholds are lenient: 65% token overlap for code, and 40% of diff lines.
- **Refusals dominate the two fastest runs:** qwen2.5-coder answers `INSUFFICIENT_CONTEXT` 117/160 times, and gemma4 86/160.

## 5. Known limitations to disclose

1. **Builder selection bias.** Localization and coupling questions are only drawn from commits whose ground-truth symbols still exist at HEAD. That selection uses future information (survival to HEAD) even in the as-of setting. It's unchanged, so the questions stay script-generated; the raw files let anyone re-slice.
2. **`docs/*.py` is indexed.** The indexer's filter excludes tests but not docs, for example requests' `docs/_themes/flask_theme_support.py`.
3. **Hardware-dependent timings.** Every latency, embed time and speedup above is from this machine (recorded in each summary's `environment`). The authors' hardware wasn't recorded; the paper's RTX 3050 4 GB claim isn't reproduced.
4. **Small n.** HistoryQA 180, SHA-free 80, localization 45 (answerable) / 50, coupling 43 / 50, SWE-bench 30, LLM 40 per answerer. One localization question is 2.2 pp and one SWE-bench instance is 3.3 pp. Most pairwise differences under ~10 pp are not significant.
5. **SWE-bench drift between runs** for embedding systems (§1), with lexical systems reproducing exactly. Exact SWE-bench numbers aren't stable to ±1–4 instances across hardware.
6. **Coupling has no core-VersionRAG ablations** (router, lineage, hybrid, AST); only the three graph ablations run on it.
7. **The judge is an LLM.** A single qwen3:14b judge with no human calibration; it is stricter than the deterministic scorer on every disagreement.
8. **Rendering not verified.** No `pdflatex` or `node` on this machine, so the LaTeX tables are only structurally validated (`tests.test_tables_latex`) and the palette validator wasn't run (the reference palette is used unchanged).

## 6. What was produced

- **`results/`**:
  - all raw files and summaries for the three Localization/Coupling configurations;
  - HistoryQA, SHA-free, hot cache, SWE-bench and the 4 LLM evals;
  - `phase2_analysis.json`, `RESULTS.md`;
  - figures (8 PNGs, including the new `leaky_vs_asof.png`, `graph_ablations.png` and `llm_eval.png`).
- **`paper/tables/`**: 14 LaTeX tables, 9 main and 5 appendix. Every caption states n, budget and setting, and the best value per column is bolded. Not yet `\input` into `main.tex`.
- **`results/archive_original/`**: the authors' outputs, cited by the appendix.

**Actual runtime:** `run_all.py` 41 min (No-AST index 14.8 min, longer than estimated), SWE-bench 10 min, LLM evals 33 min (qwen3:4b 21 min, gemma3:4b 7, qwen2.5-coder:3b 2, gemma4:e4b 3; the last two refuse most questions). **Total 1 h 24 min**, under the 1.8–3 h estimate.
