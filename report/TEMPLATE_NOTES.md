# Template notes — GenAI_IIITDM2026.zip

Unzipped untouched into `report/` (19 files). The report source is `report/main.tex`, a copy of
`GenAI_IIITDM2026.tex` with the placeholders filled in. The template file itself stays unedited.

## Inventory

| File | Role | Edited? |
|---|---|---|
| `GenAI_IIITDM2026.tex` | **the template** (acmart `sigconf.tex` sample cut down to the course sections) | never; `main.tex` is the filled copy |
| `acmart.cls` (v2.19, 2026-06-27) | document class | never |
| `ACM-Reference-Format.bst` | BibTeX style used by the template (`\bibliographystyle{ACM-Reference-Format}`) | never |
| `acmnumeric.{bbx,cbx}`, `acmauthoryear.{bbx,cbx}`, `acmdatamodel.dbx` | biblatex styles (only for the `sigconf-biblatex` variant; unused) | never |
| `sample-base.bib`, `software.bib` | sample bibliographies | unused; the report uses `references.bib` |
| `sigconf-{authordraft,biblatex,i13n,lualatex,tagged}.tex` | stock ACM samples | unused, reference only |
| `sample-franklin.png`, `sampleteaser.pdf` | sample figures | unused |
| `acmguide.pdf`, `README.txt` | acmart user guide / changelog | reference only |

The template has no figure folder. The report adds `report/figures_compact/` (one generated PNG),
`report/tables_compact/` (four generated `.tex` tables, `generate_figures_and_tables.py --paper`) and
`report/numbers.tex` (generated macros).

## What the template requires

- **Document class:** `\documentclass[sigconf,authordraft]{acmart}`, exactly as in the template (restored in
  Phase 3c). `authordraft` prints the "Unpublished working draft. Not for distribution." watermark and the
  line numbers in both margins, as the template defines them.
- **Citation style:** BibTeX + `ACM-Reference-Format` (numbered). Kept.
- **Rights block:** `\setcopyright`, `\acmConference`, `\acmDOI` and similar are all commented out in the
  template, and stay that way. The CCS concepts block is commented out too and stays out.
- **Title:** `\title{TITLE}`, a placeholder.
- **Author block:** one `\author{}` per author, each with `\affiliation{\institution{IIITDM Kurnool}\city{Kurnool}\country{India}}`
  and an `\email{}`. `\renewcommand{\shortauthors}{...}` is also used.
- **Abstract** (1 mark): "problem, strategy, proposed system, results, observations from the result analysis".
- **Keywords:** `\keywords{...}`. The placeholder says to replace it with correct terms.
- **Sections, in this order and with these names (mandatory):**
  1. `Introduction`, in four paragraphs:
     - P1 task and why it matters (1 mark);
     - P2 existing strategies (1 mark);
     - P3 new approach (extra credit);
     - P4 model, dataset and a brief excerpt of the results (extra credit).
  2. `Related Works` (4 marks):
     - **minimum 20 papers**, mainly from the last 5 years at ACL/EMNLP/NAACL/EACL/COLING/ICLR/ICML/NeurIPS/CVPR or ACM/IEEE Transactions, TIST, CL, TMLR;
     - extra credit for relating each paper to the problem and saying how this approach differs.
  3. `Methodologies` (5 marks): focus on the proposed system. Extra credit for a flowchart or block diagram.
  4. `Experiments` (2 marks): dataset, models, evaluation metrics, hyperparameters, system configuration.
  5. `Result Analysis` (3 marks): result tables with baselines, comparison with existing systems, a comparative study. Extra credit for creative analysis.
  6. `Conclusion and Future Works` (1 mark): problem, results, limitations, future work.
  7. `Use of AI`: disclose every AI tool, its purpose and the sections it was used in. The report must be the authors' own words (Turnitin check).
  8. `Acknowledgment`: help from people outside the group.
  9. `Author Specific Contribution`: an itemize with one item per author.
  10. Bibliography, then `\appendix` (allowed, may be empty).
