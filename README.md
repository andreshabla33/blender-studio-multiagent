# BlenderAgent Studio v0.4.0

Interfaz web para controlar Blender mediante IA. Reutiliza el MCP server `blender-agent` como librería Python — sin duplicar lógica. Diseñado para funcionar en producción detrás de reverse proxy (Nginx, Cloudflare, PaaS).

## Estructura del Proyecto

```
blender-studio/
├── backend/
│   ├── main.py              ← FastAPI (REST + WebSocket + static serving)
│   ├── vision.py            ← Vision-in-the-loop (verify + analyze con LLM)
│   ├── supabase_client.py   ← Cliente Supabase (logging, docs, tareas)
│   ├── blender_client.py    ← Cliente TCP síncrono para screenshots
│   ├── config.py            ← Configuración del backend
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── App.tsx                    ← Layout principal + state + WS handler
│   │   ├── components/
│   │   │   ├── ChatPanel.tsx          ← Chat (Directo / Multi-Agent)
│   │   │   ├── ViewportPanel.tsx      ← Screenshot + zoom + verify IA
│   │   │   ├── ToolsSidebar.tsx       ← Crear objetos + templates
│   │   │   ├── SettingsModal.tsx      ← BYOK (5 providers) + model selector + cost
│   │   │   ├── VerificationBadge.tsx  ← Badge de verificación visual
│   │   │   ├── Toast.tsx              ← Notificaciones animadas
│   │   │   └── ScreenshotGallery.tsx  ← Galería con thumbnails
│   │   └── hooks/
│   │       ├── useWebSocket.ts        ← Auto-reconnect WebSocket
│   │       ├── useBlenderStatus.ts    ← Polling estado Blender
│   │       └── useKeyboardShortcuts.ts← Atajos de teclado
│   ├── vite.config.ts       ← Proxy dev (API + WS → backend :8000)
│   └── tailwind.config.js
├── docs/
│   └── ARQUITECTURA.md      ← Diagramas, protocolos, flujos completos
├── Dockerfile               ← Multi-stage (Node build + Python runtime)
├── docker-compose.yml
├── ROADMAP.md               ← Fases 0-8 con checkboxes
└── README.md                ← Este archivo
```

## Setup (Desarrollo)

```bash
# 1. Instalar blender-agent como paquete local
cd blender-agent
pip install -e .

# 2. Instalar dependencias del backend
cd ../blender-studio/backend
pip install -r requirements.txt

# 3. Iniciar backend
python main.py
# → http://localhost:8000 (API + Swagger en /docs)

# 4. Iniciar frontend (en otra terminal)
cd ../frontend
npm install
npm run dev
# → http://localhost:5173 (proxy automático a backend)

# 5. Abrir Blender → activar addon BlenderAgent MCP → Start Server (puerto 9876)
```

## Setup (Docker — Producción)

```bash
# Build y ejecutar
docker-compose up --build
# → http://localhost:8000 (frontend + API + WS en un solo puerto)

# Con API keys
OPENROUTER_API_KEY=sk-or-v1-... docker-compose up --build
```

## Providers LLM Soportados

| Provider | Key format | Modelos disponibles |
|----------|-----------|---------------------|
| **OpenRouter** | `sk-or-v1-...` | Gemini, Claude, GPT-4o, Llama 3.3 (proxy multi-modelo) |
| **Anthropic** | `sk-ant-...` | Claude Sonnet 4, Claude 3.5 Sonnet |
| **OpenAI** | `sk-proj-...` | GPT-4o, GPT-4o Mini |
| **Google** | `AIza...` | Gemini 2.0 Flash |
| **Ollama** | URL local | Llama 3.2, Mistral, etc. |

Configura tu key en **Configuración** (`Ctrl+,`) → el campo del provider correspondiente → **Guardar**.

## Features

