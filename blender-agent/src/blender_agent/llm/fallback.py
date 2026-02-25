"""LLM Fallback chain — automatic model switching when a provider fails.

If Claude fails → try GPT → try Gemini → try Ollama.
Configurable per role with custom fallback chains.
"""

from __future__ import annotations

from typing import Any

import litellm

from blender_agent.config.settings import get_settings
from blender_agent.logging import get_logger

logger = get_logger(__name__)

# Default fallback chains per role
DEFAULT_FALLBACK_CHAINS: dict[str, list[str]] = {
    "planner": [
        "claude-sonnet-4-20250514",
        "gpt-4o",
        "gemini/gemini-2.0-flash",
        "ollama/llama3.3",
    ],
    "coder": [
        "gpt-4o",
        "claude-sonnet-4-20250514",
        "gemini/gemini-2.0-flash",
        "ollama/qwen2.5-coder:32b",
    ],
    "verifier": [
        "gemini/gemini-2.0-flash",
        "gpt-4o",
        "claude-sonnet-4-20250514",
        "ollama/llava:34b",
    ],
}


async def completion_with_fallback(
    role: str,
    messages: list[dict[str, Any]],
    temperature: float = 0.3,
    max_tokens: int = 4096,
    fallback_chain: list[str] | None = None,
    **kwargs: Any,
) -> tuple[str, str]:
    """Try completion with automatic fallback to alternative models.

    Args:
        role: Agent role ('planner', 'coder', 'verifier').
        messages: Chat messages in OpenAI format.
        temperature: Sampling temperature.
        max_tokens: Max response tokens.
        fallback_chain: Custom list of models to try. Defaults to role-based chain.
        **kwargs: Additional LiteLLM parameters.

    Returns:
        Tuple of (response_text, model_used).

    Raises:
        RuntimeError: If all models in the chain fail.
    """
    settings = get_settings()

    # Build the chain: configured model first, then fallbacks
    primary_model = {
        "planner": settings.planner_model,
        "coder": settings.coder_model,
        "verifier": settings.verifier_model,
    }.get(role, settings.planner_model)

    chain = fallback_chain or DEFAULT_FALLBACK_CHAINS.get(role, [])

    # Ensure primary model is first
    if primary_model not in chain:
        chain = [primary_model] + chain
    elif chain[0] != primary_model:
        chain.remove(primary_model)
        chain.insert(0, primary_model)

    errors: list[str] = []

    for model in chain:
        try:
            logger.debug("fallback_trying", role=role, model=model)

            # Import LLMProvider here to avoid circular imports if needed
            from blender_agent.llm.provider import LLMProvider
            provider = LLMProvider()

            # Temporarily override the role's model to force LLMProvider to use this specific model
            original_model = provider.get_model(role)
            if role == "planner":
                provider._settings.planner_model = model
            elif role == "coder":
                provider._settings.coder_model = model
            elif role == "verifier":
                provider._settings.verifier_model = model

            try:
                content = await provider.completion(
                    role=role,
                    messages=messages,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    **kwargs,
                )
            finally:
                # Restore original model
                if role == "planner":
                    provider._settings.planner_model = original_model
                elif role == "coder":
                    provider._settings.coder_model = original_model
                elif role == "verifier":
                    provider._settings.verifier_model = original_model

            if chain.index(model) > 0:
                logger.warning(
                    "fallback_succeeded",
                    role=role,
                    model=model,
                    primary_failed=chain[0],
                    attempts=chain.index(model) + 1,
                )
            else:
                logger.debug("primary_model_succeeded", role=role, model=model)

            return content, model

        except Exception as e:
            error_msg = f"{model}: {type(e).__name__}: {str(e)[:200]}"
            errors.append(error_msg)
            logger.warning("fallback_model_failed", role=role, model=model, error=str(e)[:200])
            continue

    error_summary = "\n".join(errors)
    raise RuntimeError(
        f"All models failed for role '{role}':\n{error_summary}"
    )