- **Placeholder guidance in red** (`\textcolor{red}{N Marks}` and the instruction prose) is the template's
  instructions to students. It is replaced by content, not kept.
- **Page limit:** none stated in the template, its README or the course text it contains.

## Mapping of required topics to template sections

| Required topic | Template section |
|---|---|
| Problem statement | Introduction, P1 ("what is the task and why is it important") |
| Motivation (token cost; missing history/coupling awareness) | Introduction, P1 |
| Existing strategies | Introduction, P2 (short), expanded in Related Works |
| Related works | Related Works |
| Method / implementation (4 axes, dual state, cache, MCP tools) | Methodologies (block diagram included) |
| Experimental setup (datasets with n, as-of vs leaky, answerable subset, hardware, judge, seeds) | Experiments |
| Results (all benchmarks, ablations, LLM eval, hot cache) | Result Analysis |
| Reproducibility and corrections | Result Analysis, last subsection ("Reproducibility and Corrections") |
| Originally reported numbers | Not in the PDF since Phase 3b (6-page limit). One sentence in "Reproducibility and Corrections" points to `results/RESULTS.md` and `results/archive_original/` |
| Limitations | Conclusion and Future Works ("Limitations" paragraph) |
| Use of AI | Use of AI |
| Author contributions | Author Specific Contribution |

## Bibliography verification (2026-11-29)

`report/references.bib` has 42 entries: 39 papers plus 3 software/specification references. Authors and
titles were generated from fetched metadata, not typed by hand (arXiv API for the arXiv entries, Crossref
for the DOI-only ones; the script is kept in the session scratchpad and summarised in AUDIT_LOG).

How each was checked:
- **Existence:** all 34 arXiv IDs resolve on the arXiv API with the expected title; the 5 DOI-only papers
  (Zimmermann 2005 TSE, Gall 1998 ICSM, Cormack 2009 SIGIR, Robertson & Zaragoza 2009 FnTIR,
  Brin & Page 1998) resolve on Crossref.
- **Venue:** confirmed by a Crossref DOI (ACL Anthology, ACM, IEEE, TACL, NeurIPS 37) and/or the
  arXiv comment / journal_ref and/or Semantic Scholar's venue field.
  - Venue confirmed by Semantic Scholar only: RepoBench (ICLR 2024).
  - Confirmed by the arXiv comment only: RepoGraph (ICLR 2025), OpenHands (ICLR 2025),
    GraphCodeBERT (ICLR 2021), SWE-bench (ICLR 2024), RLPG (ICML 2023, journal_ref),
    CrossCodeEval (NeurIPS 2023 D&B), RAG (NeurIPS 2020), Sentence-BERT (EMNLP 2019).
- **Software / spec (`@misc`):** MCP specification 2024-11-05, Aider repository map, Tree-sitter.
  Each URL returned HTTP 200 on 2026-11-29.
- **Not reachable:** DBLP answered with a bot-check page, so it was not used.

Corrections to entries taken from the old `paper/references.bib`:
- **Graph-R1** is ICML **2026** (arXiv journal_ref), not 2025. Key renamed `luo2026graphr1`.
- **TeaRAG** is now published in ACM TOIS vol. 44 (2026, doi 10.1145/3818621), not only arXiv. Key renamed `zhang2026tearag`.
- **cAST** is published in Findings of EMNLP 2025 (doi 10.18653/v1/2025.findings-emnlp.430). The old entry gave arXiv only, with "Zhang, Yilin and others".
- **Agentless**: no published venue could be confirmed (Crossref has no title match; Semantic Scholar lists arXiv). Cited as an arXiv preprint.
- **BM25 (Robertson & Zaragoza):** the old entry's vol. 3(4) pp. 333–389 does not match Crossref's record (vol. 4, pp. 1–174). Cited by DOI with volume and pages omitted.

