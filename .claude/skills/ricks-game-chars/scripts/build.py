"""Build one rigged, animated, mobile-ready Ricks character and export it for Godot and Unity.

    blender -b --factory-startup -P build.py -- specs/captain.json out/captain [--no-fbx] [--no-preview]
    python build.py specs/captain.json out/captain          # same, with the `bpy` pip module

Needs textures.py to have run into the same out dir first (make.py does both).
Writes   <name>.glb            Godot 4 (drag in) / Unity via glTFast     (+Y up, faces +Z)
         <name>.fbx            Unity native import (Generic or Humanoid)
         <name>.json           manifest: faces, clips, loop flags, face events, budgets (engine scripts read it)
         <name>_preview.png    turntable + poses + all expressions on the 3D head (check this before shipping)
         <name>.blend          source scene
"""
import json, math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, addon_utils
from mathutils import Vector
from style import FACES, ANIMS, FACE_EVENTS, TALK_ANIMS, FPS, INK, SHADE
import geo, rig

def args():
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    flags = {x for x in a if x.startswith("--")}; pos = [x for x in a if not x.startswith("--")]
    if len(pos) < 2: sys.exit(__doc__)
    return pos[0], pos[1], flags

def srgb(h):
    h = h.lstrip("#"); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)

def export_mat(name, path):
    """plain Principled + texture: what glTF / FBX can carry. Engines swap in the toon shaders."""
    m = bpy.data.materials.new(name); m.use_nodes = True; m.use_backface_culling = True
    nt = m.node_tree; bs = nt.nodes["Principled BSDF"]
    tx = nt.nodes.new("ShaderNodeTexImage"); tx.image = bpy.data.images.load(path); tx.interpolation = "Linear"
    nt.links.new(tx.outputs["Color"], bs.inputs["Base Color"])
    bs.inputs["Roughness"].default_value = 1.0
    for k in ("Specular IOR Level", "Specular"):
        if k in bs.inputs: bs.inputs[k].default_value = 0.0
    return m

def main():
    spec_path, out, flags = args(); os.makedirs(out, exist_ok=True)
    sp = json.load(open(spec_path)); name = sp["name"]; H = float(sp.get("height", 1.0))
    meta = json.load(open(os.path.join(out, f"{name}_atlas.json")))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for mod in ("io_scene_gltf2", "io_scene_fbx", "cycles"):
        try: addon_utils.enable(mod, default_set=True)
        except Exception as e: print("addon", mod, e)

    mb, sc = geo.build_character(sp, meta["swatch"], H)
    me = bpy.data.meshes.new(name + "_mesh"); mb.bm.to_mesh(me)
    ob = bpy.data.objects.new(name + "_body", me); bpy.context.scene.collection.objects.link(ob)
    me.color_attributes.active_color = me.color_attributes["Col"]
    me.materials.append(export_mat(name + "_body", os.path.join(out, meta["body"])))
    me.materials.append(export_mat(name + "_face", os.path.join(out, meta["face"])))

    arm, bones = rig.build_armature(name, sc)
    groups = {b: ob.vertex_groups.new(name=b) for b in bones if b != "Root"}
    # bmesh -> mesh keeps vertex order, so MB.W (keyed by BMVert) maps by index
    mb.bm.verts.index_update()
    for vt in mb.bm.verts:
        w = mb.W.get(vt, {"Chest": 1.0}); tot = sum(w.values())
        for b, x in w.items():
            if x > 1e-4: groups[b].add([vt.index], x / tot, "REPLACE")
    ob.parent = arm; md = ob.modifiers.new("Armature", "ARMATURE"); md.object = arm
    rig.bake_actions(arm, H)
    tris = sum(len(p.vertices) - 2 for p in me.polygons)

    # ---------------- export
    bpy.ops.object.select_all(action="DESELECT"); ob.select_set(True); arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    glb = os.path.join(out, name + ".glb")
    bpy.ops.export_scene.gltf(filepath=glb, export_format="GLB", use_selection=True, export_skins=True,
                              export_animations=True, export_animation_mode="ACTIONS", export_force_sampling=True,
                              export_vertex_color="NAME", export_vertex_color_name="Col",
                              export_all_vertex_colors=False, export_yup=True, export_apply=False,
                              export_def_bones=False, export_image_format="AUTO", export_tangents=False)
    if "--no-fbx" not in flags:
        bpy.ops.export_scene.fbx(filepath=os.path.join(out, name + ".fbx"), use_selection=True,
                                 object_types={"ARMATURE", "MESH"}, apply_unit_scale=True, apply_scale_options="FBX_SCALE_ALL",
                                 axis_forward="-Z", axis_up="Y", add_leaf_bones=False, primary_bone_axis="Y",
                                 secondary_bone_axis="X", armature_nodetype="NULL", bake_anim=True,
                                 bake_anim_use_all_actions=True, bake_anim_use_nla_strips=False,
                                 bake_anim_force_startend_keying=True, bake_anim_simplify_factor=0.0,
                                 mesh_smooth_type="FACE", path_mode="COPY", embed_textures=True, colors_type="SRGB")
    man = dict(name=name, height=H, forward="+Z (glTF/Godot/Unity)", up="+Y", fps=FPS,
               files=dict(glb=name + ".glb", fbx=name + ".fbx", body_texture=meta["body"], face_texture=meta["face"]),
               materials=dict(body=name + "_body", face=name + "_face"),
               faces=FACES, face_tiles=len(FACES), face_tile_px=meta["face_tile"],
               clips={k: dict(frames=v["frames"], seconds=round(v["frames"] / FPS, 3), loop=v["loop"],
                              face_events=FACE_EVENTS.get(k, []), talk=k in TALK_ANIMS) for k, v in ANIMS.items()},
               bones=bones, triangles=tris, ink=INK, shade=SHADE)
    # the same clips as a list of plain objects, for Unity's JsonUtility (no dictionaries there)
    man["clip_list"] = [dict(name=k, frames=v["frames"], loop=v["loop"], talk=v["talk"],
                             face_events=[dict(frame=f, face=fc) for f, fc in v["face_events"]])
                        for k, v in man["clips"].items()]
    json.dump(man, open(os.path.join(out, name + ".json"), "w"), indent=1)
    bpy.context.preferences.filepaths.save_version = 0          # no .blend1 backups
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out, name + ".blend"))
    print(f"BUILT {name}: {tris} tris, {len(bones)} bones, {len(ANIMS)} clips -> {glb}")
    if "--no-preview" not in flags:
        import preview
        preview.render(name, ob, arm, out, H)

if __name__ == "__main__":
    main()
