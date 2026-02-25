"""Few-shot examples library — validated plan+code pairs for common object types.

These examples are injected as RAG context to the planner and coder to improve
generation quality. Each example includes a category, prompt, plan, and sample code.

Reference: LL3M uses curated examples to reduce errors by 26% and increase use of
advanced Blender features (bmesh, modifiers, shader nodes) by 5x.
"""

from __future__ import annotations

from typing import TypedDict


class FewShotExample(TypedDict):
    """A validated few-shot example for a specific object category."""

    category: str
    prompt: str
    plan: list[str]
    sample_code: str  # Representative code snippet from a key step


# ── Validated few-shot examples organized by category ──

FEW_SHOT_LIBRARY: list[FewShotExample] = [
    # ── BUILDINGS / ARCHITECTURE ──
    {
        "category": "architecture",
        "prompt": "Create an Eiffel Tower",
        "plan": [
            "Clear scene. Create the ENTIRE Eiffel Tower geometry in one monolithic script: four tapered legs using bmesh vertex manipulation, first platform at z=8, four mid-pillars tapering to z=16, second platform at z=16, upper shaft to z=20, spire cone to z=22, antenna to z=24, cross-bracing beams between legs, arch decorations. Parent all to 'EiffelTower' empty. Apply smooth shading to all parts.",
            "Apply dark iron-grey metallic material (base_color=#5A5A5A, metallic=0.85, roughness=0.4) to ALL tower parts. Add green ground plane with grass material. Add Sun lamp at (10,-10,25).",
            "Position camera at (25,-25,15) looking at tower, focal_length=35mm. Set Cycles render engine.",
        ],
        "sample_code": """\
import math
import bmesh

# Clear scene
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

# Root empty
bpy.ops.object.empty_add(type='PLAIN_AXES', location=(0, 0, 0))
root = bpy.context.active_object
root.name = 'EiffelTower'

# === LEGS (bmesh taper for proper shape) ===
corners = [('Leg_FR', 3, 3), ('Leg_FL', -3, 3), ('Leg_BR', 3, -3), ('Leg_BL', -3, -3)]
for name, cx, cy in corners:
    bpy.ops.object.select_all(action='DESELECT')
    bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=0.4, depth=8, location=(cx, cy, 4))
    leg = bpy.context.active_object
    leg.name = name
    # Taper top inward using bmesh
    bm = bmesh.new()
    bm.from_mesh(leg.data)
    bm.verts.ensure_lookup_table()
    for v in bm.verts:
        t = (v.co.z + 4) / 8.0  # 0 at bottom, 1 at top
        factor = 1.0 - t * 0.6
        v.co.x *= factor
        v.co.y *= factor
        # Angle inward: shift top vertices toward center
        v.co.x += -math.copysign(t * 2.0, cx - 0.001) if abs(cx) > 0.01 else 0
        v.co.y += -math.copysign(t * 2.0, cy - 0.001) if abs(cy) > 0.01 else 0
    bm.to_mesh(leg.data)
    leg.data.update()
    bm.free()
    leg.parent = root
    bpy.ops.object.shade_smooth()

# === PLATFORMS ===
for pname, pz, ps in [('Platform1', 8, 4.5), ('Platform2', 16, 2.0), ('TopPlatform', 20, 0.8)]:
    bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=ps, depth=0.2, location=(0, 0, pz))
    plat = bpy.context.active_object
    plat.name = pname
    plat.parent = root
    bpy.ops.object.shade_smooth()

# === MID PILLARS (from Platform1 to Platform2) ===
for name, px, py in [('Pillar_FR', 1.5, 1.5), ('Pillar_FL', -1.5, 1.5), ('Pillar_BR', 1.5, -1.5), ('Pillar_BL', -1.5, -1.5)]:
    bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=0.15, depth=8, location=(px, py, 12))
    p = bpy.context.active_object
    p.name = name
    # Slight taper
    bm = bmesh.new()
    bm.from_mesh(p.data)
    bm.verts.ensure_lookup_table()
    for v in bm.verts:
        t = (v.co.z + 4) / 8.0
        v.co.x *= (1.0 - t * 0.3)
        v.co.y *= (1.0 - t * 0.3)
    bm.to_mesh(p.data)
    p.data.update()
    bm.free()
    p.parent = root
    bpy.ops.object.shade_smooth()

# === UPPER SHAFT + SPIRE + ANTENNA ===
bpy.ops.mesh.primitive_cone_add(vertices=16, radius1=0.6, radius2=0.1, depth=4, location=(0, 0, 22))
spire = bpy.context.active_object
spire.name = 'Spire'
spire.parent = root
bpy.ops.object.shade_smooth()

bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=0.05, depth=3, location=(0, 0, 25.5))
ant = bpy.context.active_object
ant.name = 'Antenna'
ant.parent = root

# === CROSS BRACING (procedural) ===
for z_level in [2, 4, 6]:
    for i in range(4):
        cx1, cy1 = corners[i][1], corners[i][2]
        cx2, cy2 = corners[(i+1)%4][1], corners[(i+1)%4][2]
        mid_x, mid_y = (cx1+cx2)/2, (cy1+cy2)/2
        length = math.sqrt((cx2-cx1)**2 + (cy2-cy1)**2)
        angle = math.atan2(cy2-cy1, cx2-cx1)
        bpy.ops.mesh.primitive_cube_add(size=1, location=(mid_x*(1-z_level/16), mid_y*(1-z_level/16), z_level))
        beam = bpy.context.active_object
        beam.name = f'Brace_{z_level}_{i}'
        beam.scale = (length*0.4, 0.03, 0.03)
        beam.rotation_euler = (0, 0, angle)
        beam.parent = root

bpy.context.view_layer.update()""",
    },
    {
        "category": "architecture",
        "prompt": "Create a simple house with a roof",
        "plan": [
            "Clear default scene objects except Camera",
            "Create a cube 'HouseBody' scaled to (3, 4, 2.5) for the main structure",
            "Create a cone 'Roof' with 4 vertices, scaled wide and flat, positioned on top of HouseBody",
            "Create a cube 'Door' scaled thin and tall, positioned at front face of house",
            "Create a cube 'Window_L' and 'Window_R' as thin squares on front face",
            "Create a cylinder 'Chimney' on one side of the roof",
            "Create wall material 'WallMat' (cream color) and apply to HouseBody",
            "Create roof material 'RoofMat' (dark red) and apply to Roof",
            "Add Sun lamp and set camera angle",
        ],
        "sample_code": """\
# Main house body
bpy.ops.object.select_all(action='DESELECT')
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 1.25))
house = bpy.context.active_object
house.name = 'HouseBody'
house.scale = (3, 4, 2.5)
bpy.context.view_layer.update()

# Roof as cone with 4 sides
bpy.ops.mesh.primitive_cone_add(vertices=4, radius1=4.5, depth=2.5, location=(0, 0, 3.75))
roof = bpy.context.active_object
roof.name = 'Roof'
roof.rotation_euler = (0, 0, 0.785)  # 45 degrees to align with house
bpy.context.view_layer.update()""",
    },
    # ── CHARACTERS / ORGANIC ──
    {
        "category": "character",
        "prompt": "Create a golden monkey head (Suzanne)",
        "plan": [
            "Clear default scene objects except Camera",
            "Add Suzanne (monkey head) primitive named 'MonkeyHead' at origin with size=2",
            "Add Subdivision Surface modifier to 'MonkeyHead' with levels=2 for smooth surface",
            "Apply smooth shading to 'MonkeyHead'",
            "Create gold material 'GoldMat' (Base Color #FFD700, Metallic=1.0, Roughness=0.25)",
            "Apply 'GoldMat' to 'MonkeyHead'",
            "Add 3-point lighting: Key light (Sun), Fill light (Area), Rim light (Spot)",
            "Position camera facing MonkeyHead from front-right angle",
        ],
        "sample_code": """\
# Add Suzanne with subdivision for smooth surface
bpy.ops.object.select_all(action='DESELECT')
bpy.ops.mesh.primitive_monkey_add(size=2, location=(0, 0, 0))
monkey = bpy.context.active_object
monkey.name = 'MonkeyHead'

# Subdivision for smooth surface
subsurf = monkey.modifiers.new(name='Subsurf', type='SUBSURF')
subsurf.levels = 2
subsurf.render_levels = 3

# Smooth shading
bpy.ops.object.shade_smooth()

# Gold material
mat = bpy.data.materials.new(name='GoldMat')
mat.use_nodes = True
nodes = mat.node_tree.nodes
principled = nodes.get('Principled BSDF')
principled.inputs['Base Color'].default_value = (1.0, 0.843, 0.0, 1.0)
principled.inputs['Metallic'].default_value = 1.0
principled.inputs['Roughness'].default_value = 0.25
monkey.data.materials.append(mat)
bpy.context.view_layer.update()""",
    },
    # ── AVATARS / HUMANOID CHARACTERS ──
    {
        "category": "avatar",
        "prompt": "Create a 3D humanoid avatar",
        "plan": [
            "Clear default scene objects except Camera",
            "Create UV sphere 'Head' at (0,0,1.7) with radius=0.15, apply SubSurf levels=2",
            "Create cylinder 'Neck' at (0,0,1.55) with radius=0.05, depth=0.1",
            "Create cube 'Torso' at (0,0,1.25) scaled to (0.3,0.15,0.4), add SubSurf levels=1",
            "Create cube 'Hips' at (0,0,0.95) scaled to (0.25,0.15,0.15)",
            "Create cylinders 'UpperArm_L','UpperArm_R' at shoulder positions, radius=0.04, depth=0.3",
            "Create cylinders 'LowerArm_L','LowerArm_R' at elbow positions, radius=0.035, depth=0.28",
            "Create cubes 'Hand_L','Hand_R' at wrist positions, scaled small",
            "Create cylinders 'UpperLeg_L','UpperLeg_R' at hip positions, radius=0.06, depth=0.4",
            "Create cylinders 'LowerLeg_L','LowerLeg_R' at knee positions, radius=0.045, depth=0.38",
            "Create cubes 'Foot_L','Foot_R' at ankle positions, elongated forward",
            "Create skin material 'SkinMat' (Base Color #DEB887, Roughness=0.7, Metallic=0)",
            "Create clothing material 'ClothMat' (blue, Roughness=0.8)",
            "Apply SkinMat to Head, Neck, Hands; ClothMat to Torso, Hips, Arms, Legs",
            "Apply smooth shading to ALL parts, parent all to Empty 'AvatarRoot'",
            "Add 3-point lighting and position camera at eye level",
        ],
        "sample_code": """\
import math
# Head
bpy.ops.object.select_all(action='DESELECT')
bpy.ops.mesh.primitive_uv_sphere_add(radius=0.15, segments=32, ring_count=16, location=(0, 0, 1.7))
head = bpy.context.active_object
head.name = 'Head'
subsurf = head.modifiers.new(name='SubSurf', type='SUBSURF')
subsurf.levels = 2
subsurf.render_levels = 3
bpy.ops.object.shade_smooth()

# Torso with SubSurf for organic shape
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 1.25))
torso = bpy.context.active_object
torso.name = 'Torso'
torso.scale = (0.3, 0.15, 0.4)
subsurf = torso.modifiers.new(name='SubSurf', type='SUBSURF')
subsurf.levels = 1

# Skin material
mat_skin = bpy.data.materials.new(name='SkinMat')
mat_skin.use_nodes = True
bsdf = mat_skin.node_tree.nodes.get('Principled BSDF')
bsdf.inputs['Base Color'].default_value = (0.87, 0.72, 0.53, 1.0)
bsdf.inputs['Roughness'].default_value = 0.7
bsdf.inputs['Metallic'].default_value = 0.0
bsdf.inputs['Subsurface Weight'].default_value = 0.15
head.data.materials.append(mat_skin)

# Arms — symmetric using loop
for side, sx in [('_L', -1), ('_R', 1)]:
    bpy.ops.mesh.primitive_cylinder_add(radius=0.04, depth=0.3, location=(sx * 0.35, 0, 1.35))
    arm = bpy.context.active_object
    arm.name = f'UpperArm{side}'
    arm.rotation_euler = (0, 0, sx * 0.1)
    bpy.ops.object.shade_smooth()
bpy.context.view_layer.update()""",
    },
    {
        "category": "avatar",
        "prompt": "Create a stylized cartoon character",
        "plan": [
            "Clear default scene objects except Camera",
            "Create large UV sphere 'Head' at (0,0,1.5) radius=0.25 — cartoon proportions (big head)",
            "Create UV spheres 'Eye_L','Eye_R' as white spheres on face",
            "Create small spheres 'Pupil_L','Pupil_R' as black pupils on eyes",
            "Create small sphere 'Nose' positioned at face center",
            "Create half-torus or curve 'Mouth' below nose",
            "Create rounded cube 'Body' at (0,0,0.9) with SubSurf — short and wide (chibi style)",
            "Create cylinders 'Arm_L','Arm_R' — short stubby arms",
            "Create spheres 'Hand_L','Hand_R' — cartoon mitten hands",
            "Create cylinders 'Leg_L','Leg_R' — short legs",
            "Create rounded cubes 'Foot_L','Foot_R' — oversized cartoon feet",
            "Create bright colorful materials: skin, shirt, pants, shoes",
            "Apply materials to all parts, smooth shading everywhere",
            "Parent all to 'CharacterRoot' Empty",
            "Add studio lighting (key + fill + rim)",
        ],
        "sample_code": """\
# Cartoon character — big head, small body (chibi proportions)
bpy.ops.object.select_all(action='DESELECT')

# Big cartoon head
bpy.ops.mesh.primitive_uv_sphere_add(radius=0.25, segments=32, ring_count=16, location=(0, 0, 1.5))
head = bpy.context.active_object
head.name = 'Head'
head.modifiers.new(name='SubSurf', type='SUBSURF').levels = 2
bpy.ops.object.shade_smooth()

# Eyes — white spheres
for side, sx in [('_L', -0.08), ('_R', 0.08)]:
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.05, location=(sx, -0.2, 1.55))
    eye = bpy.context.active_object
    eye.name = f'Eye{side}'
    bpy.ops.object.shade_smooth()
    # White eye material
    mat_eye = bpy.data.materials.new(name=f'EyeWhite{side}')
    mat_eye.use_nodes = True
    bsdf = mat_eye.node_tree.nodes.get('Principled BSDF')
    bsdf.inputs['Base Color'].default_value = (1.0, 1.0, 1.0, 1.0)
    bsdf.inputs['Roughness'].default_value = 0.1
    eye.data.materials.append(mat_eye)
    # Pupil
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.025, location=(sx, -0.24, 1.55))
    pupil = bpy.context.active_object
    pupil.name = f'Pupil{side}'
    mat_pupil = bpy.data.materials.new(name=f'PupilMat{side}')
    mat_pupil.use_nodes = True
    mat_pupil.node_tree.nodes.get('Principled BSDF').inputs['Base Color'].default_value = (0.02, 0.02, 0.02, 1.0)
    pupil.data.materials.append(mat_pupil)

# Short round body (chibi)
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0.95))
body = bpy.context.active_object
body.name = 'Body'
body.scale = (0.22, 0.15, 0.3)
body.modifiers.new(name='SubSurf', type='SUBSURF').levels = 2
bpy.ops.object.shade_smooth()
bpy.context.view_layer.update()""",
    },
    {
        "category": "avatar",
        "prompt": "Create a robot character",
        "plan": [
            "Clear default scene objects except Camera",
            "Create cube 'RobotHead' at (0,0,1.8) with Bevel modifier for rounded edges",
            "Create cylinder 'Eye_L','Eye_R' as lens-like eyes on face, emissive material",
            "Create cube 'RobotTorso' at (0,0,1.3) — main body, larger and boxy",
            "Create cylinder 'Neck' connecting head to torso",
            "Create cylinders 'Arm_L','Arm_R' — articulated robot arms",
            "Create spheres 'Joint_L','Joint_R' at elbows — visible ball joints",
            "Create cubes 'Forearm_L','Forearm_R' below joints",
            "Create cylinders 'Leg_L','Leg_R' — robot legs",
            "Create cubes 'Foot_L','Foot_R' — flat robot feet",
            "Create metallic material 'RobotMetal' (silver, Metallic=0.9, Roughness=0.2)",
            "Create emissive material 'RobotGlow' (cyan emission, strength=5.0) for eyes",
            "Create dark material 'RobotDark' for joints and details",
            "Apply materials, parent all to 'RobotRoot'",
            "Add dramatic lighting — key light + colored rim lights",
        ],
        "sample_code": """\
# Robot head — boxy with beveled edges
bpy.ops.object.select_all(action='DESELECT')
bpy.ops.mesh.primitive_cube_add(size=0.3, location=(0, 0, 1.8))
head = bpy.context.active_object
head.name = 'RobotHead'
bevel = head.modifiers.new(name='Bevel', type='BEVEL')
bevel.width = 0.02
bevel.segments = 3

# Emissive eyes
for side, sx in [('_L', -0.08), ('_R', 0.08)]:
    bpy.ops.mesh.primitive_cylinder_add(radius=0.03, depth=0.02, location=(sx, -0.15, 1.82))
    eye = bpy.context.active_object
    eye.name = f'Eye{side}'
    eye.rotation_euler = (1.5708, 0, 0)
    # Emissive cyan material
    mat_glow = bpy.data.materials.new(name=f'RobotGlow{side}')
    mat_glow.use_nodes = True
    nodes = mat_glow.node_tree.nodes
    bsdf = nodes.get('Principled BSDF')
    bsdf.inputs['Base Color'].default_value = (0.0, 0.8, 1.0, 1.0)
    bsdf.inputs['Emission Color'].default_value = (0.0, 0.8, 1.0, 1.0)
    bsdf.inputs['Emission Strength'].default_value = 5.0
    eye.data.materials.append(mat_glow)

# Metallic body material
mat_metal = bpy.data.materials.new(name='RobotMetal')
mat_metal.use_nodes = True
bsdf = mat_metal.node_tree.nodes.get('Principled BSDF')
bsdf.inputs['Base Color'].default_value = (0.7, 0.7, 0.75, 1.0)
bsdf.inputs['Metallic'].default_value = 0.9
bsdf.inputs['Roughness'].default_value = 0.2
head.data.materials.append(mat_metal)

# Torso
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 1.3))
torso = bpy.context.active_object
torso.name = 'RobotTorso'
torso.scale = (0.25, 0.15, 0.35)
torso.modifiers.new(name='Bevel', type='BEVEL').width = 0.015
torso.data.materials.append(mat_metal)
bpy.context.view_layer.update()""",
    },
    # ── FURNITURE ──
    {
        "category": "furniture",
        "prompt": "Create a wooden chair",
        "plan": [
            "Clear default scene objects except Camera",
            "Create a flat cube 'Seat' scaled to (0.5, 0.5, 0.05) at z=0.45 for the seat",
            "Create four cylinders for legs: 'Leg_FL','Leg_FR','Leg_BL','Leg_BR' at each seat corner",
            "Create a flat cube 'Backrest' scaled tall and thin, positioned behind the seat",
            "Create two cylinders 'BackSupport_L','BackSupport_R' connecting backrest to seat",
            "Create wood material 'WoodMat' (brown, Roughness=0.7, Metallic=0)",
            "Apply 'WoodMat' to all chair parts",
            "Add subtle Bevel modifier to Seat and Backrest for realistic edges",
            "Position camera and add lighting",
        ],
        "sample_code": """\
# Chair seat
bpy.ops.object.select_all(action='DESELECT')
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0.45))
seat = bpy.context.active_object
seat.name = 'Seat'
seat.scale = (0.5, 0.5, 0.05)

# Four legs
leg_positions = [
    ('Leg_FL', -0.4, -0.4), ('Leg_FR', 0.4, -0.4),
    ('Leg_BL', -0.4, 0.4), ('Leg_BR', 0.4, 0.4),
]
for name, lx, ly in leg_positions:
    bpy.ops.object.select_all(action='DESELECT')
    bpy.ops.mesh.primitive_cylinder_add(radius=0.03, depth=0.45, location=(lx, ly, 0.225))
    leg = bpy.context.active_object
    leg.name = name

# Backrest
bpy.ops.object.select_all(action='DESELECT')
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0.45, 0.72))
back = bpy.context.active_object
back.name = 'Backrest'
back.scale = (0.5, 0.04, 0.3)
bpy.context.view_layer.update()""",
    },
    # ── VEHICLES ──
    {
        "category": "vehicle",
        "prompt": "Create a simple car",
        "plan": [
            "Clear default scene objects except Camera",
            "Create a cube 'CarBody' scaled to (2, 1, 0.5) as the main body",
            "Create a cube 'CarCabin' scaled smaller, on top of CarBody, slightly back",
            "Use bmesh to round the cabin edges by scaling vertices",
            "Create four cylinders 'Wheel_FL','Wheel_FR','Wheel_BL','Wheel_BR' as wheels rotated 90° on X",
            "Create four torus 'Tire_FL' through 'Tire_BR' around each wheel",
            "Create 'CarPaintMat' (glossy red, Metallic=0.3, Roughness=0.1) and apply to body+cabin",
            "Create 'TireMat' (dark rubber, Roughness=0.9) and apply to tires",
            "Create 'ChromeMat' (Metallic=1.0, Roughness=0.05) and apply to wheels",
            "Apply smooth shading to body and cabin",
            "Add ground plane and position camera",
        ],
        "sample_code": """\
# Car body
bpy.ops.object.select_all(action='DESELECT')
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0.5))
body = bpy.context.active_object
body.name = 'CarBody'
body.scale = (2, 1, 0.5)

# Cabin
bpy.ops.mesh.primitive_cube_add(size=1, location=(-0.2, 0, 1.1))
cabin = bpy.context.active_object
cabin.name = 'CarCabin'
cabin.scale = (1.2, 0.9, 0.45)

# Wheels
import math
wheel_positions = [
    ('Wheel_FL', 1.3, 0.9, 0.3), ('Wheel_FR', 1.3, -0.9, 0.3),
    ('Wheel_BL', -1.1, 0.9, 0.3), ('Wheel_BR', -1.1, -0.9, 0.3),
]
for name, wx, wy, wz in wheel_positions:
    bpy.ops.object.select_all(action='DESELECT')
    bpy.ops.mesh.primitive_cylinder_add(radius=0.3, depth=0.15, location=(wx, wy, wz))
    wheel = bpy.context.active_object
    wheel.name = name
    wheel.rotation_euler = (math.pi / 2, 0, 0)
bpy.context.view_layer.update()""",
    },
    # ── PROPS / OBJECTS ──
    {
        "category": "prop",
        "prompt": "Create a table with objects on it",
        "plan": [
            "Clear default scene objects except Camera",
            "Create flat cube 'TableTop' scaled to (1.5, 0.8, 0.04) at z=0.75",
            "Create four cylinder legs 'TableLeg_1' through '4' at corners",
            "Create a UV sphere 'Vase' on the table, scaled tall and narrow",
            "Create a small cone 'Cup' on the table near the vase",
            "Create wood material 'TableWoodMat' and apply to table parts",
            "Create ceramic material 'CeramicMat' (white, slight gloss) for vase",
            "Position camera and add area light above table",
        ],
        "sample_code": """\
# Table top
bpy.ops.object.select_all(action='DESELECT')
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0.75))
top = bpy.context.active_object
top.name = 'TableTop'
top.scale = (1.5, 0.8, 0.04)

# Table legs
leg_pos = [(-1.3, -0.65), (1.3, -0.65), (-1.3, 0.65), (1.3, 0.65)]
for i, (lx, ly) in enumerate(leg_pos, 1):
    bpy.ops.object.select_all(action='DESELECT')
    bpy.ops.mesh.primitive_cylinder_add(radius=0.04, depth=0.75, location=(lx, ly, 0.375))
    leg = bpy.context.active_object
    leg.name = f'TableLeg_{i}'
bpy.context.view_layer.update()""",
    },
]

