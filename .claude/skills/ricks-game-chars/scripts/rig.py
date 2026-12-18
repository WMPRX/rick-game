"""Armature (Godot SkeletonProfileHumanoid names, auto-mapped by Unity Humanoid too) + the animation set.

Animations are authored as semantic poses (degrees, in armature space at rest) and converted to
bone-local quaternions, so they read the same whatever the bone rolls are:
    spine/chest/neck/head = (lean fwd, bend to own left, turn to own left)
    armL/armR   = (out, fwd)   out: 0 hangs straight down (default 34), 90 = T-pose, 180 = straight up; fwd swings forward
    elbowL/R    = (fwd, up)    forearm bend relative to the upper arm (T-pose frame)
    legL/legR   = (fwd, out)   kneeL/R = bend back (deg)   footL/R = toe up (deg)
    shrugL/R    = shoulder raise (deg)    hips = (x, y, z) offset as a fraction of the character height
"""
import math
import bpy
from mathutils import Matrix, Quaternion, Vector
from style import ANIMS, FPS

def build_armature(name, sc):
    P = sc.P; H = sc.H
    B = {  # name: (head, tail, parent, connect)
        "Root": (P(372, 1563), P(372, 1480), None, False),
        "Hips": (P(372, 1090), P(372, 960), "Root", False),
        "Spine": (P(372, 960), P(372, 830), "Hips", True),
        "Chest": (P(372, 830), P(372, 716), "Spine", True),
        "Neck": (P(372, 716), P(372, 690), "Chest", True),
        "Head": (P(372, 690), H(372, 260), "Neck", True),
    }
    for s, side in ((1, "Left"), (-1, "Right")):
        B[f"{side}Shoulder"] = (P(372 + s * 60, 655), P(372 + s * 140, 655), "Chest", False)
        B[f"{side}UpperArm"] = (P(372 + s * 140, 655), P(372 + s * 355, 655), f"{side}Shoulder", True)
        B[f"{side}LowerArm"] = (P(372 + s * 355, 655), P(372 + s * 570, 655), f"{side}UpperArm", True)
        B[f"{side}Hand"] = (P(372 + s * 570, 655), P(372 + s * 616, 655), f"{side}LowerArm", True)
        B[f"{side}UpperLeg"] = (P(372 + s * 76, 1095), P(372 + s * 76, 1312), "Hips", False)
        B[f"{side}LowerLeg"] = (P(372 + s * 76, 1312), P(372 + s * 76, 1530), f"{side}UpperLeg", True)
        B[f"{side}Foot"] = (P(372 + s * 76, 1530), P(372 + s * 80, 1548, -60), f"{side}LowerLeg", True)
    arm = bpy.data.armatures.new(name + "_skeleton"); ob = bpy.data.objects.new(name, arm)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob; ob.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    for bn, (h, t, par, con) in B.items():
        eb = arm.edit_bones.new(bn); eb.head = h; eb.tail = t; eb.roll = 0.0
    for bn, (h, t, par, con) in B.items():
        if par: eb = arm.edit_bones[bn]; eb.parent = arm.edit_bones[par]; eb.use_connect = con
    arm.edit_bones["Root"].use_deform = False
    bpy.ops.object.mode_set(mode="OBJECT")
    for pb in ob.pose.bones: pb.rotation_mode = "QUATERNION"
    return ob, list(B.keys())

# ------------------------------------------------------------------ semantic pose -> quaternions
def R(axis, deg): return Matrix.Rotation(math.radians(deg), 3, axis)
def euler3(v): lean, side, turn = v; return R("Z", turn) @ R("Y", side) @ R("X", lean)

def aim(rest_dir, target):
    return rest_dir.rotation_difference(target).to_matrix()

