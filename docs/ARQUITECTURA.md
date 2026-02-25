# BlenderAgent Studio — Arquitectura Técnica

## Visión General

BlenderAgent Studio es una interfaz web que permite a usuarios controlar Blender
mediante IA, sin necesidad de un IDE como Windsurf. Reutiliza el MCP server
`blender-agent` existente como librería Python.

**Versión actual: v0.5.0** — Arquitectura modular + fixes de estabilidad.

## Diagrama de Componentes

```
┌──────────────────────────────────────────────────────────────────────┐
│                    FRONTEND (React + Vite + TypeScript)               │
│  Puerto: 5173 (dev) / servido por FastAPI (producción)               │
│                                                                       │
│  ┌──────────────┐  ┌────────────────┐  ┌───────────────────────────┐ │
│  │  ChatPanel    │  │  ViewportPanel │  │  ToolsSidebar             │ │
│  │  - Input      │  │  - Screenshot  │  │  - Quick Create (7 prim) │ │
│  │  - Messages   │  │  - Zoom/Reset  │  │  - Templates Gallery     │ │
│  │  - Mode toggle│  │  - Verify (IA) │  │  - Connection Status     │ │
│  │  - Agent Log  │  │  - Auto-refresh│  │  - Settings button       │ │
│  └──────┬────────┘  └───────┬────────┘  └──────────┬────────────────┘│
│         │                   │                       │                 │
│  ┌──────┴───────────────────┴───────────────────────┴───────────────┐│
│  │  Hooks: useWebSocket (auto-reconnect) + useBlenderStatus (poll) ││
│  │  + useKeyboardShortcuts (Ctrl+S/V/G/,/Esc)                      ││
│  └──────────────────────────┬───────────────────────────────────────┘│
│                              │                                        │
│  ┌──────────────────────────┴───────────────────────────────────────┐│
│  │  Overlays: VerificationBadge | ToastContainer | ScreenshotGallery││
│  │  Modals: SettingsModal (BYOK + validation + cost tracking)       ││
│  └──────────────────────────────────────────────────────────────────┘│
└──────────────────────────────┬───────────────────────────────────────┘
                               │ HTTP :8000 + WS :8000/ws/chat
┌──────────────────────────────┼───────────────────────────────────────┐
│              BACKEND (FastAPI — Arquitectura Modular v0.5.0)            │
│  Puerto: 8000                                                         │
│                                                                        │
│  main.py (63 líneas) — Composition Root                               │
│  ├── state.py       (15 lín) — Estado global compartido               │
│  ├── models.py      (37 lín) — Modelos Pydantic                      │
│  ├── helpers.py     (49 lín) — get_client, apply_api_keys, track_cost │
│  ├── screenshot.py  (61 lín) — Captura + compresión Pillow            │
│  ├── vision.py      (182 lín) — verify_screenshot, analyze_scene      │
│  ├── supabase_client.py (286 lín) — Logging, docs, tareas            │
│  └── routers/                                                         │
│      ├── blender.py     (126 lín) — /api/blender/*, templates, skills │
│      ├── settings.py    (100 lín) — /api/settings/* (BYOK, cost)     │
│      ├── supabase_api.py(127 lín) — /api/actividades, docs, tareas   │
│      └── websocket.py   (309 lín) — /ws/chat (direct + autonomous)   │
│                                                                        │
│  Patrón: Layered Architecture con FastAPI Routers                     │
│  ┌────────────────────────────────────────────────────────────────┐   │
│  │ Presentation  → routers/*.py (HTTP/WS entry points)            │   │
│  │ Service       → helpers.py, screenshot.py, vision.py           │   │
│  │ Data/Schema   → models.py (Pydantic contracts)                 │   │
│  │ Infrastructure→ supabase_client.py (persistencia)              │   │
│  │ State         → state.py (singleton en memoria)                │   │
│  │ Composition   → main.py (solo wiring, cero lógica)            │   │
│  └────────────────────────────────────────────────────────────────┘   │
│                                                                        │
│  import blender_agent.* (DEPENDENCIA DIRECTA)                         │
│  - BlenderTCPClient  → conexión TCP con addon (limit=50MB)            │
│  - BlenderAgentGraph → multi-agent pipeline (astream)                 │
│  - SkillManager      → skills library                                 │
│  - get_template()    → scene templates                                │
│  - get_settings()    → configuración compartida (override dinámico)   │
└──────────────────────────────┬───────────────────────────────────────┘
                               │ TCP :9876
┌──────────────────────────────┼───────────────────────────────────────┐
│              BLENDER ADDON (TCP Server)                                │
│  Puerto: 9876                                                         │
│                                                                        │
│  Comandos soportados:                                                  │
│  - ping              → health check                                   │
│  - get_scene_info    → objetos, materiales, cámaras, luces           │
│  - execute_python    → ejecutar código bpy arbitrario                 │
│  - create_object     → crear primitivas (7 tipos)                     │
│  - apply_material    → aplicar material PBR                           │
│  - take_screenshot   → captura viewport como base64 PNG (2MB+)       │
│  - modify_object     → transformar objetos                            │
│  - render            → renderizar escena                              │
│  - import_asset      → importar archivos 3D                           │
└───────────────────────────────────────────────────────────────────────┘
```

