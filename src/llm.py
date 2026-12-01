"""Disk-cached client for local LLMs served by Ollama."""

from __future__ import annotations

import hashlib
import json
import sqlite3
import time
from dataclasses import dataclass
from typing import Optional

from src.config import CACHE_DB_PATH, LLM_MODEL, LLM_PROVIDER, ensure_dirs


class LLMUnavailableError(RuntimeError):
    """Raised when the LLM server is unreachable or the provider is unsupported."""


@dataclass
class LLMResponse:
    text: str
    model: str
    provider: str
    cached: bool
    tokens_in: int = 0
    tokens_out: int = 0


class CachedLLMClient:
    """SQLite-backed LLM client with disk caching and rate-limit safety."""

    def __init__(
        self,
        provider: str = LLM_PROVIDER,
        model: str = LLM_MODEL,
        cache_path=CACHE_DB_PATH,
        temperature: float = 0.0,
        seed: Optional[int] = None,
    ) -> None:
        ensure_dirs()
        self.provider = provider
        self.model = model
        # Sampling settings are sent to the provider and are part of the cache key whenever they
        # differ from the defaults (temperature 0.0, no seed), so cached answers never mix.
        self.temperature = float(temperature)
        self.seed = seed
        self.cache_path = cache_path
        self._init_db()
        self._client = None

    def _init_db(self) -> None:
        with sqlite3.connect(self.cache_path) as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS llm_cache (
                    cache_key TEXT PRIMARY KEY,
                    provider TEXT NOT NULL,
                    model TEXT NOT NULL,
                    system_prompt TEXT,
                    user_prompt TEXT NOT NULL,
                    response_text TEXT NOT NULL,
                    tokens_in INTEGER DEFAULT 0,
                    tokens_out INTEGER DEFAULT 0,
                    created_at REAL NOT NULL
                )
                """
            )

    @staticmethod
    def _make_key(provider: str, model: str, system: str, prompt: str, temperature: float = 0.0, seed: Optional[int] = None) -> str:
        fields = {"provider": provider, "model": model, "system": system, "prompt": prompt}
        if temperature != 0.0:
            fields["temperature"] = temperature
        if seed is not None:
            fields["seed"] = seed
        payload = json.dumps(fields, sort_keys=True)
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    def _get_cached(self, key: str) -> Optional[LLMResponse]:
        with sqlite3.connect(self.cache_path) as conn:
            row = conn.execute(
                "SELECT response_text, model, provider, tokens_in, tokens_out FROM llm_cache WHERE cache_key = ?",
                (key,),
            ).fetchone()
        if not row:
            return None
        return LLMResponse(
            text=row[0],
            model=row[1],
            provider=row[2],
            cached=True,
            tokens_in=row[3] or 0,
            tokens_out=row[4] or 0,
        )

    def _set_cached(
        self,
        key: str,
        system: str,
        prompt: str,
        resp: LLMResponse,
    ) -> None:
        with sqlite3.connect(self.cache_path) as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO llm_cache
                (cache_key, provider, model, system_prompt, user_prompt, response_text, tokens_in, tokens_out, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    key,
                    resp.provider,
                    resp.model,
                    system,
                    prompt,
                    resp.text,
                    resp.tokens_in,
                    resp.tokens_out,
                    time.time(),
                ),
            )

    def complete(
        self,
        prompt: str,
        system: str = "",
        max_tokens: int = 512,
        json_mode: bool = False,
    ) -> LLMResponse:
        key = self._make_key(self.provider, self.model, f"{system}|json={json_mode}", prompt, self.temperature, self.seed)
        cached = self._get_cached(key)
        if cached is not None:
            return cached

        if self.provider == "ollama":
            resp = self._call_ollama(prompt, system, max_tokens, json_mode=json_mode)
        else:
            raise LLMUnavailableError(f"Unsupported LLM provider: {self.provider}")

        self._set_cached(key, system, prompt, resp)
        return resp

    def _call_ollama(
        self, prompt: str, system: str, max_tokens: int, json_mode: bool = False
    ) -> LLMResponse:
        import requests

        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})
        payload = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "think": False,
            "options": {"temperature": self.temperature, "num_predict": max_tokens, "num_ctx": 4096},
        }
        if self.seed is not None:
            payload["options"]["seed"] = self.seed
        if json_mode:
            payload["format"] = "json"
        try:
            r = requests.post(
                "http://localhost:11434/api/chat",
                json=payload,
                timeout=180,
            )
            r.raise_for_status()
            data = r.json()
        except Exception as exc:
            raise LLMUnavailableError(f"Ollama API error ({self.model}): {exc}") from exc

        text = (data.get("message") or {}).get("content", "")
        return LLMResponse(
            text=text,
            model=self.model,
            provider="ollama",
            cached=False,
            tokens_in=int(data.get("prompt_eval_count", 0) or 0),
            tokens_out=int(data.get("eval_count", 0) or 0),
        )
