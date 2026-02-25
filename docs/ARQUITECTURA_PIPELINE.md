# Arquitectura del Pipeline Multi-Agente Blender

## Visión General

Sistema de modelado 3D autónomo que usa un pipeline multi-agente (Planner → Coder → Execute → Verify) para generar modelos en Blender a partir de prompts en lenguaje natural. El pipeline se comunica con Blender vía addon TCP (puerto 9876) y con el frontend vía WebSocket.

```
Usuario (Frontend React)
    ↓ WebSocket /ws/chat
Backend FastAPI (backend/routers/websocket.py)
    ↓ LangGraph State Machine
Pipeline Multi-Agente (blender-agent/src/blender_agent/agent/)
    ↓ MCP TCP (localhost:9876)
Blender + Addon (blender-agent/src/addon/)
```

---

## Repositorios y Estructura

### blender-studio/ (Backend + Frontend)
```
backend/
├── main.py                     # FastAPI app, monta routers
├── routers/websocket.py        # WebSocket handler — orquesta pipeline, streaming, guardado BD
├── supabase_client.py          # Singleton Supabase — get_supabase(), helpers CRUD
├── helpers.py                  # Utilidades varias
└── routers/blender.py          # REST endpoints para status Blender

frontend/
├── src/                        # React + Vite + TailwindCSS
└── package.json
```

### blender-agent/ (Core del Pipeline)
```
src/blender_agent/
├── agent/
│   ├── graph.py                # LangGraph state machine — define nodos y edges
│   ├── state.py                # BlenderState TypedDict — estado compartido entre nodos
│   ├── prompts.py              # System prompts para Planner, Coder, Verifier
│   └── nodes/
│       ├── perceive.py         # Nodo: captura scene_state + screenshot de Blender
│       ├── plan.py             # Nodo: genera plan de N pasos con LLM
│       ├── generate.py         # Nodo: genera código bpy con LLM + técnicas dinámicas
│       ├── execute.py          # Nodo: envía código a Blender vía MCP, retry rollback
│       ├── verify.py           # Nodo: dual QA (técnico + artístico) con LLM + visión
│       └── report.py           # Nodo: genera resumen final
├── techniques/
│   ├── classifier.py           # Clasifica prompt → categoría/subcategorías
│   └── loader.py               # Carga técnicas de modelado desde Supabase
├── llm/
│   └── provider.py             # LLMProvider — abstracción multi-modelo (Claude, GPT-4o, Gemini)
├── mcp/
│   └── tool_client.py          # MCPToolClient — cliente TCP async para comunicar con addon Blender
├── config/
│   └── settings.py             # Settings Pydantic — configuración del agente
├── rules/                      # Reglas externalizadas (FASE 6)
└── logging.py                  # structlog configurado
```

---

## Flujo del Pipeline (LangGraph)

### Grafo de Estados (graph.py)

```
perceive → plan → plan_review → generate → execute → verify → decide_next
                                                                  ├─ next_step → advance → perceive (siguiente paso)
                                                                  ├─ retry    → generate (reintentar mismo paso)
                                                                  ├─ done     → advance → report → END
                                                                  └─ skip     → skip_failure → perceive (o report)
```

### Estado Compartido (state.py — BlenderState)

```python
class BlenderState(TypedDict, total=False):
    # Input
    prompt: str                          # Prompt del usuario
    mode: str                            # 'reactive', 'autonomous', 'batch'
    
    # Scene Context
    scene_state: dict                    # Objetos, materiales, luces de Blender
    screenshot_base64: str               # Screenshot del viewport
    
    # Planning
    plan: list[str]                      # Lista de descripciones de pasos
    current_step_index: int              # Índice del paso actual (0-based)
    retry_plan: list[str]               # Plan pre-armado para reintentar pasos fallidos
    plan_approved: bool                  # Aprobación del usuario (FASE 3)
    
    # Code Generation
    generated_code: str                  # Código bpy generado por el Coder
    code_history: list[str]             # Código de pasos anteriores (contexto compartido)
    blender_api_context: str            # Introspección real de Blender API
    
    # Execution
    execution_result: str
    execution_error: str
    pre_execution_objects: list[str]    # Nombres de objetos antes de ejecutar (para rollback)
    
    # Verification
    verification_result: str             # JSON con scores, issues, suggestions
    step_passed: bool
    vision_feedback: str                 # Feedback del verifier → se inyecta en retry del coder
    
    # Inter-Agent Dialogue
    refinement_history: list[dict]       # Historial Verifier↔Coder para retries
    
    # Control Flow
    retries: int                         # Contador de reintentos del paso actual
    completed_steps: list[StepResult]
    is_complete: bool
```

