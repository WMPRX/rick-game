"""Validate the exported files the way an engine will see them: re-import the .glb (and .fbx) in a clean
Blender scene and check mobile budgets, skinning, clips, materials and the face UVs.

    blender -b --factory-startup -P check.py -- out/captain/captain.glb
    python check.py out/captain/captain.glb                # with the `bpy` pip module

Exit code 1 when a check fails. Prints one line per check.
"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, addon_utils
from style import MAX_TRIS, MAX_BONES, MAX_INFLUENCES, MAX_TEXTURE, ANIMS, FACES

def args():
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    if not a: sys.exit(__doc__)
    return a[0]

def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for mod in ("io_scene_gltf2", "io_scene_fbx"):
        try: addon_utils.enable(mod, default_set=True)
        except Exception: pass

FAIL = []
def ok(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond: FAIL.append(msg)

def inspect(kind):
    meshes = [o for o in bpy.data.objects if o.type == "MESH" and o.vertex_groups]   # skip importer bone shapes
    arms = [o for o in bpy.data.objects if o.type == "ARMATURE"]
    ok(len(meshes) == 1 and len(arms) == 1, f"{kind}: one skinned mesh + one armature ({len(meshes)} meshes, {len(arms)} armatures)")
    if not meshes or not arms: return
    me = meshes[0].data; arm = arms[0]
    tris = sum(len(p.vertices) - 2 for p in me.polygons)
    ok(tris <= MAX_TRIS, f"{kind}: {tris} triangles (budget {MAX_TRIS})")
    ok(len(arm.data.bones) <= MAX_BONES, f"{kind}: {len(arm.data.bones)} bones (budget {MAX_BONES})")
    infl = max((sum(1 for g in v.groups if g.weight > 1e-4) for v in me.vertices), default=0)
    unweighted = sum(1 for v in me.vertices if not any(g.weight > 1e-4 for g in v.groups))
    ok(infl <= MAX_INFLUENCES, f"{kind}: max {infl} bone influences per vertex")
    ok(unweighted == 0, f"{kind}: {unweighted} unweighted vertices")
    names = {m.name.split(".")[0] for m in me.materials if m}
    ok(any(n.endswith("_body") for n in names) and any(n.endswith("_face") for n in names), f"{kind}: materials {sorted(names)}")
    if kind == "glb":
        ok(all(m.use_backface_culling for m in me.materials if m), "glb: materials single-sided (needed by the ink hull)")
        ca = me.color_attributes
        ok(len(ca) == 1, f"glb: exactly one vertex colour set, COLOR_0 ({len(ca)} found)")
        if len(ca):
            alphas = {round(d.color[3]) for d in ca[0].data}
            ok(alphas == {0, 1}, f"glb: COLOR_0 alpha carries the ink hull flag {sorted(alphas)}")
        fi = [i for i, m in enumerate(me.materials) if m and m.name.split(".")[0].endswith("_face")]
        if fi:
            uv = me.uv_layers.active.data; us = [uv[li].uv[0] for p in me.polygons if p.material_index == fi[0] for li in p.loop_indices]
            ok(us and max(us) <= 1.0 / len(FACES) + 1e-4 and min(us) >= -1e-4, f"glb: face UVs inside tile 0 (u {min(us):.3f}..{max(us):.3f})")
        for im in bpy.data.images:
            if im.size[0]: ok(max(im.size) <= MAX_TEXTURE, f"glb: texture {im.name} {tuple(im.size)}")
    acts = {a.name.split("|")[-1].split(".")[0]: a for a in bpy.data.actions}
    missing = [k for k in ANIMS if not any(n == k or n.endswith(k) for n in acts)]
    ok(not missing, f"{kind}: clips present ({len(acts)} actions{', missing ' + str(missing) if missing else ''})")
    if kind == "fbx": print("INFO fbx take names:", sorted(a.name for a in bpy.data.actions)[:3], "...")

def main():
    glb = args(); base = os.path.splitext(glb)[0]
    reset(); bpy.ops.import_scene.gltf(filepath=glb); inspect("glb")
    if os.path.exists(base + ".fbx"):
        reset(); bpy.ops.import_scene.fbx(filepath=base + ".fbx"); inspect("fbx")
    if os.path.exists(base + ".json"):
        man = json.load(open(base + ".json"))
        ok(man.get("faces") == FACES and len(man.get("clip_list", [])) == len(ANIMS), "manifest: faces + clip_list")
    print("CHECK", "FAILED: " + "; ".join(FAIL) if FAIL else "ALL PASSED")
    sys.exit(1 if FAIL else 0)

if __name__ == "__main__":
    main()