## Flujo Vision-in-the-Loop (Fase 3)

```
Usuario: "Crea un castillo medieval"
    │
    ▼
[Frontend] → WebSocket {"type":"chat", "message":"...", "mode":"autonomous"}
    │
    ▼
[Backend] → graph._graph.astream(initial_state)
    │
    ├─→ 👁️ perceive → captura scene_info + screenshot
    │   └─ WS: {"type":"status", "message":"Percibiendo escena..."}
    │
    ├─→ 📋 plan → descompone en pasos
    │   └─ WS: {"type":"step", "node":"plan", "description":"Plan: 5 pasos..."}
    │
    ├─→ 💻 generate → genera código bpy
    │   └─ WS: {"type":"step", "node":"coder", "code":"bpy.ops..."}
    │
    ├─→ ⚡ execute → ejecuta en Blender via TCP
    │   └─ WS: {"type":"screenshot", "image_base64":"..."}
    │
    ├─→ 🔍 verify → LLM multimodal analiza screenshot
    │   ├─ ✅ passed → WS: {"type":"verification", "data":{"passed":true,...}}
    │   └─ ❌ failed → retry generate (max 3 intentos)
    │
    ├─→ ✅ advance → siguiente paso (o report si es el último)
    │
    └─→ 📝 report → resumen final
        ├─ WS: {"type":"result", "data":{"summary":"...", "steps_completed":5}}
        └─ WS: {"type":"cost", "data":{"session_cost_usd":0.0123,...}}
```

## Flujo Modo Directo con NL-to-Code

```
Usuario: "Agrega una esfera roja en el centro"
    │
    ▼
[Backend] → _natural_language_to_code(prompt)
    │   └─ LLM genera: bpy.ops.mesh.primitive_uv_sphere_add(location=(0,0,0))
    │
    ├─→ WS: {"type":"step", "node":"coder", "code":"..."}
    ├─→ execute_python(code) via TCP
    ├─→ WS: {"type":"result", "data":{...}}
    ├─→ take_screenshot() → WS: {"type":"screenshot"}
    └─→ verify_screenshot() → WS: {"type":"verification", "data":{...}}
```

## Protocolo WebSocket

### Mensajes Cliente → Servidor

| type | campos | descripción |
|------|--------|-------------|
| `ping` | — | Health check |
| `chat` | `message`, `mode` | Enviar prompt. mode: `direct` o `autonomous` |
| `screenshot` | — | Solicitar screenshot del viewport |
| `verify` | `description` | Verificar escena con IA (vision-in-the-loop) |
| `analyze` | `question` | Preguntar algo sobre la escena actual |

### Mensajes Servidor → Cliente

| type | campos | descripción |
|------|--------|-------------|
| `pong` | — | Respuesta a ping |
| `status` | `message` | Estado del agente (con emoji labels por nodo) |
| `step` | `step`, `node`, `description`, `code`, `status` | Progreso del multi-agent |
| `screenshot` | `image_base64` | Screenshot del viewport en base64 |
| `verification` | `data` | Resultado de verificación visual (passed, confidence, issues) |
| `result` | `data` | Resultado final (summary, answer, steps_completed) |
| `cost` | `data` | Costo de la tarea (session_tokens, session_cost_usd) |
| `error` | `message` | Error |

## REST API

