# Originality check (Phase 3c, step 3), 2026-11-30

The full abstracts of the cited papers were compared with `report/main.tex`. The check found no shared run of 8 or more
words and no close paraphrase. Six descriptions of cited work were inaccurate and were rewritten. Web searches on
8 distinctive sentences found no published match. This check is not Turnitin: it compares against abstracts only,
not full papers or other student work.

## a) Overlap with the cited abstracts

**Sources.**
- **arXiv API:** abstracts of all 34 cited arXiv papers.
- **OpenAlex** (abstract inverted index): the 5 DOI-only papers. Semantic Scholar returned their abstracts as
  "elided by the publisher".
- **No abstract available:** Brin & Page 1998, from either service, and the 3 software or specification references
  (MCP specification, Aider repository map, Tree-sitter). Their claims were checked by hand: PageRank, MCP tools,
  Aider's PageRank-ranked map, Tree-sitter parsing.
- The abstracts were fetched into the session scratchpad and are not committed, because they are other authors' text.

**Method.** `report/tools/originality_overlap.py <abstracts dir> report/main.tex`.
- Text was split into paragraphs: Abstract, Introduction, Related Works, Methodologies, Experiments, Conclusion.
  `\cite`, `\ref`, `\label` and LaTeX commands were removed.
- Each paragraph was compared with **every** fetched abstract, not only the ones it cites:
  - the longest run of consecutive shared words, lower-cased and alphanumeric only;
  - each sentence (8 words or more) against each abstract sentence, flagged if the `difflib` similarity is 0.45 or
    more, or if 4 or more three-word sequences are shared. This is the paraphrase screen.

**Result:** 27 paragraphs and 38 abstracts. The longest shared run is **5 words**, the phrase "in the middle of long",
which describes Liu et al. and is the subject of their title. Everything else is at most 4 words, and those are
technical names: "retrieval augmented generation rag", "reciprocal rank fusion rrf", "swe bench lite",
"abstract syntax tree ast", "natural language code search". **No run of 8 or more words. No paraphrase flag.**

| Paragraph | Words | Longest shared run | Source |
|---|---|---|---|
| Abstract | 228 | 4  ("on swe bench lite")| arXiv:2404.05427 |
| Introduction ¶1 | 140 | 2  ("code to")| arXiv:1901.04085 |
| Introduction ¶2 | 36 | 2  ("as a")| arXiv:2405.15793 |
| Introduction ¶3 | 64 | 4  ("abstract syntax tree ast")| arXiv:2009.08366 |
| Introduction ¶4 | 70 | 3  ("swe bench lite")| arXiv:2404.05427 |
| Related Works ¶1 | 54 | 5  ("in the middle of long")| arXiv:2307.03172 |
| Related Works ¶2 | 72 | 4  ("retrieval augmented generation rag")| arXiv:2509.18667 |
| Related Works ¶3 | 32 | 4  ("reciprocal rank fusion rrf")| 10.1145_1571941.1572114 |
| Related Works ¶4 | 55 | 4  ("natural language code search")| arXiv:2002.08155 |
| Related Works ¶5 | 37 | 4  ("cross file context for")| arXiv:2310.11248 |
| Related Works ¶6 | 43 | 2  ("and the")| arXiv:1901.04085 |
| Related Works ¶7 | 45 | 3  ("mined association rules")| 10.1109_TSE.2005.72 |
| Methodologies ¶1 | 300 | 2  ("in the")| arXiv:1901.04085 |
| Methodologies ¶2 | 12 | 2  ("the code")| arXiv:1901.04085 |
| Methodologies ¶3 | 73 | 2  ("as a")| arXiv:2405.15793 |
| Methodologies ¶4 | 51 | 2  ("in the")| arXiv:1901.04085 |
| Methodologies ¶5 | 144 | 3  ("the ms marco")| arXiv:1901.04085 |
| Methodologies ¶6 | 77 | 2  ("chunks and")| arXiv:2506.15655 |
| Methodologies ¶7 | 65 | 2  ("and the")| arXiv:1901.04085 |
| Experiments ¶1 | 111 | 3  ("swe bench lite")| arXiv:2404.05427 |
| Experiments ¶2 | 84 | 4  ("swe bench lite and")| arXiv:2407.01489 |
| Experiments ¶3 | 56 | 2  ("with a")| arXiv:2002.08155 |
| Experiments ¶4 | 127 | 3  ("and qwen2 5")| arXiv:2511.05385 |
| Experiments ¶5 | 39 | 2  ("the llm")| arXiv:2407.01489 |
| Conclusion and Future Works ¶1 | 101 | 2  ("do not")| arXiv:2307.03172 |
| Conclusion and Future Works ¶2 | 113 | 3  ("swe bench lite")| arXiv:2404.05427 |
| Conclusion and Future Works ¶3 | 37 | 2  ("of the")| arXiv:1901.04085 |

