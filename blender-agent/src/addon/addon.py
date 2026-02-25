"""Blender addon — TCP socket server, command executor, scene inspector, viewport capture.

This runs INSIDE Blender's process. It creates a non-blocking TCP server using
Blender's timer system to poll for incoming connections and commands on the main thread.

Protocol (JSON over TCP, newline-delimited):
    Request:  {"command": "<name>", "params": {<...>}}\n
    Response: {"status": "ok"|"error", "data": {<...>}}\n

Supported commands:
    - ping
    - get_scene_info
    - execute_python
    - take_screenshot
    - create_object
    - modify_object
    - apply_material
    - render_scene
    - import_asset
"""

bl_info = {
    "name": "BlenderAgent MCP",
    "author": "URPE AI Lab",
    "version": (1, 0, 0),
    "blender": (3, 6, 0),
    "location": "View3D > Sidebar > BlenderAgent",
    "description": "TCP server for AI-powered 3D modeling via MCP protocol",
    "category": "3D View",
}

import base64
import io
import json
import math
import os
import socket
import sys
import tempfile
import traceback
from contextlib import redirect_stdout

import bpy


# ── Properties ──

class BlenderAgentProperties(bpy.types.PropertyGroup):
    """Addon properties stored per-scene."""

    is_running: bpy.props.BoolProperty(name="Server Running", default=False)
    host: bpy.props.StringProperty(name="Host", default="localhost")
    port: bpy.props.IntProperty(name="Port", default=9876, min=1024, max=65535)
    log_messages: bpy.props.StringProperty(name="Log", default="")


# ── TCP Server State (module-level singleton) ──

_server_socket: socket.socket | None = None
_client_socket: socket.socket | None = None
_recv_buffer = b""
_timer_running = False


def _log(msg: str) -> None:
    """Append a log message to the addon panel."""
    print(f"[BlenderAgent] {msg}")
    try:
        scene = bpy.context.scene
        if hasattr(scene, "blenderagent"):
            lines = scene.blenderagent.log_messages.split("\n")
            lines.append(msg)
            scene.blenderagent.log_messages = "\n".join(lines[-20:])
    except Exception:
        pass


# ── Command Handlers ──

def _handle_ping(params: dict) -> dict:
    """Health check."""
    return {"pong": True, "blender_version": bpy.app.version_string}


def _handle_get_scene_info(params: dict) -> dict:
    """Serialize current scene state."""
    scene = bpy.context.scene
    objects = []
    for obj in scene.objects:
        obj_data = {
            "name": obj.name,
            "type": obj.type,
            "location": list(obj.location),
            "rotation": list(obj.rotation_euler),
            "scale": list(obj.scale),
            "dimensions": list(obj.dimensions) if hasattr(obj, "dimensions") else [0, 0, 0],
            "visible": obj.visible_get(),
        }
        if obj.active_material:
            mat = obj.active_material
            obj_data["material"] = {"name": mat.name}
            if mat.use_nodes:
                principled = None
                for node in mat.node_tree.nodes:
                    if node.type == "BSDF_PRINCIPLED":
                        principled = node
                        break
                if principled:
                    bc = principled.inputs.get("Base Color")
                    if bc and hasattr(bc, "default_value"):
                        obj_data["material"]["color"] = list(bc.default_value)
                    met = principled.inputs.get("Metallic")
                    if met and hasattr(met, "default_value"):
                        obj_data["material"]["metallic"] = met.default_value
                    rough = principled.inputs.get("Roughness")
                    if rough and hasattr(rough, "default_value"):
                        obj_data["material"]["roughness"] = rough.default_value
        objects.append(obj_data)

    cameras = [{"name": o.name, "location": list(o.location)} for o in scene.objects if o.type == "CAMERA"]
    lights = [
        {"name": o.name, "type": o.data.type if o.data else "", "location": list(o.location)}
        for o in scene.objects if o.type == "LIGHT"
    ]

    return {
        "blender_version": bpy.app.version_string,
        "scene_name": scene.name,
        "objects": objects,
        "cameras": cameras,
        "lights": lights,
        "object_count": len(objects),
        "render_engine": scene.render.engine,
    }


