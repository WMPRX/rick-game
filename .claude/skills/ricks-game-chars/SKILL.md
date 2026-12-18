---
name: ricks-game-chars
description: Build rigged, animated, mobile-ready 3D game characters in the "Ricks Clips" style (big pale head, 2D face-texture expressions, bean torso, ink noodle limbs, ink outlines) from a small JSON spec, entirely in code with Blender, and export them for Godot 4 (.glb) and Unity URP (.fbx/.glb) with toon shaders and face-swap scripts. Use when the user wants a new 3D/game/mobile character, NPC or cast member in this style ("3D karakter", "oyun karakteri", "mobil oyun karakteri", "Godot/Unity karakteri"), wants to change one (hat, clothes, colours, face, animations), or needs the engine side (toon shader, outline, expressions, blinking, talking).
---

# Ricks game characters (Godot + Unity, mobile)

The Ricks Clips kit drew characters as 2D cards. This skill turns the same design language into real 3D game
characters: one skinned mesh, 20 humanoid bones, 9 in-place clips, and **expressions as a 2D face atlas**
(the original `gen.py` eyes, brows and mouths, swapped at runtime by shifting a UV tile; no blend shapes).

One JSON spec in → `out/<name>/`:

| File | For |
|---|---|
| `<name>.glb` | Godot 4 (drag in) · Unity via glTFast. +Y up, faces +Z. |
| `<name>.fbx` | Unity native import (Mecanim, Generic or Humanoid) |
| `<name>.json` | manifest: faces, clip lengths, loop flags, face events. The engine scripts read it. |
| `<name>_body.png` / `<name>_face.png` | body atlas 512² (torso wrap + colour swatches) · face atlas 2048×256 (8 tiles) |
| `<name>_preview.png` | turntable, 6 poses, all 8 expressions on the 3D head. **Look at it before you ship.** |
| `<name>.blend` | source scene |

## Requirements

- Blender 4.2+ (tested with Blender 5.3 as the `bpy` pip module), or `pip install bpy` on Python 3.11/3.13.
- `rsvg-convert` (librsvg2-bin), Python 3 with Pillow and numpy.
- Previews render with Cycles on the CPU (headless is fine, about 5 s per character).

## Workflow

```bash
S=.claude/skills/ricks-game-chars
python3 $S/scripts/make.py $S/specs/captain.json --out out          # textures -> build -> preview -> check
python3 $S/scripts/make.py $S/specs/*.json --out out                # whole sample cast (8 characters, about 1 min)
```

`make.py` uses the `bpy` module if the running Python has it, otherwise `--blender PATH`, `$BLENDER` or `blender` on PATH.
The steps can also run alone: `textures.py spec out/name` → `build.py spec out/name` → `check.py out/name/name.glb`.

To make a new character:

1. Copy the closest spec in `specs/` and change it (see the spec reference below). Keep `name` unique, lowercase, no spaces.
2. Run `make.py`, then **Read `out/<name>/<name>_preview.png`** and check: the face sits in the middle of the head, the hat is
   not covering the eyes, the arms are visible in Wave and Cheer, the outlines are closed, the colours match the request.
3. Iterate on the spec (or on `geo.py` for new shapes) until the preview is right. `check.py` must say `ALL PASSED`
   (budgets: ≤ 8000 triangles, ≤ 32 bones, ≤ 4 influences per vertex, textures ≤ 2048).
4. Hand over the `out/<name>/` folder and the engine files from `engine/`.

## Spec reference

```jsonc
{
  "name": "captain",              // file names and material names (<name>_body, <name>_face)
  "seed": 11,                     // painted-grain noise
  "height": 1.0,                  // metres, feet to head top (hats add on top)
  "ink": 1.0,                     // outline thickness multiplier (1.0 is about 0.7 % of the height)
  "head":  {"shape": "round|egg|wide", "scale": 1.2},
  "skin":  "#FEF9F6",             // the face tiles use the same colour, so the face seam is invisible
  "hair":  {"style": "none|short|sides|bob|top|long", "color": "#7E7886", "bun": false},
  "hat":   {"type": "none|captain|beanie|crown|chef|straw|helmet|bandana|tophat",
            "color": "...", "band": "...", "brim": "..."},
  "face":  {"brows": "arc|leaf|none", "brow_color": "#2B1F2D", "glasses": false, "blush": false,
            "blush_color": "#F4A0B0", "moustache": "#C6C1CC", "extra_svg": ""},
  "beard": "#A7A2AE",             // 3D beard (covers the mouth, like the 2D captain), or omit
  "torso": {"color": "#2B4588", "patterns": [ {"type": "...", "color": "..."} ]},
  "extras": [{"type": "epaulettes|scarf|backpack|collar|belly", "color": "...", "color2": "..."}],
  "shoes": "#2B1F2D", "limbs": "#2B1F2D",
  "face_tile": 256, "body_res": 512, "grain": 1.0
}
```

Torso patterns, drawn into the torso wrap texture (1024×512 design units, front centre x = 512, y = 0 at the neck,
y = 512 at the bottom; the visible front half is roughly x 256–768):
`stripes` (count, width, top, bottom) · `bottom` (top; trousers band) · `collar` (height) · `buttons` (rows, cols, top, bottom) ·
`placket` · `lapels` · `belt` (y, height, buckle) · `apron` · `vest` · `tie` · `kerchief` · `vneck` · `pockets` (y) · `sash` ·
`cross` · `emblem` (y, r, inner) · `svg` (raw SVG in wrap units, for anything else).

