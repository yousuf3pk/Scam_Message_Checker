"""Shared Groq LLM client with automatic model fallback and Pydantic JSON parsing."""

from __future__ import annotations

import json
import os
import re
from typing import TypeVar

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_groq import ChatGroq
from pydantic import BaseModel, ValidationError

PRIMARY_MODEL = "llama-3.3-70b-versatile"
FALLBACK_MODEL = "llama-3.1-8b-instant"

T = TypeVar("T", bound=BaseModel)


class LLMUnavailableError(RuntimeError):
    """Raised when both primary and fallback Groq models fail or no key is configured."""


def wrap_untrusted_message(message: str) -> str:
    """Safely wrap untrusted user message inside <message> delimiters."""
    sanitized = re.sub(r"</?message>", lambda m: m.group(0).replace("<", "&lt;").replace(">", "&gt;"), message, flags=re.IGNORECASE)
    return f"<message>\n{sanitized}\n</message>"


def _extract_json_object(raw_text: str) -> dict:
    """Parse JSON object from model output, tolerating fenced code blocks."""
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start != -1 and end != -1 and end > start:
        cleaned = cleaned[start : end + 1]
    return json.loads(cleaned)


def invoke_structured_groq(
    system_prompt: str,
    user_prompt: str,
    schema: type[T],
    timeout_s: float = 15.0,
) -> tuple[T, str]:
    """Call Groq primary model then fallback model, retrying once on JSON parse failure."""
    api_key = os.getenv("GROQ_API_KEY", "").strip()
    if not api_key:
        raise LLMUnavailableError("GROQ_API_KEY is not set.")

    errors: list[str] = []
    for model_name in (PRIMARY_MODEL, FALLBACK_MODEL):
        llm = ChatGroq(
            model=model_name,
            api_key=api_key,
            temperature=0,
            timeout=timeout_s,
            max_retries=0,
            model_kwargs={"response_format": {"type": "json_object"}},
        )

        # Retry once on JSON/schema parse failure before switching models
        for attempt in range(2):
            try:
                prompt_msg = user_prompt
                if attempt == 1:
                    prompt_msg += "\n\nIMPORTANT: Respond ONLY with a valid JSON object matching the required schema."
                resp = llm.invoke(
                    [SystemMessage(content=system_prompt), HumanMessage(content=prompt_msg)]
                )
                content = resp.content if isinstance(resp.content, str) else str(resp.content)
                data = _extract_json_object(content)
                return schema.model_validate(data), model_name
            except (json.JSONDecodeError, ValidationError, ValueError) as parse_err:
                errors.append(f"{model_name} parse attempt {attempt + 1}: {parse_err}")
                if attempt == 0:
                    continue
                break
            except Exception as api_err:  # noqa: BLE001
                errors.append(f"{model_name} API error: {api_err}")
                break

    raise LLMUnavailableError("; ".join(errors))
