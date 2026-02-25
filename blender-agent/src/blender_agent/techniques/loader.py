"""Carga técnicas de modelado desde Supabase según la categoría del prompt.

Flujo:
1. classifier.py clasifica el prompt → categoría + subcategorías
2. loader.py busca en wp_tecnicas_modelado las técnicas relevantes
3. generate.py inyecta el contenido al prompt del coder

Budget de tokens: máximo ~1500 tokens de técnicas para no saturar el contexto.
"""

from __future__ import annotations

import os
import structlog
from typing import Any

logger = structlog.get_logger(__name__)

# Token budget — máximo de tokens estimados de técnicas a inyectar
MAX_TECHNIQUE_TOKENS = 1500


def cargar_tecnicas(categoria: str, subcategorias: list[str] | None = None) -> str:
    """Carga técnicas de modelado desde Supabase para la categoría dada.

    Args:
        categoria: Categoría principal ('organico', 'arquitectura', etc.)
        subcategorias: Lista opcional de subcategorías (['cara', 'materiales'])

    Returns:
        String formateado con técnicas relevantes, listo para inyectar en el prompt.
        String vacío si no hay técnicas o Supabase no está disponible.
    """
    try:
        # Try to reuse backend's Supabase client first
        client = None
        try:
            from supabase_client import get_supabase
            client = get_supabase()
        except ImportError:
            pass

        # Fallback: create client from env vars
        if not client:
            from supabase import create_client
            url = os.environ.get("SUPABASE_URL", "")
            key = os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "") or os.environ.get("SUPABASE_ANON_KEY", "")
            if not url or not key:
                logger.debug("supabase_not_configured_for_techniques")
                return ""
            client = create_client(url, key)

        # Buscar técnicas: universal + categoría principal
        # Hacemos 2 queries simples en vez de una compleja con OR
        all_tecnicas: list[dict] = []

        # Query 1: técnicas universales
        try:
            resp = (
                client.table("wp_tecnicas_modelado")
                .select("id, categoria, subcategoria, titulo, contenido_prompt, prioridad, tokens_estimados, veces_usado")
                .eq("activo", True)
                .eq("categoria", "universal")
                .order("prioridad", desc=True)
                .execute()
            )
            all_tecnicas.extend(resp.data or [])
        except Exception:
            pass

        # Query 2: técnicas de la categoría principal
        try:
            resp = (
                client.table("wp_tecnicas_modelado")
                .select("id, categoria, subcategoria, titulo, contenido_prompt, prioridad, tokens_estimados, veces_usado")
                .eq("activo", True)
                .eq("categoria", categoria)
                .order("prioridad", desc=True)
                .execute()
            )
            all_tecnicas.extend(resp.data or [])
        except Exception:
            pass

        if not all_tecnicas:
            logger.debug("no_techniques_found", categoria=categoria)
            return ""

        # Filtrar por subcategoría si aplica
        filtered = []
        for t in all_tecnicas:
            t_sub = t.get("subcategoria")

            # Universal o sin subcategoría → siempre entra
            if t.get("categoria") == "universal" or not t_sub:
                filtered.append(t)
                continue

            # Con subcategoría → solo si matchea
            if subcategorias and t_sub in subcategorias:
                filtered.append(t)

        # Respetar budget de tokens
        result_parts = []
        tokens_used = 0

        for t in sorted(filtered, key=lambda x: x.get("prioridad", 0), reverse=True):
            t_tokens = t.get("tokens_estimados", 200)
            if tokens_used + t_tokens > MAX_TECHNIQUE_TOKENS:
                continue
            result_parts.append(t.get("contenido_prompt", ""))
            tokens_used += t_tokens

            # Incrementar contador de uso (fire-and-forget)
            try:
                client.table("wp_tecnicas_modelado").update(
                    {"veces_usado": t.get("veces_usado", 0) + 1}
                ).eq("id", t["id"]).execute()
            except Exception:
                pass

        if not result_parts:
            return ""

        result = "\n\n".join(result_parts)
        logger.info(
            "techniques_loaded",
            categoria=categoria,
            subcategorias=subcategorias,
            techniques_count=len(result_parts),
            tokens_estimated=tokens_used,
        )
        return f"## Técnicas de Modelado (dinámicas — categoría: {categoria})\n\n{result}"

    except ImportError:
        logger.debug("supabase_not_installed")
        return ""
    except Exception as e:
        logger.warning("techniques_load_failed", error=str(e))
        return ""
