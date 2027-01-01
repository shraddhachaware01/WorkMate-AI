
"""Model access for OpenAI and Gemini providers."""

import json
import logging
from collections.abc import Iterator
from typing import Protocol

from pydantic import BaseModel

from app.ai.llm.config import LLMConfig, llm_config
from app.ai.llm.schemas import ToolCall, Usage

log = logging.getLogger("workmate.llm")


class LLMError(Exception):
    pass


class LLMProvider(Protocol):
    def complete(self, messages: list[dict]) -> tuple[str, Usage]: ...
    def stream(self, messages: list[dict]) -> Iterator[str | Usage]: ...
    def parse(
        self, messages: list[dict], schema: type[BaseModel]
    ) -> tuple[BaseModel, Usage]: ...
    def embed(self, texts: list[str]) -> list[list[float]]: ...
    def complete_with_tools(
        self, messages: list[dict], tools: list[dict]
    ) -> tuple[str, list[ToolCall], Usage]: ...


class OpenAIProvider:
    def __init__(self, config: LLMConfig):
        from openai import OpenAI

        self.config = config
        self.client = OpenAI(
            api_key=config.api_key,
            timeout=config.timeout,
            max_retries=config.retries,
        )

    def _options(self, messages):
        return {
            "model": self.config.model,
            "temperature": self.config.temperature,
            "max_completion_tokens": self.config.max_tokens,
            "messages": messages,
        }

    def _usage(self, raw):
        if raw is None:
            return Usage(model=self.config.model)

        return Usage(
            model=self.config.model,
            prompt_tokens=raw.prompt_tokens or 0,
            completion_tokens=raw.completion_tokens or 0,
        )

    def _fail(self, error: Exception):
        log.warning("LLM call failed: %s", type(error).__name__)
        raise LLMError(type(error).__name__) from error

    def complete(self, messages):
        try:
            response = self.client.chat.completions.create(
                **self._options(messages)
            )
            return (
                (response.choices[0].message.content or "").strip(),
                self._usage(response.usage),
            )
        except Exception as error:
            self._fail(error)

    def stream(self, messages):
        try:
            response = self.client.chat.completions.create(
                **self._options(messages),
                stream=True,
                stream_options={"include_usage": True},
            )

            for part in response:
                if part.choices and part.choices[0].delta.content:
                    yield part.choices[0].delta.content

                if part.usage:
                    yield self._usage(part.usage)

        except Exception as error:
            self._fail(error)

    def parse(self, messages, schema):
        try:
            response = self.client.chat.completions.parse(
                **self._options(messages),
                response_format=schema,
            )
            parsed = response.choices[0].message.parsed

            if parsed is None:
                raise ValueError("No structured output")

            return parsed, self._usage(response.usage)

        except Exception as error:
            self._fail(error)

    def complete_with_tools(self, messages, tools):
        """Native tool calling: the model may request tool calls instead of (or
        as well as) replying with text. Calls are only parsed here; the
        Toolbox allow-list decides what actually runs."""
        try:
            response = self.client.chat.completions.create(
                **self._options(messages), tools=tools, tool_choice="auto")
            message = response.choices[0].message
            calls = []
            for call in message.tool_calls or []:
                arguments = json.loads(call.function.arguments or "{}")
                if not isinstance(arguments, dict):
                    raise ValueError("Tool arguments are not an object")
                calls.append(ToolCall(id=call.id, name=call.function.name,
                                      arguments=arguments))
            return ((message.content or "").strip(), calls,
                    self._usage(response.usage))
        except Exception as error:
            self._fail(error)

    def embed(self, texts):
        vectors = []

        try:
            for i in range(0, len(texts), 100):
                response = self.client.embeddings.create(
                    model=self.config.embedding_model,
                    input=texts[i:i + 100],
                )
                vectors.extend(item.embedding for item in response.data)

            return vectors

        except Exception as error:
            self._fail(error)


