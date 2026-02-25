"""Router para endpoints de Supabase (/api/actividades, /api/documentacion, /api/tareas)."""

from __future__ import annotations

from fastapi import APIRouter
from fastapi.responses import JSONResponse
from pydantic import BaseModel

try:
    from supabase_client import (
        log_actividad,
        obtener_actividades,
        guardar_documentacion,
        obtener_documentacion,
        listar_documentacion,
        crear_tarea,
        actualizar_tarea,
        listar_tareas,
    )
except ImportError:
    def log_actividad(*a, **kw): return False
    def obtener_actividades(*a, **kw): return []
    def guardar_documentacion(*a, **kw): return False
    def obtener_documentacion(*a, **kw): return None
    def listar_documentacion(*a, **kw): return []
    def crear_tarea(*a, **kw): return None
    def actualizar_tarea(*a, **kw): return False
    def listar_tareas(*a, **kw): return []

router = APIRouter(prefix="/api", tags=["supabase"])


# ── Modelos ───────────────────────────────────────────────────

class ActividadInput(BaseModel):
    origen: str
    tipo: str
    accion: str
    detalle: dict | None = None
    usuario: str = "frontend"
    modelo_llm: str | None = None
    tokens_usados: int = 0
    costo_usd: float = 0.0


class DocumentacionInput(BaseModel):
    clave: str
    titulo: str
    contenido: str
    categoria: str = "general"
    tags: list[str] | None = None
    version: str = "1.0"


class TareaInput(BaseModel):
    titulo: str
    descripcion: str = ""
    tipo: str = "feature"
    prioridad: int = 5
    responsable: str = "sistema"
    componentes: list[str] | None = None
    dependencias: list[int] | None = None


class TareaUpdateInput(BaseModel):
    estado: str | None = None
    prioridad: int | None = None
    notas: str | None = None
    responsable: str | None = None


# ── Actividades ───────────────────────────────────────────────

@router.get("/actividades")
async def api_obtener_actividades(limite: int = 50, origen: str | None = None, tipo: str | None = None):
    """Obtiene actividades recientes del log."""
    return obtener_actividades(limite=limite, origen=origen, tipo=tipo)


@router.post("/actividades")
async def api_registrar_actividad(data: ActividadInput):
    """Registra una actividad manualmente."""
    ok = log_actividad(
        origen=data.origen,
        tipo=data.tipo,
        accion=data.accion,
        detalle=data.detalle,
        usuario=data.usuario,
        modelo_llm=data.modelo_llm,
        tokens_usados=data.tokens_usados,
        costo_usd=data.costo_usd,
    )
    return {"ok": ok}


# ── Documentación ─────────────────────────────────────────────

@router.get("/documentacion")
async def api_listar_documentacion(categoria: str | None = None):
    """Lista documentos técnicos."""
    return listar_documentacion(categoria=categoria)


@router.get("/documentacion/{clave}")
async def api_obtener_documentacion(clave: str):
    """Obtiene un documento por clave."""
    doc = obtener_documentacion(clave)
    if doc is None:
        return JSONResponse(status_code=404, content={"error": f"Documento '{clave}' no encontrado"})
    return doc


@router.post("/documentacion")
async def api_guardar_documentacion(data: DocumentacionInput):
    """Guarda o actualiza un documento."""
    ok = guardar_documentacion(
        clave=data.clave,
        titulo=data.titulo,
        contenido=data.contenido,
        categoria=data.categoria,
        tags=data.tags,
        version=data.version,
    )
    return {"ok": ok}


# ── Tareas ────────────────────────────────────────────────────

@router.get("/tareas")
async def api_listar_tareas(estado: str | None = None, tipo: str | None = None):
    """Lista tareas de desarrollo."""
    return listar_tareas(estado=estado, tipo=tipo)


@router.post("/tareas")
async def api_crear_tarea(data: TareaInput):
    """Crea una nueva tarea de desarrollo."""
    tarea_id = crear_tarea(
        titulo=data.titulo,
        descripcion=data.descripcion,
        tipo=data.tipo,
        prioridad=data.prioridad,
        responsable=data.responsable,
        componentes=data.componentes,
        dependencias=data.dependencias,
    )
    if tarea_id is None:
        return JSONResponse(status_code=500, content={"error": "No se pudo crear la tarea"})
    return {"id": tarea_id}


@router.patch("/tareas/{tarea_id}")
async def api_actualizar_tarea(tarea_id: int, data: TareaUpdateInput):
    """Actualiza una tarea existente."""
    campos = {k: v for k, v in data.model_dump().items() if v is not None}
    if not campos:
        return JSONResponse(status_code=400, content={"error": "Sin campos para actualizar"})
    ok = actualizar_tarea(tarea_id, **campos)
    return {"ok": ok}
