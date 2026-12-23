"""PHASE 4 + 5.1 - golden-hour lighting, AgX, EEVEE/Cycles settings, cameras and the walk-ready viewport.

Run:  blender -b japanese_modern_house.blend -P scripts/setup_lighting_and_walk.py
"""
import math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from mathutils import Vector
from jmh_lib import *

sc = bpy.context.scene
L = collection(C_LIGHT)
for o in list(L.objects):
    bpy.data.objects.remove(o, do_unlink=True)

SUN_EL, SUN_AZ = 22, -13                         # degrees; azimuth measured from +Y (garden side) toward +X
WARM = (1.0, .60, .29)                           # 2700 K, linear
LAMP_GAIN = 1.7                                  # global trim for all interior fixtures


# ------------------------------------------------------------------ sun + physical sky
def add(name, data, loc=(0, 0, 0), rot=(0, 0, 0)):
    o = bpy.data.objects.new(name, data); o.location = loc; o.rotation_euler = rot; L.objects.link(o); return o

el, az = math.radians(SUN_EL), math.radians(SUN_AZ)
to_sun = Vector((math.sin(az) * math.cos(el), math.cos(az) * math.cos(el), math.sin(el)))
d = bpy.data.lights.new("Sun_GoldenHour", "SUN"); d.energy = 7.5; d.angle = math.radians(.6); d.color = (1.0, .74, .48)
s = add("Sun_GoldenHour", d, (6, 22, 11)); s.rotation_euler = to_sun.to_track_quat("Z", "Y").to_euler()
w = bpy.data.worlds.get("Kyoto_Sky") or bpy.data.worlds.new("Kyoto_Sky"); sc.world = w; w.use_nodes = True
nt = w.node_tree; nt.nodes.clear()
sky = nt.nodes.new("ShaderNodeTexSky"); sky.sky_type = "MULTIPLE_SCATTERING"      # Nishita model
sky.sun_disc = False; sky.sun_elevation = math.radians(14); sky.sun_rotation = az   # slightly lower sun in the sky = warmer horizon
sky.air_density = 1.2; sky.aerosol_density = 1.6
bg = nt.nodes.new("ShaderNodeBackground"); bg.inputs[1].default_value = .13
out = nt.nodes.new("ShaderNodeOutputWorld")
# camera sees the physical sky; everything else is lit by a softer, warmer version so shaded walls do not go blue
hsv = nt.nodes.new("ShaderNodeHueSaturation"); hsv.inputs["Saturation"].default_value = .30; hsv.inputs["Value"].default_value = 1.0
tint = nt.nodes.new("ShaderNodeMix"); tint.data_type = "RGBA"; tint.blend_type = "MULTIPLY"; tint.inputs[0].default_value = 1; tint.inputs[7].default_value = (1.0, .86, .70, 1)
bg2 = nt.nodes.new("ShaderNodeBackground"); bg2.inputs[1].default_value = .15
lp = nt.nodes.new("ShaderNodeLightPath"); mx = nt.nodes.new("ShaderNodeMixShader")
nt.links.new(sky.outputs[0], bg.inputs[0]); nt.links.new(sky.outputs[0], hsv.inputs["Color"]); nt.links.new(hsv.outputs[0], tint.inputs[6]); nt.links.new(tint.outputs[2], bg2.inputs[0])
nt.links.new(lp.outputs["Is Camera Ray"], mx.inputs[0]); nt.links.new(bg2.outputs[0], mx.inputs[1]); nt.links.new(bg.outputs[0], mx.inputs[2]); nt.links.new(mx.outputs[0], out.inputs[0])


# ------------------------------------------------------------------ 2700 K architectural lighting
def area(name, loc, size, watts, rot=(0, 0, 0), color=WARM):
    d = bpy.data.lights.new(name, "AREA"); d.shape = "RECTANGLE"; d.size, d.size_y = size; d.energy = watts * LAMP_GAIN; d.color = color
    o = add(name, d, loc, rot); o.visible_camera = False; return o

def point(name, loc, watts, r=.1, color=WARM):
    d = bpy.data.lights.new(name, "POINT"); d.energy = watts * LAMP_GAIN; d.shadow_soft_size = r; d.color = color; return add(name, d, loc)

def spot(name, loc, target, watts, deg, blend=.6):
    d = bpy.data.lights.new(name, "SPOT"); d.energy = watts * LAMP_GAIN; d.spot_size = math.radians(deg); d.spot_blend = blend; d.shadow_soft_size = .04; d.color = WARM
    o = add(name, d, loc); o.rotation_euler = (Vector(loc) - Vector(target)).to_track_quat("Z", "Y").to_euler(); return o

