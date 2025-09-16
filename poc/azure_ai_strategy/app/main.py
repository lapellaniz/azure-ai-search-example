# prompt_strategy.py
from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field
from typing import List, Optional, Protocol, Any, Dict

import json
import httpx


# ---------------------------
# Data Models (Input/Output)
# ---------------------------

@dataclass(frozen=True)
class QuestionInput:
    question_id: str
    question_text: str


@dataclass(frozen=True)
class PromptRetrievalInput:
    """
    Represents the input for a prompt retrieval request.
    """
    assessment_template_id: str
    questions: List[QuestionInput]


@dataclass
class QuestionPromptMatch:
    question_id: str
    question_text: str
    match_found: bool
    match_score: Optional[float] = None
    selected_prompt_text: Optional[str] = None
    # Optional: space to surface errors per-question without failing the batch
    error: Optional[str] = None


@dataclass
class PromptRetrievalOutput:
    """
    Represents the output of a prompt retrieval request.
    """
    assessment_template_id: str
    results: List[QuestionPromptMatch] = field(default_factory=list)


# ---------------------------
# Dependency Models (DI)
# ---------------------------

@dataclass(frozen=True)
class AzureAISearchConfig:
    """
    DI configuration for Azure AI Search.
    """
    endpoint: str  # e.g., "https://<your-search>.search.windows.net"
    api_key: str
    api_version: str  # e.g., "2024-07-01-preview" or a supported GA version that supports vectorQueries(kind='text')
    index_name: str
    similarity_threshold: float = 0.2  # Default threshold—tune as needed


class AzureOpenAIClientLike(Protocol):
    """
    Optional DI protocol for Azure OpenAI client.
    Included to satisfy the requirement to inject AzureOpenAI client.
    Actual implementation is not used when vectorQueries(kind='text') is employed.
    """
    def __getattr__(self, item): ...  # pragma: no cover


# ---------------------------
# Strategy Base Class
# ---------------------------

class PromptRetrievalStrategy(Protocol):
    """
    Strategy interface for retrieving prompts for questions.
    Implementations should return the most relevant prompt (top-1) per question.
    """
    async def retrieve_prompts(self, request: PromptRetrievalInput) -> PromptRetrievalOutput:
        """
        For each input question, retrieve the best prompt candidate (top 1) and return
        a structured output, including whether a match was found and the score.
        """
        ...


# ---------------------------
# Azure AI Search Strategy Implementation
# ---------------------------

