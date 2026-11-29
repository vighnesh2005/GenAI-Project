"""Fix 5: LLM eval harness configuration (no real LLM is called).

- the judge defaults to a model different from the answerer; an identical judge needs allow_same_judge
- stratified_subset supports per_type=10 (N=40) and rejects impossible sizes
- temperature/seed reach the provider payload and the cache key (defaults keep the historical key)
- 5-question sanity run of run_llm_eval with stubbed LLM calls and a temp cache: rows for all 4
  systems incl. versionrag_flat; summary records answerer, judge, seed, temperature

Run: python -m tests.test_llm_eval_harness
"""

from __future__ import annotations

import hashlib
import json
import tempfile
from pathlib import Path

import src.eval.run_llm_eval as harness
import src.llm as llm_mod
from src.config import BENCHMARK_DIR, RANDOM_SEED
from src.eval.run_experiments import load_jsonl


def test_judge_defaults_differ() -> None:
    assert harness.resolve_judge("ollama", "qwen3:4b", None) == "gemma3:4b"
    assert harness.resolve_judge("ollama", "gemma3:4b", None) == "qwen3:4b"
    assert harness.resolve_judge("ollama", "gemma4:e4b", None) == "qwen3:4b"
    assert harness.resolve_judge("anthropic", "claude-sonnet-5-5", None) == "claude-haiku-5-5"
    try:
        harness.resolve_judge("ollama", "qwen3:4b", "qwen3:4b")
    except ValueError:
        pass
    else:
        raise AssertionError("judge == answerer must be refused by default")
    assert harness.resolve_judge("ollama", "qwen3:4b", "qwen3:4b", allow_same_judge=True) == "qwen3:4b"


def test_per_type_10() -> None:
    hqa = load_jsonl(BENCHMARK_DIR / "historyqa_eval.jsonl")
    sub = harness.stratified_subset(hqa, per_type=10)
    assert len(sub) == 40 and all(sum(q["type"] == t for q in sub) == 10 for t in harness.QTYPES)
    try:
        harness.stratified_subset(hqa, per_type=1000)
    except ValueError:
        pass
    else:
        raise AssertionError("per_type larger than the pool must raise")


def test_client_temperature_seed() -> None:
    old_style = hashlib.sha256(json.dumps({"provider": "ollama", "model": "m", "system": "s", "prompt": "p"}, sort_keys=True).encode()).hexdigest()
    assert llm_mod.CachedLLMClient._make_key("ollama", "m", "s", "p") == old_style, "default key must stay backward compatible"
    assert llm_mod.CachedLLMClient._make_key("ollama", "m", "s", "p", seed=42) != old_style
    assert llm_mod.CachedLLMClient._make_key("ollama", "m", "s", "p", temperature=0.7) != old_style

    captured = {}

    class _Resp:
        def raise_for_status(self):
            pass

        def json(self):
            return {"message": {"content": "ok"}, "prompt_eval_count": 1, "eval_count": 1}

    import requests

    real_post = requests.post
    requests.post = lambda url, json=None, timeout=None: captured.update(json) or _Resp()  # type: ignore[assignment]
    try:
        with tempfile.TemporaryDirectory() as td:
            c = llm_mod.CachedLLMClient(provider="ollama", model="m", cache_path=Path(td) / "c.sqlite", temperature=0.3, seed=7)
            assert c.complete("hello").text == "ok"
    finally:
        requests.post = real_post
    assert captured["options"]["temperature"] == 0.3 and captured["options"]["seed"] == 7


