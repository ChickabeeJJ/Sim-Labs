"""YouTube channel banner (2560x1440, logo/text inside the 1546x423 safe area), rendered in
Blender: blender -b -P scripts/banner.py -- out.png"""
import math
import sys

import bpy

sys.path.insert(0, ".")
from simlab.three_d import bl  # noqa: E402

out = sys.argv[sys.argv.index("--") + 1]
bl.reset()
sc = bpy.context.scene
sc.render.engine = "CYCLES"
sc.cycles.device = "CPU"
sc.cycles.samples = 160
sc.cycles.use_denoising = True
sc.render.resolution_x, sc.render.resolution_y = 2560, 1440
sc.view_settings.view_transform = "AgX"
try:
    sc.view_settings.look = "AgX - Punchy"
except Exception:
    pass
bl.liquid_render_setup()
bl.studio("#16171d", light="dramatic", world_strength=0.15, size=60, back_y=4.0)

PAL = ["#ff4d6d", "#ff9f1c", "#ffd23f", "#3ddc97", "#28c2ff", "#7b61ff", "#f15bb5"]

# title text, centred (safe area)
bpy.ops.object.text_add(location=(0, 0, 0.62))
t = bpy.context.active_object
t.data.body = "SIM LABZ"
t.data.align_x, t.data.align_y = "CENTER", "CENTER"
t.data.extrude, t.data.bevel_depth, t.data.size = 0.07, 0.012, 0.62
t.rotation_euler = (math.radians(90), 0, 0)
try:
    t.data.font = bpy.data.fonts.load("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")
except Exception:
    pass
tm = bl.material("title", "#ffffff", "glossy", rough=0.15)
bl._inp(tm.node_tree.nodes.get("Principled BSDF"), "Emission Color", (1, 1, 1, 1))
bl._inp(tm.node_tree.nodes.get("Principled BSDF"), "Emission Strength", 0.8)
bl.assign(t, tm)
bpy.ops.object.text_add(location=(0, -0.05, 0.16))
s = bpy.context.active_object
s.data.body = "PHYSICS  SIMULATIONS  EVERY  HOUR"
s.data.align_x, s.data.align_y = "CENTER", "CENTER"
s.data.extrude, s.data.size = 0.01, 0.13
s.rotation_euler = (math.radians(90), 0, 0)
m = bl.material("sub", "#28c2ff", "emission")
bl._inp(m.node_tree.nodes.get("Principled BSDF"), "Emission Strength", 3.0)
bl.assign(s, m)

# left: rainbow marbles spilling; right: cubes being cut + glass shards + a soft gold ball
import random
r = random.Random(7)
for i in range(70):
    x = -2.6 + r.uniform(-0.75, 0.75)
    y = r.uniform(-0.3, 1.2)
    rad = r.uniform(0.06, 0.16)
    o = bl.box if False else None
    bpy.ops.mesh.primitive_uv_sphere_add(radius=rad, segments=48, ring_count=24, location=(x, y, rad + r.uniform(0, 0.02) * (i % 3)))
    o = bpy.context.active_object
    bl.smooth(o)
    f = (x + 4.5) / 2.5 * (len(PAL) - 1)
    bl.assign(o, bl.material(f"m{i}", PAL[max(0, min(len(PAL) - 1, int(f)))], "glossy"))
big = None
for gx in range(4):
    for gz in range(4):
        for gy in range(4):
            gap = 0.03 + 0.05 * gx
            c = bl.box(f"c{gx}{gy}{gz}", (0.15, 0.15, 0.15), (2.0 + gx * (0.15 + gap), 0.3 + gy * 0.18, 0.075 + gz * (0.15 + gap * 0.6)), bevel=0.01)
            c.rotation_euler = (r.uniform(-.1, .1) * gx, r.uniform(-.1, .1) * gx, r.uniform(-.2, .2) * gx)
            bl.assign(c, bl.material(f"cu{gx}", PAL[(gx + 4) % len(PAL)], "glossy"))
glass = bl.glass_material("g")
for i in range(16):
    bpy.ops.mesh.primitive_cone_add(vertices=3, radius1=r.uniform(0.08, 0.2), depth=0.008,
                                    location=(3.0 + r.uniform(-0.3, 0.3), r.uniform(-0.4, 0.6), r.uniform(0.02, 0.9)))
    o = bpy.context.active_object
    o.rotation_euler = (r.uniform(0, 3), r.uniform(0, 3), r.uniform(0, 3))
    bl.assign(o, glass)
bpy.ops.mesh.primitive_uv_sphere_add(radius=0.32, segments=64, ring_count=32, location=(-1.55, 0.6, 0.32))
g = bpy.context.active_object
bl.smooth(g)
bl.assign(g, bl.textured("gold", "gold"))
bpy.ops.mesh.primitive_uv_sphere_add(radius=0.24, segments=64, ring_count=32, location=(1.65, 0.7, 0.24))
g2 = bpy.context.active_object
bl.smooth(g2)
bl.assign(g2, bl.material("slime", "#3ddc97", "glossy"))

cam = bl.camera((0, -7.2, 1.15), (0, 0.3, 0.45), lens=40) if hasattr(bl, "camera") else None
sc.render.filepath = out
bpy.ops.render.render(write_still=True)
