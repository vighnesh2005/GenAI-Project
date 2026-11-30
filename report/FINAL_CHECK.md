# Final completeness check (Phase 3d, 2026-11-30)

Every finding in `PHASE2_REPORT.md` and `results/` was checked against `report/main.tex` and the four generated
tables. "Where" names the report section or table that carries it.

The check covered:
- each headline table of `PHASE2_REPORT.md`, its claim-by-claim verdicts, the graph-ablation table, the LLM study and
  the limitations list;
- the 274 generated number macros, listing the 158 that `main.tex` does not use and checking whether each value appears
  in a table or is required.

## Findings and where they appear

| Finding (source) | Where in the report | Status |
|---|---|---|
| Index: occurrences, unique chunks, dedup %, nodes, edges, co-change edges (`data/index/*.json`) | §5 "Index" | **added in 3d** (only unique chunks and edges were given before) |
| AST vs sliding-window chunking: 3.5× more chunks, 21.5% vs 39.0% dedup (`data/index_no_ast`) | §5 "Index" | **added in 3d**; this is the evidence for the AST-deduplication design |
| Index before vs after the base-snapshot fix, including co-change edges | — | **removed in 3e** (user request; see below) |
| HistoryQA and SHA-free: all systems, core ablations, budget scaling | Table 1, §5 History questions | present |
| Localization and coupling, as-of, paired differences, all graph ablations, leaky column | Table 2, Figure 2, §5 | present |
| Localization gap persists at 4,000 tokens | §5 Bug localization | **added in 3d** |
| Temporal-edge ablation on coupling full-cluster hit (significant) | §5 Coupling | **added in 3d** |
| Coupling tie with +MS-MARCO at 4,000 tokens | §5 Coupling | **added in 3d** |
| Effect of leakage (as-of − leaky); Repo-Map significantly hurt | §5 Effect of leakage | present |
| SWE-bench Lite at 2k and 4k | Table 3, §5 | present |
| LLM study: per-answerer scores, paired tests, refusals, judge harshness | Table 4, §5 | present |
| Judge–scorer agreement rate per answerer | §5 End-to-end answers | **added in 3d** |
| Hot-Chunk Cache | §5 Hot-Chunk Cache | present |
| Originally reported vs new: which original claims hold and which fail (`results/archive_original/`, PHASE2_REPORT §2) | — | **removed in 3e** (user request; see below) |
| Corrections: dependency pin, pinned repos, base-snapshot bug, leak, smoke test, judge, integrity | — | **removed in 3e** (user request; see below) |
| Limitations 1–7 of PHASE2_REPORT §5 | §6 Limitations (i)–(ix) | present |
| Unverified claims (small LLMs are the bottleneck; CPU-friendly; RTX 3050) | not claimed | correct to omit; listed in CLAIM_AUDIT "Not claimed" |

## Intentionally not in the PDF

Each item is in `results/RESULTS.md`, which §5 "Availability" points to:
- full leaky results over all 50 questions;
- per-system leaky MRR;
- the remaining 4,000-token rows;
- embedding times (hardware-specific);
- index size in MB;
- the cache hit rate (fixed by the benchmark's design).

## Phase 3e: corrections section removed (2026-11-30)

At the authors' request the report now presents one project, not a re-evaluation. §5.1 "Reproducibility and
Corrections" was removed with every reference to it: the title suffix "with a Leakage-Free Re-Evaluation", the
abstract's "found and fixed an indexing bug and a benchmark leak", the introduction's pointer to §5.1, "the original
evaluation" in the leaky/as-of definition, the "originally reported localization lead" clause, the conclusion's
"re-evaluated it after fixing", and the "original runs" wording in limitations (iii) and (v).

Kept, because they are findings of this project rather than corrections: the leaky vs as-of comparison (Table 2,
"Effect of leakage"), the as-of protocol and answerable subset, and the code/results link (now §5 "Availability").

No longer in the PDF (all still in `PHASE2_REPORT.md`, `results/RESULTS.md` and this repository): the dependency pin,
pinned repositories, base-snapshot bug and the old index counts, the benchmark leak as a fix, smoke-test
contamination, the judge parser bug and the self-judged original LLM run, the original-vs-new claim outcomes, and
the integrity notes (PYTHONHASHSEED, raw files, generated numbers).

Use of AI still says that Claude Code found and fixed an indexing bug, because the section must not understate what
the AI tools did; it no longer refers to an "original" report or a "re-evaluation".
