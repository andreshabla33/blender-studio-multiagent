"""Cliente Supabase para BlenderAgent Studio.

Maneja logging de actividades, documentación y tareas de desarrollo.
Todas las funciones registran eventos en wp_actividades_log.
"""

from __future__ import annotations

import os
import time
from datetime import datetime, timezone
from typing import Any

try:
    from supabase import create_client, Client
except ImportError:
    create_client = None  # type: ignore
    Client = None  # type: ignore

# ── Configuración ─────────────────────────────────────────────

SUPABASE_URL = os.environ.get(
    "SUPABASE_URL", "https://ydjlicfqbhtpluvuhahf.supabase.co"
)
SUPABASE_ANON_KEY = os.environ.get(
    "SUPABASE_ANON_KEY",
    "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6InlkamxpY2ZxYmh0cGx1dnVoYWhmIiwicm9sZSI6ImFub24iLCJpYXQiOjE3NzE2MjMyNjcsImV4cCI6MjA4NzE5OTI2N30.PNYZXU-1azgS_k4i4-nEcxFokExrr8UxVxxZ5f7Wbnc",
)

_client: Any = None


def get_supabase() -> Any:
    """Obtiene o crea el cliente Supabase singleton."""
    global _client
    if _client is not None:
        return _client

    if create_client is None:
        print("[supabase] supabase-py no instalado. pip install supabase")
        return None

    if not SUPABASE_URL or not SUPABASE_ANON_KEY:
        print("[supabase] SUPABASE_URL o SUPABASE_ANON_KEY no configurados")
        return None

    try:
        _client = create_client(SUPABASE_URL, SUPABASE_ANON_KEY)
        return _client
    except Exception as e:
        print(f"[supabase] Error al conectar: {e}")
        return None


# ── Logging (wp_actividades_log) ──────────────────────────────

def log_actividad(
    origen: str,
    tipo: str,
    accion: str,
    detalle: dict | None = None,
    usuario: str = "sistema",
    modelo_llm: str | None = None,
    tokens_usados: int = 0,
    costo_usd: float = 0.0,
    duracion_ms: int | None = None,
) -> bool:
    """Registra una actividad en wp_actividades_log.

    Args:
        origen: Módulo que genera el log (backend, vision, ws, agent, frontend).
        tipo: Tipo de evento (info, warning, error, debug, accion).
        accion: Descripción breve de la acción.
        detalle: Datos adicionales en formato dict.
        usuario: Quién ejecutó la acción.
        modelo_llm: Modelo LLM usado (si aplica).
        tokens_usados: Tokens consumidos.
        costo_usd: Costo estimado en USD.
        duracion_ms: Duración de la operación en ms.

    Returns:
        True si se registró correctamente, False si falló.
    """
    sb = get_supabase()
    if sb is None:
        return False

    try:
        row = {
            "origen": origen,
            "tipo": tipo,
            "accion": accion,
            "detalle": detalle or {},
            "usuario": usuario,
            "modelo_llm": modelo_llm,
            "tokens_usados": tokens_usados,
            "costo_usd": costo_usd,
            "duracion_ms": duracion_ms,
        }
        sb.table("wp_actividades_log").insert(row).execute()
        return True
    except Exception as e:
        print(f"[supabase] Error al registrar actividad: {e}")
        return False


def obtener_actividades(
    limite: int = 50,
    origen: str | None = None,
    tipo: str | None = None,
) -> list[dict]:
    """Obtiene actividades recientes del log.

    Args:
        limite: Número máximo de registros.
        origen: Filtrar por módulo de origen.
        tipo: Filtrar por tipo de evento.

    Returns:
        Lista de actividades ordenadas por fecha descendente.
    """
    sb = get_supabase()
    if sb is None:
        return []

    try:
        query = sb.table("wp_actividades_log").select("*").order("fecha", desc=True).limit(limite)
        if origen:
            query = query.eq("origen", origen)
        if tipo:
            query = query.eq("tipo", tipo)
        result = query.execute()
        return result.data or []
    except Exception as e:
        print(f"[supabase] Error al obtener actividades: {e}")
        return []


