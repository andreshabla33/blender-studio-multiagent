"""Router WebSocket para chat con el agente (/ws/chat)."""

from __future__ import annotations

import asyncio
import json

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from helpers import get_client, apply_api_keys, build_litellm_auth_kwargs, track_cost
from screenshot import take_and_cache
import state

try:
    from supabase_client import (
        log_actividad,
        crear_sesion_chat,
        guardar_mensaje_chat,
        actualizar_sesion_chat,
        crear_ejecucion_pipeline,
        actualizar_ejecucion_pipeline,
        guardar_paso_pipeline,
    )
except ImportError:
    def log_actividad(*a, **kw): return False
    def crear_sesion_chat(*a, **kw): return None
    def guardar_mensaje_chat(*a, **kw): return None
    def actualizar_sesion_chat(*a, **kw): return False
    def crear_ejecucion_pipeline(*a, **kw): return None
    def actualizar_ejecucion_pipeline(*a, **kw): return False
    def guardar_paso_pipeline(*a, **kw): return None

router = APIRouter(tags=["websocket"])


@router.websocket("/ws/chat")
async def websocket_chat(ws: WebSocket):
    """WebSocket para chat con el agente.

    Mensajes del cliente:
        {"type": "chat", "message": "...", "mode": "direct|autonomous"}
        {"type": "screenshot"}
        {"type": "verify", "description": "..."}
        {"type": "analyze", "question": "..."}
        {"type": "ping"}

    Mensajes del servidor:
        {"type": "pong"}
        {"type": "status", "message": "..."}
        {"type": "step", "step": N, "node": "...", "description": "...", "code": "..."}
        {"type": "verification", "data": {...}}
        {"type": "screenshot_ready", "ts": float}
        {"type": "result", "data": {...}}
        {"type": "cost", "data": {...}}
        {"type": "error", "message": "..."}
    """
    await ws.accept()
    print(f"[WS] Conexión aceptada desde {ws.client}")
    log_actividad(origen="ws", tipo="info", accion="WebSocket conectado")

    pipeline_task: asyncio.Task | None = None
    sesion_id: int | None = None

    try:
        while True:
            raw = await ws.receive_text()
            msg = json.loads(raw)
            msg_type = msg.get("type", "")

            if msg_type == "ping":
                await ws.send_json({"type": "pong"})

            elif msg_type == "screenshot":
                image_b64 = await take_and_cache()
                if image_b64:
                    await ws.send_json({"type": "screenshot_ready", "ts": state.last_screenshot["ts"]})
                else:
                    await ws.send_json({"type": "error", "message": "No se pudo capturar screenshot"})

            elif msg_type == "verify":
                from vision import verify_screenshot
                apply_api_keys()
                image_b64 = await take_and_cache()
                if image_b64:
                    await ws.send_json({"type": "screenshot_ready", "ts": state.last_screenshot["ts"]})
                    result = await verify_screenshot(
                        screenshot_base64=image_b64,
                        step_description=msg.get("description", "Verificar escena"),
                    )
                    await ws.send_json({"type": "verification", "data": result})
                    log_actividad(
                        origen="vision", tipo="accion", accion="Verificación visual",
                        detalle={"passed": result.get("passed"), "confidence": result.get("confidence")},
                    )
                else:
                    await ws.send_json({"type": "error", "message": "No se pudo capturar screenshot"})

            elif msg_type == "analyze":
                from vision import analyze_scene
                apply_api_keys()
                image_b64 = await take_and_cache()
                if image_b64:
                    await ws.send_json({"type": "screenshot_ready", "ts": state.last_screenshot["ts"]})
                    answer = await analyze_scene(
                        screenshot_base64=image_b64,
                        question=msg.get("question", "¿Qué hay en la escena?"),
                    )
                    await ws.send_json({"type": "result", "data": {"answer": answer}})
                    log_actividad(
                        origen="vision", tipo="accion", accion="Análisis de escena",
                        detalle={"question": msg.get("question", "")[:200]},
                    )

            elif msg_type == "approve_plan":
                # User approved the plan — release the pipeline gate
                state.plan_approved_by_user = True
                state.plan_edited_by_user = None
                if state.plan_approval_event:
                    state.plan_approval_event.set()

            elif msg_type == "edit_plan":
                # User edited the plan — store edited text and release gate
                state.plan_approved_by_user = True
                state.plan_edited_by_user = msg.get("plan_text", None)
                if state.plan_approval_event:
                    state.plan_approval_event.set()

            elif msg_type == "cancel":
                state.pipeline_cancel_requested = True
                if state.plan_approval_event:
                    state.plan_approval_event.set()  # Unblock if waiting for plan approval
                if pipeline_task and not pipeline_task.done():
                    await ws.send_json({"type": "status", "message": "🛑 Cancelando pipeline..."})
                else:
                    await ws.send_json({"type": "status", "message": "No hay pipeline en ejecución."})

            elif msg_type == "load_session":
                loaded_id = msg.get("session_id")
                if loaded_id:
                    sesion_id = int(loaded_id)
                    await ws.send_json({"type": "session_loaded", "session_id": sesion_id})
                else:
                    await ws.send_json({"type": "error", "message": "session_id requerido"})

            elif msg_type == "new_session":
                sesion_id = None
                await ws.send_json({"type": "session_cleared"})

            elif msg_type == "chat":
                user_message = msg.get("message", "")
                mode = msg.get("mode", "direct")
                log_actividad(
                    origen="ws", tipo="accion", accion=f"Chat ({mode})",
                    detalle={"message": user_message[:200], "mode": mode},
                )

                # Resumir sesión existente si el cliente la envió
                client_session = msg.get("session_id")
                if client_session:
                    sesion_id = int(client_session)

                # Crear sesión de chat si es la primera vez
                if sesion_id is None:
                    sesion_id = crear_sesion_chat(
                        titulo=user_message[:80],
                        modelo_llm=state.preferred_model,
                    )
                    # Notificar al frontend el nuevo session_id
                    await ws.send_json({"type": "session_created", "session_id": sesion_id})

                # Guardar mensaje del usuario
                guardar_mensaje_chat(
                    sesion_id=sesion_id or 0,
                    rol="user",
                    contenido=user_message,
                )

                if mode == "autonomous":
                    # Detect retry request
                    is_retry = _is_retry_request(user_message) and len(state.last_failed_steps) > 0

                    async def _safe_pipeline(ws_ref, msg, sid, retry=False):
                        try:
                            if retry:
                                await _handle_retry_failed(ws_ref, sesion_id=sid)
                            else:
                                await _handle_autonomous_chat(ws_ref, msg, sesion_id=sid)
                        except Exception as exc:
                            print(f"[PIPELINE] ❌ Error no manejado: {exc}")
                            try:
                                await ws_ref.send_json({"type": "error", "message": f"Error en pipeline: {exc}"})
                            except Exception:
                                pass
                    pipeline_task = asyncio.create_task(
                        _safe_pipeline(ws, user_message, sesion_id, retry=is_retry)
                    )
                else:
                    await _handle_direct_chat(ws, user_message)

            else:
                await ws.send_json({"type": "error", "message": f"Tipo desconocido: {msg_type}"})

    except WebSocketDisconnect:
        if pipeline_task and not pipeline_task.done():
            state.pipeline_cancel_requested = True
            pipeline_task.cancel()
        log_actividad(origen="ws", tipo="info", accion="WebSocket desconectado")
    except Exception as e:
        try:
            await ws.send_json({"type": "error", "message": str(e)})
        except Exception:
            pass


