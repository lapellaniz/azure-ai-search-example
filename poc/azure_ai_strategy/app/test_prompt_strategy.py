import asyncio
import json
import time
from typing import Callable, Dict, Tuple, Any, Optional

import pytest

from prompt_strategy import (
    AzureAISearchConfig,
    AzureAISearchPromptStrategy,
    PromptRetrievalInput,
    QuestionInput,
)

# ---------------------------
# Test Utilities / Fakes
# ---------------------------

class FakeResponse:
    def __init__(self, status_code: int, payload: Optional[Dict[str, Any]] = None, text: str = ""):
        self.status_code = status_code
        self._payload = payload or {}
        self.text = text

    def json(self):
        return self._payload


class FakeAsyncClient:
    """
    A fake replacement for httpx.AsyncClient that:
    - Supports async context management.
    - Routes POST requests through a response_provider callable based on the request body.
    - Optionally simulates latency and tracks concurrency to test the semaphore limit.
    """
    # Class-level config (reset per test)
    response_provider: Callable[[str], Tuple[int, Optional[Dict[str, Any]], str]] = lambda text: (200, {"value": []}, "")
    delay_seconds: float = 0.0
    track_concurrency: bool = False
    current_concurrency: int = 0
    max_concurrency: int = 0

    def __init__(self, *args, **kwargs):
        # Accept any args passed by production code
        pass

    async def __aenter__(self):
        # Returning self allows "async with" usage
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False

    async def post(self, url: str, headers: Dict[str, str], content: Any):
        # Extract the question text from the JSON content body
        if isinstance(content, (bytes, bytearray)):
            body = json.loads(content.decode("utf-8"))
        elif isinstance(content, str):
            body = json.loads(content)
        else:
            body = content  # already a dict in some contexts, but production sends string

        # With Azure Search vectorQueries(kind='text'), the text input is:
        # body["vectorQueries"][0]["text"]
        try:
            question_text = body["vectorQueries"][0]["text"]
        except Exception:
            question_text = ""

        # Concurrency tracking
        if self.track_concurrency:
            FakeAsyncClient.current_concurrency += 1
            FakeAsyncClient.max_concurrency = max(
                FakeAsyncClient.max_concurrency, FakeAsyncClient.current_concurrency
            )

        # Optional latency simulation
        if self.delay_seconds > 0:
            await asyncio.sleep(self.delay_seconds)

        status_code, payload, text = FakeAsyncClient.response_provider(question_text)

        # Decrement concurrency after response is prepared
        if self.track_concurrency:
            FakeAsyncClient.current_concurrency -= 1

        return FakeResponse(status_code=status_code, payload=payload, text=text)

    # Helpers to reset state between tests
    @classmethod
    def reset(cls):
        cls.response_provider = lambda text: (200, {"value": []}, "")
        cls.delay_seconds = 0.0
        cls.track_concurrency = False
        cls.current_concurrency = 0
        cls.max_concurrency = 0


@pytest.fixture(autouse=True)
def reset_fake_client(monkeypatch):
    """
    Automatically replaces httpx.AsyncClient with FakeAsyncClient for all tests and resets its state.
    """
    FakeAsyncClient.reset()
    # Monkeypatch httpx.AsyncClient constructor to our fake
    import httpx  # noqa
    monkeypatch.setattr(httpx, "AsyncClient", FakeAsyncClient)
    yield
    FakeAsyncClient.reset()


def make_strategy(threshold: float = 0.75, max_parallel: int = 5) -> AzureAISearchPromptStrategy:
    cfg = AzureAISearchConfig(
        endpoint="https://fake.search.windows.net",
        api_key="fake-key",
        api_version="2024-07-01-preview",
        index_name="fake-index",
        similarity_threshold=threshold,
    )
    # Use default logger; not needed for tests
    return AzureAISearchPromptStrategy(search_config=cfg, max_parallel_requests=max_parallel)


def mk_questions(n: int):
    return [QuestionInput(question_id=f"q{i+1}", question_text=f"Question text {i+1}") for i in range(n)]


# ---------------------------
# Tests
# ---------------------------

@pytest.mark.asyncio
async def test_returns_same_number_of_results_as_questions():
    """
    Given 5 questions as input, expect 5 responses (regardless of matches).
    """
    # Provide empty results for every question (no hits)
    def provider(_text: str):
        return 200, {"value": []}, ""

