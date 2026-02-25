"""Router para historial de chat (/api/sesiones, /api/sesiones/{id}/mensajes)."""

from __future__ import annotations

from fastapi import APIRouter
from fastapi.responses import JSONResponse
from pydantic import BaseModel

try:
    from supabase_client import (
        obtener_sesiones_chat,
        obtener_mensajes_sesion,
        actualizar_sesion_chat,
        eliminar_sesion_chat,
        buscar_sesiones_chat,
    )
except ImportError:
    def obtener_sesiones_chat(*a, **kw): return []
    def obtener_mensajes_sesion(*a, **kw): return []
    def actualizar_sesion_chat(*a, **kw): return False
    def eliminar_sesion_chat(*a, **kw): return False
    def buscar_sesiones_chat(*a, **kw): return []

router = APIRouter(prefix="/api", tags=["chat_history"])


# ── Modelos ───────────────────────────────────────────────────

class SesionUpdateInput(BaseModel):
    titulo: str | None = None
    estado: str | None = None


# ── Endpoints ─────────────────────────────────────────────────

@router.get("/sesiones")
async def api_listar_sesiones(limite: int = 50, buscar: str | None = None):
    """Lista sesiones de chat. Si se pasa 'buscar', filtra por título."""
    if buscar:
        return buscar_sesiones_chat(query=buscar, limite=limite)
    return obtener_sesiones_chat(limite=limite)


@router.get("/sesiones/{sesion_id}/mensajes")
async def api_obtener_mensajes(sesion_id: int, limite: int = 200):
    """Obtiene los mensajes de una sesión."""
    mensajes = obtener_mensajes_sesion(sesion_id, limite=limite)
    if not mensajes:
        return JSONResponse(
            status_code=404,
            content={"error": f"Sesión {sesion_id} no encontrada o sin mensajes"},
        )
    return mensajes


@router.patch("/sesiones/{sesion_id}")
async def api_actualizar_sesion(sesion_id: int, data: SesionUpdateInput):
    """Actualiza título o estado de una sesión."""
    campos = {k: v for k, v in data.model_dump().items() if v is not None}
    if not campos:
        return JSONResponse(status_code=400, content={"error": "Sin campos para actualizar"})
    ok = actualizar_sesion_chat(sesion_id, **campos)
    return {"ok": ok}


@router.delete("/sesiones/{sesion_id}")
async def api_eliminar_sesion(sesion_id: int):
    """Elimina una sesión (soft delete)."""
    ok = eliminar_sesion_chat(sesion_id)
    return {"ok": ok}