# ── Documentación (wp_documentacion) ─────────────────────────

def guardar_documentacion(
    clave: str,
    titulo: str,
    contenido: str,
    categoria: str = "general",
    tags: list[str] | None = None,
    version: str = "1.0",
) -> bool:
    """Guarda o actualiza un documento en wp_documentacion.

    Si la clave ya existe, actualiza el contenido y la versión.
    """
    sb = get_supabase()
    if sb is None:
        return False

    try:
        row = {
            "clave": clave,
            "titulo": titulo,
            "contenido": contenido,
            "categoria": categoria,
            "tags": tags or [],
            "version": version,
            "fecha_actualizacion": datetime.now(timezone.utc).isoformat(),
        }
        sb.table("wp_documentacion").upsert(row, on_conflict="clave").execute()
        return True
    except Exception as e:
        print(f"[supabase] Error al guardar documentación: {e}")
        return False


def obtener_documentacion(clave: str) -> dict | None:
    """Obtiene un documento por su clave."""
    sb = get_supabase()
    if sb is None:
        return None

    try:
        result = sb.table("wp_documentacion").select("*").eq("clave", clave).limit(1).execute()
        return result.data[0] if result.data else None
    except Exception as e:
        print(f"[supabase] Error al obtener documentación: {e}")
        return None


def listar_documentacion(categoria: str | None = None) -> list[dict]:
    """Lista documentos, opcionalmente filtrados por categoría."""
    sb = get_supabase()
    if sb is None:
        return []

    try:
        query = sb.table("wp_documentacion").select("id, clave, titulo, categoria, version, tags, fecha_actualizacion")
        if categoria:
            query = query.eq("categoria", categoria)
        result = query.order("fecha_actualizacion", desc=True).execute()
        return result.data or []
    except Exception as e:
        print(f"[supabase] Error al listar documentación: {e}")
        return []


# ── Tareas de desarrollo (wp_desarrollo_programacion) ─────────

def crear_tarea(
    titulo: str,
    descripcion: str = "",
    tipo: str = "feature",
    prioridad: int = 5,
    responsable: str = "sistema",
    componentes: list[str] | None = None,
    dependencias: list[int] | None = None,
) -> int | None:
    """Crea una nueva tarea de desarrollo.

    Returns:
        ID de la tarea creada, o None si falló.
    """
    sb = get_supabase()
    if sb is None:
        return None

    try:
        row = {
            "titulo": titulo,
            "descripcion": descripcion,
            "tipo": tipo,
            "prioridad": prioridad,
            "estado": "pendiente",
            "responsable": responsable,
            "componentes_afectados": componentes or [],
            "dependencias": dependencias or [],
        }
        result = sb.table("wp_desarrollo_programacion").insert(row).execute()
        if result.data:
            tarea_id = result.data[0]["id"]
            log_actividad(
                origen="desarrollo",
                tipo="accion",
                accion=f"Tarea creada: {titulo}",
                detalle={"tarea_id": tarea_id, "tipo": tipo, "prioridad": prioridad},
            )
            return tarea_id
        return None
    except Exception as e:
        print(f"[supabase] Error al crear tarea: {e}")
        return None


def actualizar_tarea(tarea_id: int, **campos) -> bool:
    """Actualiza campos de una tarea existente.

    Args:
        tarea_id: ID de la tarea.
        **campos: Campos a actualizar (estado, prioridad, notas, etc.)
    """
    sb = get_supabase()
    if sb is None:
        return False

    try:
        if "estado" in campos and campos["estado"] == "completado":
            campos["fecha_completado_real"] = datetime.now(timezone.utc).isoformat()

        sb.table("wp_desarrollo_programacion").update(campos).eq("id", tarea_id).execute()

        log_actividad(
            origen="desarrollo",
            tipo="accion",
            accion=f"Tarea {tarea_id} actualizada",
            detalle={"tarea_id": tarea_id, "campos": list(campos.keys())},
        )
        return True
    except Exception as e:
        print(f"[supabase] Error al actualizar tarea: {e}")
        return False


