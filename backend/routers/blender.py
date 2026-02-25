"""Router para endpoints de Blender (/api/blender/*)."""

from __future__ import annotations

import time

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from blender_agent.agent.templates import get_template, list_templates
from blender_agent.skills.manager import SkillManager

from helpers import get_client
from models import CreateObjectRequest, ApplyMaterialRequest, ExecutePythonRequest
from screenshot import take_and_cache
import state

router = APIRouter(prefix="/api", tags=["blender"])


@router.get("/health")
async def health():
    """Health check del servidor."""
    return {"status": "ok", "service": "blender-studio"}


@router.get("/blender/status")
async def blender_status():
    """Verifica conexión con Blender."""
    client = get_client()
    try:
        connected = await client.ping()
        if connected:
            scene = await client.get_scene_info()
            return {
                "connected": True,
                "blender_version": scene.get("blender_version", "unknown"),
                "objects_count": len(scene.get("objects", [])),
            }
        return {"connected": False, "error": "No response"}
    except Exception as e:
        return {"connected": False, "error": str(e)}
    finally:
        await client.disconnect()


@router.get("/blender/scene")
async def get_scene():
    """Obtiene info completa de la escena."""
    client = get_client()
    try:
        await client.connect()
        return await client.get_scene_info()
    except Exception as e:
        return JSONResponse(status_code=500, content={"error": str(e)})
    finally:
        await client.disconnect()


@router.get("/blender/screenshot")
async def get_screenshot(fresh: bool = False):
    """Retorna el último screenshot cacheado o captura uno nuevo."""
    if not fresh and state.last_screenshot["data"]:
        return {"image_base64": state.last_screenshot["data"], "ts": state.last_screenshot["ts"]}

    image_b64 = await take_and_cache()
    if image_b64:
        return {"image_base64": image_b64, "ts": state.last_screenshot["ts"]}
    return JSONResponse(status_code=500, content={"error": "Screenshot failed"})


@router.post("/blender/execute")
async def execute_python(req: ExecutePythonRequest):
    """Ejecuta código Python en Blender."""
    client = get_client()
    try:
        await client.connect()
        return await client.execute_python(req.code)
    except Exception as e:
        return JSONResponse(status_code=500, content={"error": str(e)})
    finally:
        await client.disconnect()


@router.post("/blender/create-object")
async def create_object(req: CreateObjectRequest):
    """Crea un objeto primitivo en Blender."""
    client = get_client()
    try:
        await client.connect()
        return await client.create_object(
            obj_type=req.obj_type,
            name=req.name or None,
            location=(req.location_x, req.location_y, req.location_z),
        )
    except Exception as e:
        return JSONResponse(status_code=500, content={"error": str(e)})
    finally:
        await client.disconnect()


@router.post("/blender/apply-material")
async def apply_material(req: ApplyMaterialRequest):
    """Aplica material PBR a un objeto."""
    material_config = {
        "color": [req.color_r, req.color_g, req.color_b, 1.0],
        "metallic": req.metallic,
        "roughness": req.roughness,
    }
    if req.material_name:
        material_config["name"] = req.material_name

    client = get_client()
    try:
        await client.connect()
        return await client.apply_material(req.object_name, material_config)
    except Exception as e:
        return JSONResponse(status_code=500, content={"error": str(e)})
    finally:
        await client.disconnect()


@router.get("/templates")
async def templates():
    """Lista templates disponibles."""
    return list_templates()


@router.post("/templates/{template_name}/apply")
async def apply_template(template_name: str):
    """Aplica un template de escena."""
    template = get_template(template_name)
    if not template:
        available = [t["name"] for t in list_templates()]
        return JSONResponse(
            status_code=404,
            content={"error": f"Template '{template_name}' not found", "available": available},
        )

    client = get_client()
    try:
        await client.connect()
        result = await client.execute_python(template["code"])
        return {"template": template_name, "result": result}
    except Exception as e:
        return JSONResponse(status_code=500, content={"error": str(e)})
    finally:
        await client.disconnect()


@router.get("/skills")
async def skills():
    """Lista skills disponibles."""
    manager = SkillManager()
    return manager.list_skills()
