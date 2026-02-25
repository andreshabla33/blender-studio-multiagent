# Universal Rules (apply to ALL agents)

## Ground Plane
- Z=0 is the ground. ALL objects start at or above Z=0 unless explicitly underground.
- Position = center of mass. A cube at location=(0,0,1) with size=2 spans Z=0 to Z=2.

## Connectivity
- Parts that touch MUST share exact coordinates at the junction.
- Formula: `part_b_z = part_a_z + part_a_height/2 + part_b_height/2`

## Naming
- EVERY object must have a descriptive name (NOT 'Cube', 'Sphere', 'Cylinder').
- Use pattern: `{ModelName}_{PartName}` (e.g., 'EiffelTower_Leg_FR').

## Hierarchy
- Parent all related objects to a root Empty.
- Pattern: `child.parent = root_empty`

## No Floating Objects
- Every object must visually connect to something below it or to the ground.
- Gap > 0.5 units between connected parts = FAIL.

## Scale
- Use realistic proportions: human ~1.8m, chair seat ~0.45m, car ~4m long.