def listar_tareas(estado: str | None = None, tipo: str | None = None) -> list[dict]:
    """Lista tareas de desarrollo, opcionalmente filtradas."""
    sb = get_supabase()
    if sb is None:
        return []

    try:
        query = sb.table("wp_desarrollo_programacion").select("*")
        if estado:
            query = query.eq("estado", estado)
        if tipo:
            query = query.eq("tipo", tipo)
        result = query.order("prioridad").order("fecha_creacion", desc=True).execute()
        return result.data or []
    except Exception as e:
        print(f"[supabase] Error al listar tareas: {e}")
        return []


# ── Sesiones de chat (wp_sesiones_chat) ──────────────────────

def crear_sesion_chat(
    titulo: str = "Nueva sesión",
    modelo_llm: str | None = None,
    usuario: str = "sistema",
    metadata: dict | None = None,
) -> int | None:
    """Crea una nueva sesión de chat y devuelve su ID."""
    sb = get_supabase()
    if sb is None:
        return None

    try:
        row = {
            "titulo": titulo,
            "modelo_llm": modelo_llm,
            "usuario": usuario,
            "metadata": metadata or {},
        }
        result = sb.table("wp_sesiones_chat").insert(row).execute()
        if result.data:
            sesion_id = result.data[0]["id"]
            log_actividad(
                origen="chat", tipo="accion", accion="Sesión creada",
                detalle={"sesion_id": sesion_id, "titulo": titulo},
            )
            return sesion_id
        return None
    except Exception as e:
        print(f"[supabase] Error al crear sesión: {e}")
        return None


def guardar_mensaje_chat(
    sesion_id: int,
    rol: str,
    contenido: str,
    codigo: str | None = None,
    nodo: str | None = None,
    estado_paso: str | None = None,
    numero_paso: int | None = None,
    metadata: dict | None = None,
) -> int | None:
    """Guarda un mensaje en una sesión de chat y devuelve su ID."""
    sb = get_supabase()
    if sb is None:
        return None

    try:
        row = {
            "sesion_id": sesion_id,
            "rol": rol,
            "contenido": contenido,
            "codigo": codigo,
            "nodo": nodo,
            "estado_paso": estado_paso,
            "numero_paso": numero_paso,
            "metadata": metadata or {},
        }
        result = sb.table("wp_mensajes_chat").insert(row).execute()
        return result.data[0]["id"] if result.data else None
    except Exception as e:
        print(f"[supabase] Error al guardar mensaje: {e}")
        return None


def obtener_sesiones_chat(
    estado: str | None = None,
    limite: int = 50,
) -> list[dict]:
    """Lista sesiones de chat recientes (excluye eliminadas por defecto)."""
    sb = get_supabase()
    if sb is None:
        return []

    try:
        query = sb.table("wp_sesiones_chat").select("*")
        if estado:
            query = query.eq("estado", estado)
        else:
            query = query.neq("estado", "eliminada")
        result = query.order("fecha_actualizacion", desc=True).limit(limite).execute()
        return result.data or []
    except Exception as e:
        print(f"[supabase] Error al obtener sesiones: {e}")
        return []


def obtener_mensajes_sesion(sesion_id: int, limite: int = 200) -> list[dict]:
    """Obtiene los mensajes de una sesión de chat."""
    sb = get_supabase()
    if sb is None:
        return []

    try:
        result = (
            sb.table("wp_mensajes_chat")
            .select("*")
            .eq("sesion_id", sesion_id)
            .order("fecha_creacion")
            .limit(limite)
            .execute()
        )
        return result.data or []
    except Exception as e:
        print(f"[supabase] Error al obtener mensajes: {e}")
        return []


def actualizar_sesion_chat(sesion_id: int, **campos) -> bool:
    """Actualiza campos de una sesión (titulo, estado, metadata, etc.)."""
    sb = get_supabase()
    if sb is None:
        return False

    try:
        campos["fecha_actualizacion"] = datetime.now(timezone.utc).isoformat()
        sb.table("wp_sesiones_chat").update(campos).eq("id", sesion_id).execute()
        return True
    except Exception as e:
        print(f"[supabase] Error al actualizar sesión: {e}")
        return False


