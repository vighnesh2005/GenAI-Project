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

The template has no figure folder. The report adds `report/figures/` (generated PNGs), `report/tables/`
(generated `.tex`) and `report/numbers.tex` (generated macros).

## What the template requires

- **Document class:** `\documentclass[sigconf,authordraft]{acmart}`, kept unchanged. That fixes the
  two-column ACM sigconf layout, its margins, Libertine fonts, and the "Unpublished working draft" stamp
  that `authordraft` adds.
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
| Originally reported numbers | Appendix (after the bibliography, as the template places it) |
| Limitations | Conclusion and Future Works ("Limitations" paragraph) |
| Use of AI | Use of AI |
| Author contributions | Author Specific Contribution |

## Bibliography verification

See the "Bibliography verification" section appended below after Step 2.
