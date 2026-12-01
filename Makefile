PYTHON ?= python
LLM_ARGS = --provider ollama --judge-model qwen3:14b --per-type 10 --budget 2000 --temperature 0 --seed 42 \
	--systems full_file_grep dense_snapshot versionrag_flat chronographrag

.PHONY: all index index-no-ast benchmarks eval chronograph nosha swebench llm-eval analysis figures test

all: index index-no-ast benchmarks eval chronograph nosha figures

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

swebench:
	$(PYTHON) -m src.eval.run_swebench_lite

llm-eval:
	$(PYTHON) -m src.eval.run_llm_eval --model qwen3:4b $(LLM_ARGS) --out-stem llm_eval_qwen3_4b
	$(PYTHON) -m src.eval.run_llm_eval --model gemma3:4b $(LLM_ARGS) --out-stem llm_eval_gemma3_4b
	$(PYTHON) -m src.eval.run_llm_eval --model qwen2.5-coder:3b $(LLM_ARGS) --out-stem llm_eval_qwen25coder3b
	$(PYTHON) -m src.eval.run_llm_eval --model gemma4:e4b $(LLM_ARGS) --out-stem llm_eval_gemma4_e4b

analysis:
	$(PYTHON) -m src.eval.analyze_paired

figures:
	$(PYTHON) -m src.eval.generate_figures_and_tables

test:
	$(PYTHON) -m tests.test_reproducibility
	$(PYTHON) -m tests.test_index_coverage
	$(PYTHON) -m tests.test_asof
	$(PYTHON) -m tests.test_raw_results
	$(PYTHON) -m tests.test_llm_eval_harness
	$(PYTHON) -m tests.test_hotcache_isolation
	$(PYTHON) -m tests.test_tables_latex
	$(PYTHON) -m tests.test_dual_state_and_cache
	$(PYTHON) -m tests.smoke_test