def test_sanity_run_with_stub_llm() -> None:
    with tempfile.TemporaryDirectory() as td:
        cache = Path(td) / "llm_cache.sqlite"
        calls = []

        class StubClient(llm_mod.CachedLLMClient):
            def __init__(self, provider, model, temperature=0.0, seed=None):
                super().__init__(provider=provider, model=model, cache_path=cache, temperature=temperature, seed=seed)

            def _call_ollama(self, prompt, system, max_tokens, json_mode=False):
                calls.append((self.model, json_mode))
                text = '{"correct": true}' if json_mode else prompt.split("Context:\n", 1)[-1][:300]
                return llm_mod.LLMResponse(text=text, model=self.model, provider="ollama", cached=False, tokens_in=10, tokens_out=5)

        real = harness.CachedLLMClient
        harness.CachedLLMClient = StubClient  # type: ignore[misc]
        try:
            out = Path(td) / "out"
            summ = harness.run_llm_eval(provider="ollama", model="qwen3:4b", per_type=10, limit=5, out_dir=out, out_stem="sanity")
        finally:
            harness.CachedLLMClient = real  # type: ignore[misc]
        rows = [json.loads(ln) for ln in (out / "sanity_raw.jsonl").read_text().splitlines()]
        saved = json.loads((out / "sanity_summary.json").read_text())
    assert {r["system"] for r in rows} == set(harness.DEFAULT_SYSTEMS) and "versionrag_flat" in summ["systems"]
    assert len(rows) == 5 * len(harness.DEFAULT_SYSTEMS)
    assert saved["answerer"] == {"provider": "ollama", "model": "qwen3:4b"}
    assert saved["judge"]["model"] == "gemma3:4b" and saved["judge"]["same_as_answerer"] is False
    assert saved["seed"] == RANDOM_SEED and saved["temperature"] == 0.0 and saved["n_questions"] == 5
    assert all(r["judge_parsed"] for r in rows) and all(blk["judge_unparsed"] == 0 for blk in saved["systems"].values())
    assert {m for m, j in calls if j} == {"gemma3:4b"} and {m for m, j in calls if not j} == {"qwen3:4b"}
    print(f"    sanity: {len(rows)} rows, systems {sorted(summ['systems'])}, answerer qwen3:4b, judge gemma3:4b, seed {saved['seed']}")


def test_parse_judge_verdict() -> None:
    P = harness.parse_judge_verdict
    cases = {
        '{"correct": true}': True,
        '{"correct": false}': False,
        '{\n\n"correct": false}': False,
        '{"correct": "false"}': False,  # old code: bool("false") == True
        '{"correct": "true"}': True,
        '<think>The candidate says "correct": true? No, the SHA differs.</think>{"correct": false}': False,
        '<think>\nhmm {"correct": false} maybe\n</think>\n\n{"correct": true}': True,
        '```json\n{"correct": true}\n```': True,
        'Verdict: {"correct": false} ... final {"correct": true}': True,
        '<think>still reasoning, "correct": true': None,  # unterminated think: no verdict
        "": None,
        "I cannot decide": None,
        '{"verdict": "yes"}': None,
    }
    for text, want in cases.items():
        got = P(text)
        assert got is want, f"{text!r}: expected {want}, got {got}"
    q = {"question": "q", "type": "why_changed", "gt_answer": "a"}

    class Fixed:
        def __init__(self, text):
            self.text = text

        def complete(self, **_):
            return llm_mod.LLMResponse(text=self.text, model="j", provider="ollama", cached=False)

    assert harness.judge_with_llm_detail(Fixed('<think>x</think>{"correct": true}'), q, "some answer") == (1.0, True, '<think>x</think>{"correct": true}')
    assert harness.judge_with_llm_detail(Fixed("garbage"), q, "some answer")[:2] == (0.0, False)
    assert harness.judge_with_llm_detail(Fixed("unused"), q, "INSUFFICIENT_CONTEXT")[:2] == (0.0, True)


def main() -> None:
    for t in (test_judge_defaults_differ, test_per_type_10, test_client_temperature_seed, test_parse_judge_verdict, test_sanity_run_with_stub_llm):
        t()
        print(f"[PASS] {t.__name__}")
    print("[PASS] test_llm_eval_harness: 5 tests")


if __name__ == "__main__":
    main()
