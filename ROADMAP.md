# BlenderAgent Studio — Roadmap

> Interfaz web propia para modelado 3D con IA via MCP blender-agent.
> Inspirado en: Google Antigravity, Emergent.sh, MCP UI (Shopify), MCP Apps (Anthropic+OpenAI).

---

## Fase 0 — Investigación y Fundamentos
> **Estado: ✅ COMPLETADA**

- [x] Investigar MCP Apps Extension (SEP-1865, estándar oficial Anthropic+OpenAI)
- [x] Investigar MCP UI (Shopify) — intent system, adaptive styling, 3 delivery methods
- [x] Investigar Google Antigravity — Agent Manager, Artifacts, verify-by-artifact
- [x] Investigar Emergent.sh — Multi-Agent Orchestration, sub-agentes de testing
- [x] Investigar FastAPI + MCP Web Client (Ferry Djaja) — patrón backend puente
- [x] Investigar Open WebUI + mcpo proxy
- [x] Definir arquitectura: React + FastAPI + blender-agent (import directo)
- [x] Definir UX patterns: Chat+Canvas, Vision-in-the-Loop, BYOK, Intent System

---

## Fase 1 — Estructura del Proyecto + Backend API
> **Estado: ✅ COMPLETADA**

- [x] Crear estructura del proyecto (`blender-studio/`)
- [x] Backend FastAPI con endpoints REST para tools de blender-agent
- [x] WebSocket para chat en tiempo real con streaming
- [x] Integración directa con `blender-agent` (import, no duplicación)
- [x] Endpoint de screenshot (reutiliza socket síncrono probado)
- [x] Endpoint BYOK para API keys (Anthropic, OpenAI, Google, Ollama)
- [x] Endpoint de model selector (preferred + fallback)
- [x] README.md con arquitectura y setup

---

## Fase 2 — Frontend React MVP
> **Estado: ✅ COMPLETADA**

- [x] Inicializar proyecto React + Vite + TypeScript
- [x] Instalar TailwindCSS v3 + Lucide icons
- [x] Layout principal: Sidebar + Chat + Viewport + Tools
- [x] **Chat Panel** — Input, mensajes, streaming de respuestas, modo Directo/Multi-Agent
- [x] **Viewport Panel** — Screenshot auto-refresh, zoom in/out/reset, controles
- [x] **Tools Panel** — Crear objetos (7 primitivas), templates gallery
- [x] **Connection Status** — Indicador Blender + WebSocket conectado/desconectado
- [x] **Settings Modal** — API keys BYOK (4 providers), model selector (preferred + fallback)
- [x] WebSocket client con auto-reconnect para comunicación en tiempo real
- [x] Dark mode por defecto (paleta estilo Blender)
- [ ] Responsive design (pendiente refinamiento)

---

## Fase 3 — Vision-in-the-Loop
> **Estado: ✅ COMPLETADA**

- [x] Auto-screenshot después de cada acción del agente (directo + autónomo)
- [x] Envío de screenshot al LLM multimodal (Claude/GPT-4o/Gemini) para análisis
- [x] Ciclo de auto-corrección: screenshot → análisis → nuevo código → re-ejecutar
- [x] Mostrar en UI: VerificationBadge con passed/confidence/observations/issues
- [x] Botón "Verificar escena con IA" (ScanEye) en ViewportPanel
- [x] Endpoints REST: `/api/vision/verify`, `/api/vision/analyze`
- [x] WS messages: `verify`, `analyze` → `verification` response
- [x] Auto-detect del mejor modelo con visión según API keys configuradas
- [x] Módulo `backend/vision.py` con `verify_screenshot()` y `analyze_scene()`

---

## Fase 4 — Multi-Agent Streaming
> **Estado: ✅ COMPLETADA**