---

## Nodos del Pipeline (Detalle)

### 1. PERCEIVE (nodes/perceive.py)
- **Input**: prompt
- **Output**: scene_state, screenshot_base64
- **Lógica**: 
  - Conecta a Blender vía MCP
  - Ejecuta `get_scene_info()` → obtiene lista de objetos, materiales, luces
  - Ejecuta `take_screenshot()` → captura viewport como base64 PNG
  - En paso 1: limpia escena automáticamente (elimina objetos default)

### 2. PLAN (nodes/plan.py)
- **Input**: prompt, scene_state
- **Output**: plan (list[str])
- **Lógica**:
  - Si existe `retry_plan` → lo usa directamente (sin LLM)
  - LLM genera plan de 3-5 pasos consolidados
  - Estructura fija: Paso 1=Geometría, Paso 2=Materiales, Paso 3=Cámara/Render
  - System prompt: `PLANNER_SYSTEM_PROMPT` (prompts.py líneas 1-80)
- **Reglas del Planner**:
  - Paso 1 SIEMPRE es geometría completa
  - NO incluir "limpiar escena" (ya se limpia en perceive)
  - Para modelos orgánicos: instruir bmesh sculpting, overlap, proporciones exageradas
  - Máximo 3-5 pasos consolidados

### 3. PLAN_REVIEW (graph.py)
- **Input**: plan
- **Output**: plan_approved
- **Lógica**: Emite plan como artefacto al frontend vía WebSocket. El websocket.py pausa y espera aprobación del usuario (timeout 120s → auto-aprueba).

### 4. GENERATE (nodes/generate.py)
- **Input**: plan, current_step_index, scene_state, code_history, blender_api_context, retries, vision_feedback, refinement_history
- **Output**: generated_code
- **Lógica**:
  1. Obtiene `step_description` del plan actual
  2. **Inyección dinámica de técnicas** (desde Supabase):
     - `classifier.py` clasifica el prompt → categoría + subcategorías
     - `loader.py` carga técnicas de `wp_tecnicas_modelado` respetando token budget
     - Se inyecta como sección en el user message del coder
  3. Construye user_message con:
     - Contexto de escena (objetos actuales)
     - Código de pasos anteriores (`code_history`, últimos 5 bloques)
     - API introspection de Blender (inputs reales de Principled BSDF, modifiers, etc.)
     - Técnicas dinámicas de Supabase
     - Reglas externalizadas
     - Few-shot examples
     - Error context (en retries: código fallido + feedback del verifier)
     - Inter-Agent Dialogue (historial Verifier↔Coder)
  4. LLM genera código bpy
  5. **Sanitizador** (post-generación):
     - En pasos con `step_index > 0`: comenta líneas destructivas
     - Bloquea: `bpy.ops.object.delete`, `select_all(SELECT)`, `objects.remove` en bulk

### 5. EXECUTE (nodes/execute.py)
- **Input**: generated_code, retries, pre_execution_objects
- **Output**: execution_result, execution_error, screenshot_base64, scene_state, pre_execution_objects
- **Lógica**:
  1. **Retry Rollback** (si `retries > 0`):
     - Lee `pre_execution_objects` (snapshot de objetos antes del intento anterior)
     - Elimina todos los objetos que NO estaban en el snapshot (los `.001` duplicados)
     - Esto previene acumulación de objetos duplicados en retries
  2. **Snapshot pre-ejecución**: guarda nombres de objetos actuales → `pre_execution_objects`
  3. Envía código a Blender vía `mcp.execute_python(code)`
  4. Fuerza viewport Material Preview para screenshots precisos
  5. Captura screenshot si vision está habilitada
  6. Actualiza scene_state con `mcp.get_scene_info()`