Faces (atlas order, fixed): `deadpan, blink, sus, smug, shock, happy, panic, talk`.
Clips (30 fps, in place): `Idle, Walk, Run, Jump, Wave, Point, Cheer, Hit, Talk`. Loop: all except Jump, Point and Hit.

## Godot 4.3+

Copy `engine/godot/` (`rick_toon.gdshader` + `rick_character.gd`) and the character folder into the project.

```gdscript
var rick := RickCharacter.new()
rick.model = preload("res://chars/captain/captain.glb")
rick.manifest = "res://chars/captain/captain.json"
add_child(rick)
rick.play("Wave")        # cross-fades; loop flags and face events come from the manifest
rick.set_face("smug")    # hold an expression
rick.say(2.5)            # flap the mouth for a line of dialogue
```

The script swaps every surface to the toon shader (2-band shade in the Ricks lavender, rim, unlit ink hull),
blinks on its own and applies the per-clip face events (Hit → shock → panic, Cheer → happy, ...).
Tested in Godot 4.5.1 (Compatibility renderer): import, 9 clips with loop flags, 20 bones, face swap, ink hull.
The model faces +Z (Godot's `MODEL_FRONT`).

## Unity (URP 2022.3+ / Unity 6)

`engine/unity/` is a UPM package (`com.ricks.gamechars`): Package Manager → *Add package from disk* → `engine/unity/package.json`.

1. Put `<name>.fbx`, `<name>.json`, `<name>_body.png`, `<name>_face.png` in one folder under `Assets/`.
   The importer sees the manifest and sets *Bake Axis Conversion*, Generic rig, clip names (`captain|Idle` → `Idle`) and loop flags.
2. Select the FBX → **Assets › Ricks › Build Character Prefab**: makes `Ricks/Toon` materials (body + face), an Animator Controller
   with one state per clip (default Idle) and a prefab with `RickCharacter`.
3. Code: `GetComponent<RickCharacter>().Play("Wave"); .SetFace("happy"); .Say(2f);`
   For Humanoid retargeting, switch the rig to Humanoid in the import settings: bone names follow the Godot/Unity humanoid profile.
   With glTFast and the `.glb` instead, `RickCharacter` (applyToonMaterials on) converts the materials and drives the legacy Animation.

The Unity scripts compile against API stubs (checked with Mono), but **they have not been run inside Unity here**: on first use,
check the console and one character's look in Play mode. The shader lights with the main light + SH ambient (no additional lights).

## How it works (where to change things)

| File | What |
|---|---|
| `scripts/style.py` | ink/skin/shade colours, face list, clip list + loop flags + face events, budgets |
| `scripts/textures.py` | face atlas (SVG from the 2D kit, rendered with rsvg-convert), torso wrap patterns, swatches, painted grain |
| `scripts/geo.py` | mesh: head (deformed sphere; front faces get material 1 and tile-0 UVs), hair shell, hats, torso, noodle limbs, extras, ink hull |
| `scripts/rig.py` | armature (Godot `SkeletonProfileHumanoid` names) and the clips as semantic poses |
| `scripts/build.py` | Blender scene, weights, glTF/FBX export, manifest |
| `scripts/preview.py` / `check.py` | Cycles preview sheet / re-import validation |
| `engine/godot`, `engine/unity` | toon shaders, character controllers, Unity importer + prefab builder |

All geometry is authored in the 2D card pixel space of the kit (feet at y = 1563, neck pivot (372, 716), head ×1.2), so
new parts can be placed by reading coordinates off `kit/gen.py`. The character faces −Y in Blender, its left is +X.

- **New hat**: add a branch to `build_hat()` in `geo.py` (unscaled head space; `head_r(y)` gives the head radius at a height).
- **New torso pattern**: add a branch to `_pat()` in `textures.py`.
- **New expression**: add it to `FACES` in `style.py` and draw it in `face_svg()`. The atlas grows by one 256 px tile, and the engines read
  the count from the manifest. Keep the total width ≤ 2048 (8 tiles at 256) for old mobile GPUs.
- **New clip**: add it to `ANIMS` (+ `FACE_EVENTS`) in `style.py` and its keyframes to `clips()` in `rig.py`. Poses are semantic:
  `armL=(out, fwd)` (out 0 = hanging, 90 = T-pose, 180 = up; default 34 keeps the arms clear of the torso),
  `elbowL=(fwd, up)`, `legL=(fwd, out)`, `kneeL`, `footL`, `spine/chest/head=(lean, side, turn)`, `hips=(x, y, z)` in heights.
  The arms are short next to the 1.2× head: raised hands need `out` ≥ about 110 or a forward swing, or they hide behind the head (check the preview).

## Style rules

- Ink `#2B1F2D` for outlines, limbs and hands. Outlines come from the inverted hull (vertex colour alpha 0), never from a post effect.
- Heads are pale (`#FEF9F6`), 1.2× scale, and shaded by the lavender `#B9AECB` in a hard 2-band toon. Faces are flat 2D, never sculpted.
- Clothes are flat colours plus painted grain on the torso; details live in the texture, not in geometry.
- Mobile: one mesh, 2 materials (body + face), 2 bone influences, about 5–6.5k triangles including the outline hull.

## Known limits

- No LODs. Godot generates them on import; in Unity add a LOD Group if needed.
- Props (swords, jugs) are not built: parent them to the `RightHand` bone in the engine.
- The hair shell is a simple offset of the head; long flowing hair or capes need new geometry and bones.