def _handle_execute_python(params: dict) -> dict:
    """Execute arbitrary Python code in Blender's context."""
    code = params.get("code", "")
    if not code:
        return {"error": "No code provided"}

    # Limit execution to local context
    stdout_capture = io.StringIO()
    result_value = None

    try:
        with redirect_stdout(stdout_capture):
            # Ensure we don't hang on large data processing or recursive calls
            # bpy.context.view_layer.update() is usually safe but can be slow
            exec_globals = {
                "bpy": bpy, 
                "math": math, 
                "os": os,
                "sys": sys,
                "__builtins__": __builtins__
            }
            exec(code, exec_globals)
            result_value = exec_globals.get("result", None)

        return {
            "stdout": stdout_capture.getvalue(),
            "result": str(result_value) if result_value is not None else "Code executed successfully",
        }
    except Exception as e:
        error_msg = f"{type(e).__name__}: {e}"
        _log(f"Python Error: {error_msg}")
        return {
            "stdout": stdout_capture.getvalue(),
            "error": error_msg,
            "traceback": traceback.format_exc(),
        }


def _handle_take_screenshot(params: dict) -> dict:
    """Capture viewport screenshot as base64 PNG."""
    tmp_path = os.path.join(tempfile.gettempdir(), "blenderagent_screenshot.png")

    try:
        # Force scene update so the viewport reflects the latest state
        bpy.context.view_layer.update()
        if hasattr(bpy.context, "evaluated_depsgraph_get"):
            bpy.context.evaluated_depsgraph_get()

        # Find the 3D viewport area
        target_area = None
        for area in bpy.context.screen.areas:
            if area.type == "VIEW_3D":
                target_area = area
                break

        if not target_area:
            return {"error": "No 3D viewport found"}

        # Force viewport redraw before capture
        target_area.tag_redraw()
        for region in target_area.regions:
            if region.type == "WINDOW":
                region.tag_redraw()

        width = target_area.width
        height = target_area.height

        # Use screen.screenshot_area which is fast and non-blocking
        override = bpy.context.copy()
        override["area"] = target_area

        with bpy.context.temp_override(**override):
            bpy.ops.screen.screenshot_area(filepath=tmp_path)

        if os.path.exists(tmp_path):
            with open(tmp_path, "rb") as f:
                image_data = f.read()

            image_base64 = base64.b64encode(image_data).decode("utf-8")

            try:
                os.remove(tmp_path)
            except OSError:
                pass

            return {"image_base64": image_base64, "width": width, "height": height}

        return {"error": "Screenshot file was not created"}

    except Exception as e:
        return {"error": f"Screenshot failed: {e}"}


def _handle_create_object(params: dict) -> dict:
    """Create a primitive object."""
    obj_type = params.get("type", "cube").lower()
    location = tuple(params.get("location", [0, 0, 0]))
    name = params.get("name", "")

    bpy.ops.object.select_all(action="DESELECT")

    ops_map = {
        "cube": bpy.ops.mesh.primitive_cube_add,
        "sphere": bpy.ops.mesh.primitive_uv_sphere_add,
        "cylinder": bpy.ops.mesh.primitive_cylinder_add,
        "plane": bpy.ops.mesh.primitive_plane_add,
        "cone": bpy.ops.mesh.primitive_cone_add,
        "torus": bpy.ops.mesh.primitive_torus_add,
        "monkey": bpy.ops.mesh.primitive_monkey_add,
    }

    op = ops_map.get(obj_type)
    if not op:
        return {"error": f"Unknown object type: {obj_type}. Valid: {list(ops_map.keys())}"}

    op(location=location)
    obj = bpy.context.active_object

    if name:
        obj.name = name

    bpy.context.view_layer.update()

    return {
        "name": obj.name,
        "type": obj.type,
        "location": list(obj.location),
    }


def _handle_modify_object(params: dict) -> dict:
    """Modify an existing object's transforms."""
    name = params.get("name", "")
    obj = bpy.data.objects.get(name)
    if not obj:
        return {"error": f"Object '{name}' not found"}

    if "location" in params:
        obj.location = tuple(params["location"])
    if "rotation" in params:
        obj.rotation_euler = tuple(params["rotation"])
    if "scale" in params:
        obj.scale = tuple(params["scale"])

    bpy.context.view_layer.update()

    return {
        "name": obj.name,
        "location": list(obj.location),
        "rotation": list(obj.rotation_euler),
        "scale": list(obj.scale),
    }


def _handle_apply_material(params: dict) -> dict:
    """Create and apply a PBR material to an object."""
    obj_name = params.get("object_name", "")
    mat_config = params.get("material", {})

    obj = bpy.data.objects.get(obj_name)
    if not obj:
        return {"error": f"Object '{obj_name}' not found"}

    mat_name = mat_config.get("name", f"Material_{obj_name}")
    mat = bpy.data.materials.new(name=mat_name)
    mat.use_nodes = True

    principled = None
    for node in mat.node_tree.nodes:
        if node.type == "BSDF_PRINCIPLED":
            principled = node
            break

    if principled:
        color = mat_config.get("color", [0.8, 0.8, 0.8, 1.0])
        principled.inputs["Base Color"].default_value = color
        principled.inputs["Metallic"].default_value = mat_config.get("metallic", 0.0)
        principled.inputs["Roughness"].default_value = mat_config.get("roughness", 0.5)

    if obj.data.materials:
        obj.data.materials[0] = mat
    else:
        obj.data.materials.append(mat)

    return {"material_name": mat.name, "applied_to": obj_name}


