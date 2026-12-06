"""Outside of the sunken storage block (block4_basement): roof edge, hatch, vents, handrails, stair lamp.
The room itself stays in BuildingAssembler._build_basement_lab. "UpperDetail" goes away with the roof.
blender -b --factory-startup -P art_src/estate/build_basement.py"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from estate_kit import Part, Face, box, tube, rect, level, CON, PAINT, GLOW, MODELS, STEEL, DARK, FLASH, RAIL

for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
W, D, FY = 10.0, 9.0, -1.6
ROOF = FY + 2.30 + 0.24
g, up = Part("Ground"), Part("Upper")
Z = Face((0, 0, 1), 0)
hw, hd = W / 2 + 0.08, D / 2 + 0.08
k = [0.0]


def col(t=1.0):
    k[0] = (k[0] + 0.21) % 1.0
    return (t, t * 0.985, t * 0.96, k[0])


# roof kerb in lengths, metal cap, hatch, vents
for i in range(4):
    a, b = -hw + i * hw / 2, -hw + (i + 1) * hw / 2
    for z0, z1 in ((-hd, -hd + 0.28), (hd - 0.28, hd)):
        box(up, CON, Z, a + 0.008, b - 0.008, ROOF - 0.26, ROOF + 0.24, z0 - 0.02, z1 + 0.02, col(), 0.03)
        box(up, PAINT, Z, a, b, ROOF + 0.23, ROOF + 0.28, z0 - 0.06, z1 + 0.06, FLASH, 0.012)
for i in range(3):
    a, b = -hd + 0.3 + i * (2 * hd - 0.6) / 3, -hd + 0.3 + (i + 1) * (2 * hd - 0.6) / 3
    for x0, x1 in ((-hw, -hw + 0.28), (hw - 0.28, hw)):
        box(up, CON, Z, x0 - 0.02, x1 + 0.02, ROOF - 0.26, ROOF + 0.24, a + 0.008, b - 0.008, col(), 0.03)
        box(up, PAINT, Z, x0 - 0.06, x1 + 0.06, ROOF + 0.23, ROOF + 0.28, a, b, FLASH, 0.012)
box(up, CON, Z, 1.2, 2.5, ROOF, ROOF + 0.4, -1.7, -0.4, col(0.9), 0.03)
box(up, PAINT, Z, 1.12, 2.58, ROOF + 0.4, ROOF + 0.48, -1.78, -0.32, (0.09, 0.10, 0.095), 0.015)
tube(up, PAINT, [(1.7, ROOF + 0.5, -1.0), (1.7, ROOF + 0.58, -1.0), (2.0, ROOF + 0.58, -1.0), (2.0, ROOF + 0.5, -1.0)], 0.015, STEEL, 4)
for x, z, h in ((-2.8, 2.4, 0.7), (-1.9, 2.5, 0.5), (3.4, 2.2, 0.6)):
    tube(up, PAINT, [(x, ROOF, z), (x, ROOF + h, z)], 0.1, STEEL, 8)
    tube(up, PAINT, [(x, ROOF + h, z), (x, ROOF + h + 0.1, z)], 0.17, FLASH, 8)
box(up, PAINT, Z, -1.0, 0.1, ROOF, ROOF + 0.62, -2.9, -2.1, (0.21, 0.21, 0.20), 0.025)
for i in range(5):
    box(up, PAINT, Z, -0.95, 0.05, ROOF + 0.12 + i * 0.09, ROOF + 0.15 + i * 0.09, -2.1, -2.08, DARK, 0)

# stair: handrails on both cheeks, coping, lamp on the wall
sx, sw = -W / 2 + 1.0, 1.76
z0, z1 = -D / 2 - 3.15, -D / 2 + 0.3
for s in (-1, 1):
    x = sx + s * (sw / 2 + 0.14)
    box(g, CON, Z, x - 0.16, x + 0.16, 0.50, 0.62, z0, -D / 2, col(0.95), 0.03)
    tube(g, PAINT, [(x, 0.6, z0 + 0.2), (x, 1.45, z0 + 0.2), (x, 1.45, -D / 2 - 0.05)], 0.024, RAIL, 5)
    for zz in (z0 + 1.2, z0 + 2.2):
        tube(g, PAINT, [(x, 0.6, zz), (x, 1.45, zz)], 0.018, RAIL, 4)
    tube(g, PAINT, [(x, 1.02, z0 + 0.2), (x, 1.02, -D / 2 - 0.05)], 0.014, RAIL, 4)
F = Face((0, 0, -1), D / 2)
box(g, PAINT, F, 1.95, 2.25, 0.25, 0.38, 0.0, 0.22, STEEL, 0.01, ('back',))
box(g, GLOW, F, 1.98, 2.22, 0.18, 0.25, 0.02, 0.20, (1.0, 0.75, 0.42), 0, ('back',))

for part in (g, up):
    print("EST", *part.to_object()[1:])
bpy.ops.export_scene.gltf(filepath=os.path.join(MODELS, "basement_dress.glb"), export_format='GLB', export_yup=True, export_apply=True,
                          export_vertex_color='ACTIVE', export_all_vertex_colors=False, export_texcoords=False)