def eliminar_sesion_chat(sesion_id: int) -> bool:
    """Elimina una sesión y todos sus mensajes (soft delete → estado='eliminada')."""
    sb = get_supabase()
    if sb is None:
        return False

    try:
        sb.table("wp_sesiones_chat").update({
            "estado": "eliminada",
            "fecha_actualizacion": datetime.now(timezone.utc).isoformat(),
        }).eq("id", sesion_id).execute()
        log_actividad(
            origen="chat", tipo="accion", accion="Sesión eliminada",
            detalle={"sesion_id": sesion_id},
        )
        return True
    except Exception as e:
        print(f"[supabase] Error al eliminar sesión: {e}")
        return False


def buscar_sesiones_chat(query: str, limite: int = 20) -> list[dict]:
    """Busca sesiones cuyo título contenga el texto indicado."""
    sb = get_supabase()
    if sb is None:
        return []

    try:
        result = (
            sb.table("wp_sesiones_chat")
            .select("*")
            .neq("estado", "eliminada")
            .ilike("titulo", f"%{query}%")
            .order("fecha_actualizacion", desc=True)
            .limit(limite)
            .execute()
        )
        return result.data or []
    except Exception as e:
        print(f"[supabase] Error al buscar sesiones: {e}")
        return []


# ── Pipeline ejecuciones (wp_pipeline_ejecuciones) ───────────

def crear_ejecucion_pipeline(
    prompt: str,
    sesion_id: int | None = None,
    modelo_planner: str | None = None,
    modelo_coder: str | None = None,
    modelo_verifier: str | None = None,
) -> int | None:
    """Crea un registro de ejecución del pipeline y devuelve su ID."""
    sb = get_supabase()
    if sb is None:
        return None

    try:
        row = {
            "prompt": prompt,
            "sesion_id": sesion_id,
            "modelo_planner": modelo_planner,
            "modelo_coder": modelo_coder,
            "modelo_verifier": modelo_verifier,
            "estado": "en_progreso",
        }
        result = sb.table("wp_pipeline_ejecuciones").insert(row).execute()
        if result.data:
            ej_id = result.data[0]["id"]
            log_actividad(
                origen="pipeline", tipo="accion", accion="Pipeline iniciado",
                detalle={"ejecucion_id": ej_id, "prompt": prompt[:200]},
            )
            return ej_id
        return None
    except Exception as e:
        print(f"[supabase] Error al crear ejecución pipeline: {e}")
        return None


def actualizar_ejecucion_pipeline(ejecucion_id: int, **campos) -> bool:
    """Actualiza campos de una ejecución (estado, resumen, tokens, etc.)."""
    sb = get_supabase()
    if sb is None:
        return False

    try:
        sb.table("wp_pipeline_ejecuciones").update(campos).eq("id", ejecucion_id).execute()
        return True
    except Exception as e:
        print(f"[supabase] Error al actualizar ejecución: {e}")
        return False


def guardar_paso_pipeline(
    ejecucion_id: int,
    numero_paso: int,
    descripcion: str,
    codigo_generado: str | None = None,
    resultado_ejecucion: str | None = None,
    error_ejecucion: str | None = None,
    verificacion: dict | None = None,
    paso_exitoso: bool = False,
    reintentos: int = 0,
    tokens_usados: int = 0,
    costo_usd: float = 0.0,
    duracion_ms: int | None = None,
) -> int | None:
    """Guarda un paso del pipeline y devuelve su ID."""
    sb = get_supabase()
    if sb is None:
        return None

    try:
        row = {
            "ejecucion_id": ejecucion_id,
            "numero_paso": numero_paso,
            "descripcion": descripcion,
            "codigo_generado": codigo_generado,
            "resultado_ejecucion": resultado_ejecucion,
            "error_ejecucion": error_ejecucion,
            "verificacion": verificacion,
            "paso_exitoso": paso_exitoso,
            "reintentos": reintentos,
            "tokens_usados": tokens_usados,
            "costo_usd": costo_usd,
            "duracion_ms": duracion_ms,
        }
        result = sb.table("wp_pipeline_pasos").insert(row).execute()
        return result.data[0]["id"] if result.data else None
    except Exception as e:
        print(f"[supabase] Error al guardar paso pipeline: {e}")
        return None


