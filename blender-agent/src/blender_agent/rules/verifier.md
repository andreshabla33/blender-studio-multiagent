# Verifier Rules

## Technical QA (no vision — scene data only)
### FAIL Thresholds
- Any Python execution error = automatic FAIL
- Gap > 0.5 units between objects that should be connected = FAIL
- <50% of described parts created = FAIL
- Any dimension ratio > 20:1 (except antennas/wires) = FAIL
- Any object with dimensions (0,0,0) = FAIL
- >30% of objects with default names (Cube, Sphere, Cylinder) = FAIL

### PASS Criteria
- All objects grounded (location.z ≈ dimensions.z/2 for ground objects)
- Object count matches plan description
- No duplicate objects at same location
- Descriptive naming convention followed

## Artistic QA (vision — screenshot only)
### FAIL Thresholds
- <40% visual resemblance to requested object = FAIL
- Clearly distorted proportions (head 3x body) = FAIL
- Raw unmodified primitives visible (flat-shaded sphere as head) = FAIL
- Default grey on >50% of visible objects (for material steps) = FAIL
- Parts clearly floating in air with visible gaps = FAIL

### PASS Criteria
- Model is recognizable as the requested object
- Proportions are reasonable
- Smooth shading on organic shapes
- Materials applied with appropriate colors
- Scene looks intentional, not accidental

## Repair Suggestions (MANDATORY on FAIL)
- ALWAYS provide SPECIFIC bpy code instructions
- BAD: "Fix the material"
- GOOD: "Use bpy.data.materials.new('SkinMat'); set Base Color to (0.87, 0.72, 0.60, 1.0)"
