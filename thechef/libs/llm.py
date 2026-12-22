"""Thin wrappers around Claude or OpenAI for structured (Pydantic) outputs, with friendly errors.

Domain modules (foods/ai.py, recipes/ai.py) own their prompts and schemas; this module only
knows how to call a model and turn failures into `LLMError`. Both classes take the same input:
a prompt string, or a list of content blocks in Anthropic's shape ({"type": "text"} and
{"type": "image", "source": {...base64...}}). `OpenAILLM` converts those blocks itself.
"""

from __future__ import annotations

import logging
from typing import TypeVar

import anthropic
import openai
from pydantic import BaseModel

log = logging.getLogger("thechef.llm")

T = TypeVar("T", bound=BaseModel)


class LLMError(Exception):
    """Safe-to-show message for the user."""


class StructuredLLM:
    """Claude via the Anthropic API (needs ANTHROPIC_API_KEY)."""

    def __init__(self, model: str, client: anthropic.AsyncAnthropic | None = None):
        self.model = model
        self.client = client or anthropic.AsyncAnthropic()

    async def parse(self, content: str | list, schema: type[T], effort: str = "medium") -> T:
        try:
            response = await self.client.messages.parse(
                model=self.model,
                max_tokens=16000,
                output_config={"effort": effort},
                messages=[{"role": "user", "content": content}],
                output_format=schema,
            )
        except anthropic.RateLimitError as e:
            raise LLMError("AI is busy right now - try again in a minute.") from e
        except anthropic.AuthenticationError as e:
            raise LLMError("AI key is invalid. Check ANTHROPIC_API_KEY.") from e
        except anthropic.BadRequestError as e:
            log.warning("LLM bad request: %s", e.message)
            raise LLMError("The AI couldn't process that input.") from e
        except anthropic.APIStatusError as e:
            log.warning("LLM API error %s (request %s)", e.status_code, getattr(e, "request_id", None))
            raise LLMError("AI service error - try again.") from e
        except anthropic.APIConnectionError as e:
            raise LLMError("Couldn't reach the AI service.") from e

        if response.stop_reason == "refusal":
            raise LLMError("The AI declined this request.")
        if response.stop_reason == "max_tokens" or response.parsed_output is None:
            raise LLMError("The AI response was incomplete - try again.")
        return response.parsed_output


def to_openai_input(content: str | list) -> str | list:
    """Convert Anthropic-style content blocks to OpenAI Responses API input."""
    if isinstance(content, str):
        return content
    parts = []
    for block in content:
        if block["type"] == "text":
            parts.append({"type": "input_text", "text": block["text"]})
        elif block["type"] == "image":
            src = block["source"]
            parts.append({"type": "input_image", "image_url": f"data:{src['media_type']};base64,{src['data']}"})
        else:
            raise ValueError(f"Unsupported content block: {block['type']}")
    return [{"role": "user", "content": parts}]


class OpenAILLM:
    """OpenAI via the Responses API (needs OPENAI_API_KEY)."""

    def __init__(self, model: str, client: openai.AsyncOpenAI | None = None):
        self.model = model
        self.client = client or openai.AsyncOpenAI()

    async def parse(self, content: str | list, schema: type[T], effort: str = "medium") -> T:
        try:
            response = await self.client.responses.parse(
                model=self.model,
                input=to_openai_input(content),
                text_format=schema,
                reasoning={"effort": effort},
                max_output_tokens=16000,
                store=False,
            )
        except openai.RateLimitError as e:
            raise LLMError("AI is busy right now - try again in a minute.") from e
        except openai.AuthenticationError as e:
            raise LLMError("AI key is invalid. Check OPENAI_API_KEY.") from e
        except openai.BadRequestError as e:
            log.warning("LLM bad request: %s", e.message)
            raise LLMError("The AI couldn't process that input.") from e
        except openai.APIStatusError as e:
            log.warning("LLM API error %s (request %s)", e.status_code, getattr(e, "request_id", None))
            raise LLMError("AI service error - try again.") from e
        except openai.APIConnectionError as e:
            raise LLMError("Couldn't reach the AI service.") from e

        for item in response.output:
            if item.type == "message" and any(c.type == "refusal" for c in item.content):
                raise LLMError("The AI declined this request.")
        if response.status == "incomplete" or response.output_parsed is None:
            raise LLMError("The AI response was incomplete - try again.")
        return response.output_parsed


def make_llm(settings) -> StructuredLLM | OpenAILLM | None:
    """The configured AI client, or None when no AI key is set."""
    if settings.ai_provider == "anthropic":
        return StructuredLLM(settings.model)
    if settings.ai_provider == "openai":
        return OpenAILLM(settings.openai_model)
    return None


LLM = StructuredLLM | OpenAILLM