**Removed because they could not be verified:** none. Every entry in the old bib was found. Entries that
are only preprints (TERAG, A-RAG, RANGER, GraphRAG, Agentless, CodeSearchNet, Jina Embeddings 2,
MS MARCO, Nogueira & Cho) are cited as arXiv preprints, not as venue papers.

Related Works cites 39 papers, above the template's minimum of 20.

## Front matter: placeholders filled or removed (Phase 3b)

- **Title:** `TITLE` → the report title, with short title "ChronoGraphRAG" for headers.
- **Authors:** `Author 1/2` and `larst@affiliation.org` → the three authors as supplied (name, `\department{Roll No. ...}`,
  IIITDM Kurnool, Kurnool, India, `...@iiitk.ac.in`); `\shortauthors` → the three names.
- **Abstract, keywords, all nine sections:** the red mark annotations and instruction text are replaced by content.
  The keywords placeholder ("Do, Not, Use, This, Code, ...") → seven real keywords.
- **CCS concepts:** commented out in the template and left out (no generated CCS code exists for this report).
- **Conference / copyright / DOI / ISBN / `\received`:** commented out in the template and left unfilled, because
  this is a course report, not an ACM publication. Since Phase 3c no rights or page-style command is added, so acmart
  prints what the untouched template prints: its sample permission block, the running header
  "Conference'17, July 2017, Washington, DC, USA", and an "ACM Reference Format" box with the template's placeholder
  DOI (`10.1145/nnnnnnn.nnnnnnn`). (Phase 3b had switched these off with `\setcopyright{none}`, `\settopmatter{...}`,
  an empty `\footnotetextcopyrightpermission` and `\pagestyle{plain}`; all four were reverted.)
- **Teaser figure, sample bib, sample images:** not used.
- **Appendix:** the template's empty `\appendix` is kept, empty, after the bibliography (restored in Phase 3c); it prints nothing.

## Deviations from the template (Phase 3c)

`main.tex` was diffed against the untouched `GenAI_IIITDM2026.tex` from `GenAI_IIITDM2026.zip` (preamble and front matter,
comments ignored). Every remaining difference, and why it is needed:

| Deviation | Why it is needed |
|---|---|
| `\usepackage{xspace}` | Every generated number macro in `numbers.tex` ends in `\xspace`; the report does not compile without it. |
| `\usepackage{tikz}`, `\usetikzlibrary{positioning,arrows.meta}` | Figure 1, the block diagram the template asks for as Methodologies extra credit, is drawn in TikZ. |
| `\input{numbers}` | The generated number macros (`src/eval/export_paper_numbers.py`); no result number is typed into the prose. |
| `\newcommand{\sys}`, `\vrag`, `\pp` | Shorthands for the system names and "pp", used throughout the text. They print words only. |
| `\title[ChronoGraphRAG]{...}` | Real title. The optional short title is the template's own documented parameter, used in the running header. |
| `\department{Roll No.~...}` inside each `\affiliation` | The authors asked for their roll numbers; the template has no roll-number field, and `\department` is acmart's affiliation subfield. Otherwise the author block is the template's: `\institution{IIITDM Kurnool}`, `\city{Kurnool}`, `\country{India}`, `\email`. |
| Third `\author` block, `\shortauthors` | Three authors instead of the template's two placeholders. |
| `\bibliography{references}` | The report's bibliography instead of the template's `sample-base`. |

**Reverted in Phase 3c** (not needed by the template format): the class option change (`[sigconf]` → `[sigconf,authordraft]`),
`\setcopyright{none}`, `\settopmatter{printacmref=false}`, `\settopmatter{printfolios=true}`, the empty
`\footnotetextcopyrightpermission`, `\pagestyle{plain}` / `\thispagestyle{plain}`, and `\emergencystretch=1.5em`.
The overfull lines that `\emergencystretch` used to absorb were removed by rewording the sentences instead.

Also unchanged from the template: the `\BibTeX` definition, the CCS block (commented out), the teaser
(commented out), `\bibliographystyle{ACM-Reference-Format}` and the empty `\appendix`.

