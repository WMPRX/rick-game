"""Preview sheet: 4 turntable views, 4 poses from the clips, every expression on the 3D head.

Rendered with Cycles on the CPU (works headless) using an emission-only toon material that mimics the
engine shaders: 2-band lambert with the lavender shade, ink hull drawn only where it faces the camera.
"""
import math, os
import bpy
from mathutils import Vector
from PIL import Image, ImageDraw
from style import FACES, INK, SHADE

LIGHT = Vector((-0.40, -0.80, 0.45)).normalized()

def _hex(h, a=1.0):
    h = h.lstrip("#"); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c) + (a,)

def toon(mat, face=False):
    """rebuild an exported material as the preview toon shader; returns the face Mapping node (or None)"""
    img = None
    for n in mat.node_tree.nodes:
        if n.type == "TEX_IMAGE": img = n.image
    nt = mat.node_tree; nt.nodes.clear(); N = nt.nodes.new; Lk = nt.links.new
    out = N("ShaderNodeOutputMaterial")
    uv = N("ShaderNodeUVMap"); uv.uv_map = "UVMap"
    mp = N("ShaderNodeMapping"); Lk(uv.outputs[0], mp.inputs["Vector"])
    tx = N("ShaderNodeTexImage"); tx.image = img; tx.interpolation = "Linear"; Lk(mp.outputs[0], tx.inputs["Vector"])
    geo = N("ShaderNodeNewGeometry")
    dot = N("ShaderNodeVectorMath"); dot.operation = "DOT_PRODUCT"; dot.inputs[1].default_value = LIGHT
    Lk(geo.outputs["Normal"], dot.inputs[0])
    ramp = N("ShaderNodeValToRGB"); ramp.color_ramp.interpolation = "CONSTANT"
    e = ramp.color_ramp.elements; e[0].position = 0.0; e[0].color = _hex(SHADE); e[1].position = 0.06; e[1].color = (1, 1, 1, 1)
    Lk(dot.outputs["Value"], ramp.inputs["Fac"])
    mul = N("ShaderNodeMix"); mul.data_type = "RGBA"; mul.blend_type = "MULTIPLY"; mul.inputs["Factor"].default_value = 1.0
    Lk(tx.outputs["Color"], mul.inputs[6]); Lk(ramp.outputs["Color"], mul.inputs[7])
    lw = N("ShaderNodeLayerWeight"); lw.inputs["Blend"].default_value = 0.35
    rim = N("ShaderNodeMath"); rim.operation = "GREATER_THAN"; rim.inputs[1].default_value = 0.72
    Lk(lw.outputs["Facing"], rim.inputs[0])
    rs = N("ShaderNodeMath"); rs.operation = "MULTIPLY"; rs.inputs[1].default_value = 0.10; Lk(rim.outputs[0], rs.inputs[0])
    add = N("ShaderNodeMix"); add.data_type = "RGBA"; add.blend_type = "ADD"; add.inputs[7].default_value = (1, 1, 1, 1)
    Lk(rs.outputs[0], add.inputs["Factor"]); Lk(mul.outputs[2], add.inputs[6])
    em = N("ShaderNodeEmission"); Lk(add.outputs[2], em.inputs["Color"])
    if face:
        Lk(em.outputs[0], out.inputs["Surface"]); return mp
    # ink hull: colour-attribute alpha 0, visible only where it faces the camera
    vc = N("ShaderNodeVertexColor"); vc.layer_name = "Col"
    ink = N("ShaderNodeEmission"); ink.inputs["Color"].default_value = _hex(INK)
    tr = N("ShaderNodeBsdfTransparent")
    m1 = N("ShaderNodeMixShader"); Lk(geo.outputs["Backfacing"], m1.inputs[0]); Lk(ink.outputs[0], m1.inputs[1]); Lk(tr.outputs[0], m1.inputs[2])
    m2 = N("ShaderNodeMixShader"); Lk(vc.outputs["Alpha"], m2.inputs[0]); Lk(m1.outputs[0], m2.inputs[1]); Lk(em.outputs[0], m2.inputs[2])
    Lk(m2.outputs[0], out.inputs["Surface"])
    return None