| Endpoint | Método | Descripción |
|----------|--------|-------------|
| `/api/blender/status` | GET | Estado de conexión con Blender |
| `/api/blender/scene` | GET | Info de la escena actual |
| `/api/blender/screenshot` | GET | Capturar screenshot |
| `/api/blender/create-object` | POST | Crear primitiva |
| `/api/blender/execute` | POST | Ejecutar código Python |
| `/api/blender/apply-material` | POST | Aplicar material PBR |
| `/api/templates` | GET | Listar templates |
| `/api/templates/{name}/apply` | POST | Aplicar template |
| `/api/skills` | GET | Listar skills |
| `/api/vision/verify` | POST | Verificar escena con IA |
| `/api/vision/analyze` | POST | Analizar escena con pregunta |
| `/api/settings/keys` | GET/POST | Consultar/actualizar API keys |
| `/api/settings/keys/validate` | POST | Validar API key con test call |
| `/api/settings/model` | POST | Actualizar modelo preferido/fallback |
| `/api/settings/cost` | GET | Costos acumulados de la sesión |
| `/docs` | GET | Documentación OpenAPI (Swagger) auto-generada |

## Componentes Frontend

| Componente | Descripción |
|-----------|-------------|
| `App.tsx` | Layout principal, state management, WS handler |
| `ChatPanel.tsx` | Chat con input, mensajes, modo Directo/Multi-Agent |
| `ViewportPanel.tsx` | Screenshot con zoom, refresh, botón verify IA |
| `ToolsSidebar.tsx` | Crear objetos (7 primitivas), templates, settings |
| `SettingsModal.tsx` | BYOK (5 providers: OpenRouter, Anthropic, OpenAI, Google, Ollama), model selector, key validation, cost display |
| `VerificationBadge.tsx` | Badge de verificación visual (passed/failed + confidence) |
| `Toast.tsx` | Notificaciones animadas (success/error/warning/info) |
| `ScreenshotGallery.tsx` | Galería con thumbnails, navegación, descarga |

## Hooks

| Hook | Descripción |
|------|-------------|
| `useWebSocket` | Conexión WS con auto-reconnect y tipado |
| `useBlenderStatus` | Polling de estado Blender via REST |
| `useKeyboardShortcuts` | Atajos de teclado globales |

## Providers LLM

| Provider | Env var | Prefijo litellm | Ejemplo modelo |
|----------|---------|-----------------|----------------|
| **OpenRouter** | `OPENROUTER_API_KEY` | `openrouter/` | `openrouter/google/gemini-2.0-flash-001` |
| **Anthropic** | `ANTHROPIC_API_KEY` | (ninguno) | `claude-sonnet-4-20250514` |
| **OpenAI** | `OPENAI_API_KEY` | (ninguno) | `gpt-4o` |
| **Google** | `GOOGLE_API_KEY` | `gemini/` | `gemini/gemini-2.0-flash` |
| **Ollama** | `OLLAMA_API_BASE` | `ollama/` | `ollama/llama3.2` |

OpenRouter actúa como proxy multi-modelo: con una sola key accedes a Claude, GPT-4o, Gemini, Llama, etc.

## Compresión de Screenshots

El addon de Blender envía screenshots como PNG base64 (~2-3MB). Esto causaba dos problemas:
1. **`asyncio.LimitOverrunError`** en el TCP client (límite default de 64KB)
2. **Overflow en proxies WebSocket** con límites de buffer

Solución aplicada en v0.5.0:

```
Blender Addon → PNG base64 (~2MB)
    │
    ▼
BlenderTCPClient (asyncio.open_connection limit=50MB)  ← Fix v0.5.0
    │
    ▼
Backend (screenshot.py → take_and_cache)
    │
    ├── Pillow: decode base64 → Image
    ├── Resize: max_width=960px (proporcional)
    ├── JPEG: quality=75, optimize=True
    └── base64 encode → ~100-200KB → cache en state.last_screenshot
    │
    ▼
REST GET /api/blender/screenshot → Frontend  ← Fix v0.5.0 (no por WS)
WS solo envía señal {"type":"screenshot_ready"}
```

Fallback: si Pillow no está instalado, se envía el PNG original.

## WebSocket Escalable

```
Desarrollo (WS directo, HTTP proxy):
  Browser :5173 → WS directo → Backend :8000/ws/chat  (bypass Vite proxy)
  Browser :5173 → Vite proxy /api → Backend :8000/api/*

Producción (FastAPI sirve todo):
  Browser :8000 → FastAPI /ws/chat (directo)

Producción con reverse proxy:
  Browser → Nginx/Cloudflare (HTTPS+WSS) → FastAPI :8000/ws/chat
```