class GeminiProvider:
    def __init__(self, config: LLMConfig):
        from google import genai

        self.config = config
        self.client = genai.Client(api_key=config.api_key)

    def _convert_messages(self, messages):
        """Convert OpenAI-style messages into Gemini input."""

        system_parts = []
        contents = []

        for message in messages:
            role = message.get("role", "user")
            content = str(message.get("content") or "")

            if role == "system":
                system_parts.append(content)
                continue

            gemini_role = "model" if role == "assistant" else "user"

            contents.append({
                "role": gemini_role,
                "parts": [{"text": content}],
            })

        return "\n\n".join(system_parts), contents

    def _generation_config(self, system_instruction=None, schema=None):
        from google.genai import types

        options = {
            "temperature": self.config.temperature,
            "max_output_tokens": self.config.max_tokens,
        }

        if system_instruction:
            options["system_instruction"] = system_instruction

        if schema:
            options["response_mime_type"] = "application/json"
            options["response_schema"] = schema

        return types.GenerateContentConfig(**options)

    def _usage(self, raw):
        if raw is None:
            return Usage(model=self.config.model)

        return Usage(
            model=self.config.model,
            prompt_tokens=raw.prompt_token_count or 0,
            completion_tokens=raw.candidates_token_count or 0,
        )

    def _fail(self, error: Exception):
        log.warning("LLM call failed: %s", type(error).__name__)
        raise LLMError(type(error).__name__) from error

    def complete(self, messages):
        try:
            system_instruction, contents = self._convert_messages(messages)

            response = self.client.models.generate_content(
                model=self.config.model,
                contents=contents,
                config=self._generation_config(system_instruction),
            )

            return (
                (response.text or "").strip(),
                self._usage(response.usage_metadata),
            )

        except Exception as error:
            self._fail(error)

    def stream(self, messages):
        try:
            system_instruction, contents = self._convert_messages(messages)

            response = self.client.models.generate_content_stream(
                model=self.config.model,
                contents=contents,
                config=self._generation_config(system_instruction),
            )

            for chunk in response:
                if chunk.text:
                    yield chunk.text

                if chunk.usage_metadata:
                    yield self._usage(chunk.usage_metadata)

        except Exception as error:
            self._fail(error)

    def parse(self, messages, schema):
        try:
            system_instruction, contents = self._convert_messages(messages)

            response = self.client.models.generate_content(
                model=self.config.model,
                contents=contents,
                config=self._generation_config(
                    system_instruction,
                    schema,
                ),
            )

            parsed = response.parsed

            if parsed is None and response.text:
                parsed = schema.model_validate_json(response.text)
            elif parsed is not None:
                parsed = schema.model_validate(parsed)

            if parsed is None:
                raise ValueError("No structured output")

            return parsed, self._usage(response.usage_metadata)

        except Exception as error:
            self._fail(error)

    def complete_with_tools(self, messages, tools):
        """Gemini function calling: convert the shared tool definitions to
        function declarations and parse function_call parts. Calls are only
        parsed here; the Toolbox allow-list decides what actually runs."""
        from google.genai import types

        try:
            declarations = []
            for tool in tools:
                fn = tool["function"]
                params = fn["parameters"]
                properties = {}
                for name, spec in params["properties"].items():
                    enum = [e for e in spec.get("enum", []) if e is not None]
                    properties[name] = types.Schema(
                        type=types.Type.STRING,
                        description=spec.get("description"),
                        enum=enum or None)
                declarations.append(types.FunctionDeclaration(
                    name=fn["name"], description=fn["description"],
                    parameters=types.Schema(
                        type=types.Type.OBJECT, properties=properties,
                        required=params.get("required") or None)))
            system_instruction, contents = self._convert_messages(messages)
            config = self._generation_config(system_instruction)
            config.tools = [types.Tool(function_declarations=declarations)]
            response = self.client.models.generate_content(
                model=self.config.model, contents=contents, config=config)
            calls, texts = [], []
            for candidate in response.candidates or []:
                for part in candidate.content.parts or []:
                    call = getattr(part, "function_call", None)
                    if call is not None:
                        args = dict(call.args or {})
                        calls.append(ToolCall(id=f"gemini-{len(calls)}",
                                              name=call.name, arguments=args))
                    elif getattr(part, "text", None):
                        texts.append(part.text)
            return ("".join(texts).strip(), calls,
                    self._usage(response.usage_metadata))
        except Exception as error:
            self._fail(error)

    def embed(self, texts):
        vectors = []

        try:
            for i in range(0, len(texts), 100):
                response = self.client.models.embed_content(
                    model=self.config.embedding_model,
                    contents=texts[i:i + 100],
                )

                vectors.extend(
                    item.values for item in response.embeddings
                )

            return vectors

        except Exception as error:
            self._fail(error)


PROVIDERS = {
    "openai": OpenAIProvider,
    "gemini": GeminiProvider,
}

_override: LLMProvider | None = None
_cache: dict[LLMConfig, LLMProvider] = {}


def set_provider(provider: LLMProvider | None) -> None:
    global _override
    _override = provider


def get_provider() -> LLMProvider | None:
    """None means offline mode."""

    if _override is not None:
        return _override

    config = llm_config()

    if not config.api_key or config.provider not in PROVIDERS:
        return None

    if config not in _cache:
        _cache[config] = PROVIDERS[config.provider](config)

    return _cache[config]


def enabled() -> bool:
    return get_provider() is not None