# ── Category index for quick lookup ──
_CATEGORY_INDEX: dict[str, list[FewShotExample]] = {}
for _ex in FEW_SHOT_LIBRARY:
    _CATEGORY_INDEX.setdefault(_ex["category"], []).append(_ex)

# Keywords mapped to categories for matching user prompts
CATEGORY_KEYWORDS: dict[str, list[str]] = {
    "architecture": ["tower", "building", "house", "castle", "bridge", "skyscraper", "temple",
                      "church", "torre", "edificio", "casa", "castillo", "puente"],
    "avatar": ["avatar", "humanoid", "person", "human", "body", "mannequin", "character",
               "robot", "android", "mech", "cartoon", "chibi", "stylized", "figure",
               "avatár", "humanoide", "persona", "humano", "cuerpo", "maniquí",
               "personaje", "robot", "androide", "caricatura"],
    "character": ["monkey", "head", "face", "creature", "animal", "dragon", "cat", "dog",
                  "mono", "cabeza", "cara", "criatura", "dragón", "gato", "perro"],
    "furniture": ["chair", "table", "desk", "shelf", "bed", "sofa", "bench", "cabinet",
                  "silla", "mesa", "escritorio", "estante", "cama", "sofá"],
    "vehicle": ["car", "truck", "bike", "airplane", "ship", "boat", "train",
                "carro", "auto", "camión", "avión", "barco", "tren"],
    "prop": ["lamp", "vase", "cup", "bottle", "sword", "shield", "tool",
             "lámpara", "vaso", "copa", "botella", "espada", "escudo"],
}