class AzureAISearchPromptStrategy(PromptRetrievalStrategy):
    """
    Implementation of PromptRetrievalStrategy that queries Azure AI Search with a vector query
    of kind 'text' against the field 'questionTextVector' and returns top 1 result.

    It selects and returns 'promptText', 'questionText', and 'questionId'.
    Match determination is based on a configurable similarity threshold
    compared against the returned score.
    """

    def __init__(
        self,
        search_config: AzureAISearchConfig,
        logger: Optional[logging.Logger] = None,
        azure_openai_client: Optional[AzureOpenAIClientLike] = None,  # injected, not required for 'kind': 'text'
        max_parallel_requests: int = 5,
        http_timeout_seconds: float = 15.0
    ) -> None:
        self._config = search_config
        self._logger = logger or logging.getLogger(__name__)
        self._azure_openai_client = azure_openai_client  # DI: included for extensibility
        self._semaphore = asyncio.Semaphore(max_parallel_requests)
        self._http_timeout = http_timeout_seconds

        # Prebuild URL for performance
        self._search_url = (
            f"{self._config.endpoint}/indexes/{self._config.index_name}/docs/search"
            f"?api-version={self._config.api_version}"
        )

        # Validate basic config quickly
        if not (self._config.endpoint and self._config.api_key and self._config.index_name and self._config.api_version):
            raise ValueError("AzureAISearchConfig is missing required fields.")

    async def retrieve_prompts(self, request: PromptRetrievalInput) -> PromptRetrievalOutput:
        self._logger.info(
            "Starting prompt retrieval for assessment_template_id=%s with %d questions",
            request.assessment_template_id, len(request.questions)
        )

        output = PromptRetrievalOutput(assessment_template_id=request.assessment_template_id)

        async with httpx.AsyncClient(timeout=self._http_timeout) as client:
            tasks = [
                self._query_top1_for_question(client, q)
                for q in request.questions
            ]
            # Gather with concurrency control is enforced inside each task by semaphore
            results = await asyncio.gather(*tasks, return_exceptions=True)

        # Collate results
        for res in results:
            if isinstance(res, Exception):
                # Should not normally happen because we handle per-question exceptions,
                # but we guard anyway.
                self._logger.exception("Unhandled exception during prompt retrieval: %s", res)
                # We cannot map to a specific question here; skip.
                continue
            output.results.append(res)

        self._logger.info(
            "Finished prompt retrieval for assessment_template_id=%s",
            request.assessment_template_id
        )
        return output

    async def _query_top1_for_question(
        self,
        client: httpx.AsyncClient,
        q: QuestionInput
    ) -> QuestionPromptMatch:
        """
        Performs a single top-1 vector query (kind='text') against Azure AI Search.
        Uses a semaphore to limit concurrency.
        """
        async with self._semaphore:
            self._logger.debug("Querying Azure AI Search for question_id=%s", q.question_id)
            body: Dict[str, Any] = {
                "vectorQueries": [
                    {
                        "kind": "text",                        # Use integrated vectorizer configured in the index
                        "text": q.question_text,               # Question text as the input
                        "k": 1,                                # Top 1
                        "fields": "questionTextVector",        # Vector field in the index
                    }
                ],
                "select": "promptText,questionText,questionId",  # Only fetch the fields we need
                "top": 1
            }

            headers = {
                "Content-Type": "application/json",
                "api-key": self._config.api_key,
            }

            try:
                resp = await client.post(self._search_url, headers=headers, content=json.dumps(body))
                if resp.status_code >= 400:
                    # Provide details for easier diagnostics
                    msg = f"Search error {resp.status_code} for question_id={q.question_id}: {resp.text}"
                    self._logger.error(msg)
                    return QuestionPromptMatch(
                        question_id=q.question_id,
                        question_text=q.question_text,
                        match_found=False,
                        match_score=None,
                        selected_prompt_text=None,
                        error=msg
                    )

                payload = resp.json()
                docs = payload.get("value", [])  # REST format returns results under 'value'
                if not docs:
                    self._logger.info("No results for question_id=%s", q.question_id)
                    return QuestionPromptMatch(
                        question_id=q.question_id,
                        question_text=q.question_text,
                        match_found=False,
                        match_score=None,
                        selected_prompt_text=None
                    )

                doc = docs[0]
                # Azure Search score field—REST returns '@search.score'
                score = doc.get("@search.score") or doc.get("score")  # be defensive
                prompt_text = doc.get("promptText")
                result_question_text = doc.get("questionText")
                result_question_id = doc.get("questionId")

                # Decide match on threshold (defensive default if score is None)
                match_found = False
                numeric_score: Optional[float] = None
                if isinstance(score, (int, float)):
                    numeric_score = float(score)
                    match_found = numeric_score >= self._config.similarity_threshold
                else:
                    # If score missing, treat as no match
                    self._logger.warning(
                        "Missing score for question_id=%s; treating as no match.",
                        q.question_id
                    )

                # Return the selected prompt text, but also provide what we saw in case of analysis
                return QuestionPromptMatch(
                    question_id=result_question_id,
                    question_text=result_question_text,
                    match_found=match_found,
                    match_score=numeric_score,
                    selected_prompt_text=prompt_text
                )

            except Exception as ex:
                self._logger.exception("Exception querying question_id=%s: %s", q.question_id, ex)
                return QuestionPromptMatch(
                    question_id=q.question_id,
                    question_text=q.question_text,
                    match_found=False,
                    match_score=None,
                    selected_prompt_text=None,
                    error=str(ex)
                )