- [x] Integrar `BlenderAgentGraph` (Planner → Coder → Verifier) desde blender-agent
- [x] Streaming real via `graph._graph.astream()` con progreso por nodo
- [x] UI de progreso: mensajes por nodo con labels (👁️📋💻⚡🔍✅❌📝)
- [x] Mostrar código generado por el Coder en cada paso
- [x] Mostrar feedback del Verifier con screenshot post-execute
- [x] Modo directo con NL-to-code: lenguaje natural → LLM genera bpy → ejecuta
- [ ] Botón de cancelar tarea en progreso (pendiente)

---

## Fase 5 — Settings Avanzados + Cost Tracking
> **Estado: ✅ COMPLETADA**

- [x] Panel BYOK completo: Anthropic, OpenAI, Google, Ollama (local)
- [x] Validación de API keys (test call con `/api/settings/keys/validate`)
- [x] Model selector con dropdown (Claude Sonnet 4, GPT-4o, Gemini, Ollama)
- [x] Fallback chain configurable (preferred + fallback)
- [x] Cost tracking en tiempo real (tokens + USD en header)
- [x] Panel de costos en Settings (total, tokens, llamadas)
- [x] Cost tracking por tarea en modo autónomo (WS `cost` message)
- [x] Keys en memoria del servidor (no persisten en disco)

---

## Fase 6 — UX Avanzado
> **Estado: ✅ COMPLETADA**

- [x] Galería de screenshots con historial, thumbnails, navegación y descarga
- [x] Botón de galería en header con contador de screenshots
- [x] Keyboard shortcuts: `Ctrl+S` screenshot, `Ctrl+V` verify, `Ctrl+G` galería, `Ctrl+,` settings, `Esc` cerrar
- [x] Notificaciones toast animadas (success/error/warning/info) con auto-dismiss
- [x] Toast en resultados y errores del agente
- [ ] Undo/Redo visual (snapshots de la escena) — pendiente
- [ ] Drag & drop de archivos 3D para importar — pendiente
- [ ] Skills marketplace (crear, compartir, ejecutar) — pendiente

---

## Fase 7 — Producción + Docker
> **Estado: ✅ COMPLETADA**

- [x] Dockerfile multi-stage (Node build + Python runtime)
- [x] docker-compose.yml con variables de entorno para API keys
- [x] Servir frontend estático desde FastAPI en producción
- [x] Conexión a Blender via `host.docker.internal`
- [x] Documentación de API auto-generada (FastAPI OpenAPI/Swagger en `/docs`)
- [ ] Adoptar estándar MCP Apps (`ui://` resources) — futuro
- [ ] Autenticación de usuarios (Supabase Auth) — futuro
- [ ] CI/CD pipeline — futuro

---

## Fase 8 — Supabase + OpenRouter + Producción Escalable
> **Estado: ✅ COMPLETADA**

### Supabase (Persistencia + Logging)
- [x] Proyecto Supabase: `ydjlicfqbhtpluvuhahf`
- [x] Tabla `wp_actividades_log` — registro de actividades para auditoría y depuración
- [x] Tabla `wp_desarrollo_programacion` — gestión de tareas de desarrollo
- [x] Tabla `wp_documentacion` — documentación técnica del sistema
- [x] Módulo `backend/supabase_client.py` — cliente con funciones CRUD + MedirDuracion
- [x] Endpoints REST: `/api/actividades`, `/api/documentacion`, `/api/tareas`
- [x] Logging automático en WebSocket (connect, disconnect, chat, verify, analyze)
- [x] Logging de costos LLM en `_track_cost()` → wp_actividades_log
- [x] Documentación inicial insertada (arquitectura, tablas, protocolo WS)
- [x] Tareas pendientes registradas en wp_desarrollo_programacion
- [x] RLS habilitado con policies permisivas (sin auth aún)

### OpenRouter como provider LLM
- [x] Campo `openrouter` en `ApiKeysUpdate` y `_apply_api_keys()`
- [x] Variable de entorno `OPENROUTER_API_KEY` para litellm
- [x] Validación de key con `openrouter/google/gemini-2.0-flash-001`
- [x] 5 modelos OpenRouter en SettingsModal (Gemini, Claude, GPT-4o, GPT-4o Mini, Llama 3.3)
- [x] Coexiste con providers directos (Anthropic, OpenAI, Google, Ollama)