- **Chat Directo** — Escribe código bpy o lenguaje natural (NL-to-code con LLM)
- **Chat Multi-Agent** — Pipeline autónomo: Planner → Coder → Verifier con streaming
- **Viewport 3D** — Screenshots comprimidos (JPEG) con zoom, refresh y galería
- **Vision-in-the-Loop** — Verificación visual con LLM multimodal (auto-corrección)
- **BYOK** — 5 providers: OpenRouter, Anthropic, OpenAI, Google, Ollama
- **Validación de Keys** — Test call al guardar para verificar que funcionan
- **Cost Tracking** — Tokens + USD en tiempo real en el header
- **Multi-Agent Streaming** — Progreso por nodo del graph en tiempo real
- **Templates** — Aplica escenas predefinidas (studio lighting, landscape, etc.)
- **Skills** — Reutiliza recetas de modelado 3D
- **Galería** — Historial de screenshots con thumbnails y descarga
- **Notificaciones** — Toast animados para resultados y errores
- **Keyboard Shortcuts** — Atajos para acciones frecuentes
- **Supabase** — Logging de actividades, documentación técnica, gestión de tareas

## Keyboard Shortcuts

| Shortcut | Acción |
|----------|--------|
| `Ctrl+S` | Capturar screenshot |
| `Ctrl+V` | Verificar escena con IA |
| `Ctrl+G` | Abrir galería de screenshots |
| `Ctrl+,` | Abrir settings |
| `Escape` | Cerrar modales |

## Supabase

Proyecto: `ydjlicfqbhtpluvuhahf` — Persistencia y auditoría.

| Tabla | Descripción |
|-------|-------------|
| `wp_actividades_log` | Registro de actividades (auditoría, costos LLM, depuración) |
| `wp_desarrollo_programacion` | Gestión de tareas de desarrollo |
| `wp_documentacion` | Documentación técnica del sistema |

Endpoints REST: `/api/actividades`, `/api/documentacion`, `/api/tareas`

Variables de entorno: `SUPABASE_URL`, `SUPABASE_ANON_KEY` (defaults en `supabase_client.py`).

## Arquitectura de Producción

```
                    ┌─────────────────────┐
                    │   Reverse Proxy     │
                    │  (Nginx/Cloudflare) │
                    │   HTTPS + WSS      │
                    └─────────┬───────────┘
                              │
                    ┌─────────▼───────────┐
                    │   FastAPI :8000     │
                    │  ┌───────────────┐  │
                    │  │ Static Files  │  │  ← frontend/dist/
                    │  │ REST API      │  │  ← /api/*
                    │  │ WebSocket     │  │  ← /ws/chat
                    │  │ Supabase Log  │  │  ← logging automático
                    │  └───────────────┘  │
                    └─────────┬───────────┘
                              │ TCP :9876
                    ┌─────────▼───────────┐
                    │   Blender Addon    │
                    │   (TCP Server)     │
                    └─────────────────────┘
```

- **WebSocket URL relativa**: `ws(s)://${host}/ws/chat` — funciona con HTTP y HTTPS
- **Screenshots comprimidos**: PNG→JPEG resize 960px quality 75 (~100-200KB vs ~2MB)
- **Un solo puerto** en producción (FastAPI sirve frontend + API + WS)

## Requisitos

- **Blender 4.0+ / 5.0+** con el addon TCP activo (puerto 9876)
- **Python 3.11+** con `blender-agent`, `supabase` y `Pillow` instalados
- **Node.js 18+** (solo para desarrollo del frontend)
- **API Key** de al menos un provider LLM (OpenRouter recomendado para acceso multi-modelo)

## Documentación

- [`ROADMAP.md`](./ROADMAP.md) — Fases 0-8 del proyecto con estado
- [`docs/ARQUITECTURA.md`](./docs/ARQUITECTURA.md) — Diagramas, protocolos, flujos, Supabase
- [`/docs`](http://localhost:8000/docs) — Swagger/OpenAPI auto-generada (cuando el backend está corriendo)