def render(name, ob, arm, out, H):
    sc = bpy.context.scene; sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"; sc.cycles.samples = 12; sc.cycles.use_denoising = False
    sc.cycles.transparent_max_bounces = 16; sc.cycles.max_bounces = 16
    sc.view_settings.view_transform = "Standard"; sc.render.film_transparent = False
    w = bpy.data.worlds.new("bg"); w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = _hex("#EDE6F2")
    sc.world = w
    mats = ob.data.materials; toon(mats[0]); fmap = toon(mats[1], face=True)
    cam_d = bpy.data.cameras.new("cam"); cam_d.type = "ORTHO"; cam = bpy.data.objects.new("cam", cam_d)
    sc.collection.objects.link(cam); sc.camera = cam
    tmp = os.path.join(out, "_prev"); os.makedirs(tmp, exist_ok=True)

    def shot(path, az, zc, scale, w, h, el=0.0):
        a = math.radians(az); e = math.radians(el); D = 10 * H
        cam.location = (D * math.sin(a) * math.cos(e), -D * math.cos(a) * math.cos(e), zc + D * math.sin(e))
        cam.rotation_euler = (math.pi / 2 - e, 0, a); cam_d.ortho_scale = scale
        sc.render.resolution_x, sc.render.resolution_y = w, h; sc.render.filepath = path
        bpy.ops.render.render(write_still=True)
        return Image.open(path).convert("RGB")

    def set_pose(action, frame):
        arm.animation_data.action = action; sc.frame_set(frame)

    zc = 0.58 * H; S = 1.45 * H; cells = []
    arm.animation_data.action = None
    for bone in arm.pose.bones: bone.rotation_quaternion = (1, 0, 0, 0); bone.location = (0, 0, 0)
    sc.frame_set(1)
    for lab, az in (("front", 0), ("3/4", 35), ("side", 90), ("back", 180)):
        cells.append((lab, shot(f"{tmp}/v{az}.png", az, zc, S, 300, 450)))
    poses = []
    for clip, fr, az in (("Walk", 1, 30), ("Wave", 11, 20), ("Cheer", 16, 25), ("Hit", 4, 30), ("Run", 1, 60), ("Point", 20, 40)):
        act = bpy.data.actions.get(clip)
        if act: set_pose(act, fr); poses.append((clip, shot(f"{tmp}/p_{clip}.png", az, zc, S, 200, 300)))
    arm.animation_data.action = None; sc.frame_set(1)
    for bone in arm.pose.bones: bone.rotation_quaternion = (1, 0, 0, 0); bone.location = (0, 0, 0)
    head_z = 0.80 * H; faces = []
    for i, f in enumerate(FACES):
        fmap.inputs["Location"].default_value[0] = i / len(FACES)
        faces.append((f, shot(f"{tmp}/f{i}.png", 0, head_z, 0.5 * H, 150, 150)))
    fmap.inputs["Location"].default_value[0] = 0.0

    sheet = Image.new("RGB", (1200, 450 + 300 + 150 + 3 * 22), "#FFFFFF"); dr = ImageDraw.Draw(sheet); y = 0
    for row, cw in ((cells, 300), (poses, 200), (faces, 150)):
        for i, (lab, im) in enumerate(row):
            sheet.paste(im, (i * cw, y + 22)); dr.text((i * cw + 6, y + 5), lab, fill=(43, 31, 45))
        y += 22 + row[0][1].height
    dr.text((1200 - 8 * len(name) - 8, sheet.height - 16), name, fill=(43, 31, 45))
    p = os.path.join(out, f"{name}_preview.png"); sheet.save(p)
    for fn in os.listdir(tmp): os.remove(os.path.join(tmp, fn))
    os.rmdir(tmp)
    print("PREVIEW", p)
