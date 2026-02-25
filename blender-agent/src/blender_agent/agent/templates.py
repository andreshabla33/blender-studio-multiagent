"""Pre-defined scene templates — ready-to-use setups for common 3D scenarios.

Templates are batch pipelines that set up complete scenes with one command.
Each template is a list of bpy code blocks executed sequentially.
"""

from __future__ import annotations

from typing import Any

TEMPLATES: dict[str, dict[str, Any]] = {
    "studio_lighting": {
        "name": "Studio Lighting Setup",
        "description": "Professional 3-point lighting with backdrop for product shots",
        "category": "lighting",
        "code": """
import math

# Clear default objects
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)

# Backdrop (curved plane)
bpy.ops.mesh.primitive_plane_add(size=10, location=(0, 2, 0))
backdrop = bpy.context.active_object
backdrop.name = "Backdrop"
backdrop.scale = (3, 3, 1)
backdrop.rotation_euler = (math.radians(90), 0, 0)

# Ground plane
bpy.ops.mesh.primitive_plane_add(size=20, location=(0, 0, 0))
ground = bpy.context.active_object
ground.name = "Ground"

# Key light (main)
bpy.ops.object.light_add(type='AREA', location=(4, -3, 5))
key = bpy.context.active_object
key.name = "KeyLight"
key.data.energy = 500
key.data.size = 2
key.rotation_euler = (math.radians(55), 0, math.radians(35))

# Fill light (softer)
bpy.ops.object.light_add(type='AREA', location=(-3, -2, 3))
fill = bpy.context.active_object
fill.name = "FillLight"
fill.data.energy = 200
fill.data.size = 3
fill.rotation_euler = (math.radians(60), 0, math.radians(-30))

# Rim light (back)
bpy.ops.object.light_add(type='AREA', location=(0, 4, 4))
rim = bpy.context.active_object
rim.name = "RimLight"
rim.data.energy = 300
rim.data.size = 1.5
rim.rotation_euler = (math.radians(-50), 0, math.radians(180))

# Camera
bpy.ops.object.camera_add(location=(7, -7, 4))
cam = bpy.context.active_object
cam.name = "Camera"
cam.rotation_euler = (math.radians(70), 0, math.radians(45))
bpy.context.scene.camera = cam

# White backdrop material
mat = bpy.data.materials.new("BackdropMat")
mat.use_nodes = True
bsdf = mat.node_tree.nodes["Principled BSDF"]
bsdf.inputs["Base Color"].default_value = (0.95, 0.95, 0.95, 1.0)
bsdf.inputs["Roughness"].default_value = 0.8
backdrop.data.materials.append(mat)
ground.data.materials.append(mat)

# Render settings
bpy.context.scene.render.engine = 'CYCLES'
bpy.context.scene.cycles.samples = 128
bpy.context.scene.render.resolution_x = 1920
bpy.context.scene.render.resolution_y = 1080

result = "Studio lighting setup complete"
""",
    },
    "low_poly_landscape": {
        "name": "Low-Poly Landscape",
        "description": "Stylized low-poly terrain with trees, rocks, and water",
        "category": "scene",
        "code": """
import math
import random

random.seed(42)

# Clear scene
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)

# Ground plane
bpy.ops.mesh.primitive_plane_add(size=20, location=(0, 0, 0))
ground = bpy.context.active_object
ground.name = "Ground"

# Ground material (green)
mat_ground = bpy.data.materials.new("GroundMat")
mat_ground.use_nodes = True
bsdf = mat_ground.node_tree.nodes["Principled BSDF"]
bsdf.inputs["Base Color"].default_value = (0.2, 0.5, 0.15, 1.0)
bsdf.inputs["Roughness"].default_value = 0.9
ground.data.materials.append(mat_ground)

# Low-poly trees
mat_trunk = bpy.data.materials.new("TrunkMat")
mat_trunk.use_nodes = True
mat_trunk.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.35, 0.2, 0.1, 1.0)

mat_leaves = bpy.data.materials.new("LeavesMat")
mat_leaves.use_nodes = True
mat_leaves.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.15, 0.45, 0.1, 1.0)

for i in range(8):
    x = random.uniform(-8, 8)
    y = random.uniform(-8, 8)
    height = random.uniform(1.5, 3.0)

    # Trunk
    bpy.ops.mesh.primitive_cylinder_add(radius=0.15, depth=height, location=(x, y, height/2))
    trunk = bpy.context.active_object
    trunk.name = f"Trunk_{i}"
    trunk.data.materials.append(mat_trunk)

    # Canopy (cone)
    bpy.ops.mesh.primitive_cone_add(radius1=1.0, depth=1.5, vertices=6, location=(x, y, height + 0.5))
    canopy = bpy.context.active_object
    canopy.name = f"Canopy_{i}"
    canopy.data.materials.append(mat_leaves)

# Rocks
mat_rock = bpy.data.materials.new("RockMat")
mat_rock.use_nodes = True
mat_rock.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.4, 0.38, 0.35, 1.0)
mat_rock.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.95

for i in range(5):
    x = random.uniform(-7, 7)
    y = random.uniform(-7, 7)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=random.uniform(0.3, 0.8), location=(x, y, 0.2))
    rock = bpy.context.active_object
    rock.name = f"Rock_{i}"
    rock.scale = (random.uniform(0.8, 1.5), random.uniform(0.8, 1.5), random.uniform(0.5, 1.0))
    rock.data.materials.append(mat_rock)

# Water plane
bpy.ops.mesh.primitive_plane_add(size=8, location=(5, 5, 0.05))
water = bpy.context.active_object
water.name = "Water"
mat_water = bpy.data.materials.new("WaterMat")
mat_water.use_nodes = True
bsdf = mat_water.node_tree.nodes["Principled BSDF"]
bsdf.inputs["Base Color"].default_value = (0.1, 0.3, 0.6, 1.0)
bsdf.inputs["Roughness"].default_value = 0.1
bsdf.inputs["Metallic"].default_value = 0.2
water.data.materials.append(mat_water)

# Sun light
bpy.ops.object.light_add(type='SUN', location=(0, 0, 10))
sun = bpy.context.active_object
sun.name = "Sun"
sun.data.energy = 3
sun.rotation_euler = (math.radians(45), math.radians(15), math.radians(30))

# Camera
bpy.ops.object.camera_add(location=(12, -12, 8))
cam = bpy.context.active_object
cam.rotation_euler = (math.radians(60), 0, math.radians(45))
bpy.context.scene.camera = cam

# Sky background
world = bpy.data.worlds.new("Sky")
bpy.context.scene.world = world
world.use_nodes = True
bg = world.node_tree.nodes["Background"]
bg.inputs["Color"].default_value = (0.4, 0.6, 0.9, 1.0)
bg.inputs["Strength"].default_value = 1.5

bpy.context.scene.render.engine = 'BLENDER_EEVEE'
result = "Low-poly landscape created"
""",
    },
    "architectural_interior": {
        "name": "Architectural Interior",
        "description": "Simple room with walls, floor, window opening, and basic furniture",
        "category": "architecture",
        "code": """
import math

# Clear scene
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)

# Floor
bpy.ops.mesh.primitive_plane_add(size=8, location=(0, 0, 0))
floor = bpy.context.active_object
floor.name = "Floor"

# Walls (4 planes)
wall_positions = [
    ((0, 4, 1.5), (math.radians(90), 0, 0)),          # Back
    ((0, -4, 1.5), (math.radians(90), 0, 0)),         # Front
    ((-4, 0, 1.5), (math.radians(90), 0, math.radians(90))),  # Left
    ((4, 0, 1.5), (math.radians(90), 0, math.radians(90))),   # Right
]
for i, (loc, rot) in enumerate(wall_positions):
    bpy.ops.mesh.primitive_plane_add(size=8, location=loc)
    wall = bpy.context.active_object
    wall.name = f"Wall_{i}"
    wall.rotation_euler = rot
    wall.scale.y = 0.375  # 3m height / 8m size

# Materials
mat_floor = bpy.data.materials.new("WoodFloor")
mat_floor.use_nodes = True
mat_floor.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.45, 0.3, 0.18, 1.0)
mat_floor.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.6
floor.data.materials.append(mat_floor)

mat_wall = bpy.data.materials.new("WhiteWall")
mat_wall.use_nodes = True
mat_wall.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.9, 0.88, 0.85, 1.0)
mat_wall.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.8
for obj in bpy.data.objects:
    if obj.name.startswith("Wall_"):
        obj.data.materials.append(mat_wall)

# Simple table
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0.4))
table_top = bpy.context.active_object
table_top.name = "TableTop"
table_top.scale = (1.2, 0.7, 0.03)

mat_table = bpy.data.materials.new("TableMat")
mat_table.use_nodes = True
mat_table.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.35, 0.22, 0.12, 1.0)
table_top.data.materials.append(mat_table)

# Table legs
for lx, ly in [(-1.0, -0.55), (1.0, -0.55), (-1.0, 0.55), (1.0, 0.55)]:
    bpy.ops.mesh.primitive_cylinder_add(radius=0.03, depth=0.8, location=(lx, ly, 0.2))
    leg = bpy.context.active_object
    leg.name = f"TableLeg"
    leg.data.materials.append(mat_table)

# Ceiling light
bpy.ops.object.light_add(type='AREA', location=(0, 0, 2.8))
light = bpy.context.active_object
light.name = "CeilingLight"
light.data.energy = 200
light.data.size = 1.5

# Window light (simulated)
bpy.ops.object.light_add(type='AREA', location=(3.9, 0, 1.5))
window_light = bpy.context.active_object
window_light.name = "WindowLight"
window_light.data.energy = 300
window_light.data.size = 2
window_light.rotation_euler = (0, math.radians(90), 0)

# Camera
bpy.ops.object.camera_add(location=(3, -3, 1.7))
cam = bpy.context.active_object
cam.rotation_euler = (math.radians(80), 0, math.radians(40))
cam.data.lens = 24
bpy.context.scene.camera = cam

bpy.context.scene.render.engine = 'CYCLES'
bpy.context.scene.cycles.samples = 128
result = "Architectural interior created"
""",
    },
    "product_showcase": {
        "name": "Product Showcase",
        "description": "Clean pedestal with gradient background for product rendering",
        "category": "product",
        "code": """
import math

# Clear scene
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)

# Pedestal (cylinder)
bpy.ops.mesh.primitive_cylinder_add(radius=1.5, depth=0.15, location=(0, 0, 0.075))
pedestal = bpy.context.active_object
pedestal.name = "Pedestal"

mat_ped = bpy.data.materials.new("PedestalMat")
mat_ped.use_nodes = True
bsdf = mat_ped.node_tree.nodes["Principled BSDF"]
bsdf.inputs["Base Color"].default_value = (0.15, 0.15, 0.15, 1.0)
bsdf.inputs["Roughness"].default_value = 0.3
bsdf.inputs["Metallic"].default_value = 0.1
pedestal.data.materials.append(mat_ped)

# Infinite backdrop (large curved plane)
bpy.ops.mesh.primitive_plane_add(size=30, location=(0, 5, 0))
backdrop = bpy.context.active_object
backdrop.name = "Backdrop"
backdrop.rotation_euler = (math.radians(90), 0, 0)

mat_bg = bpy.data.materials.new("BackdropMat")
mat_bg.use_nodes = True
bsdf = mat_bg.node_tree.nodes["Principled BSDF"]
bsdf.inputs["Base Color"].default_value = (0.08, 0.08, 0.1, 1.0)
bsdf.inputs["Roughness"].default_value = 1.0
backdrop.data.materials.append(mat_bg)

# Ground
bpy.ops.mesh.primitive_plane_add(size=30, location=(0, 0, 0))
ground = bpy.context.active_object
ground.name = "Ground"
mat_ground = bpy.data.materials.new("GroundMat")
mat_ground.use_nodes = True
bsdf = mat_ground.node_tree.nodes["Principled BSDF"]
bsdf.inputs["Base Color"].default_value = (0.08, 0.08, 0.1, 1.0)
bsdf.inputs["Roughness"].default_value = 0.5
ground.data.materials.append(mat_ground)

# Key light
bpy.ops.object.light_add(type='AREA', location=(3, -2, 4))
key = bpy.context.active_object
key.name = "KeyLight"
key.data.energy = 400
key.data.size = 2
key.rotation_euler = (math.radians(50), 0, math.radians(30))

# Fill light
bpy.ops.object.light_add(type='AREA', location=(-2, -1, 2))
fill = bpy.context.active_object
fill.name = "FillLight"
fill.data.energy = 150
fill.data.size = 3

# Rim light
bpy.ops.object.light_add(type='AREA', location=(0, 3, 3))
rim = bpy.context.active_object
rim.name = "RimLight"
rim.data.energy = 250
rim.data.size = 1.5
rim.rotation_euler = (math.radians(-40), 0, math.radians(180))

# Camera
bpy.ops.object.camera_add(location=(4, -4, 2.5))
cam = bpy.context.active_object
cam.rotation_euler = (math.radians(72), 0, math.radians(45))
cam.data.lens = 85
bpy.context.scene.camera = cam

bpy.context.scene.render.engine = 'CYCLES'
bpy.context.scene.cycles.samples = 256
bpy.context.scene.render.resolution_x = 2048
bpy.context.scene.render.resolution_y = 2048
result = "Product showcase setup complete"
""",
    },
}


def get_template(name: str) -> dict[str, Any] | None:
    """Get a template by name."""
    return TEMPLATES.get(name)


def list_templates() -> list[dict[str, str]]:
    """List all available templates with name, description, and category."""
    return [
        {"name": key, "description": t["description"], "category": t["category"]}
        for key, t in TEMPLATES.items()
    ]