def _handle_render_scene(params: dict) -> dict:
    """Render the scene with given settings."""
    scene = bpy.context.scene

    if "engine" in params:
        scene.render.engine = params["engine"]
    if "resolution_x" in params:
        scene.render.resolution_x = params["resolution_x"]
    if "resolution_y" in params:
        scene.render.resolution_y = params["resolution_y"]
    if "samples" in params:
        if scene.render.engine == "CYCLES":
            scene.cycles.samples = params["samples"]

    tmp_path = os.path.join(tempfile.gettempdir(), "blenderagent_render.png")
    scene.render.filepath = tmp_path
    scene.render.image_settings.file_format = "PNG"

    bpy.ops.render.render(write_still=True)

    with open(tmp_path, "rb") as f:
        image_base64 = base64.b64encode(f.read()).decode("utf-8")

    return {
        "output_path": tmp_path,
        "image_base64": image_base64,
        "resolution": f"{scene.render.resolution_x}x{scene.render.resolution_y}",
        "engine": scene.render.engine,
    }


def _handle_import_asset(params: dict) -> dict:
    """Import a 3D asset from file or PolyHaven."""
    source = params.get("source", "file")
    path_or_url = params.get("path_or_url", "")

    if source == "file":
        ext = os.path.splitext(path_or_url)[1].lower()
        import_ops = {
            ".fbx": lambda p: bpy.ops.import_scene.fbx(filepath=p),
            ".obj": lambda p: bpy.ops.wm.obj_import(filepath=p),
            ".gltf": lambda p: bpy.ops.import_scene.gltf(filepath=p),
            ".glb": lambda p: bpy.ops.import_scene.gltf(filepath=p),
            ".stl": lambda p: bpy.ops.import_mesh.stl(filepath=p),
        }
        op = import_ops.get(ext)
        if not op:
            return {"error": f"Unsupported format: {ext}"}
        op(path_or_url)
        return {"imported": True, "source": source, "path": path_or_url}

    return {"error": f"Source '{source}' not yet implemented"}


# ── Command Router ──

COMMAND_HANDLERS = {
    "ping": _handle_ping,
    "get_scene_info": _handle_get_scene_info,
    "execute_python": _handle_execute_python,
    "take_screenshot": _handle_take_screenshot,
    "create_object": _handle_create_object,
    "modify_object": _handle_modify_object,
    "apply_material": _handle_apply_material,
    "render_scene": _handle_render_scene,
    "import_asset": _handle_import_asset,
}


def _process_request(data: bytes) -> bytes:
    """Parse a JSON request, route to handler, return JSON response."""
    try:
        request = json.loads(data.decode("utf-8").strip())
        command = request.get("command", "")
        params = request.get("params", {})

        handler = COMMAND_HANDLERS.get(command)
        if not handler:
            response = {"status": "error", "data": {"message": f"Unknown command: {command}"}}
        else:
            result = handler(params)
            if "error" in result:
                response = {"status": "error", "data": {"message": result["error"]}}
            else:
                response = {"status": "ok", "data": result}

    except json.JSONDecodeError as e:
        response = {"status": "error", "data": {"message": f"Invalid JSON: {e}"}}
    except Exception as e:
        response = {"status": "error", "data": {"message": f"Internal error: {e}", "traceback": traceback.format_exc()}}

    return json.dumps(response).encode("utf-8") + b"\n"


# ── Timer-based Non-blocking Server ──