La URL del WebSocket se construye dinámicamente en el frontend:
```typescript
const wsUrl = `${protocol === 'https:' ? 'wss:' : 'ws:'}//${window.location.host}/ws/chat`
```

Esto funciona en cualquier entorno sin configuración adicional.

## Seguridad

- **API Keys**: Se almacenan solo en memoria del proceso backend. No se persisten en disco.
- **Validación**: Test call mínimo al guardar keys para verificar que funcionan.
- **CORS**: Configurado para permitir solo el frontend local en desarrollo.
- **Screenshots**: Comprimidos a JPEG antes de enviar por WebSocket. No se guardan en disco.
- **Docker**: Variables de entorno para API keys (no hardcoded).
- **Supabase RLS**: Habilitado en las 3 tablas con policies permisivas (sin auth aún).
- **WebSocket**: URL relativa — no expone puertos internos al cliente.

## Producción (Docker)

```bash
# Build y ejecutar
docker-compose up --build

# O manualmente
docker build -t blender-studio .
docker run -p 8000:8000 -e ANTHROPIC_API_KEY=sk-... blender-studio
```

El Dockerfile usa multi-stage build:
1. **Stage 1**: Node.js build del frontend (`npm run build`)
2. **Stage 2**: Python runtime con backend + frontend estático

En producción, FastAPI sirve el frontend desde `frontend/dist/` y la API desde `/api/*`.

## Supabase (Fase 8)

**Proyecto:** `ydjlicfqbhtpluvuhahf` — `https://ydjlicfqbhtpluvuhahf.supabase.co`

### Tablas

| Tabla | Descripción |
|-------|-------------|
| `wp_actividades_log` | Registro de actividades para auditoría (origen, tipo, accion, detalle JSONB, modelo_llm, tokens, costo) |
| `wp_desarrollo_programacion` | Gestión de tareas de desarrollo (titulo, tipo, prioridad 1-10, estado, componentes[], dependencias[]) |
| `wp_documentacion` | Documentación técnica (clave unique, contenido markdown, categoria, tags[], version) |

### Módulo `supabase_client.py`

| Función | Descripción |
|---------|-------------|
| `log_actividad()` | Registra evento en wp_actividades_log |
| `obtener_actividades()` | Lista actividades con filtros |
| `guardar_documentacion()` | Upsert documento por clave |
| `obtener_documentacion()` | Obtiene documento por clave |
| `listar_documentacion()` | Lista documentos por categoría |
| `crear_tarea()` | Crea tarea de desarrollo |
| `actualizar_tarea()` | Actualiza campos de tarea |
| `listar_tareas()` | Lista tareas con filtros |
| `MedirDuracion` | Context manager para medir y loguear duración |

### Endpoints REST Supabase

| Endpoint | Método | Descripción |
|----------|--------|-------------|
| `/api/actividades` | GET | Listar actividades (filtros: limite, origen, tipo) |
| `/api/actividades` | POST | Registrar actividad manualmente |
| `/api/documentacion` | GET | Listar documentos (filtro: categoria) |
| `/api/documentacion/{clave}` | GET | Obtener documento por clave |
| `/api/documentacion` | POST | Guardar/actualizar documento |
| `/api/tareas` | GET | Listar tareas (filtros: estado, tipo) |
| `/api/tareas` | POST | Crear tarea |
| `/api/tareas/{id}` | PATCH | Actualizar tarea |

### Logging automático

Se registran en `wp_actividades_log`:
- Conexión/desconexión WebSocket
- Cada mensaje de chat (directo/autónomo)
- Verificaciones visuales (passed, confidence)
- Análisis de escena
- Cada llamada LLM (modelo, tokens, costo USD)

## Dependencias entre proyectos

```
blender-studio/backend/main.py (Composition Root)
    │
    ├── include_router(blender_router)      → routers/blender.py
    ├── include_router(settings_router)     → routers/settings.py
    ├── include_router(supabase_router)     → routers/supabase_api.py
    └── include_router(ws_router)           → routers/websocket.py

routers/*.py
    │
    ├── from helpers import get_client, apply_api_keys, track_cost
    ├── from screenshot import take_and_cache
    ├── import state  (estado global compartido)
    ├── import models  (Pydantic schemas)
    ├── from blender_agent.blender.tcp_client import BlenderTCPClient
    ├── from blender_agent.config.settings import get_settings  (override dinámico)
    ├── from blender_agent.agent.graph import BlenderAgentGraph  (lazy import)
    └── from blender_agent.agent.state import BlenderState       (lazy import)

blender-studio/backend/vision.py
    │
    ├── import litellm  (LLM multimodal para verificación visual)
    └── import state  (_detect_vision_model usa state.preferred_model)

blender-studio/backend/supabase_client.py
    │
    ├── from supabase import create_client  (supabase-py)
    └── → Supabase project ydjlicfqbhtpluvuhahf
```

El backend NO duplica ninguna lógica de blender-agent. Solo agrega:
1. Capa HTTP/WebSocket para el frontend
2. Gestión de API keys (BYOK) con validación
3. Streaming de progreso del multi-agent (astream)
4. Vision-in-the-loop standalone (verify + analyze)
5. NL-to-code para modo directo
6. Cost tracking por sesión
7. Servir frontend estático en producción
8. Persistencia en Supabase (logging, documentación, tareas)
9. Override dinámico de modelos del MCP (planner, coder, verifier) con el modelo seleccionado en la UI

## Changelog v0.5.0 (2026-02-20)

### Refactorización: Monolito → Modular
- **main.py** reducido de 857 líneas a 63 líneas (Composition Root)
- Creados 4 módulos de servicio: `state.py`, `models.py`, `helpers.py`, `screenshot.py`
- Creados 4 routers FastAPI: `blender.py`, `settings.py`, `supabase_api.py`, `websocket.py`
- Patrón: Layered Architecture (Presentation → Service → Data → Infrastructure → State)
- Dependencias fluyen siempre hacia abajo, nunca al revés

### Fix: "Separator is not found, and chunk exceed the limit"
- **Causa raíz**: `asyncio.open_connection()` en `BlenderTCPClient` tenía límite default de 64KB para `readline()`.
  Screenshots base64 de Blender (~2MB) excedían el límite y lanzaban `asyncio.LimitOverrunError`.
- **Fix**: Aumentar `limit` a 50MB en `asyncio.open_connection()` en `blender-agent/src/blender_agent/blender/tcp_client.py`.
- **Archivo**: `blender-agent/src/blender_agent/blender/tcp_client.py:36-38`

### Fix: Screenshots por REST en vez de WebSocket
- **Causa raíz**: Enviar imágenes base64 grandes (~200KB comprimidas) por WebSocket causaba problemas con proxies HTTP.
- **Fix**: WS solo envía señal `{"type":"screenshot_ready"}`. Frontend hace `GET /api/blender/screenshot` para obtener la imagen.
- **Archivos**: `routers/websocket.py`, `screenshot.py`, `frontend/src/App.tsx`

### Fix: WebSocket race condition en React
- **Causa raíz**: `onMessage` en `useCallback` dependencies causaba reconexiones infinitas por re-renders de React.
- **Fix**: Patrón `onMessageRef` (useRef) + check `CONNECTING` state antes de reconectar.
- **Archivo**: `frontend/src/hooks/useWebSocket.ts`

### Fix: "Missing Anthropic API Key" persistente
- **Causa raíz 1**: `vision.py` → `_detect_vision_model()` buscaba env vars de Anthropic/OpenAI/Google ignorando Ollama.
- **Causa raíz 2**: `routers/websocket.py` → auto-verify usaba `any(state.api_keys.values())` que incluía `ollama_url`.
- **Causa raíz 3**: `blender-agent/config/settings.py` → modelos hardcodeados (planner=Claude, coder=GPT-4o, verifier=Gemini).
- **Causa raíz 4**: Chrome Autofill rellenaba el campo de Anthropic con la key de Google.
- **Fixes aplicados**:
  1. `vision.py`: `_detect_vision_model()` ahora usa `state.preferred_model`.
  2. `websocket.py`: auto-verify solo se dispara si hay keys de cloud providers (no Ollama).
  3. `websocket.py`: override dinámico de `settings.planner_model`, `coder_model`, `verifier_model` con `state.preferred_model`.
  4. `SettingsModal.tsx`: `autoComplete="new-password"` + `data-1p-ignore` en todos los inputs de keys.

### Fix: Vite proxy "Separator" error
- **Causa raíz**: `http-proxy` de Vite fallaba al parsear respuestas HTTP chunked grandes del backend.
- **Fix**: Eliminar header `transfer-encoding` en respuestas proxied. WS bypasea el proxy de Vite (conexión directa a :8000).
- **Archivo**: `frontend/vite.config.ts`

### Fix: "[WinError 64] El nombre de red especificado ya no está disponible"
- **Causa raíz**: Blender addon cerraba la conexión TCP abruptamente cuando el código bpy generado por el LLM causaba un error fatal.
- **Mitigación**: El `BlenderTCPClient` reconecta automáticamente en la siguiente llamada.
