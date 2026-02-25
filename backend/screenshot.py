"""Captura y compresión de screenshots del viewport de Blender via MCP."""

from __future__ import annotations

import base64
import time

import state


async def take_screenshot(max_width: int = 960, quality: int = 75) -> str:
    """Captura screenshot via MCP y lo comprime.

    Args:
        max_width: Ancho máximo en px (se redimensiona proporcionalmente).
        quality: Calidad JPEG (1-100). 75 da ~100-200KB vs ~2MB del PNG original.
    """
    from mcp_client import get_mcp_client

    client = get_mcp_client()

    try:
        # Auto-frame: encuadrar todos los objetos antes de capturar
        try:
            await client.execute_python("""
for area in bpy.context.screen.areas:
    if area.type == 'VIEW_3D':
        for region in area.regions:
            if region.type == 'WINDOW':
                with bpy.context.temp_override(area=area, region=region):
                    bpy.ops.view3d.view_all()
                break
        break
""")
        except Exception:
            pass  # No bloquear si falla el frame-all

        image_b64 = await client.take_screenshot()
        if not image_b64:
            print("[screenshot] MCP retornó vacío")
            return ""

        # Comprimir: PNG base64 → resize + JPEG → base64 (~10x más pequeño)
        try:
            from PIL import Image
            import io

            img_bytes = base64.b64decode(image_b64)
            img = Image.open(io.BytesIO(img_bytes))

            if img.width > max_width:
                ratio = max_width / img.width
                img = img.resize((max_width, int(img.height * ratio)), Image.LANCZOS)

            buf = io.BytesIO()
            img.convert("RGB").save(buf, format="JPEG", quality=quality, optimize=True)
            return base64.b64encode(buf.getvalue()).decode()
        except ImportError:
            return image_b64

    except Exception as e:
        print(f"[screenshot] Error via MCP: {e}")
        return ""


async def take_and_cache() -> str:
    """Captura screenshot, lo cachea en state y retorna el base64."""
    image_b64 = await take_screenshot()
    if image_b64:
        state.last_screenshot["data"] = image_b64
        state.last_screenshot["ts"] = time.time()
    return image_b64
