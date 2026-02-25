"""Funciones helper compartidas entre módulos."""

from __future__ import annotations

import os

from blender_agent.blender.tcp_client import BlenderTCPClient
from blender_agent.config.settings import get_settings

import state


def get_client() -> BlenderTCPClient:
    """Crea un cliente TCP reutilizando la config de blender-agent."""
    settings = get_settings()
    return BlenderTCPClient(host=settings.blender_host, port=settings.blender_port)


def apply_api_keys():
    """Aplica las API keys del usuario como variables de entorno para litellm."""
    if state.api_keys.get("anthropic"):
        os.environ["ANTHROPIC_API_KEY"] = state.api_keys["anthropic"].strip()
    if state.api_keys.get("openai"):
        os.environ["OPENAI_API_KEY"] = state.api_keys["openai"].strip()
    if state.api_keys.get("openrouter"):
        os.environ["OPENROUTER_API_KEY"] = state.api_keys["openrouter"].strip()
    if state.api_keys.get("google"):
        os.environ["GOOGLE_API_KEY"] = state.api_keys["google"].strip()
    if state.api_keys.get("ollama_url"):
        os.environ["OLLAMA_API_BASE"] = state.api_keys["ollama_url"].strip()


def build_litellm_auth_kwargs(model: str) -> dict[str, str]:
    """Construye kwargs explícitos de auth para LiteLLM según el modelo."""
    kwargs: dict[str, str] = {}

    if model.startswith("openrouter/"):
        key = (state.api_keys.get("openrouter") or "").strip()
        if key:
            kwargs["api_key"] = key
            kwargs["api_base"] = "https://openrouter.ai/api/v1"
        return kwargs

    if model.startswith("gemini/"):
        key = (state.api_keys.get("google") or "").strip()
        if key:
            kwargs["api_key"] = key
        return kwargs

    if "claude" in model or "anthropic" in model:
        key = (state.api_keys.get("anthropic") or "").strip()
        if key:
            kwargs["api_key"] = key
        return kwargs

    if "gpt" in model or "openai" in model:
        key = (state.api_keys.get("openai") or "").strip()
        if key:
            kwargs["api_key"] = key

    return kwargs


def track_cost(model: str, input_tokens: int, output_tokens: int):
    """Registra el costo de una llamada LLM."""
    from supabase_client import log_actividad

    cost_per_1m = {
        # Google (directo)
        "gemini/gemini-3-pro-preview": {"input": 2.0, "output": 8.0},
        "gemini/gemini-3-flash-preview": {"input": 0.075, "output": 0.3},
        "gemini/gemini-3.1-pro-preview": {"input": 2.0, "output": 12.0},
        "gemini/gemini-2.5-pro": {"input": 1.25, "output": 10.0},
        "gemini/gemini-2.5-flash": {"input": 0.15, "output": 0.6},
        "gemini/gemini-2.5-flash-lite": {"input": 0.075, "output": 0.15},
        # Anthropic (directo)
        "claude-sonnet-4-20250514": {"input": 3.0, "output": 15.0},
        "claude-opus-4-6": {"input": 5.0, "output": 25.0},
        "claude-sonnet-4-6": {"input": 3.0, "output": 15.0},
        "claude-haiku-4-5-20251001": {"input": 1.0, "output": 5.0},
        # OpenAI (directo)
        "gpt-5.2": {"input": 1.75, "output": 14.0},
        "gpt-5.2-pro": {"input": 21.0, "output": 168.0},
        "gpt-5": {"input": 2.0, "output": 10.0},
        "gpt-5-mini": {"input": 0.4, "output": 1.6},
        "gpt-4.1": {"input": 2.0, "output": 8.0},
        "gpt-4o": {"input": 2.5, "output": 10.0},
        "o3": {"input": 10.0, "output": 40.0},
        "o4-mini": {"input": 1.1, "output": 4.4},
        # OpenRouter
        "openrouter/google/gemini-3-pro-preview": {"input": 2.0, "output": 8.0},
        "openrouter/google/gemini-3-flash-preview": {"input": 0.075, "output": 0.3},
        "openrouter/anthropic/claude-opus-4-6": {"input": 5.0, "output": 25.0},
        "openrouter/anthropic/claude-sonnet-4-6": {"input": 3.0, "output": 15.0},
        "openrouter/anthropic/claude-sonnet-4": {"input": 3.0, "output": 15.0},
        "openrouter/anthropic/claude-haiku-4-5": {"input": 1.0, "output": 5.0},
        "openrouter/openai/gpt-5.2": {"input": 1.75, "output": 14.0},
        "openrouter/openai/gpt-5": {"input": 2.0, "output": 10.0},
        "openrouter/openai/gpt-4.1": {"input": 2.0, "output": 8.0},
        "openrouter/google/gemini-2.5-pro": {"input": 1.25, "output": 10.0},
        "openrouter/google/gemini-2.5-flash": {"input": 0.15, "output": 0.6},
        "openrouter/qwen/qwen3.5-plus-2026-02-15": {"input": 0.4, "output": 2.4},
        "openrouter/qwen/qwen3-coder-next": {"input": 0.12, "output": 0.75},
        "openrouter/deepseek/deepseek-chat-v3-0324": {"input": 0.28, "output": 1.1},
        "openrouter/meta-llama/llama-3.3-70b-instruct": {"input": 0.12, "output": 0.3},
    }
    rates = cost_per_1m.get(model, {"input": 1.0, "output": 3.0})
    cost = (input_tokens * rates["input"] + output_tokens * rates["output"]) / 1_000_000

    state.session_cost["total_tokens"] += input_tokens + output_tokens
    state.session_cost["total_cost_usd"] += cost
    state.session_cost["calls"].append({
        "model": model,
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "cost_usd": round(cost, 6),
    })
    log_actividad(
        origen="llm", tipo="info", accion="Llamada LLM",
        modelo_llm=model,
        tokens_usados=input_tokens + output_tokens,
        costo_usd=round(cost, 6),
        detalle={"input_tokens": input_tokens, "output_tokens": output_tokens},
    )
