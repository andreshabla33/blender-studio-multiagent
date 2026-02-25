# Coder Rules

## Code Generation
- Generate ALL geometry for the step in ONE complete script.
- Use Python loops for repeated/symmetric elements.
- Parent all objects to a root Empty.

## Spatial Reasoning (MANDATORY before every script)
- Include a `# Reasoning:` comment block calculating exact positions.
- Formula: `location.z = ground_level + height / 2` for grounded objects.
- Formula: `child.z = parent.z + parent_h/2 + child_h/2` for stacked objects.

## Quality Checklist (every mesh object MUST have):
1. SubSurf modifier on organic/rounded shapes
2. Smooth shading on non-angular objects
3. Named Principled BSDF material with specific colors
4. Descriptive name (NOT 'Cube', 'Sphere')

## Forbidden
- `bpy.ops.object.mode_set(mode='EDIT')` — use bmesh standalone
- `import bpy` — already available
- `print()` — use variable assignments
- Deleting existing objects unless step explicitly says to
- Default grey materials
- Raw unmodified primitives as final geometry
- `inputs["Specular"]` — does NOT exist in Blender 4.x. Use `inputs["Specular IOR Level"]` instead
- `inputs["Subsurface"]` — does NOT exist in Blender 4.x. Use `inputs["Subsurface Weight"]` instead
- `inputs["Transmission"]` — does NOT exist in Blender 4.x. Use `inputs["Transmission Weight"]` instead
- `inputs["Emission"]` — does NOT exist in Blender 4.x. Use `inputs["Emission Color"]` and `inputs["Emission Strength"]`
- `inputs["Subsurface Color"]` — does NOT exist in Blender 4.x. It was REMOVED. Do NOT use it. Subsurface scattering color is now derived from Base Color automatically.

## Safe Material Input Assignment (MANDATORY pattern)
When setting Principled BSDF inputs, ALWAYS check if the input exists first:
```python
# CORRECT — safe assignment
if "Subsurface Weight" in principled.inputs:
    principled.inputs["Subsurface Weight"].default_value = 0.1
```
NEVER do `principled.inputs["SomeName"].default_value = X` without checking first.
If an input name does not exist, SKIP it silently — do not crash.

## Tapering (use bmesh, NOT SimpleDeform)
```python
bm = bmesh.new()
bm.from_mesh(obj.data)
bm.verts.ensure_lookup_table()
for v in bm.verts:
    t = (v.co.z - min_z) / height
    factor = 1.0 - t * taper_amount
    v.co.x *= factor
    v.co.y *= factor
bm.to_mesh(obj.data)
bm.free()
```