def _server_poll() -> float:
    """Timer callback — polls for TCP connections and data (non-blocking, runs on main thread)."""
    global _server_socket, _client_socket, _recv_buffer

    if _server_socket is None:
        return 1.0  # Check again in 1 second

    # Accept new connections
    try:
        conn, addr = _server_socket.accept()
        conn.setblocking(False)
        # Close previous client if still connected
        if _client_socket:
            try:
                _client_socket.shutdown(socket.SHUT_RDWR)
                _client_socket.close()
            except Exception:
                pass
        _client_socket = conn
        _recv_buffer = b""
        _log(f"Client connected: {addr}")
    except BlockingIOError:
        pass  # No pending connections

    # Read data from client
    if _client_socket:
        try:
            chunk = _client_socket.recv(4096)
            if chunk:
                _recv_buffer += chunk
                if b"\n" in _recv_buffer:
                    lines = _recv_buffer.split(b"\n")
                    # Last element is either empty string or incomplete line
                    for i in range(len(lines) - 1):
                        line = lines[i].strip()
                        if line:
                            response = _process_request(line)
                            # Switch to blocking mode for sendall — large responses
                            # (screenshots can be 2MB+) need reliable delivery
                            _client_socket.setblocking(True)
                            _client_socket.settimeout(30)
                            try:
                                _client_socket.sendall(response)
                            except Exception as e:
                                _log(f"Send error: {e}")
                            finally:
                                _client_socket.setblocking(False)
                    _recv_buffer = lines[-1]
            else:
                # Client disconnected
                _client_socket.close()
                _client_socket = None
                _recv_buffer = b""
                _log("Client disconnected")
        except BlockingIOError:
            pass  # No data available
        except (ConnectionResetError, BrokenPipeError, OSError):
            if _client_socket:
                try:
                    _client_socket.close()
                except:
                    pass
            _client_socket = None
            _recv_buffer = b""
            _log("Client connection lost")

    return 0.1  # Poll every 100ms


# ── Operators ──

class BLENDERAGENT_OT_start_server(bpy.types.Operator):
    """Start the BlenderAgent TCP server."""

    bl_idname = "blenderagent.start_server"
    bl_label = "Start MCP Server"

    def execute(self, context):
        global _server_socket, _timer_running

        props = context.scene.blenderagent
        host = props.host
        port = props.port

        if _server_socket is not None:
            self.report({"WARNING"}, "Server already running")
            return {"CANCELLED"}

        try:
            _server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            _server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            _server_socket.bind((host, port))
            _server_socket.listen(5)
            _server_socket.setblocking(False)

            if not _timer_running:
                bpy.app.timers.register(_server_poll, persistent=True)
                _timer_running = True

            props.is_running = True
            _log(f"Server started on {host}:{port}")
            self.report({"INFO"}, f"BlenderAgent server started on {host}:{port}")

        except OSError as e:
            _server_socket = None
            self.report({"ERROR"}, f"Failed to start server: {e}")
            return {"CANCELLED"}

        return {"FINISHED"}


class BLENDERAGENT_OT_stop_server(bpy.types.Operator):
    """Stop the BlenderAgent TCP server."""

    bl_idname = "blenderagent.stop_server"
    bl_label = "Stop MCP Server"

    def execute(self, context):
        global _server_socket, _client_socket, _timer_running

        if _client_socket:
            _client_socket.close()
            _client_socket = None

        if _server_socket:
            _server_socket.close()
            _server_socket = None

        if _timer_running:
            try:
                bpy.app.timers.unregister(_server_poll)
            except ValueError:
                pass
            _timer_running = False

        context.scene.blenderagent.is_running = False
        _log("Server stopped")
        self.report({"INFO"}, "BlenderAgent server stopped")

        return {"FINISHED"}


# ── UI Panel ──

class BLENDERAGENT_PT_panel(bpy.types.Panel):
    """BlenderAgent sidebar panel in the 3D Viewport."""

    bl_label = "BlenderAgent MCP"
    bl_idname = "BLENDERAGENT_PT_panel"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "BlenderAgent"

    def draw(self, context):
        layout = self.layout
        props = context.scene.blenderagent

        # Connection settings
        box = layout.box()
        box.label(text="Server Settings", icon="WORLD")
        row = box.row()
        row.prop(props, "host")
        row.prop(props, "port")

        # Start/Stop button
        if props.is_running:
            box.operator("blenderagent.stop_server", text="Stop Server", icon="PAUSE")
            box.label(text=f"● Running on {props.host}:{props.port}", icon="CHECKMARK")
        else:
            box.operator("blenderagent.start_server", text="Start Server", icon="PLAY")
            box.label(text="○ Not running", icon="X")

        # Log
        if props.log_messages:
            log_box = layout.box()
            log_box.label(text="Log", icon="TEXT")
            for line in props.log_messages.split("\n")[-8:]:
                if line.strip():
                    log_box.label(text=line[:80])


# ── Register / Unregister ──

_classes = (
    BlenderAgentProperties,
    BLENDERAGENT_OT_start_server,
    BLENDERAGENT_OT_stop_server,
    BLENDERAGENT_PT_panel,
)


def register():
    for cls in _classes:
        bpy.utils.register_class(cls)
    bpy.types.Scene.blenderagent = bpy.props.PointerProperty(type=BlenderAgentProperties)


def unregister():
    del bpy.types.Scene.blenderagent
    for cls in reversed(_classes):
        bpy.utils.unregister_class(cls)


if __name__ == "__main__":
    register()
