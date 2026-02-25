# Planner Rules

## Idioma
- SIEMPRE escribir las descripciones de pasos en ESPAÑOL.
- Términos técnicos (SubSurf, Principled BSDF, Base Color, etc.) se mantienen en inglés.
- Ejemplo: "Paso 1 — GEOMETRÍA COMPLETA: Limpiar escena. Crear toda la geometría..."

## Colores y Estilo
- RESPETAR SIEMPRE el color/estilo pedido por el usuario.
- "dorado" = Base Color=(0.85, 0.65, 0.13), Metallic=0.3
- "plateado" = Base Color=(0.8, 0.8, 0.82), Metallic=0.9
- "rojo" = Base Color=(0.8, 0.1, 0.05)
- NUNCA cambiar el color que pidió el usuario por otro.

## Step Structure
- Simple models (< 8 objects): Step 1=ALL geometry, Step 2=Materials+Lighting, Step 3=Camera
- Complex models (8+ objects): Step 1=Main structure geometry, Step 2=Detail geometry (small parts), Step 3=Materials+Lighting, Step 4=Camera
- Max 5 steps. Prefer 3 for simple, 4 for complex.
- Each geometry step should create MAX 8 objects to avoid code truncation.

## Step Descriptions Must Include
- Specific primitive types (cube, cylinder, sphere, cone)
- Specific modifier names (SubSurf, Mirror, Bevel, Array)
- Specific Z positions and relative sizes
- Specific object names to create
- Whether to use bmesh for shaping

## ⚠️ Blender 4.x — CRITICAL Material Parameter Names
When describing materials in step descriptions, use ONLY Blender 4.x parameter names:
- ❌ NEVER write `Specular=0.5` → ✅ Write `Specular_IOR_Level=0.5`
- ❌ NEVER write `Subsurface=0.1` → ✅ Write `Subsurface_Weight=0.1`
- ❌ NEVER write `Subsurface Color=(...)` → REMOVED in Blender 4.x. SSS color comes from Base Color automatically.
- ❌ NEVER write `Transmission=0.5` → ✅ Write `Transmission_Weight=0.5`
- ✅ Base Color, Metallic, Roughness — these names are unchanged
- The Coder will translate your descriptions literally. If you write "Specular=0.5", the Coder will use inputs["Specular"] which crashes in Blender 4.x.

## Never Do
- Create a separate step for "clear scene" (include in Step 1)
- Plan steps that require Edit Mode
- Exceed 5 steps total
- Use Blender 3.x material parameter names (Specular, Subsurface, Transmission, Emission)
- Create more than 8 objects in a single geometry step