### 6. VERIFY (nodes/verify.py)
- **Input**: execution_result, execution_error, scene_state, screenshot_base64, step_desc
- **Output**: verification_result (JSON), step_passed, retries, vision_feedback, refinement_history
- **Lógica** (Dual QA — Technical + Artistic):
  1. **Error de ejecución** → falla inmediato, retry con error context
  2. **Scene state check** → verifica objetos existen, nombres correctos
  3. **Max retries alcanzado** → marca como FAILED, route a skip
  4. **Dual QA paralelo**:
     - **Technical QA** (sin visión): verifica conteo objetos, naming, spatial coherence
     - **Artistic QA** (con screenshot): verifica resemblance, proporciones, materiales
  5. AMBOS deben pasar para que el paso sea exitoso
  6. Si falla: construye `vision_feedback` con issues + suggestions → se inyecta en retry
  7. **Inter-Agent Dialogue**: acumula mensajes Verifier en `refinement_history`
- **Max retries**: 
  - Structural: 1
  - Visual: 3
  - Global: `settings.max_retries_per_step` = 3

### 7. DECIDE_NEXT (graph.py — conditional edge)
- **Lógica**:
  - `step_passed=True` + último paso → "done"
  - `step_passed=True` + más pasos → "next_step"
  - `step_passed=False` + `retries < max` → "retry"
  - `step_passed=False` + `retries >= max` → "skip"

### 8. ADVANCE (graph.py)
- Incrementa `current_step_index`
- Acumula código en `code_history`
- Resetea retries, errors, refinement_history

### 9. SKIP_FAILURE (graph.py)
- Registra paso fallido en `completed_steps`
- Incrementa `current_step_index`
- Continúa al siguiente paso (no mata el pipeline)

---

## Inyección Dinámica de Técnicas

### Flujo
```
Prompt usuario → classifier.py → categoría + subcategorías
                                        ↓
                    loader.py → query Supabase wp_tecnicas_modelado
                                        ↓
                    Técnicas relevantes (respetando token budget)
                                        ↓
                    generate.py → inyecta en user_message del Coder
```

### Tabla Supabase: wp_tecnicas_modelado
```sql
- id: SERIAL PRIMARY KEY
- categoria: TEXT           -- 'universal', 'organico', 'arquitectura', 'vehiculos', 'muebles'
- subcategoria: TEXT        -- 'cara', 'materiales', 'estructura', etc.
- contenido: TEXT           -- Instrucciones técnicas de modelado (bpy code patterns)
- prioridad: INT            -- 1=más importante
- estimacion_tokens: INT    -- Estimación de tokens para budget
- veces_usado: INT          -- Counter de uso
- promedio_calidad: FLOAT   -- Score promedio de calidad cuando se usa
```

### Clasificador (classifier.py)
- Heurística por keywords (no usa LLM — instantáneo)
- Categorías: universal, organico, arquitectura, vehiculos, muebles
- Subcategorías por categoría (ej: organico → cara, materiales, cuerpo)
- Umbral: 1 keyword match para subcategoría
- Output: `PromptClassification(categoria, subcategorias, confianza)`

### Loader (loader.py)
- Consulta Supabase con 2 queries simples:
  1. Técnicas universales (`categoria='universal'`)
  2. Técnicas de la categoría detectada (filtradas por subcategorías si hay)
- Respeta token budget (default 2000 tokens)
- Ordena por prioridad
- Reutiliza singleton Supabase client del backend

---

## Prompts del Sistema (prompts.py)

### PLANNER_SYSTEM_PROMPT
- Rol: descomponer prompt en 3-5 pasos consolidados
- Reglas: paso 1=geometría completa, NO limpiar escena, orgánicos con bmesh
- Output: lista numerada de descripciones detalladas

### CODER_SYSTEM_PROMPT
- Rol: generar código bpy válido para UN paso
- Reglas clave:
  - NUNCA usar Edit Mode (usar bmesh standalone)
  - NUNCA delete/remove objetos (escena gestionada automáticamente)
  - Nombrar objetos descriptivamente
  - Usar `safe_set()` para inputs de nodos shader
  - Referenciar objetos por nombre del code_history
- Recibe: scene context, API introspection, técnicas dinámicas, code_history, error context

### VERIFIER_TECHNICAL_PROMPT
- Rol: verificar correctitud técnica (scene data only)
- Evalúa: conteo objetos, naming, spatial coherence, completeness

### VERIFIER_ARTISTIC_PROMPT
- Rol: verificar calidad visual (screenshot)
- Evalúa: resemblance, proporciones, materiales, composición

---

## WebSocket Handler (websocket.py)