# ── Configuración persistente (wp_configuracion) ─────────────

def guardar_configuracion(clave: str, valor: str, tipo: str = "text", descripcion: str | None = None) -> bool:
    """Guarda o actualiza un valor de configuración."""
    sb = get_supabase()
    if sb is None:
        return False

    try:
        row = {
            "clave": clave,
            "valor": valor,
            "tipo": tipo,
            "fecha_actualizacion": datetime.now(timezone.utc).isoformat(),
        }
        if descripcion:
            row["descripcion"] = descripcion
        sb.table("wp_configuracion").upsert(row, on_conflict="clave").execute()
        return True
    except Exception as e:
        print(f"[supabase] Error al guardar configuración: {e}")
        return False


def obtener_configuracion(clave: str) -> str | None:
    """Obtiene un valor de configuración por su clave."""
    sb = get_supabase()
    if sb is None:
        return None

    try:
        result = sb.table("wp_configuracion").select("valor").eq("clave", clave).limit(1).execute()
        return result.data[0]["valor"] if result.data else None
    except Exception as e:
        print(f"[supabase] Error al obtener configuración: {e}")
        return None


def obtener_configuraciones_por_prefijo(prefijo: str) -> dict[str, str]:
    """Obtiene todas las configuraciones cuya clave empieza con el prefijo dado."""
    sb = get_supabase()
    if sb is None:
        return {}

    try:
        result = sb.table("wp_configuracion").select("clave, valor").like("clave", f"{prefijo}%").execute()
        return {row["clave"]: row["valor"] for row in (result.data or [])}
    except Exception as e:
        print(f"[supabase] Error al obtener configuraciones: {e}")
        return {}


def cargar_api_keys() -> dict[str, str]:
    """Carga todas las API keys persistidas desde Supabase."""
    configs = obtener_configuraciones_por_prefijo("api_key_")
    keys: dict[str, str] = {}
    for clave, valor in configs.items():
        provider = clave.replace("api_key_", "")
        if valor:
            keys[provider] = valor
    return keys


def persistir_api_keys(api_keys: dict[str, str]) -> None:
    """Guarda todas las API keys en Supabase."""
    for provider, key in api_keys.items():
        if key and key.strip():
            guardar_configuracion(
                clave=f"api_key_{provider}",
                valor=key.strip(),
                tipo="secret",
                descripcion=f"API key para {provider}",
            )


def cargar_modelo_preferido() -> tuple[str | None, str | None]:
    """Carga modelo preferido y fallback desde Supabase."""
    preferred = obtener_configuracion("preferred_model")
    fallback = obtener_configuracion("fallback_model")
    return preferred, fallback


def persistir_modelo_preferido(preferred: str, fallback: str) -> None:
    """Guarda modelo preferido y fallback en Supabase."""
    guardar_configuracion("preferred_model", preferred, tipo="text", descripcion="Modelo LLM preferido")
    guardar_configuracion("fallback_model", fallback, tipo="text", descripcion="Modelo LLM de respaldo")


# ── Helper para medir duración ────────────────────────────────

class MedirDuracion:
    """Context manager para medir duración y loguear automáticamente.

    Uso:
        with MedirDuracion("backend", "accion", "Ejecutar código en Blender"):
            resultado = await client.execute_python(code)
    """

    def __init__(self, origen: str, tipo: str, accion: str, **extra):
        self.origen = origen
        self.tipo = tipo
        self.accion = accion
        self.extra = extra
        self.start = 0.0

    def __enter__(self):
        self.start = time.time()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        duracion = int((time.time() - self.start) * 1000)
        detalle = self.extra.copy()
        if exc_type:
            detalle["error"] = str(exc_val)
            log_actividad(
                origen=self.origen,
                tipo="error",
                accion=self.accion,
                detalle=detalle,
                duracion_ms=duracion,
            )
        else:
            log_actividad(
                origen=self.origen,
                tipo=self.tipo,
                accion=self.accion,
                detalle=detalle,
                duracion_ms=duracion,
            )
        return False  # no suprimir excepciones
