PYTHON ?= python

.PHONY: all index index-no-ast benchmarks eval chronograph nosha figures paper report test clean

all: index index-no-ast benchmarks eval chronograph nosha figures paper

index:
	$(PYTHON) -m src.indexer.cli --repos click flask httpx requests rich --commits 200

index-no-ast:
	$(PYTHON) -m src.indexer.cli --repos click flask httpx requests rich --commits 200 --no-ast --index-dir data/index_no_ast

benchmarks:
	$(PYTHON) -m src.eval.build_historyqa --per-type 50 --sanity 20
	$(PYTHON) -m src.eval.build_localization --n 50
	$(PYTHON) -m src.eval.build_coupling_bench --n 50

eval:
	$(PYTHON) -m src.eval.run_experiments --setting leaky --questions all
	$(PYTHON) -m src.eval.run_experiments --sections localization --setting asof --questions answerable
	$(PYTHON) -m src.eval.run_experiments --sections localization --setting leaky --questions answerable

chronograph:
	$(PYTHON) -m src.eval.run_chronograph_eval --setting leaky --questions all
	$(PYTHON) -m src.eval.run_chronograph_eval --sections localization coupling --setting asof --questions answerable
	$(PYTHON) -m src.eval.run_chronograph_eval --sections localization coupling --setting leaky --questions answerable

nosha:
	$(PYTHON) -m src.eval.run_nosha_eval

figures:
	$(PYTHON) -m src.eval.generate_figures_and_tables

paper:
	cd paper && pdflatex -interaction=nonstopmode GenAI_IIITDM2026.tex && bibtex GenAI_IIITDM2026 && pdflatex -interaction=nonstopmode GenAI_IIITDM2026.tex && pdflatex -interaction=nonstopmode GenAI_IIITDM2026.tex

test:
	$(PYTHON) -m tests.test_reproducibility
	$(PYTHON) -m tests.test_index_coverage
	$(PYTHON) -m tests.test_asof
	$(PYTHON) -m tests.test_raw_results
	$(PYTHON) -m tests.test_llm_eval_harness
	$(PYTHON) -m tests.test_hotcache_isolation
	$(PYTHON) -m tests.test_tables_latex
	$(PYTHON) -m tests.test_report_numbers
	$(PYTHON) -m tests.test_dual_state_and_cache
	$(PYTHON) -m tests.smoke_test

report:
	$(PYTHON) -m src.eval.export_paper_numbers
	$(PYTHON) -m src.eval.generate_figures_and_tables --tables-dir report/tables --figures-dir report/figures
	cd report && latexmk -pdf -interaction=nonstopmode main.tex

clean:
	rm -rf data/index data/index_no_ast results/
