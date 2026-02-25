"""Curated collection of working bpy code examples for RAG indexing.

Each example is a real, tested snippet that the Coder agent can reference
when generating code for similar tasks.
"""

BPY_EXAMPLES: list[dict[str, str]] = [
    # ── Object Creation ──
    {
        "category": "creation",
        "title": "Create a cube at a specific location",
        "code": """bpy.ops.mesh.primitive_cube_add(size=2, location=(0, 0, 1))
obj = bpy.context.active_object
obj.name = "MyCube"
bpy.context.view_layer.update()""",
    },
    {
        "category": "creation",
        "title": "Create a UV sphere with custom segments",
        "code": """bpy.ops.mesh.primitive_uv_sphere_add(
    radius=1.5,
    segments=32,
    ring_count=16,
    location=(3, 0, 0)
)
bpy.context.active_object.name = "MySphere"
""",
    },
    {
        "category": "creation",
        "title": "Create a cylinder with specific dimensions",
        "code": """bpy.ops.mesh.primitive_cylinder_add(
    radius=0.5,
    depth=3,
    vertices=32,
    location=(0, 0, 1.5)
)
bpy.context.active_object.name = "Pillar"
""",
    },
    {
        "category": "creation",
        "title": "Create a plane as ground",
        "code": """bpy.ops.mesh.primitive_plane_add(size=20, location=(0, 0, 0))
bpy.context.active_object.name = "Ground"
""",
    },
    {
        "category": "creation",
        "title": "Create a torus (donut shape)",
        "code": """bpy.ops.mesh.primitive_torus_add(
    major_radius=1.0,
    minor_radius=0.3,
    major_segments=48,
    minor_segments=12,
    location=(0, 0, 2)
)
bpy.context.active_object.name = "Donut"
""",
    },
    {
        "category": "creation",
        "title": "Create a cone",
        "code": """bpy.ops.mesh.primitive_cone_add(
    radius1=1,
    radius2=0,
    depth=2,
    vertices=32,
    location=(0, 0, 1)
)
bpy.context.active_object.name = "Cone"
""",
    },
    {
        "category": "creation",
        "title": "Create text object",
        "code": """bpy.ops.object.text_add(location=(0, 0, 0))
text_obj = bpy.context.active_object
text_obj.data.body = "Hello World"
text_obj.data.size = 1.5
text_obj.data.extrude = 0.1
text_obj.name = "MyText"
""",
    },
    # ── Transforms ──
    {
        "category": "transform",
        "title": "Move, rotate and scale an object",
        "code": """import math
obj = bpy.data.objects["MyCube"]
obj.location = (2, 3, 1)
obj.rotation_euler = (0, 0, math.radians(45))
obj.scale = (1.5, 1.5, 1.5)
bpy.context.view_layer.update()
""",
    },
    {
        "category": "transform",
        "title": "Duplicate an object",
        "code": """src = bpy.data.objects["MyCube"]
new_obj = src.copy()
new_obj.data = src.data.copy()
new_obj.name = "MyCube_Copy"
new_obj.location.x += 3
bpy.context.collection.objects.link(new_obj)
""",
    },
    {
        "category": "transform",
        "title": "Array of objects in a line",
        "code": """import math
for i in range(5):
    bpy.ops.mesh.primitive_cube_add(size=1, location=(i * 2, 0, 0.5))
    bpy.context.active_object.name = f"Cube_{i}"
""",
    },
    {
        "category": "transform",
        "title": "Circular array of objects",
        "code": """import math
count = 8
radius = 5
for i in range(count):
    angle = (2 * math.pi / count) * i
    x = radius * math.cos(angle)
    y = radius * math.sin(angle)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.3, depth=2, location=(x, y, 1))
    bpy.context.active_object.name = f"Pillar_{i}"
    bpy.context.active_object.rotation_euler.z = angle
""",
    },
    # ── Materials ──
    {
        "category": "material",
        "title": "Create and apply a solid color material",
        "code": """obj = bpy.data.objects["MyCube"]
mat = bpy.data.materials.new(name="RedMaterial")
mat.use_nodes = True
bsdf = mat.node_tree.nodes["Principled BSDF"]
bsdf.inputs["Base Color"].default_value = (0.8, 0.1, 0.1, 1.0)
bsdf.inputs["Roughness"].default_value = 0.4
if obj.data.materials:
    obj.data.materials[0] = mat
else:
    obj.data.materials.append(mat)
""",
    },
    {
        "category": "material",
        "title": "Create a metallic gold material",
        "code": """obj = bpy.data.objects["MySphere"]
mat = bpy.data.materials.new(name="Gold")
mat.use_nodes = True
bsdf = mat.node_tree.nodes["Principled BSDF"]
bsdf.inputs["Base Color"].default_value = (1.0, 0.766, 0.336, 1.0)
bsdf.inputs["Metallic"].default_value = 1.0
bsdf.inputs["Roughness"].default_value = 0.2
if obj.data.materials:
    obj.data.materials[0] = mat
else:
    obj.data.materials.append(mat)
""",
    },
    {
        "category": "material",
        "title": "Create a glass/transparent material",
        "code": """obj = bpy.context.active_object
mat = bpy.data.materials.new(name="Glass")
mat.use_nodes = True
bsdf = mat.node_tree.nodes["Principled BSDF"]
bsdf.inputs["Base Color"].default_value = (0.8, 0.9, 1.0, 1.0)
bsdf.inputs["Metallic"].default_value = 0.0
bsdf.inputs["Roughness"].default_value = 0.0
bsdf.inputs["Transmission Weight"].default_value = 1.0
bsdf.inputs["IOR"].default_value = 1.45
mat.blend_method = 'HASHED'
if obj.data.materials:
    obj.data.materials[0] = mat
else:
    obj.data.materials.append(mat)
""",
    },
    {
        "category": "material",
        "title": "Create an emission/glowing material",
        "code": """obj = bpy.context.active_object
mat = bpy.data.materials.new(name="Glow")
mat.use_nodes = True
nodes = mat.node_tree.nodes
links = mat.node_tree.links
bsdf = nodes["Principled BSDF"]
bsdf.inputs["Emission Color"].default_value = (0.0, 0.5, 1.0, 1.0)
bsdf.inputs["Emission Strength"].default_value = 5.0
if obj.data.materials:
    obj.data.materials[0] = mat
else:
    obj.data.materials.append(mat)
""",
    },
    # ── Modifiers ──
    {
        "category": "modifier",
        "title": "Add subdivision surface modifier",
        "code": """obj = bpy.data.objects["MyCube"]
mod = obj.modifiers.new(name="Subdivision", type='SUBSURF')
mod.levels = 2
mod.render_levels = 3
""",
    },
    {
        "category": "modifier",
        "title": "Add mirror modifier",
        "code": """obj = bpy.context.active_object
mod = obj.modifiers.new(name="Mirror", type='MIRROR')
mod.use_axis[0] = True  # X axis
mod.use_axis[1] = False
mod.use_axis[2] = False
""",
    },
    {
        "category": "modifier",
        "title": "Add solidify modifier (give thickness to a plane)",
        "code": """obj = bpy.data.objects["Ground"]
mod = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
mod.thickness = 0.1
mod.offset = -1
""",
    },
    {
        "category": "modifier",
        "title": "Add bevel modifier for rounded edges",
        "code": """obj = bpy.data.objects["MyCube"]
mod = obj.modifiers.new(name="Bevel", type='BEVEL')
mod.width = 0.05
mod.segments = 3
mod.limit_method = 'ANGLE'
""",
    },
    {
        "category": "modifier",
        "title": "Add array modifier",
        "code": """obj = bpy.context.active_object
mod = obj.modifiers.new(name="Array", type='ARRAY')
mod.count = 5
mod.relative_offset_displace = (1.2, 0, 0)
""",
    },
    {
        "category": "modifier",
        "title": "Boolean difference (cut hole)",
        "code": """target = bpy.data.objects["MyCube"]
cutter = bpy.data.objects["MySphere"]
mod = target.modifiers.new(name="Boolean", type='BOOLEAN')
mod.operation = 'DIFFERENCE'
mod.object = cutter
cutter.hide_viewport = True
cutter.hide_render = True
""",
    },
    # ── Lighting ──
    {
        "category": "lighting",
        "title": "Add a point light",
        "code": """bpy.ops.object.light_add(type='POINT', location=(3, -3, 5))
light = bpy.context.active_object
light.name = "KeyLight"
light.data.energy = 1000
light.data.color = (1.0, 0.95, 0.9)
light.data.shadow_soft_size = 0.5
""",
    },
    {
        "category": "lighting",
        "title": "Three-point lighting setup",
        "code": """# Key light
bpy.ops.object.light_add(type='AREA', location=(4, -3, 5))
key = bpy.context.active_object
key.name = "KeyLight"
key.data.energy = 500
key.data.size = 2
key.rotation_euler = (1.0, 0, 0.8)

# Fill light
bpy.ops.object.light_add(type='AREA', location=(-3, -2, 3))
fill = bpy.context.active_object
fill.name = "FillLight"
fill.data.energy = 200
fill.data.size = 3
fill.rotation_euler = (1.2, 0, -0.6)

# Rim/back light
bpy.ops.object.light_add(type='AREA', location=(0, 4, 4))
rim = bpy.context.active_object
rim.name = "RimLight"
rim.data.energy = 300
rim.data.size = 1.5
rim.rotation_euler = (-0.8, 0, 3.14)
""",
    },
    {
        "category": "lighting",
        "title": "Add sun light for outdoor scene",
        "code": """import math
bpy.ops.object.light_add(type='SUN', location=(0, 0, 10))
sun = bpy.context.active_object
sun.name = "Sun"
sun.data.energy = 5
sun.data.angle = math.radians(0.526)
sun.rotation_euler = (math.radians(50), math.radians(10), math.radians(30))
""",
    },
    {
        "category": "lighting",
        "title": "Add HDRI environment lighting",
        "code": """world = bpy.context.scene.world
if world is None:
    world = bpy.data.worlds.new("World")
    bpy.context.scene.world = world
world.use_nodes = True
nodes = world.node_tree.nodes
links = world.node_tree.links
nodes.clear()
bg = nodes.new('ShaderNodeBackground')
bg.inputs['Strength'].default_value = 1.0
bg.inputs['Color'].default_value = (0.05, 0.05, 0.1, 1.0)
output = nodes.new('ShaderNodeOutputWorld')
links.new(bg.outputs['Background'], output.inputs['Surface'])
""",
    },
    # ── Camera ──
    {
        "category": "camera",
        "title": "Set up camera looking at origin",
        "code": """import math
cam = bpy.data.objects.get("Camera")
if cam is None:
    bpy.ops.object.camera_add()
    cam = bpy.context.active_object
cam.location = (7, -7, 5)
cam.rotation_euler = (math.radians(63), 0, math.radians(45))
bpy.context.scene.camera = cam
""",
    },
    {
        "category": "camera",
        "title": "Set camera to isometric view",
        "code": """import math
cam = bpy.data.objects.get("Camera")
if cam is None:
    bpy.ops.object.camera_add()
    cam = bpy.context.active_object
cam.location = (10, -10, 10)
cam.rotation_euler = (math.radians(54.736), 0, math.radians(45))
cam.data.type = 'ORTHO'
cam.data.ortho_scale = 10
bpy.context.scene.camera = cam
""",
    },
    {
        "category": "camera",
        "title": "Track camera to an object",
        "code": """cam = bpy.data.objects["Camera"]
target = bpy.data.objects["MyCube"]
constraint = cam.constraints.new(type='TRACK_TO')
constraint.target = target
constraint.track_axis = 'TRACK_NEGATIVE_Z'
constraint.up_axis = 'UP_Y'
""",
    },
    # ── Scene Management ──
    {
        "category": "scene",
        "title": "Delete all objects in scene",
        "code": """bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
""",
    },
    {
        "category": "scene",
        "title": "Delete default cube",
        "code": """cube = bpy.data.objects.get("Cube")
if cube:
    bpy.data.objects.remove(cube, do_unlink=True)
""",
    },
    {
        "category": "scene",
        "title": "Set render engine to Cycles",
        "code": """bpy.context.scene.render.engine = 'CYCLES'
bpy.context.scene.cycles.samples = 128
bpy.context.scene.cycles.use_denoising = True
""",
    },
    {
        "category": "scene",
        "title": "Set render resolution",
        "code": """scene = bpy.context.scene
scene.render.resolution_x = 1920
scene.render.resolution_y = 1080
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = 'PNG'
""",
    },
    {
        "category": "scene",
        "title": "Set world background color",
        "code": """world = bpy.context.scene.world
if world is None:
    world = bpy.data.worlds.new("World")
    bpy.context.scene.world = world
world.use_nodes = True
bg = world.node_tree.nodes.get("Background")
if bg:
    bg.inputs['Color'].default_value = (0.05, 0.05, 0.08, 1.0)
    bg.inputs['Strength'].default_value = 1.0
""",
    },
    # ── BMesh Operations ──
    {
        "category": "bmesh",
        "title": "Create a custom mesh with bmesh",
        "code": """import bmesh

mesh = bpy.data.meshes.new("CustomMesh")
bm = bmesh.new()

# Create vertices for a simple house shape
v1 = bm.verts.new((-1, -1, 0))
v2 = bm.verts.new((1, -1, 0))
v3 = bm.verts.new((1, 1, 0))
v4 = bm.verts.new((-1, 1, 0))
v5 = bm.verts.new((-1, -1, 2))
v6 = bm.verts.new((1, -1, 2))
v7 = bm.verts.new((1, 1, 2))
v8 = bm.verts.new((-1, 1, 2))
v9 = bm.verts.new((0, -1, 3))  # Roof peak
v10 = bm.verts.new((0, 1, 3))

bm.verts.ensure_lookup_table()

# Create faces
bm.faces.new([v1, v2, v6, v5])  # Front wall
bm.faces.new([v2, v3, v7, v6])  # Right wall
bm.faces.new([v3, v4, v8, v7])  # Back wall
bm.faces.new([v4, v1, v5, v8])  # Left wall
bm.faces.new([v5, v6, v9])      # Front roof
bm.faces.new([v7, v8, v10])     # Back roof
bm.faces.new([v6, v7, v10, v9]) # Right roof
bm.faces.new([v5, v8, v10, v9]) # Left roof (reversed for correct normal)

bm.to_mesh(mesh)
bm.free()

obj = bpy.data.objects.new("House", mesh)
bpy.context.collection.objects.link(obj)
""",
    },
    {
        "category": "bmesh",
        "title": "Extrude faces of a mesh",
        "code": """import bmesh

obj = bpy.data.objects["MyCube"]
bpy.context.view_layer.objects.active = obj
bpy.ops.object.mode_set(mode='EDIT')

bm = bmesh.from_edit_mesh(obj.data)
bm.faces.ensure_lookup_table()

# Select top face (highest Z normal)
for face in bm.faces:
    face.select = face.normal.z > 0.9

# Extrude selected faces
result = bmesh.ops.extrude_face_region(bm, geom=[f for f in bm.faces if f.select])
verts = [e for e in result['geom'] if isinstance(e, bmesh.types.BMVert)]
bmesh.ops.translate(bm, verts=verts, vec=(0, 0, 1))

bmesh.update_edit_mesh(obj.data)
bpy.ops.object.mode_set(mode='OBJECT')
""",
    },
    # ── Animation ──
    {
        "category": "animation",
        "title": "Simple keyframe animation (move object)",
        "code": """obj = bpy.data.objects["MyCube"]
scene = bpy.context.scene

# Frame 1: start position
scene.frame_set(1)
obj.location = (0, 0, 0)
obj.keyframe_insert(data_path="location", frame=1)

# Frame 60: end position
scene.frame_set(60)
obj.location = (5, 0, 3)
obj.keyframe_insert(data_path="location", frame=60)

# Set animation range
scene.frame_start = 1
scene.frame_end = 60
scene.frame_set(1)
""",
    },
    {
        "category": "animation",
        "title": "Rotation animation (spinning object)",
        "code": """import math
obj = bpy.data.objects["MyCube"]

obj.rotation_euler = (0, 0, 0)
obj.keyframe_insert(data_path="rotation_euler", frame=1)

obj.rotation_euler = (0, 0, math.radians(360))
obj.keyframe_insert(data_path="rotation_euler", frame=120)

# Make it linear interpolation
for fc in obj.animation_data.action.fcurves:
    for kp in fc.keyframe_points:
        kp.interpolation = 'LINEAR'
""",
    },
    # ── Import/Export ──
    {
        "category": "io",
        "title": "Export scene as GLTF",
        "code": """bpy.ops.export_scene.gltf(
    filepath="/tmp/scene.glb",
    export_format='GLB',
    use_selection=False,
)
""",
    },
    {
        "category": "io",
        "title": "Export selected objects as FBX",
        "code": """bpy.ops.export_scene.fbx(
    filepath="/tmp/model.fbx",
    use_selection=True,
    apply_scale_options='FBX_SCALE_ALL',
)
""",
    },
    # ── Render ──
    {
        "category": "render",
        "title": "Render current frame to file",
        "code": """scene = bpy.context.scene
scene.render.filepath = "/tmp/render_output.png"
scene.render.image_settings.file_format = 'PNG'
scene.render.resolution_x = 1920
scene.render.resolution_y = 1080
bpy.ops.render.render(write_still=True)
""",
    },
    {
        "category": "render",
        "title": "Setup Cycles GPU rendering",
        "code": """scene = bpy.context.scene
scene.render.engine = 'CYCLES'
prefs = bpy.context.preferences.addons['cycles'].preferences
prefs.compute_device_type = 'CUDA'  # or 'OPTIX' or 'HIP'
prefs.get_devices()
for device in prefs.devices:
    device.use = True
scene.cycles.device = 'GPU'
scene.cycles.samples = 256
scene.cycles.use_denoising = True
""",
    },
]


def get_all_examples() -> list[dict[str, str]]:
    """Return all curated bpy examples."""
    return BPY_EXAMPLES


def get_examples_by_category(category: str) -> list[dict[str, str]]:
    """Return examples filtered by category."""
    return [ex for ex in BPY_EXAMPLES if ex["category"] == category]


def format_example_for_rag(example: dict[str, str]) -> str:
    """Format an example as a RAG document string."""
    return f"## {example['title']}\nCategory: {example['category']}\n\n```python\n{example['code'].strip()}\n```"
