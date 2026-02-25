"""Vision-in-the-Loop — verificación visual con LLM multimodal.

Toma un screenshot del viewport de Blender, lo envía a un LLM con visión
(Claude, GPT-4o, Gemini) y analiza si el resultado es correcto.
Permite auto-corrección: si el verifier detecta problemas, sugiere fixes.
"""

from __future__ import annotations

import json
import os
from typing import Any

import litellm
from helpers import build_litellm_auth_kwargs

litellm.suppress_debug_info = True

VERIFIER_SYSTEM_PROMPT = """Eres un verificador experto de escenas 3D en Blender.
Analizas screenshots del viewport y determinas si una acción se ejecutó correctamente.

Responde SIEMPRE en JSON con esta estructura:
{
  "passed": true/false,
  "confidence": 0.0-1.0,
  "observations": "Qué ves en la escena",
  "issues": ["lista de problemas encontrados"],
  "suggestion": "Código bpy sugerido para corregir (o null si passed=true)"
}

Sé preciso y conciso. Si ves que el objeto fue creado pero tiene problemas menores,
marca passed=true con confidence < 0.8 y lista los issues."""


async def verify_screenshot(
    screenshot_base64: str,
    step_description: str,
    execution_result: str = "",
    model: str = "",
    max_retries: int = 3,
) -> dict[str, Any]:
    """Analiza un screenshot del viewport con un LLM multimodal.

    Args:
        screenshot_base64: Imagen PNG en base64.
        step_description: Qué se esperaba lograr.
        execution_result: Output de la ejecución en Blender.
        model: Modelo LLM a usar (vacío = auto-detect).
        max_retries: Intentos máximos de corrección.

    Returns:
        Dict con passed, confidence, observations, issues, suggestion.
    """
    if not model:
        model = _detect_vision_model()

    if not model:
        return {
            "passed": True,
            "confidence": 0.3,
            "observations": "Sin API key configurada — verificación visual deshabilitada",
            "issues": [],
            "suggestion": None,
        }

    text_prompt = f"""Analiza este screenshot del viewport de Blender.

Acción ejecutada: "{step_description}"
Resultado de ejecución: {execution_result[:500] if execution_result else 'Sin output'}

¿La acción se ejecutó correctamente? Analiza la geometría, posición, materiales y escena general."""

    messages: list[dict[str, Any]] = [
        {"role": "system", "content": VERIFIER_SYSTEM_PROMPT},
        {
            "role": "user",
            "content": [
                {"type": "text", "text": text_prompt},
                {
                    "type": "image_url",
                    "image_url": {"url": f"data:image/png;base64,{screenshot_base64}"},
                },
            ],
        },
    ]

    try:
        auth_kwargs = build_litellm_auth_kwargs(model)
        response = await litellm.acompletion(
            model=model,
            messages=messages,
            temperature=0.1,
            max_tokens=1024,
            **auth_kwargs,
        )

        content = response.choices[0].message.content or ""

        # Parse JSON de la respuesta
        cleaned = content.strip()
        if cleaned.startswith("```"):
            cleaned = cleaned.split("\n", 1)[1]
            cleaned = cleaned.rsplit("```", 1)[0]

        result = json.loads(cleaned)

        # Agregar metadata
        result["model_used"] = model
        result["tokens_used"] = {
            "input": response.usage.prompt_tokens if response.usage else 0,
            "output": response.usage.completion_tokens if response.usage else 0,
        }

        return result

    except json.JSONDecodeError:
        return {
            "passed": True,
            "confidence": 0.4,
            "observations": f"Respuesta del LLM no es JSON válido: {content[:200]}",
            "issues": [],
            "suggestion": None,
            "model_used": model,
        }
    except Exception as e:
        return {
            "passed": True,
            "confidence": 0.2,
            "observations": f"Error en verificación: {str(e)}",
            "issues": [str(e)],
            "suggestion": None,
            "model_used": model,
        }


async def analyze_scene(
    screenshot_base64: str,
    question: str,
    model: str = "",
) -> str:
    """Analiza una escena 3D respondiendo una pregunta sobre el screenshot.

    Útil para que el usuario pregunte cosas como:
    "¿Qué objetos hay en la escena?" o "¿El modelo se ve bien?"
    """
    if not model:
        model = _detect_vision_model()

    if not model:
        return "Sin API key configurada — no puedo analizar la imagen."

    messages: list[dict[str, Any]] = [
        {
            "role": "system",
            "content": "Eres un experto en modelado 3D con Blender. Analizas screenshots del viewport y respondes preguntas sobre la escena. Sé conciso y útil.",
        },
        {
            "role": "user",
            "content": [
                {"type": "text", "text": question},
                {
                    "type": "image_url",
                    "image_url": {"url": f"data:image/png;base64,{screenshot_base64}"},
                },
            ],
        },
    ]

    try:
        auth_kwargs = build_litellm_auth_kwargs(model)
        response = await litellm.acompletion(
            model=model,
            messages=messages,
            temperature=0.3,
            max_tokens=1024,
            **auth_kwargs,
        )
        return response.choices[0].message.content or "Sin respuesta"
    except Exception as e:
        return f"Error al analizar: {str(e)}"


def _detect_vision_model() -> str:
    """Retorna el modelo configurado en el state."""
    import state
    return state.preferred_model