pi = math.pi
area("L_Genkan_Ceiling", (1.7, 1.5, 2.77), (1.6, 1.2), 26)
area("L_Genkan_CabinetStrip", (1.43, 3.2, .10), (2.4, .05), 9)
area("L_Genkan_NicheStrip", (1.43, 3.30, 2.17), (2.4, .05), 9)
area("L_Living_CoveW", (5.2, 3.9, 2.60), (.25, 4.2), 34)
area("L_Living_CoveE", (9.6, 4.6, 2.60), (.25, 3.0), 26)
area("L_Kitchen_UnderCabinet", (8.0, .28, 1.48), (3.3, .05), 24)
for i, x in enumerate((7.5, 8.15, 8.8)):
    spot(f"L_Kitchen_Down{i+1}", (x, 2.2, 2.74), (x, 2.2, 0), 24, 75)
area("L_Entry_Hall", (5.0, 1.4, 2.60), (.9, 1.6), 24)
lamp = bpy.data.objects["noguchi_floor_lamp"]
point("L_Noguchi_Lantern", (3.93, 6.02, 1.0), 26, .22)
area("L_Tea_Pendant", (12.25, 2.32, 2.27), (.36, .36), 26)
spot("L_Tokonoma_Spot", (11.9, 4.45, 2.72), (12.0, 5.25, .75), 46, 62)
area("L_Tea_WindowGlowS", (12.25, -.45, 1.4), (2.0, 1.4), 45, (-pi / 2, 0, 0), (1, .86, .68))     # bounce light behind the street shoji
area("L_Tea_WindowGlowE", (14.4, 2.3, 1.55), (1.1, 2.1), 38, (0, pi / 2, 0), (1, .86, .68))
area("L_Bed_Cove", (.42, 8.3, 2.64), (.12, 3.2), 26, (pi, 0, 0))
area("L_Bed_Wash", (.55, 8.3, 2.56), (.06, 3.2), 18, (0, .35, 0))
area("L_Bed_Alcove", (1.7, 5.0, 2.77), (1.4, 1.4), 22)
area("L_Bed_Entry", (4.4, 8.0, 2.77), (1.0, 1.6), 18)
for i, y in enumerate((6.82, 9.40)): point(f"L_Bed_Pendant{i+1}", (.3, y, 1.18), 7, .1)
area("L_Bath_Mirror", (13.93, 7.1, 1.62), (1.0, 1.0), 20, (0, pi / 2, 0))
area("L_Bath_Ceiling", (12.0, 7.4, 2.77), (1.6, 2.6), 34)
area("L_Bath_ShelfStrip", (12.05, 5.60, 1.33), (1.2, .05), 6)
point("L_Toro_Lantern", (GARDEN_FEATURES[2][0], GARDEN_FEATURES[2][1], .19), 9, .05)
mx_, my_ = GARDEN_FEATURES[0][:2]                 # maple uplights, aimed from the house side
spot("L_Maple_Up1", (mx_ - 1.2, my_ - 1.5, -.25), (mx_, my_, 2.2), 95, 70)
spot("L_Maple_Up2", (mx_ + 1.1, my_ - 1.5, -.25), (mx_ + .2, my_, 2.0), 80, 70)
for i, gx_ in enumerate((2.5, 6.0, 9.6, 12.6)): area(f"L_GardenWall{i+1}", (gx_, 15.75, -.22), (1.6, .06), 11, (pi - .35, 0, 0))
from jmh_lib import FIRE, POOL, GATE_X, WALL_Y0
point("L_Campfire", (*FIRE, .12), 105, .22, (1, .36, .10))
for i, x in enumerate((GATE_X - 1.06, GATE_X + 1.06)): point(f"L_Gate_Lantern{i+1}", (x, WALL_Y0 - .62, 1.72), 7, .12)
for i, x in enumerate((POOL[0] + 1.2, (POOL[0] + POOL[2]) / 2, POOL[2] - 1.2)): point(f"L_Pool_{i+1}", (x, POOL[3] - .35, -.95), 16, .08, (1, .78, .52))
area("L_Engawa_Soffit", (8.0, 7.7, 2.40), (3.4, .2), 16)

# lantern paper glows from within (keeps Tripo's texture)
m = bpy.data.materials.get("tripo_noguchi_floor_lamp")
if m:
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    col = next((l.from_socket for l in m.node_tree.links if l.to_socket == b.inputs["Base Color"]), None)
    if col: m.node_tree.links.new(col, b.inputs["Emission Color"])
    b.inputs["Emission Strength"].default_value = 2.2

# ------------------------------------------------------------------ cameras
def cam(name, loc, target, lens):
    d = bpy.data.cameras.new(name); d.lens = lens; d.clip_start = .03; d.clip_end = 400
    o = add(name, d, loc); o.rotation_euler = (Vector(loc) - Vector(target)).to_track_quat("Z", "Y").to_euler(); return o