## Build notes (Phase 3c, final)

- `latexmk -pdf main.tex` in `report/`: 0 errors, 0 undefined references or citations, 0 overfull lines (hbox), no "??".
  One overfull **vbox** of 1.15 pt remains. It is raised by the `balance` package, which acmart loads to even out the
  two columns of the last page, and it occurs on the last references page. It does not come from report content and
  has no visible effect. Experiments in a scratch copy showed that it appears at almost every body length whenever the
  reference list starts in a left column. Removing it would need a class option (`balance=false`) that the template
  does not use.
- **Length (Phase 3d):** 7 pages in all. The body ends on page 5, and References run from the top of page 6 into page 7.
  This is within the authors' limit of 6 pages excluding references. The template itself states no page limit.
- **Line numbers and watermark:** visible on every page (`authordraft`).
- **Layout settings:** none. No font, margin, vertical-space or line-breaking parameter is changed.
- **Packages added in the preamble:** `xspace` and `tikz` (see the deviations table). The class, bst and sty files are untouched.
- **acmart warnings:** "CCS concepts are mandatory for papers over two pages" (the template leaves CCS commented out)
  and a `\balance` note. Both also come from the template's own setup.
- **BibTeX warnings** (missing publisher/address, no pages for arXiv entries) come from ACM-Reference-Format
  on preprints and proceedings. They are cosmetic.

## Format checklist (Phase 3c, step 2)

Checked against the untouched template and the rendered PDF (pages rendered to PNG).

| Requirement (template) | Status in `main.tex` / PDF |
|---|---|
| Class `[sigconf,authordraft]`, watermark and line numbers | OK: restored in step 1, visible on every page |
| Section order and names: Introduction, Related Works, Methodologies, Experiments, Result Analysis, Conclusion and Future Works, Use of AI, Acknowledgment, Author Specific Contribution, bibliography, `\appendix` | OK: same order, same names, all `\section` |
| Heading levels | OK: template uses `\section` only; the report adds one `\subsection` (5.1 Reproducibility and Corrections) inside Result Analysis, which acmart supports and the template does not forbid |
| Introduction in four paragraphs (task, existing strategies, new approach, models/data/results) | OK: four paragraphs, in that order |
| Related Works: at least 20 papers, related to the problem, with how this work differs | OK: 39 papers; each paragraph ends with how \sys differs |
| Methodologies: focus on the proposed system; block diagram (extra credit) | OK: Figure 1 block diagram, then the system description |
| Experiments: dataset, models, metrics, hyperparameters, system configuration | OK: one bold paragraph each |
| Result Analysis: tables with baselines, comparison, comparative study | OK: four tables with baselines, one ablation figure |
| Conclusion: problem, results, limitations, future work | OK |
| Use of AI: every tool, its purpose and the sections it was used in | Fixed in step 4: the Phase 3b text did not name sections per tool |
| Acknowledgment: outside help | OK: open-source maintainers; no person outside the group helped |
| Author Specific Contribution: itemize, one item per author | OK: three items |
| Author block: `\author`, `\affiliation{\institution{IIITDM Kurnool}\city{Kurnool}\country{India}}`, `\email` | OK: three authors in a row on page 1; plus `\department{Roll No.}` (deviations table) |
| Abstract and keywords before `\maketitle`, keywords replaced | OK: abstract, then `\keywords` with seven terms, then `\maketitle` |
| Table captions above the table | OK: all four generated tables put `\caption` before `tabular` |
| Figure captions below the figure | OK: both figures put `\caption` after the drawing/image, with `\Description` |
| Citation style: numbered, `\cite` | OK: only `\cite` is used; rendered as [n] |
| Bibliography style `ACM-Reference-Format` (BibTeX) | OK |
| CCS concepts, rights, conference fields | Left as in the template (commented out). acmart warns that CCS is mandatory over two pages; the template ships that way |