"Methodologies ¶1" includes the TikZ block diagram, so it counts node labels as words.

**Overlap with the project's own earlier paper** (`paper/main.tex`, `GenAI_IIITDM2026.tex`), which Turnitin may hold:
the only shared 8-word run is the authors' own contribution line ("benchmark curation (HistoryQA, Coupling, SWE-bench Lite
harnesses), baseline retrieval implementations"). The authors supplied that wording.

## b) Are claims about other papers cited and accurate?

Every sentence of Introduction ¶2, Related Works and Methodologies that describes another paper's method or result was
checked against that paper's abstract. Every such sentence has a citation. Six descriptions were inaccurate or
overstated and were rewritten in Related Works. Citations are unchanged.

| Paper(s) | Before | Problem | Now |
|---|---|---|---|
| LLMLingua, LongLLMLingua, LLMLingua-2 | "drop low-information tokens" | LLMLingua-2 argues against entropy-based dropping and trains a token classifier on distilled data | LLMLingua and LongLLMLingua delete tokens a small LM scores as uninformative; LLMLingua-2 trains a token classifier on compressions distilled from a larger LLM |
| TeaRAG, TERAG, A-RAG, GraphRAG, Graph-R1 | all "reduce tokens or retrieve over entity graphs" | A-RAG does neither: it gives the model hierarchical retrieval tools. Graph-R1 uses a hypergraph | TeaRAG and TERAG cut tokens (retrieval, reasoning, graph construction); GraphRAG and Graph-R1 retrieve over LLM-extracted entity graphs or hypergraphs; A-RAG lets the model call hierarchical retrieval tools |
| Jina Embeddings 2 | listed among models that "embed code" | the paper is about long-document text embedders; the code model is a variant | the models extend text embedders to long documents, and we use their code variant |
| CodeSearchNet | "defined code search" | overstated: it released a corpus and challenge for semantic code search | released a corpus and challenge for natural-language code search |
| CrossCodeEval, RepoBench | listed among systems that "select cross-file context" | both are benchmarks, not methods | benchmark completion that needs cross-file context; RepoCoder, RLPG and Aider select it |
| Gall 1998; Zimmermann 2005 | both "showed that past co-changes predict future ones" | Gall et al. detect logical coupling from release history; only Zimmermann et al. predict further changes | Gall et al. uncovered logical coupling from release history; Zimmermann et al. mined association rules from version histories to suggest further changes |

Also re-worded: OpenHands is called a "platform" (its abstract's own word), not an agent.

These were checked and are accurate:
- Liu et al. (middle of long contexts);
- RAG; BM25, DPR, Sentence-BERT, FAISS, RRF, BERT re-ranking;
- CodeBERT, GraphCodeBERT, UniXcoder; cAST (AST-boundary chunking);
- RepoCoder, RLPG;
- RepoGraph, LocAgent, CodexGraph, RANGER (graph-based repository retrieval);
- SWE-agent, AutoCodeRover; Agentless (no agent loop); SWE-bench.

## c) Web search of distinctive report sentences

Each was searched as an exact-phrase web query on 2026-11-30. None returned a page containing the sentence; the
results were only topically related.

| # | Sentence (or exact fragment) searched | Result |
|---|---|---|
| 1 | "snapshot retrievers ignore two signals that version control records" (Abstract) | no match |
| 2 | "Coupled changes need functions that are neither called by the edited one nor textually similar" (Intro) | no match (change-coupling papers only) |
| 3 | "They compress text already chosen; we choose less text and keep code intact" (Related Works) | no match |
| 4 | "deduplicates identical abstract-syntax-tree chunks across commits" (Intro) | no match (HyperAST/LISA describe related ideas in other words) |
| 5 | "large class chunks that have method chunks are pruned" (Methodologies) | no match |
| 6 | As-of view sentence ("only versions introduced before … alive at …; lineage is cut") (Methodologies) | no match |
| 7 | "Our graph comes from the parser and git, with no LLM in the loop" (Related Works) | no match |
| 8 | "The judge is strictly harsher than the deterministic scorer" (Result Analysis) | no match |

## d) Summary

- **Paragraphs checked:** 27 (Abstract; Introduction 4; Related Works 7; Methodologies 7; Experiments 5; Conclusion 3).
- **Overlaps found:** none of 8 or more words, and no paraphrase flag. The longest shared run is 5 words, a descriptive
  phrase about Liu et al.
- **Rewritten:** six Related Works sentences, for accuracy rather than overlap (table in b). No direct quotes are used.
- **Not covered:** full texts of the cited papers, the Brin & Page abstract (unavailable), and Turnitin's private
  repository of student submissions.