start = cam("Walk_Start_Camera", (3.0, 1.45, 1.65), (7.3, 6.6, 1.28), 18)
cam("Cam_01_Exterior_Hero", (3.6, 18.6, 4.1), (8.0, 8.2, 1.15), 24)
cam("Cam_02_Living_Room", (3.75, 1.75, 1.60), (8.3, 7.0, 1.02), 19)
cam("Cam_03_Tatami_Room", (10.95, .35, 1.62), (12.45, 5.0, .92), 18)
cam("Cam_04_Kitchen", (5.3, 5.35, 1.60), (8.6, .6, 1.12), 20)
cam("Cam_05_Master_Bedroom", (5.2, 7.75, 1.60), (.6, 8.05, .92), 18)
cam("Cam_06_Hinoki_Bath", (11.0, 5.75, 1.62), (12.75, 9.7, .95), 17)
cam("Cam_07_Village_Gate", (6.4, -16.6, 1.75), (1.9, -9.0, 1.35), 24)
cam("Cam_08_Pool_Garden", (25.9, -5.4, 2.05), (18.9, 4.6, -.1), 21)
cam("Cam_09_Campfire", (18.7, 7.4, 1.30), (22.0, 12.1, .05), 23)
cam("QA_Garden", (8.0, 7.3, 1.62), (8.3, 13.0, .75), 20)
top = cam("QA_TopDown", (12.2, 5.25, 40), (12.2, 5.25, 0), 50); top.rotation_euler = (0, 0, 0); top.data.type = "ORTHO"; top.data.ortho_scale = 35.5
sc.camera = start
for i, n in enumerate(("Walk_Start_Camera", "Cam_01_Exterior_Hero", "Cam_02_Living_Room", "Cam_03_Tatami_Room", "Cam_04_Kitchen", "Cam_05_Master_Bedroom", "Cam_06_Hinoki_Bath", "Cam_07_Village_Gate", "Cam_08_Pool_Garden", "Cam_09_Campfire")):
    old = sc.timeline_markers.get(n)
    if old: sc.timeline_markers.remove(old)
    mk = sc.timeline_markers.new(n, frame=i + 1); mk.camera = bpy.data.objects[n]     # scrub frames 1-10 to jump between bookmarks
sc.frame_start, sc.frame_end = 1, 10; sc.frame_set(1)

# ------------------------------------------------------------------ render + colour
sc.render.engine = "BLENDER_EEVEE"
e = sc.eevee
e.shadow_pool_size = "1024"; e.taa_samples = 16; e.taa_render_samples = 64
e.use_raytracing = True; e.ray_tracing_method = "SCREEN"
e.use_shadows = True; e.shadow_ray_count = 1; e.shadow_step_count = 4
sc.cycles.samples = 128; sc.cycles.use_denoising = True; sc.cycles.use_adaptive_sampling = True; sc.cycles.adaptive_threshold = .03
sc.cycles.max_bounces = 8; sc.cycles.diffuse_bounces = 4; sc.cycles.transparent_max_bounces = 12; sc.cycles.caustics_reflective = False; sc.cycles.caustics_refractive = False
sc.cycles.sample_clamp_indirect = 4
sc.render.resolution_x, sc.render.resolution_y = 1600, 900
sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Medium High Contrast"; sc.view_settings.exposure = .35

# ------------------------------------------------------------------ viewport: open straight into the walk camera
prefs_note = "Shift+` walk | WASD move | Tab gravity | scroll = speed | V = jump"
for scr in bpy.data.screens:
    for a in scr.areas:
        if a.type == "VIEW_3D":
            sp = a.spaces.active
            # Blender resets "Rendered" to Solid when a file loads, and it is too slow to walk in on integrated GPUs: use Material Preview
            sp.shading.type = "MATERIAL"; sp.shading.use_scene_lights = False; sp.shading.use_scene_world = False
            sp.shading.use_scene_lights_render = True; sp.shading.use_scene_world_render = True
            sp.clip_start = .03; sp.clip_end = 400; sp.lens = 24
            sp.overlay.show_overlays = False; sp.show_gizmo = False
            sp.region_3d.view_perspective = "CAMERA"; sp.camera = start
sc["walk_help"] = prefs_note
bpy.ops.file.pack_all()
bpy.ops.file.make_paths_relative(); sc.render.filepath = "//renders/"
bpy.ops.wm.save_as_mainfile(filepath=BLEND, compress=True)
print("LIGHTING OK lights", sum(o.type == "LIGHT" for o in L.objects), "cams", sum(o.type == "CAMERA" for o in L.objects), "screens", len(bpy.data.screens))