def pose_mats(p):
    """semantic pose dict -> {bone: 3x3 rotation in armature space (relative to rest)}"""
    out = {}
    for key, bone in (("spine", "Spine"), ("chest", "Chest"), ("neck", "Neck"), ("head", "Head")):
        if key in p: out[bone] = euler3(p[key])
    for s, sd, side in ((1, "L", "Left"), (-1, "R", "Right")):
        o, f = p.get("arm" + sd, (34, 0))   # hangs clear of the bean torso, like the 2D cards
        a = math.radians(o)
        d = R("X", -f) @ Vector((s * math.sin(a), 0, -math.cos(a)))
        out[f"{side}UpperArm"] = aim(Vector((s, 0, 0)), d)
        ef, eu = p.get("elbow" + sd, (10, 0))
        out[f"{side}LowerArm"] = R("Z", -s * ef) @ R("Y", -s * eu)
        if "hand" + sd in p: out[f"{side}Hand"] = euler3(p["hand" + sd])
        if "shrug" + sd in p: out[f"{side}Shoulder"] = R("Y", -s * p["shrug" + sd])
        lf, lo = p.get("leg" + sd, (0, 0))
        d = R("X", -lf) @ R("Y", -s * lo) @ Vector((0, 0, -1))
        out[f"{side}UpperLeg"] = aim(Vector((0, 0, -1)), d)
        out[f"{side}LowerLeg"] = R("X", p.get("knee" + sd, 0))
        out[f"{side}Foot"] = R("X", -p.get("foot" + sd, 0))
    return out

def mirror(p):
    q = {}
    for k, v in p.items():
        if k.endswith("L") or k.endswith("R"):
            q[k[:-1] + ("R" if k.endswith("L") else "L")] = v
        elif k in ("spine", "chest", "neck", "head"): q[k] = (v[0], -v[1], -v[2])
        elif k == "hips": q[k] = (-v[0], v[1], v[2])
        else: q[k] = v
    return q

# ------------------------------------------------------------------ the clips
def clips():
    walkA = dict(hips=(0, 0, -0.012), spine=(4, 0, 0), chest=(0, 0, 6), head=(-2, 0, -5),
                 legL=(26, 0), kneeL=4, footL=12, legR=(-22, 0), kneeR=14, footR=-12,
                 armL=(34, -24), elbowL=(10, 0), armR=(34, 24), elbowR=(28, 0))
    walkP = dict(hips=(0, 0, 0.016), spine=(3, 0, 0), legL=(0, 0), kneeL=4, legR=(16, 0), kneeR=54, footR=6,
                 armL=(34, 0), elbowL=(14, 0), armR=(34, 0), elbowR=(16, 0))
    runA = dict(hips=(0, 0, -0.02), spine=(14, 0, 0), chest=(0, 0, 10), head=(-10, 0, -6),
                legL=(40, 0), kneeL=20, footL=10, legR=(-30, 0), kneeR=60, footR=-20,
                armL=(36, -50), elbowL=(80, 0), armR=(36, 50), elbowR=(90, 0))
    runP = dict(hips=(0, 0, 0.03), spine=(14, 0, 0), head=(-10, 0, 0), legL=(10, 0), kneeL=12, legR=(30, 0), kneeR=100,
                armL=(36, 0), elbowL=(85, 0), armR=(36, 0), elbowR=(85, 0))
    idle1 = dict(hips=(0, 0, -0.006), spine=(2, 0, 0), chest=(1, 0, 0), head=(-2, 1.5, 0),
                 armL=(37, 2), elbowL=(16, 0), armR=(37, 2), elbowR=(16, 0))
    wave = lambda up: dict(armR=(100, 24), elbowR=(0, up), head=(0, -4, -4), spine=(0, -3, 0), armL=(34, 0))
    crouch = dict(hips=(0, 0, -0.07), spine=(18, 0, 0), legL=(35, 0), kneeL=70, footL=35, legR=(35, 0), kneeR=70, footR=35,
                  armL=(30, -40), armR=(30, -40), elbowL=(20, 0), elbowR=(20, 0), head=(-8, 0, 0))
    cheer = lambda **kw: dict(dict(armL=(120, 16), armR=(120, 16), elbowL=(0, 10), elbowR=(0, 10)), **kw)
    talk = lambda h, a, e: dict(head=h, armR=a, elbowR=e, armL=(34, 0), chest=(1, 0, h[2] * 0.5))
    return {
        "Idle": [(0, {}), (30, idle1), (60, {})],
        "Walk": [(0, walkA), (8, walkP), (16, mirror(walkA)), (24, mirror(walkP)), (32, walkA)],
        "Run": [(0, runA), (5, runP), (10, mirror(runA)), (15, mirror(runP)), (20, runA)],
        "Jump": [(0, {}), (5, crouch),
                 (10, dict(hips=(0, 0, 0.12), spine=(-4, 0, 0), legL=(-5, 0), kneeL=5, footL=-25, legR=(-5, 0), kneeR=5, footR=-25,
                           armL=(135, 10), armR=(135, 10), elbowL=(10, 0), elbowR=(10, 0), head=(-10, 0, 0))),
                 (17, dict(hips=(0, 0, 0.16), spine=(6, 0, 0), legL=(30, 0), kneeL=60, legR=(30, 0), kneeR=60, armL=(120, 0), armR=(120, 0))),
                 (24, dict(crouch, hips=(0, 0, -0.05), legL=(30, 0), legR=(30, 0), kneeL=60, kneeR=60, footL=30, footR=30,
                           spine=(14, 0, 0), armL=(40, 20), armR=(40, 20))),
                 (30, {})],
        "Wave": [(0, wave(22)), (10, wave(58)), (20, wave(22)), (30, wave(58)), (40, wave(22))],
        "Point": [(0, {}), (8, dict(armR=(14, 84), elbowR=(0, 0), chest=(0, 0, -8), head=(0, 0, -6), spine=(4, 0, 0),
                                   armL=(38, -10), elbowL=(40, 0))),
                  (24, dict(armR=(14, 82), elbowR=(0, 0), chest=(0, 0, -8), head=(-2, 2, -6), spine=(4, 0, 0),
                            armL=(38, -10), elbowL=(40, 0)))],
        "Cheer": [(0, cheer()), (7, cheer(hips=(0, 0, -0.03), legL=(10, 0), legR=(10, 0), kneeL=20, kneeR=20, footL=10, footR=10,
                                          armL=(112, 14), armR=(112, 14), elbowL=(0, 30), elbowR=(0, 30))),
                  (15, cheer(hips=(0, 0, 0.06), kneeL=5, kneeR=5, footL=-20, footR=-20, armL=(128, 18), armR=(128, 18), head=(-10, 0, 0))),
                  (22, cheer(hips=(0, 0, -0.02), legL=(8, 0), legR=(8, 0), kneeL=15, kneeR=15, footL=7, footR=7)),
                  (30, cheer())],
        "Hit": [(0, {}), (3, dict(hips=(0, 0.03, 0), spine=(-14, 0, 6), chest=(-8, 0, 0), head=(-16, 6, 0),
                                  armL=(60, -30), armR=(60, -30), elbowL=(40, 0), elbowR=(40, 0))),
                (10, dict(spine=(-6, 0, 2), head=(-6, 2, 0), armL=(40, -10), armR=(40, -10), elbowL=(20, 0), elbowR=(20, 0))),
                (20, {})],
        "Talk": [(0, talk((0, 0, 0), (40, 20), (70, 0))), (10, talk((4, -2, 3), (44, 26), (60, 10))),
                 (20, talk((-2, 2, -2), (40, 20), (78, 0))), (30, talk((3, 0, 2), (46, 24), (64, 6))),
                 (40, talk((0, 0, 0), (40, 20), (70, 0)))],
    }

