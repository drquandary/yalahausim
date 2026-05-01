"""Factory for creating Concordia LanguageModel and embedder instances."""

from __future__ import annotations

import time

import numpy as np
from concordia.language_model import google_aistudio_model
from concordia.language_model import language_model

from backend import config


class _RateLimitRetryModel(language_model.LanguageModel):
    """Wraps a LanguageModel to retry on 429 rate-limit errors."""

    def __init__(self, inner: language_model.LanguageModel, max_retries: int = 5):
        self._inner = inner
        self._max_retries = max_retries

    def sample_text(self, prompt, **kwargs) -> str:
        for attempt in range(self._max_retries):
            try:
                return self._inner.sample_text(prompt, **kwargs)
            except Exception as e:
                if "429" in str(e) or "Resource exhausted" in str(e):
                    wait = 2 ** attempt * 2  # 2, 4, 8, 16, 32 seconds
                    print(f"Rate limited (attempt {attempt + 1}), waiting {wait}s...")
                    time.sleep(wait)
                else:
                    raise
        return self._inner.sample_text(prompt, **kwargs)

    def sample_choice(self, prompt, responses, **kwargs):
        for attempt in range(self._max_retries):
            try:
                return self._inner.sample_choice(prompt, responses, **kwargs)
            except Exception as e:
                if "429" in str(e) or "Resource exhausted" in str(e):
                    wait = 2 ** attempt * 2
                    print(f"Rate limited (attempt {attempt + 1}), waiting {wait}s...")
                    time.sleep(wait)
                else:
                    raise
        return self._inner.sample_choice(prompt, responses, **kwargs)


class LMFactory:
    """Creates and caches LLM + embedder instances."""

    def __init__(
        self,
        api_key: str | None = None,
        model_name: str | None = None,
        embedding_model_name: str | None = None,
    ):
        self._api_key = api_key or config.GEMINI_API_KEY
        self._model_name = model_name or config.GEMINI_MODEL_NAME
        self._embedding_model_name = (
            embedding_model_name or config.EMBEDDING_MODEL_NAME
        )
        self._model: language_model.LanguageModel | None = None
        self._embedder = None

    def create_model(self) -> language_model.LanguageModel:
        """Create or return cached LanguageModel with rate-limit retry."""
        if self._model is None:
            inner = google_aistudio_model.GoogleAIStudioLanguageModel(
                model_name=self._model_name,
                api_key=self._api_key,
                sleep_periodically=False,
            )
            self._model = _RateLimitRetryModel(inner)
        return self._model

    def create_embedder(self):
        """Create or return cached sentence embedder function.

        Uses the Gemini embedding API to avoid the heavy torch/sentence_transformers
        dependency.  Returns a callable ``(str) -> np.ndarray``.
        """
        if self._embedder is None:
            import google.generativeai as genai

            genai.configure(api_key=self._api_key)

            def _embed(text: str) -> np.ndarray:
                for attempt in range(5):
                    try:
                        result = genai.embed_content(
                            model="models/gemini-embedding-001",
                            content=text,
                        )
                        return np.array(result["embedding"], dtype=np.float32)
                    except Exception as e:
                        if "429" in str(e) or "Resource exhausted" in str(e):
                            wait = 2 ** attempt * 3
                            print(f"Embedding rate limited, waiting {wait}s...")
                            time.sleep(wait)
                        else:
                            raise
                # Final attempt without catch
                result = genai.embed_content(
                    model="models/gemini-embedding-001",
                    content=text,
                )
                return np.array(result["embedding"], dtype=np.float32)

            self._embedder = _embed
        return self._embedder