### WebSocket escalable para producción
- [x] URL relativa: `ws(s)://${window.location.host}/ws/chat` — funciona en dev y prod
- [x] Soporta HTTPS/WSS automáticamente (Nginx, Cloudflare, PaaS)
- [x] Proxy Vite solo para desarrollo, FastAPI sirve todo en producción
- [x] Compresión de screenshots: PNG (~2MB) → JPEG resize 960px quality 75 (~100-200KB)
- [x] Pillow para compresión de imágenes (fallback a original si no está)
- [x] Compatibilidad con reverse proxy (Nginx, Cloudflare, Railway, Fly.io)

### Compatibilidad Blender 5
- [x] `blender_manifest.toml` para sistema de extensiones de Blender 5
- [x] Probado con Blender 5.0.1

---

## Fase 9 — Coherencia Espacial v5 (Ground Truth)
> **Estado: ✅ COMPLETADA**

- [x] Inyectar `dimensions` (bounding box) en `get_scene_info` (Blender addon)
- [x] Pasar coordenadas y medidas reales al nodo Coder (`generate.py`)
- [x] Implementar Spatial CoT (Chain of Thought) en prompt del Coder
- [x] Verificación Híbrida: Verificador usa datos técnicos + visión (`verify.py`)
- [x] Documentación técnica en Supabase (`wp_documentacion`)

---

## Decisiones de Arquitectura

| Decisión | Elección | Razón |
|----------|---------|-------|
| Frontend framework | React + Vite + TypeScript | Ecosistema maduro, fast HMR, type safety |
| Styling | TailwindCSS v3 + Lucide icons | Componentes ligeros, dark mode nativo |
| Backend | FastAPI | Async nativo, WebSocket, integración Python directa |
| MCP Integration | Import directo de `blender-agent` | Sin duplicación, sin overhead stdio |
| 3D Preview | Screenshots JPEG comprimidos | PNG→JPEG resize con Pillow (~10x más pequeño) |
| Streaming | WebSocket + LangGraph astream | Bidireccional, progreso por nodo en tiempo real |
| WebSocket URL | Relativa (`ws(s)://host/ws/chat`) | Funciona en dev (proxy Vite) y prod (FastAPI) |
| API Keys | BYOK en memoria del servidor | Seguro, no persiste en disco, validación online |
| LLM Providers | Anthropic, OpenAI, OpenRouter, Google, Ollama | OpenRouter como proxy multi-modelo |
| Multi-Agent | LangGraph (blender-agent existente) | Ya implementado y probado |
| Vision | LLM multimodal analiza screenshots | Patrón Antigravity Artifacts |
| Cost Tracking | Por llamada LLM con rates por modelo | Transparencia de costos en tiempo real |
| Persistencia | Supabase (PostgreSQL) | Logging, docs, tareas — RLS habilitado |
| Producción | Docker multi-stage + static serving | Un solo contenedor, fácil deploy |
| Screenshots | Pillow resize + JPEG compress | Evita overflow en proxies, ~100-200KB vs ~2MB |

## Keyboard Shortcuts

| Shortcut | Acción |
|----------|--------|
| `Ctrl+S` | Capturar screenshot |
| `Ctrl+V` | Verificar escena con IA |
| `Ctrl+G` | Abrir galería de screenshots |
| `Ctrl+,` | Abrir settings |
| `Escape` | Cerrar modales |

## Referencias

- [MCP Apps Extension (SEP-1865)](https://github.com/modelcontextprotocol/ext-apps)
- [MCP UI (Shopify)](https://github.com/MCP-UI-Org/mcp-ui) — 4.4k stars
- [Google Antigravity](https://antigravity.google/) — Agent Manager + Artifacts
- [Emergent.sh](https://app.emergent.sh/) — Multi-Agent Orchestration
- [FastAPI MCP Web Client](https://djajafer.medium.com/building-a-model-context-protocol-mcp-web-client-with-fastapi-oauth-and-a-sleek-front-end-af31102039d1)
