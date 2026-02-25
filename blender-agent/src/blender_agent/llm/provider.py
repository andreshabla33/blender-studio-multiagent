"""Unified LLM provider using LiteLLM — supports Claude, GPT, Gemini, Ollama and 100+ models."""

from __future__ import annotations

import asyncio
import os
from typing import Any

import litellm

from blender_agent.config.settings import get_settings
from blender_agent.logging import get_logger

logger = get_logger(__name__)

# Suppress LiteLLM's verbose logging
litellm.suppress_debug_info = True


class LLMProvider:
    """Unified interface for all LLM providers via LiteLLM.

    Automatically configures API keys from settings and provides
    role-based model selection (planner, coder, verifier).
    """

    def __init__(self) -> None:
        self._settings = get_settings()
        self._configure_api_keys()

    def _configure_api_keys(self) -> None:
        """Set API keys as environment variables for LiteLLM."""
        if self._settings.anthropic_api_key:
            os.environ["ANTHROPIC_API_KEY"] = self._settings.anthropic_api_key
        if self._settings.openai_api_key:
            os.environ["OPENAI_API_KEY"] = self._settings.openai_api_key
        if self._settings.google_api_key:
            os.environ.setdefault("GEMINI_API_KEY", self._settings.google_api_key)
        if self._settings.openrouter_api_key:
            os.environ["OPENROUTER_API_KEY"] = self._settings.openrouter_api_key
        if self._settings.ollama_base_url:
            os.environ["OLLAMA_API_BASE"] = self._settings.ollama_base_url

    def _build_auth_kwargs(self, model: str) -> dict[str, str]:
        """Build explicit auth kwargs for LiteLLM based on model/provider."""
        kwargs: dict[str, str] = {}

        if model.startswith("openrouter/"):
            key = (self._settings.openrouter_api_key or os.environ.get("OPENROUTER_API_KEY") or "").strip()
            if key:
                kwargs["api_key"] = key
                kwargs["api_base"] = "https://openrouter.ai/api/v1"
            return kwargs

        if model.startswith("gemini/"):
            key = (self._settings.google_api_key or os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY") or "").strip()
            if key:
                kwargs["api_key"] = key
            return kwargs

        if "claude" in model or "anthropic" in model:
            key = (self._settings.anthropic_api_key or os.environ.get("ANTHROPIC_API_KEY") or "").strip()
            if key:
                kwargs["api_key"] = key
            return kwargs

        if "gpt" in model or "openai" in model:
            key = (self._settings.openai_api_key or os.environ.get("OPENAI_API_KEY") or "").strip()
            if key:
                kwargs["api_key"] = key

        return kwargs

    def get_model(self, role: str) -> str:
        """Get the configured model name for a given agent role.

        Args:
            role: Agent role ('planner', 'coder', 'verifier').

        Returns:
            Model identifier string compatible with LiteLLM.
        """
        model_map = {
            "planner": self._settings.planner_model,
            "coder": self._settings.coder_model,
            "verifier": self._settings.verifier_model,
        }
        model = model_map.get(role)
        if not model:
            raise ValueError(f"Unknown role: {role}. Must be one of: {list(model_map.keys())}")
        return model

    async def completion(
        self,
        role: str,
        messages: list[dict[str, Any]],
        temperature: float = 0.3,
        max_tokens: int = 4096,
        **kwargs: Any,
    ) -> str:
        """Send a completion request to the appropriate model for the given role.

        Args:
            role: Agent role ('planner', 'coder', 'verifier').
            messages: Chat messages in OpenAI format.
            temperature: Sampling temperature (lower = more deterministic).
            max_tokens: Maximum tokens in the response.
            **kwargs: Additional LiteLLM parameters.

        Returns:
            The assistant's response text.
        """
        model = self.get_model(role)

        print(f"[LLM] ▶ Llamando {model} (role={role}, msgs={len(messages)}, temp={temperature})")
        logger.info(
            "llm_request",
            role=role,
            model=model,
            messages_count=len(messages),
            temperature=temperature,
        )

        try:
            call_kwargs = {
                "model": model,
                "messages": messages,
                "temperature": temperature,
                "max_tokens": max_tokens,
                **kwargs,
            }

            call_kwargs.update(self._build_auth_kwargs(model))

            # Higher timeout for large code generation (monolithic geometry blocks)
            timeout_seconds = 180.0 if max_tokens > 8000 else 120.0
            response = await asyncio.wait_for(
                litellm.acompletion(**call_kwargs),
                timeout=timeout_seconds,
            )

            content = response.choices[0].message.content or ""

            in_tok = response.usage.prompt_tokens if response.usage else 0
            out_tok = response.usage.completion_tokens if response.usage else 0
            print(f"[LLM] ✓ {model} (role={role}) → {out_tok} tokens out, {len(content)} chars")
            logger.info(
                "llm_response",
                role=role,
                model=model,
                input_tokens=in_tok,
                output_tokens=out_tok,
            )

            return content

        except asyncio.TimeoutError:
            print(f"[LLM] ⏱️ TIMEOUT {model} (role={role}) después de 90s")
            logger.error("llm_timeout", role=role, model=model, timeout=90)
            raise TimeoutError(f"LLM call timed out after 90s (role={role}, model={model})")
        except Exception as e:
            print(f"[LLM] ❌ ERROR {model} (role={role}): {e}")
            logger.error("llm_error", role=role, model=model, error=str(e))
            raise

    async def completion_with_vision(
        self,
        role: str,
        text_prompt: str,
        image_base64: str,
        system_prompt: str | None = None,
        temperature: float = 0.3,
        max_tokens: int = 2048,
    ) -> str:
        """Send a vision completion request (text + image).

        Args:
            role: Agent role (typically 'verifier').
            text_prompt: Text description/question about the image.
            image_base64: Base64-encoded PNG image.
            system_prompt: Optional system prompt.
            temperature: Sampling temperature.
            max_tokens: Maximum tokens in the response.

        Returns:
            The assistant's analysis of the image.
        """
        messages: list[dict[str, Any]] = []

        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})

        messages.append(
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": text_prompt},
                    {
                        "type": "image_url",
                        "image_url": {"url": f"data:image/png;base64,{image_base64}"},
                    },
                ],
            }
        )

        return await self.completion(
            role=role,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
        )
