"""BlenderAgent Studio — Backend FastAPI.

Servidor web modular que expone los tools del MCP blender-agent existente
via REST + WebSocket para el frontend React.

Arquitectura modular:
    main.py          ← App init, middleware, include routers (este archivo)
    state.py         ← Estado global compartido (api_keys, models, screenshot cache, cost)
    models.py        ← Modelos Pydantic para requests
    helpers.py       ← Funciones helper (get_client, apply_api_keys, track_cost)
    screenshot.py    ← Captura + compresión de screenshots (Pillow)
    vision.py        ← Vision-in-the-loop (verify + analyze con LLM)
    supabase_client.py ← Cliente Supabase (logging, docs, tareas)
    routers/
        blender.py     ← /api/blender/*, /api/templates/*, /api/skills
        settings.py    ← /api/settings/* (BYOK, model, cost, validate, vision)
        supabase_api.py← /api/actividades, /api/documentacion, /api/tareas
        websocket.py   ← /ws/chat + handlers (direct, autonomous)
"""

from __future__ import annotations

import os
import sys

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

# ── Agregar blender-agent al path ──────────────────────────────
_blender_agent_src = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "..", "blender-agent", "src")
)
if _blender_agent_src not in sys.path:
    sys.path.insert(0, _blender_agent_src)

# ── App FastAPI ────────────────────────────────────────────────

app = FastAPI(
    title="BlenderAgent Studio",
    description="Interfaz web modular para el MCP blender-agent",
    version="0.5.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Cargar configuración persistida desde Supabase ────────────

import state
from helpers import apply_api_keys

try:
    from supabase_client import cargar_api_keys, cargar_modelo_preferido

    _saved_keys = cargar_api_keys()
    if _saved_keys:
        state.api_keys.update(_saved_keys)
        apply_api_keys()
        print(f"[startup] API keys cargadas desde Supabase: {list(_saved_keys.keys())}")

    _pref, _fall = cargar_modelo_preferido()
    if _pref:
        state.preferred_model = _pref
    if _fall:
        state.fallback_model = _fall
    print(f"[startup] Modelo preferido: {state.preferred_model}, fallback: {state.fallback_model}")
except Exception as e:
    print(f"[startup] No se pudo cargar configuración de Supabase: {e}")

# ── Registrar routers ─────────────────────────────────────────

from routers.blender import router as blender_router
from routers.settings import router as settings_router
from routers.supabase_api import router as supabase_router
from routers.websocket import router as websocket_router
from routers.chat_history import router as chat_history_router

app.include_router(blender_router)
app.include_router(settings_router)
app.include_router(supabase_router)
app.include_router(websocket_router)
app.include_router(chat_history_router)

# ── Servir frontend estático (producción/Docker) ──────────────

_frontend_dist = os.path.join(os.path.dirname(__file__), "..", "frontend", "dist")
if os.path.isdir(_frontend_dist):
    from fastapi.staticfiles import StaticFiles
    from fastapi.responses import FileResponse

    @app.get("/")
    async def serve_index():
        return FileResponse(os.path.join(_frontend_dist, "index.html"))

    app.mount("/", StaticFiles(directory=_frontend_dist, html=True), name="frontend")


# ── Entrypoint ─────────────────────────────────────────────────

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
