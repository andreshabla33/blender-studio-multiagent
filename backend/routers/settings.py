"""Router para endpoints de configuración (/api/settings/*)."""

from __future__ import annotations

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from helpers import apply_api_keys, build_litellm_auth_kwargs, track_cost
from models import ApiKeysUpdate, ModelConfig
import state

try:
    from supabase_client import (
        persistir_api_keys,
        cargar_api_keys,
        persistir_modelo_preferido,
        cargar_modelo_preferido,
    )
except ImportError:
    def persistir_api_keys(*a, **kw): pass
    def cargar_api_keys(*a, **kw): return {}
    def persistir_modelo_preferido(*a, **kw): pass
    def cargar_modelo_preferido(*a, **kw): return (None, None)

router = APIRouter(prefix="/api/settings", tags=["settings"])


@router.get("/keys")
async def get_api_keys():
    """Retorna qué providers tienen key configurada (sin exponer las keys)."""
    return {
        "anthropic": bool(state.api_keys.get("anthropic")),
        "openai": bool(state.api_keys.get("openai")),
        "openrouter": bool(state.api_keys.get("openrouter")),
        "google": bool(state.api_keys.get("google")),
        "ollama": bool(state.api_keys.get("ollama_url")),
        "preferred_model": state.preferred_model,
        "fallback_model": state.fallback_model,
    }


@router.post("/keys")
async def update_api_keys(keys: ApiKeysUpdate):
    """Actualiza API keys (BYOK). Se guardan en memoria y en Supabase."""
    if keys.anthropic is not None:
        state.api_keys["anthropic"] = keys.anthropic
    if keys.openai is not None:
        state.api_keys["openai"] = keys.openai
    if keys.openrouter is not None:
        state.api_keys["openrouter"] = keys.openrouter
    if keys.google is not None:
        state.api_keys["google"] = keys.google
    if keys.ollama_url is not None:
        state.api_keys["ollama_url"] = keys.ollama_url
    apply_api_keys()
    # Persistir en Supabase
    persistir_api_keys(state.api_keys)
    return {"status": "ok", "configured": list(k for k, v in state.api_keys.items() if v)}


@router.post("/model")
async def update_model(config: ModelConfig):
    """Actualiza modelo preferido y fallback. Persiste en Supabase."""
    state.preferred_model = config.preferred
    state.fallback_model = config.fallback
    persistir_modelo_preferido(config.preferred, config.fallback)
    return {"preferred": state.preferred_model, "fallback": state.fallback_model}


@router.get("/cost")
async def get_session_cost():
    """Retorna el costo acumulado de la sesión."""
    return {
        "total_tokens": state.session_cost["total_tokens"],
        "total_cost_usd": round(state.session_cost["total_cost_usd"], 4),
        "total_calls": len(state.session_cost["calls"]),
        "last_calls": state.session_cost["calls"][-10:],
    }


@router.post("/keys/validate")
async def validate_api_key(provider: str):
    """Valida una API key haciendo una llamada de prueba mínima."""
    import litellm as _litellm

    import os
    apply_api_keys()
    model_map = {
        "anthropic": os.environ.get("VALIDATION_MODEL_ANTHROPIC", "claude-sonnet-4-20250514"),
        "openai": os.environ.get("VALIDATION_MODEL_OPENAI", "gpt-4o-mini"),
        "openrouter": os.environ.get("VALIDATION_MODEL_OPENROUTER", "openrouter/google/gemini-2.0-flash-001"),
        "google": os.environ.get("VALIDATION_MODEL_GOOGLE", "gemini/gemini-2.0-flash"),
    }
    model = model_map.get(provider)
    if not model:
        return {"valid": False, "error": f"Provider '{provider}' no soportado para validación"}

    try:
        auth_kwargs = build_litellm_auth_kwargs(model)
        response = await _litellm.acompletion(
            model=model,
            messages=[{"role": "user", "content": "Responde solo 'ok'"}],
            max_tokens=5,
            temperature=0,
            **auth_kwargs,
        )
        return {"valid": True, "model": model, "response": response.choices[0].message.content}
    except Exception as e:
        return {"valid": False, "error": str(e)}


# ── Vision endpoints ──────────────────────────────────────────

@router.post("/vision/verify", tags=["vision"])
async def vision_verify(step_description: str = "Verificar escena"):
    """Captura screenshot y lo analiza con LLM multimodal."""
    from vision import verify_screenshot
    from screenshot import take_and_cache

    apply_api_keys()
    image_b64 = await take_and_cache()
    if not image_b64:
        return JSONResponse(status_code=500, content={"error": "No se pudo capturar screenshot"})

    result = await verify_screenshot(
        screenshot_base64=image_b64,
        step_description=step_description,
    )
    return {"screenshot": image_b64[:100] + "...", "verification": result}


@router.post("/vision/analyze", tags=["vision"])
async def vision_analyze(question: str = "¿Qué hay en la escena?"):
    """Analiza la escena respondiendo una pregunta sobre el viewport."""
    from vision import analyze_scene
    from screenshot import take_and_cache

    apply_api_keys()
    image_b64 = await take_and_cache()
    if not image_b64:
        return JSONResponse(status_code=500, content={"error": "No se pudo capturar screenshot"})

    answer = await analyze_scene(screenshot_base64=image_b64, question=question)
    return {"answer": answer}