def get_few_shot_for_prompt(prompt: str) -> str:
    """Find the best matching few-shot example for a given prompt.

    Returns formatted context string with plan and sample code, or empty string
    if no good match is found.
    """
    prompt_lower = prompt.lower()

    # Find matching category
    best_category = None
    best_score = 0
    for category, keywords in CATEGORY_KEYWORDS.items():
        score = sum(1 for kw in keywords if kw in prompt_lower)
        if score > best_score:
            best_score = score
            best_category = category

    if not best_category or best_category not in _CATEGORY_INDEX:
        return ""

    # Get the best example from the category
    examples = _CATEGORY_INDEX[best_category]
    # Pick the one with most keyword overlap
    best_example = examples[0]
    best_overlap = 0
    for ex in examples:
        overlap = sum(1 for word in ex["prompt"].lower().split() if word in prompt_lower)
        if overlap > best_overlap:
            best_overlap = overlap
            best_example = ex

    # Format as context
    plan_str = "\n".join(f"  {i+1}. {step}" for i, step in enumerate(best_example["plan"]))
    # Show full sample code for architecture examples (monolithic blocks are large)
    max_code = 3000 if best_category == "architecture" else 1000
    code_preview = best_example["sample_code"][:max_code]
    if len(best_example["sample_code"]) > max_code:
        code_preview += "\n  # ... (truncated)"

    return f"""## Reference Example: {best_example['prompt']}
Plan ({len(best_example['plan'])} steps):
{plan_str}

Sample code (key step):
{code_preview}
"""