async def _handle_direct_chat(ws: WebSocket, message: str):
    """Maneja chat directo — ejecuta código en Blender via MCP + vision verify."""
    await ws.send_json({"type": "status", "message": "Ejecutando en Blender..."})

    client = get_client()
    try:
        if any(kw in message for kw in ["bpy.", "import ", "def ", "for ", "=", "("]):
            result = await client.execute_python(message)
            await ws.send_json({"type": "result", "data": result})
        else:
            code = await _natural_language_to_code(message)
            if code:
                await ws.send_json({"type": "step", "step": 1, "node": "coder", "description": "Código generado", "code": code, "status": "running"})
                result = await client.execute_python(code)
                await ws.send_json({"type": "result", "data": result})
            else:
                await ws.send_json({"type": "error", "message": "No se pudo generar código. Configura una API key."})
                return

        # Auto-screenshot + vision verify
        image_b64 = await take_and_cache()
        if image_b64:
            await ws.send_json({"type": "screenshot_ready", "ts": state.last_screenshot["ts"]})

            cloud_keys = [
                state.api_keys.get("anthropic"),
                state.api_keys.get("openai"),
                state.api_keys.get("google"),
                state.api_keys.get("openrouter")
            ]
            if any(cloud_keys):
                from vision import verify_screenshot
                apply_api_keys()
                verification = await verify_screenshot(
                    screenshot_base64=image_b64,
                    step_description=message,
                )
                await ws.send_json({"type": "verification", "data": verification})

    except Exception as e:
        await ws.send_json({"type": "error", "message": str(e)})