def bake_actions(ob, height):
    """one action per clip, every bone keyed at every key time; actions are kept on muted NLA tracks"""
    ad = ob.animation_data_create(); rest = {b.name: b.matrix_local.to_3x3() for b in ob.data.bones}
    made = []
    for name, keys in clips().items():
        assert keys[-1][0] == ANIMS[name]["frames"], name
        act = bpy.data.actions.new(name); act.use_fake_user = True; ad.action = act
        prev = {}
        for fr, p in keys:
            mats = pose_mats(p)
            for pb in ob.pose.bones:
                Rr = rest[pb.name]; M = mats.get(pb.name, Matrix.Identity(3))
                q = (Rr.inverted() @ M @ Rr).to_quaternion(); q.normalize()
                if pb.name in prev and prev[pb.name].dot(q) < 0: q.negate()
                prev[pb.name] = q; pb.rotation_quaternion = q
                pb.keyframe_insert("rotation_quaternion", frame=fr + 1, group=pb.name)
                if pb.name == "Hips":
                    v = Vector(p.get("hips", (0, 0, 0))) * height
                    pb.location = Rr.inverted() @ v; pb.keyframe_insert("location", frame=fr + 1, group=pb.name)
                elif pb.name == "Root":
                    pb.location = (0, 0, 0); pb.keyframe_insert("location", frame=fr + 1, group=pb.name)
        tr = ad.nla_tracks.new(); tr.name = name; tr.strips.new(name, 1, act); tr.mute = True
        made.append(act)
        for pb in ob.pose.bones:
            pb.rotation_quaternion = (1, 0, 0, 0); pb.location = (0, 0, 0)
    ad.action = None
    bpy.context.scene.render.fps = FPS
    return made