### Flujo Principal
```
1. Recibe mensaje usuario → crea sesión chat + ejecución pipeline
2. Inicializa BlenderState con prompt, scene_state, plan_approval_event
3. Ejecuta graph.astream(stream_mode="updates")
4. Para cada nodo completado:
   - plan      → envía plan al frontend, espera aprobación
   - generate  → envía código al frontend, guarda en chat
   - execute   → envía status, captura screenshot
   - verify    → envía resultado verificación
   - advance   → guarda paso en wp_pipeline_pasos
   - skip      → registra paso fallido, guarda en BD
   - report    → envía resumen final
5. Al terminar: actualiza ejecución pipeline con estado final
```

### Retry de Pasos Fallidos
- El frontend puede enviar "reintenta los pasos fallidos"
- El websocket construye un `retry_plan` con las descripciones de los pasos fallidos
- Se ejecuta nuevo pipeline con `retry_plan` (sin pasar por planner LLM)

---

## Modelo de Datos (Supabase)

### wp_pipeline_ejecuciones
```
id, prompt, estado (en_progreso/completado/cancelado/error),
modelo_planner, modelo_coder, modelo_verifier,
total_pasos, pasos_exitosos, pasos_fallidos,
tokens_totales, costo_total_usd,
fecha_inicio, fecha_fin
```

### wp_pipeline_pasos
```
id, ejecucion_id, numero_paso, descripcion,
codigo_generado, resultado_ejecucion, error_ejecucion,
verificacion (JSONB), paso_exitoso, reintentos,
tokens_usados, costo_usd, duracion_ms,
screenshot_url, fecha_inicio, fecha_fin
```

### wp_mensajes_chat
```
id, sesion_id, rol (user/agent/system), contenido, codigo,
nodo, estado_paso, numero_paso, metadata, fecha_creacion
```

### wp_tecnicas_modelado
```
id, categoria, subcategoria, contenido, prioridad,
estimacion_tokens, veces_usado, promedio_calidad
```

### wp_actividades_log
```
Tabla de logging para auditoría de todas las operaciones.
```

---

## Bugs Conocidos y Fixes Aplicados (Feb 2026)

### Fix 1: Retry Rollback (execute.py)
- **Bug**: Retries acumulaban objetos `.001` duplicados → verifier siempre fallaba → skip → cascada
- **Fix**: Antes de cada retry, elimina objetos creados en intento anterior usando `pre_execution_objects`

### Fix 2: Subcategoría Umbral (classifier.py)
- **Bug**: Umbral=2 keywords no matcheaba subcategorías con prompts cortos
- **Fix**: Umbral bajado a 1

### Fix 3: Planner "Limpiar Escena" (prompts.py)
- **Bug**: Planner instruía "limpiar escena" → coder usaba delete → conflicto con sanitizador
- **Fix**: Planner prompt dice "scene is ALREADY cleaned — do NOT include clean/delete"

### Fix 4: Coder Delete Prohibido (prompts.py)
- **Bug**: Coder generaba `bpy.ops.object.delete` en pasos que no debería
- **Fix**: Regla explícita FORBIDDEN para delete/select_all+delete/bulk remove

### Fix 5: Sanitizador + Logging (generate.py)
- **Bug**: Logging silencioso impedía diagnosticar fallos
- **Fix**: `sanitizer_check` log con step_index, `techniques_injection_failed` como warning

---

## Configuración

### Variables de Entorno (backend/.env)
```
SUPABASE_URL=https://ydjlicfqbhtpluvuhahf.supabase.co
SUPABASE_ANON_KEY=...
ANTHROPIC_API_KEY=...          # Para Claude (planner, coder, verifier)
OPENAI_API_KEY=...             # Opcional — GPT-4o para coder
GOOGLE_API_KEY=...             # Opcional — Gemini para verifier vision
```

### Settings (config/settings.py)
```python
max_retries_per_step: int = 3
max_steps_per_task: int = 25
enable_vision_verification: bool = True
mcp_tcp_port: int = 9876       # Puerto del addon Blender
```

### Selección de Modelos (websocket.py)
```
Planner:  Claude Opus 4.6 (default) — bueno en razonamiento
Coder:    GPT-4o (si OPENAI_API_KEY) → fallback Claude
Verifier: Gemini (si GOOGLE_API_KEY, visión) → fallback Claude
```