async def _natural_language_to_code(prompt: str) -> str:
    """Convierte lenguaje natural a código bpy usando LLM."""
    apply_api_keys()

    try:
        import litellm as _litellm

        model = state.preferred_model
        auth_kwargs = build_litellm_auth_kwargs(model)
        response = await _litellm.acompletion(
            model=model,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "Eres un experto en Blender Python (bpy). "
                        "Genera SOLO código Python válido para Blender. "
                        "No incluyas explicaciones, solo código. "
                        "No incluyas ```python ni ```. Solo código puro. "
                        "bpy ya está importado."
                    ),
                },
                {"role": "user", "content": prompt},
            ],
            temperature=0.2,
            max_tokens=2048,
            **auth_kwargs,
        )

        code = response.choices[0].message.content or ""
        if code.startswith("```"):
            code = code.split("\n", 1)[1] if "\n" in code else code[3:]
            code = code.rsplit("```", 1)[0]

        if response.usage:
            track_cost(model, response.usage.prompt_tokens, response.usage.completion_tokens)

        return code.strip()
    except Exception:
        return ""


async def _handle_autonomous_chat(ws: WebSocket, prompt: str, sesion_id: int | None = None):
    """Maneja chat autónomo — usa BlenderAgentGraph con streaming paso a paso.

    Usa LangGraph astream para emitir progreso en tiempo real:
    plan → código → ejecución → screenshot → verificación → siguiente paso.
    """
    import time as _time
    from datetime import datetime, timezone

    if not any(state.api_keys.values()):
        await ws.send_json({
            "type": "error",
            "message": "Configura al menos una API key en Settings para usar el modo autónomo.",
        })
        return

    apply_api_keys()

    # Propagar API keys y modelo al Settings del agente (compartido in-process)
    # IMPORTANTE: Cada rol necesita un modelo óptimo:
    #   - Planner: reasoning (Claude/GPT-4o) — descomponer tareas
    #   - Coder: code generation (GPT-4o preferido) — generar bpy code
    #   - Verifier: vision model (Gemini Flash) — DEBE tener visión para screenshots
    try:
        from blender_agent.config.settings import get_settings
        settings = get_settings()
        settings.openrouter_api_key = (state.api_keys.get("openrouter") or "").strip()
        settings.anthropic_api_key = (state.api_keys.get("anthropic") or "").strip()
        settings.openai_api_key = (state.api_keys.get("openai") or "").strip()
        settings.google_api_key = (state.api_keys.get("google") or "").strip()

        # Planner: user's preferred model (good at reasoning)
        settings.planner_model = state.preferred_model

        # Coder: prefer GPT-4o for code gen, fallback to preferred
        if settings.openai_api_key:
            settings.coder_model = "gpt-4o"
        elif settings.openrouter_api_key:
            settings.coder_model = "openrouter/openai/gpt-4o"
        else:
            settings.coder_model = state.preferred_model

        # Verifier: MUST be a vision model — Gemini Flash is best (free, fast, vision)
        if settings.google_api_key:
            settings.verifier_model = "gemini/gemini-2.0-flash"
        elif settings.openai_api_key:
            settings.verifier_model = "gpt-4o"  # GPT-4o has vision
        elif settings.openrouter_api_key:
            settings.verifier_model = "openrouter/google/gemini-2.0-flash-exp:free"
        else:
            settings.verifier_model = state.preferred_model  # last resort

        print(f"[Pipeline] Modelos: planner={settings.planner_model}, coder={settings.coder_model}, verifier={settings.verifier_model}")
    except Exception:
        pass

    await ws.send_json({"type": "status", "message": "🤖 Iniciando pipeline multi-agente..."})
    guardar_mensaje_chat(sesion_id=sesion_id or 0, rol="system", contenido="Iniciando pipeline multi-agente...")
    state.pipeline_cancel_requested = False
    state.last_failed_steps = []
    pipeline_start = _time.time()

    ejecucion_id = crear_ejecucion_pipeline(
        prompt=prompt,
        sesion_id=sesion_id,
        modelo_planner=state.preferred_model,
        modelo_coder=state.preferred_model,
        modelo_verifier=state.preferred_model,
    )

    try:
        from blender_agent.agent.graph import BlenderAgentGraph

        graph = BlenderAgentGraph()
        initial_state = {
            "prompt": prompt,
            "mode": "autonomous",
            "scene_state": {},
            "screenshot_base64": "",
            "plan": [],
            "current_step_index": 0,
            "generated_code": "",
            "code_history": [],
            "rag_context": "",
            "polyhaven_assets": [],
            "matched_skills": [],
            "available_templates": [],
            "available_skills": [],
            "execution_result": "",
            "execution_error": "",
            "verification_result": "",
            "step_passed": False,
            "vision_feedback": "",
            "refinement_history": [],
            "plan_approved": False,
            "retries": 0,
            "completed_steps": [],
            "is_complete": False,
            "final_summary": "",
            "total_tokens_used": 0,
            "total_cost_usd": 0.0,
        }

        # Estado local para tracking entre nodos
        current_plan: list[str] = []
        current_step = 0
        step_start = _time.time()
        last_code = ""
        last_verification: dict | None = None
        accumulated_tokens = 0
        accumulated_cost = 0.0
        cancelled = False

        async for event in graph._graph.astream(initial_state, stream_mode="updates"):
            if state.pipeline_cancel_requested:
                await ws.send_json({"type": "status", "message": "� Pipeline cancelado por el usuario."})
                guardar_mensaje_chat(sesion_id=sesion_id or 0, rol="system", contenido="Pipeline cancelado por el usuario.")
                cancelled = True
                break

            for node_name, node_output in event.items():
                if node_name == "__start__" or not node_output:
                    continue

                # Actualizar trackers locales
                if "plan" in node_output:
                    current_plan = node_output["plan"]
                if "current_step_index" in node_output:
                    current_step = node_output["current_step_index"]
                if "total_tokens_used" in node_output:
                    accumulated_tokens = node_output["total_tokens_used"]
                if "total_cost_usd" in node_output:
                    accumulated_cost = node_output["total_cost_usd"]

                # ── PERCEIVE ──
                if node_name == "perceive":
                    step_label = f" (paso {current_step + 1}/{len(current_plan)})" if current_plan else ""
                    await ws.send_json({"type": "status", "message": f"📸 Percibiendo escena...{step_label}"})
                    step_start = _time.time()

                # ── PLAN ──
                elif node_name == "plan":
                    plan = node_output.get("plan", [])
                    await ws.send_json({"type": "status", "message": f"📋 Plan generado: {len(plan)} pasos"})
                    
                    # Actualizar total de pasos en Supabase
                    if ejecucion_id:
                        actualizar_ejecucion_pipeline(ejecucion_id, total_pasos=len(plan))
                        
                    for i, desc in enumerate(plan):
                        await ws.send_json({
                            "type": "step", "step": i + 1, "node": "planner",
                            "description": desc, "status": "pending",
                        })
                    guardar_mensaje_chat(
                        sesion_id=sesion_id or 0, rol="agent",
                        contenido=f"Plan: {len(plan)} pasos\n" + "\n".join(f"{i+1}. {d}" for i, d in enumerate(plan)),
                        nodo="planner", estado_paso="done",
                    )

                # ── PLAN_REVIEW (FASE 3: Artifact-First Review) ──
                elif node_name == "plan_review":
                    # Only pause for approval on the FIRST pass (step 0)
                    # Subsequent steps auto-approve (plan_review runs every loop)
                    if current_step == 0:
                        state.plan_approval_event = asyncio.Event()
                        state.plan_approved_by_user = False
                        state.plan_edited_by_user = None

                        await ws.send_json({
                            "type": "plan_review",
                            "plan": current_plan,
                            "message": f"📋 Plan generado ({len(current_plan)} pasos). Revisa y aprueba para continuar.",
                            "awaiting_approval": True,
                        })

                        # Wait for user to approve/edit (timeout 120s)
                        try:
                            await asyncio.wait_for(state.plan_approval_event.wait(), timeout=120.0)
                        except asyncio.TimeoutError:
                            await ws.send_json({"type": "status", "message": "⏰ Timeout esperando aprobación. Ejecutando plan automáticamente..."})

                        if state.pipeline_cancel_requested:
                            break

                        await ws.send_json({
                            "type": "status",
                            "message": "✅ Plan aprobado. Ejecutando pasos...",
                        })
                        state.plan_approval_event = None

                # ── GENERATE ──
                elif node_name == "generate":
                    code = node_output.get("generated_code", "")
                    last_code = code
                    step_desc = current_plan[current_step] if current_step < len(current_plan) else "..."
                    await ws.send_json({
                        "type": "step", "step": current_step + 1, "node": "coder",
                        "description": step_desc, "code": code, "status": "running",
                    })
                    guardar_mensaje_chat(
                        sesion_id=sesion_id or 0, rol="agent",
                        contenido=step_desc, codigo=code,
                        nodo="coder", numero_paso=current_step + 1, estado_paso="running",
                    )

                # ── EXECUTE ──
                elif node_name == "execute":
                    error = node_output.get("execution_error", "")
                    if error:
                        await ws.send_json({"type": "status", "message": f"⚠️ Error de ejecución: {error[:200]}"})
                    else:
                        await ws.send_json({"type": "status", "message": "⚡ Código ejecutado en Blender"})

                    # Screenshot después de ejecución
                    try:
                        image_b64 = await take_and_cache()
                        if image_b64:
                            await ws.send_json({"type": "screenshot_ready", "ts": state.last_screenshot["ts"]})
                    except Exception:
                        pass

                # ── VERIFY ──
                elif node_name == "verify":
                    passed = node_output.get("step_passed", False)
                    verification_raw = node_output.get("verification_result", "")
                    
                    # Parsear verificación para guardado técnico
                    try:
                        last_verification = json.loads(verification_raw) if verification_raw else None
                    except Exception:
                        last_verification = {"raw": verification_raw}
                        
                    retries = node_output.get("retries", 0)
                    feedback = node_output.get("vision_feedback", "")
                    emoji = "✅" if passed else ("🔄" if retries > 0 else "❌")
                    await ws.send_json({
                        "type": "step", "step": current_step + 1, "node": "verifier",
                        "description": f"{emoji} Verificación ({int(node_output.get('step_passed', False) and 100 or 0)}%): {verification_raw[:200]}",
                        "status": "done" if passed else "running",
                    })
                    if not passed and feedback:
                        await ws.send_json({"type": "status", "message": f"🔧 Autocorrigiendo: {feedback[:150]}"})

                # ── ADVANCE (paso exitoso) ──
                elif node_name == "advance":
                    completed = node_output.get("completed_steps", [])
                    new_step = node_output.get("current_step_index", current_step + 1)
                    last = completed[-1] if completed else {}
                    success = last.get("success", True)
                    step_dur = int((_time.time() - step_start) * 1000)

                    await ws.send_json({
                        "type": "step", "step": current_step + 1, "node": "advance",
                        "description": f"{'✅' if success else '❌'} Paso {current_step + 1} completado",
                        "status": "done" if success else "error",
                    })
                    guardar_mensaje_chat(
                        sesion_id=sesion_id or 0, rol="agent",
                        contenido=f"{'✅' if success else '❌'} Paso {current_step + 1} completado",
                        nodo="advance", numero_paso=current_step + 1, estado_paso="done" if success else "error",
                    )
                    if ejecucion_id:
                        guardar_paso_pipeline(
                            ejecucion_id=ejecucion_id,
                            numero_paso=current_step + 1,
                            descripcion=current_plan[current_step] if current_step < len(current_plan) else "",
                            codigo_generado=last_code,
                            resultado_ejecucion=last.get("execution_result", ""),
                            verificacion=last_verification,
                            paso_exitoso=success,
                            duracion_ms=step_dur,
                        )
                    current_step = new_step
                    step_start = _time.time()

                # ── SKIP_FAILURE (paso fallido, saltando) ──
                elif node_name == "skip_failure":
                    new_step = node_output.get("current_step_index", current_step + 1)
                    step_dur = int((_time.time() - step_start) * 1000)
                    failed_desc = current_plan[current_step] if current_step < len(current_plan) else ""
                    await ws.send_json({
                        "type": "step", "step": current_step + 1, "node": "skip",
                        "description": f"❌ Paso {current_step + 1} falló — saltando",
                        "status": "error",
                    })
                    guardar_mensaje_chat(
                        sesion_id=sesion_id or 0, rol="agent",
                        contenido=f"❌ Paso {current_step + 1} falló — saltando al siguiente",
                        nodo="skip", numero_paso=current_step + 1, estado_paso="error",
                    )
                    # Track failed step for retry
                    state.last_failed_steps.append({
                        "step_number": current_step + 1,
                        "description": failed_desc,
                        "error": node_output.get("execution_error", "Max retries exceeded"),
                        "last_code": last_code,
                    })
                    if ejecucion_id:
                        guardar_paso_pipeline(
                            ejecucion_id=ejecucion_id,
                            numero_paso=current_step + 1,
                            descripcion=failed_desc,
                            codigo_generado=last_code,
                            error_ejecucion=node_output.get("execution_error", "Max retries exceeded"),
                            verificacion=last_verification,
                            paso_exitoso=False,
                            duracion_ms=step_dur,
                        )
                    current_step = new_step
                    step_start = _time.time()

                # ── REPORT (resumen final) ──
                elif node_name == "report":
                    summary = node_output.get("final_summary", "")
                    completed_steps = node_output.get("completed_steps") or []
                    total_dur = int((_time.time() - pipeline_start) * 1000)

                    await ws.send_json({
                        "type": "result",
                        "data": {
                            "summary": summary,
                            "steps_completed": sum(1 for s in completed_steps if s.get("success")),
                            "total_steps": len(current_plan),
                            "duration_ms": total_dur,
                        },
                    })
                    guardar_mensaje_chat(
                        sesion_id=sesion_id or 0, rol="agent",
                        contenido=summary, nodo="report", estado_paso="done",
                    )

                    # Screenshot final
                    try:
                        image_b64 = await take_and_cache()
                        if image_b64:
                            await ws.send_json({"type": "screenshot_ready", "ts": state.last_screenshot["ts"]})
                    except Exception:
                        pass

                    # Notify user about failed steps retry option
                    if state.last_failed_steps:
                        failed_count = len(state.last_failed_steps)
                        failed_names = ", ".join(
                            f"#{s['step_number']}" for s in state.last_failed_steps
                        )
                        retry_msg = (
                            f"⚠️ {failed_count} paso(s) fallaron ({failed_names}). "
                            f"Escribe \"reintenta los pasos fallidos\" para reintentar con contexto actualizado."
                        )
                        await ws.send_json({"type": "status", "message": retry_msg})
                        guardar_mensaje_chat(
                            sesion_id=sesion_id or 0, rol="system",
                            contenido=retry_msg,
                        )

        # Finalizar ejecución en Supabase
        total_dur = int((_time.time() - pipeline_start) * 1000)
        
        # Obtener métricas finales acumuladas del flujo de eventos
        # (En LangGraph, los nodos devuelven actualizaciones que se fusionan en el estado)
        tokens_final = 0
        try:
            # Buscamos en el último estado recibido si hay tokens_used
            # Nota: current_step_index y otros campos ya se extraen en el loop
            pass
        except Exception:
            pass

        if ejecucion_id:
            actualizar_ejecucion_pipeline(
                ejecucion_id,
                estado="cancelado" if cancelled else "completado",
                duracion_ms=total_dur,
                pasos_completados=current_step,
                tokens_usados=accumulated_tokens,
                costo_usd=round(accumulated_cost, 6),
                resumen=(f"Cancelado por usuario tras {current_step} pasos" if cancelled else "")[:500],
                fecha_fin=datetime.now(timezone.utc).isoformat(),
            )

    except Exception as e:
        if ejecucion_id:
            actualizar_ejecucion_pipeline(ejecucion_id, estado="fallido", resumen=str(e)[:500])
        guardar_mensaje_chat(
            sesion_id=sesion_id or 0, rol="system",
            contenido=f"❌ Error: {e}", estado_paso="error",
        )
        await ws.send_json({"type": "error", "message": str(e)})


# ── Retry keywords detection ─────────────────────────────────────────────
_RETRY_KEYWORDS = [
    "reintenta", "reintentar", "retry", "reintento",
    "pasos fallidos", "failed steps", "vuelve a intentar",
    "intenta de nuevo", "try again", "reitenta",
]


def _is_retry_request(message: str) -> bool:
    """Detect if the user message is asking to retry failed steps."""
    msg_lower = message.lower().strip()
    return any(kw in msg_lower for kw in _RETRY_KEYWORDS)


async def _handle_retry_failed(ws: WebSocket, sesion_id: int | None = None):
    """Retry only the failed steps from the last pipeline execution.

    Uses the stored failed step descriptions as a pre-set plan (retry_plan),
    bypassing the planner LLM. Gets fresh scene context via perceive node.
    """
    import time as _time
    from datetime import datetime, timezone

    failed_steps = list(state.last_failed_steps)
    if not failed_steps:
        await ws.send_json({"type": "status", "message": "No hay pasos fallidos para reintentar."})
        return

    apply_api_keys()

    # Propagate settings (same role-based model selection as handle_autonomous)
    try:
        from blender_agent.config.settings import get_settings
        agent_settings = get_settings()
        agent_settings.openrouter_api_key = (state.api_keys.get("openrouter") or "").strip()
        agent_settings.anthropic_api_key = (state.api_keys.get("anthropic") or "").strip()
        agent_settings.openai_api_key = (state.api_keys.get("openai") or "").strip()
        agent_settings.google_api_key = (state.api_keys.get("google") or "").strip()

        agent_settings.planner_model = state.preferred_model
        if agent_settings.openai_api_key:
            agent_settings.coder_model = "gpt-4o"
        elif agent_settings.openrouter_api_key:
            agent_settings.coder_model = "openrouter/openai/gpt-4o"
        else:
            agent_settings.coder_model = state.preferred_model
        if agent_settings.google_api_key:
            agent_settings.verifier_model = "gemini/gemini-2.0-flash"
        elif agent_settings.openai_api_key:
            agent_settings.verifier_model = "gpt-4o"
        elif agent_settings.openrouter_api_key:
            agent_settings.verifier_model = "openrouter/google/gemini-2.0-flash-exp:free"
        else:
            agent_settings.verifier_model = state.preferred_model
    except Exception:
        pass

    failed_descriptions = [s["description"] for s in failed_steps if s.get("description")]
    failed_nums = ", ".join(f"#{s['step_number']}" for s in failed_steps)

    await ws.send_json({
        "type": "status",
        "message": f"🔄 Reintentando {len(failed_descriptions)} paso(s) fallidos ({failed_nums}) con contexto actualizado...",
    })
    guardar_mensaje_chat(
        sesion_id=sesion_id or 0, rol="system",
        contenido=f"Reintentando {len(failed_descriptions)} paso(s) fallidos: {failed_nums}",
    )

    state.pipeline_cancel_requested = False
    state.last_failed_steps = []
    pipeline_start = _time.time()

    retry_prompt = f"Retry failed steps: {'; '.join(failed_descriptions)}"
    ejecucion_id = crear_ejecucion_pipeline(
        prompt=retry_prompt,
        sesion_id=sesion_id,
        modelo_planner=state.preferred_model,
        modelo_coder=state.preferred_model,
        modelo_verifier=state.preferred_model,
    )

    try:
        from blender_agent.agent.graph import BlenderAgentGraph

        graph = BlenderAgentGraph()
        initial_state = {
            "prompt": retry_prompt,
            "mode": "autonomous",
            "scene_state": {},
            "screenshot_base64": "",
            "plan": [],
            "current_step_index": 0,
            "retry_plan": failed_descriptions,
            "generated_code": "",
            "code_history": [],
            "rag_context": "",
            "blender_api_context": "",
            "polyhaven_assets": [],
            "matched_skills": [],
            "available_templates": [],
            "available_skills": [],
            "execution_result": "",
            "execution_error": "",
            "verification_result": "",
            "step_passed": False,
            "vision_feedback": "",
            "refinement_history": [],
            "plan_approved": False,
            "retries": 0,
            "completed_steps": [],
            "is_complete": False,
            "final_summary": "",
            "total_tokens_used": 0,
            "total_cost_usd": 0.0,
        }

        current_plan: list[str] = []
        current_step = 0
        step_start = _time.time()
        last_code = ""
        cancelled = False

        async for event in graph._graph.astream(initial_state, stream_mode="updates"):
            if state.pipeline_cancel_requested:
                await ws.send_json({"type": "status", "message": "🛑 Retry cancelado por el usuario."})
                cancelled = True
                break

            for node_name, node_output in event.items():
                if node_name == "__start__" or not node_output:
                    continue

                if "plan" in node_output:
                    current_plan = node_output["plan"]
                if "current_step_index" in node_output:
                    current_step = node_output["current_step_index"]

                if node_name == "perceive":
                    step_label = f" (paso {current_step + 1}/{len(current_plan)})" if current_plan else ""
                    await ws.send_json({"type": "status", "message": f"📸 Percibiendo escena...{step_label}"})
                    step_start = _time.time()

                elif node_name == "plan":
                    plan = node_output.get("plan", [])
                    await ws.send_json({"type": "status", "message": f"🔄 Retry: {len(plan)} paso(s) a reintentar"})
                    for i, desc in enumerate(plan):
                        await ws.send_json({
                            "type": "step", "step": i + 1, "node": "planner",
                            "description": f"🔄 {desc}", "status": "pending",
                        })

                elif node_name == "generate":
                    code = node_output.get("generated_code", "")
                    last_code = code
                    step_desc = current_plan[current_step] if current_step < len(current_plan) else "..."
                    await ws.send_json({
                        "type": "step", "step": current_step + 1, "node": "coder",
                        "description": step_desc, "code": code, "status": "running",
                    })

                elif node_name == "execute":
                    error = node_output.get("execution_error", "")
                    if error:
                        await ws.send_json({"type": "status", "message": f"⚠️ Error: {error[:200]}"})
                    else:
                        await ws.send_json({"type": "status", "message": "⚡ Código ejecutado en Blender"})
                    try:
                        image_b64 = await take_and_cache()
                        if image_b64:
                            await ws.send_json({"type": "screenshot_ready", "ts": state.last_screenshot["ts"]})
                    except Exception:
                        pass

                elif node_name == "verify":
                    passed = node_output.get("step_passed", False)
                    verification = node_output.get("verification_result", "")
                    emoji = "✅" if passed else "🔄"
                    await ws.send_json({
                        "type": "step", "step": current_step + 1, "node": "verifier",
                        "description": f"{emoji} {verification[:200]}",
                        "status": "done" if passed else "running",
                    })

                elif node_name == "advance":
                    completed = node_output.get("completed_steps", [])
                    new_step = node_output.get("current_step_index", current_step + 1)
                    last_result = completed[-1] if completed else {}
                    success = last_result.get("success", True)
                    step_dur = int((_time.time() - step_start) * 1000)
                    await ws.send_json({
                        "type": "step", "step": current_step + 1, "node": "advance",
                        "description": f"{'✅' if success else '❌'} Retry paso {current_step + 1} completado",
                        "status": "done" if success else "error",
                    })
                    if ejecucion_id:
                        guardar_paso_pipeline(
                            ejecucion_id=ejecucion_id,
                            numero_paso=current_step + 1,
                            descripcion=current_plan[current_step] if current_step < len(current_plan) else "",
                            codigo_generado=last_code,
                            resultado_ejecucion=last_result.get("execution_result", ""),
                            paso_exitoso=success,
                            duracion_ms=step_dur,
                        )
                    current_step = new_step
                    step_start = _time.time()

                elif node_name == "skip_failure":
                    new_step = node_output.get("current_step_index", current_step + 1)
                    retry_failed_desc = current_plan[current_step] if current_step < len(current_plan) else ""
                    await ws.send_json({
                        "type": "step", "step": current_step + 1, "node": "skip",
                        "description": f"❌ Retry paso {current_step + 1} falló de nuevo",
                        "status": "error",
                    })
                    state.last_failed_steps.append({
                        "step_number": current_step + 1,
                        "description": retry_failed_desc,
                        "error": node_output.get("execution_error", "Max retries exceeded"),
                        "last_code": last_code,
                    })
                    if ejecucion_id:
                        guardar_paso_pipeline(
                            ejecucion_id=ejecucion_id,
                            numero_paso=current_step + 1,
                            descripcion=retry_failed_desc,
                            codigo_generado=last_code,
                            error_ejecucion="Retry failed",
                            paso_exitoso=False,
                            duracion_ms=int((_time.time() - step_start) * 1000),
                        )
                    current_step = new_step
                    step_start = _time.time()

                elif node_name == "report":
                    summary = node_output.get("final_summary", "")
                    total_dur = int((_time.time() - pipeline_start) * 1000)
                    await ws.send_json({
                        "type": "result",
                        "data": {
                            "summary": f"🔄 Retry completado\n{summary}",
                            "steps_completed": len(current_plan) - len(state.last_failed_steps),
                            "total_steps": len(current_plan),
                            "duration_ms": total_dur,
                        },
                    })
                    guardar_mensaje_chat(
                        sesion_id=sesion_id or 0, rol="agent",
                        contenido=f"Retry completado: {summary}", nodo="report", estado_paso="done",
                    )
                    try:
                        image_b64 = await take_and_cache()
                        if image_b64:
                            await ws.send_json({"type": "screenshot_ready", "ts": state.last_screenshot["ts"]})
                    except Exception:
                        pass

                    if state.last_failed_steps:
                        still_failed = len(state.last_failed_steps)
                        await ws.send_json({
                            "type": "status",
                            "message": f"⚠️ {still_failed} paso(s) siguen fallando después del retry.",
                        })

        total_dur = int((_time.time() - pipeline_start) * 1000)
        if ejecucion_id:
            actualizar_ejecucion_pipeline(
                ejecucion_id,
                estado="cancelado" if cancelled else "completado",
                duracion_ms=total_dur,
                resumen=f"Retry de {len(failed_descriptions)} pasos"[:500],
                fecha_fin=datetime.now(timezone.utc).isoformat(),
            )

    except Exception as e:
        if ejecucion_id:
            actualizar_ejecucion_pipeline(ejecucion_id, estado="fallido", resumen=str(e)[:500])
        guardar_mensaje_chat(
            sesion_id=sesion_id or 0, rol="system",
            contenido=f"❌ Error en retry: {e}", estado_paso="error",
        )
        await ws.send_json({"type": "error", "message": f"Error en retry: {e}"})
