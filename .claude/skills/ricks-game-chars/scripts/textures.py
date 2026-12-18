"""Textures for one character: face atlas (2D expressions) + body atlas (torso wrap + flat swatches).

    python3 textures.py specs/captain.json out/captain

Writes  <name>_face.png   one row of square expression tiles (style.FACES order), opaque, skin background
        <name>_body.png   square: top half = torso wrap (patterns, painted grain), bottom half = 8x4 swatches
        <name>_atlas.json swatch UVs + layout, read by build.py

Faces reuse the drawing rules of the Ricks Clips kit (kit/gen.py eyes/mouths + castlib.py arc brows),
in the same card-pixel coordinates, so expressions match the 2D cast exactly.
Needs: rsvg-convert (librsvg), Pillow, numpy.
"""
import io, json, math, os, subprocess, sys
import numpy as np
from PIL import Image, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from style import INK, SKIN, FACES, FACE_WIN, SW_COLS, SW_ROWS

L = f'fill="none" stroke="{INK}" stroke-linecap="round" stroke-linejoin="round"'
def SO(sw=12): return f'stroke="{INK}" stroke-width="{sw}" stroke-linejoin="round" stroke-linecap="round"'

def rsvg(svg, w, h):
    out = subprocess.run(["rsvg-convert", "-w", str(w), "-h", str(h)], input=svg.encode(), capture_output=True, check=True).stdout
    return Image.open(io.BytesIO(out)).convert("RGBA")

# ------------------------------------------------------------------ painted grain (castlib.paint without cv2)
def paint(im, seed, amt=1.0):
    a = np.asarray(im).astype(np.float32); h, w = a.shape[:2]; r = np.random.default_rng(seed)
    def up(arr, size): return np.asarray(Image.fromarray(arr.astype(np.float32), "F").resize(size, Image.BICUBIC))
    n1 = up(r.random((max(2, h // 3), max(2, w // 3))), (w, h)) - .5
    n2 = up(r.random((max(2, h // 14), w)), (w, h)) - .5              # vertical brush streaks
    n3 = up(r.random((max(2, h // 60), max(2, w // 60))), (w, h)) - .5
    lum = a[..., :3].mean(-1)
    m = ((a[..., 3] > 0) & (lum > 70)).astype(np.float32)
    m = np.asarray(Image.fromarray(m * 255).convert("L").filter(ImageFilter.GaussianBlur(1.5))) / 255.0
    k = 1 + amt * (0.07 * n1 + 0.16 * n2 + 0.10 * n3) * m
    a[..., :3] = np.clip(a[..., :3] * k[..., None], 0, 255)
    return Image.fromarray(a.astype(np.uint8), "RGBA")

# ------------------------------------------------------------------ faces (card-pixel space of the head)
def _brow_arc(x1, y1, x2, y2, bow, col):
    mx, my = (x1 + x2) / 2, (y1 + y2) / 2 - 16 - abs(bow) * 1.5
    return f'<path d="M{x1},{y1} Q{mx:.0f},{my:.0f} {x2},{y2}" fill="none" stroke="{col}" stroke-width="11" stroke-linecap="round"/>'
def _brow_leaf(x1, y1, x2, y2, bow, col, th=17):
    dx, dy = x2 - x1, y2 - y1; l = math.hypot(dx, dy); nx, ny = -dy / l, dx / l
    mx, my = (x1 + x2) / 2 + nx * bow, (y1 + y2) / 2 + ny * bow
    return (f'<path d="M{x1},{y1} Q{mx + nx * th:.1f},{my + ny * th:.1f} {x2},{y2} Q{mx - nx * th:.1f},{my - ny * th:.1f} {x1},{y1}Z" '
            f'fill="{col}" stroke="{col}" stroke-width="6" stroke-linejoin="round"/>')
def drop(x, y, s=1.0):
    return (f'<path d="M{x},{y - 40 * s} C{x + 26 * s},{y - 6 * s} {x + 26 * s},{y + 22 * s} {x},{y + 24 * s} C{x - 26 * s},{y + 22 * s} {x - 26 * s},{y - 6 * s} {x},{y - 40 * s}Z" fill="#9FD8FF" {SO(8)}/>'
            f'<ellipse cx="{x - 8 * s}" cy="{y + 2 * s}" rx="{6 * s}" ry="{9 * s}" fill="#fff"/>')
TEETH = (f'<rect x="296" y="446" width="166" height="62" rx="22" fill="#FFFFFF" {SO(12)}/><path d="M298,477 h162" stroke="{INK}" stroke-width="7"/>'
         + ''.join(f'<path d="M{x},450 v54" stroke="{INK}" stroke-width="7"/>' for x in (338, 379, 420)))

def face_svg(e, fs, skin):
    """one expression; fs = spec['face'] options. Coordinates are kit/gen.py head coordinates."""
    x0, y0, n = FACE_WIN
    s = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{n}" height="{n}" viewBox="{x0} {y0} {n} {n}">',
         f'<rect x="{x0 - 10}" y="{y0 - 10}" width="{n + 20}" height="{n + 20}" fill="{skin}"/>']
    if fs.get("blush"):
        s.append(f'<ellipse cx="214" cy="452" rx="44" ry="24" fill="{fs.get("blush_color", "#F4A0B0")}" opacity="0.55"/>'
                 f'<ellipse cx="540" cy="446" rx="44" ry="24" fill="{fs.get("blush_color", "#F4A0B0")}" opacity="0.55"/>')
    glasses = fs.get("glasses", False); bcol = fs.get("brow_color", INK); style = fs.get("brows", "arc")
    blink = e == "blink"; ex = {"blink": "deadpan", "panic": "shock", "talk": "deadpan"}.get(e, e)
    brow = _brow_arc if style == "arc" else _brow_leaf
    by = {"shock": -30, "happy": -14}.get(ex, 0)
    if style != "none":
        if ex in ("sus", "smug"): s.append(brow(256, 292, 350, 296, -3, bcol) + brow(389, 256, 480, 246, -6, bcol))
        else: s.append(brow(256, 284 + by, 350, 280 + by, -5, bcol) + brow(389, 276 + by, 480, 274 + by, -5, bcol))
    RIM = f'<path d="M353,368 q26,-12 50,0 M253,366 L150,350 M505,362 L606,346" {L} stroke-width="10"/>'
    if blink:
        s.append(f'<path d="M262,372 q40,14 80,0 M412,366 q42,14 84,0" {L} stroke-width="13"/>')
        if glasses: s.append(f'<circle cx="303" cy="372" r="50" fill="none" stroke="{INK}" stroke-width="11"/><circle cx="455" cy="366" r="52" fill="none" stroke="{INK}" stroke-width="11"/>' + RIM)
    elif glasses and ex == "shock":
        s.append(f'<circle cx="303" cy="372" r="50" fill="#fff" stroke="{INK}" stroke-width="11"/><circle cx="455" cy="366" r="52" fill="#fff" stroke="{INK}" stroke-width="11"/>' + RIM +
                 f'<circle cx="306" cy="376" r="8" fill="{INK}"/><circle cx="459" cy="370" r="8" fill="{INK}"/>')
    elif glasses:
        s.append(f'<circle cx="303" cy="372" r="50" fill="#fff" fill-opacity="0.35" stroke="{INK}" stroke-width="11"/><circle cx="455" cy="366" r="52" fill="#fff" fill-opacity="0.35" stroke="{INK}" stroke-width="11"/>' + RIM +
                 f'<circle cx="306" cy="376" r="13" fill="{INK}"/><circle cx="459" cy="370" r="14" fill="{INK}"/>')
    elif ex == "shock":
        s.append(f'<circle cx="303" cy="368" r="40" fill="#FFFFFF" stroke="{INK}" stroke-width="12"/><circle cx="455" cy="362" r="42" fill="#FFFFFF" stroke="{INK}" stroke-width="12"/>'
                 f'<circle cx="308" cy="372" r="9" fill="{INK}"/><circle cx="460" cy="366" r="9.5" fill="{INK}"/>')
    elif ex == "happy":
        s.append(f'<ellipse cx="303" cy="372" rx="22" ry="32" fill="{INK}"/><ellipse cx="455" cy="366" rx="24" ry="34" fill="{INK}"/>'
                 f'<circle cx="296" cy="360" r="6" fill="#fff"/><circle cx="447" cy="353" r="6.5" fill="#fff"/>')
    else:
        dy = 14 if ex in ("sus", "smug") else 0
        s.append(f'<path d="M283,{349 + dy} L327,{349 + dy} C330,376 320,401 305,401 C290,401 280,376 283,{349 + dy}Z" fill="{INK}"/>'
                 f'<path d="M434,344 L476,343 C479,370 469,396 455,396 C441,396 431,370 434,344Z" fill="{INK}"/>'
                 f'<path d="M250,{348 + dy} L344,{348 + dy}" {L} stroke-width="18"/><path d="M396,343 L494,340" {L} stroke-width="18"/>')
    # mouth
    if e == "panic": s.append(TEETH)
    elif e == "talk": s.append(f'<ellipse cx="376" cy="472" rx="44" ry="32" fill="{INK}"/><ellipse cx="380" cy="488" rx="26" ry="12" fill="#D86A78"/>')
    elif ex == "happy": s.append(f'<path d="M300,452 Q375,470 450,438 Q388,522 300,452Z" fill="{INK}"/>')
    elif ex == "shock": s.append(f'<ellipse cx="378" cy="476" rx="20" ry="26" fill="{INK}"/>')
    elif ex == "smug": s.append(f'<path d="M316,470 Q380,480 448,452" {L} stroke-width="20"/>')
    elif ex == "sus": s.append(f'<path d="M306,466 Q380,452 452,470" fill="none" stroke="#342833" stroke-width="22" stroke-linecap="round"/>')
    else: s.append(f'<path d="M292,461 Q372,440 458,457 Q374,482 292,461Z" fill="#342833" stroke="#342833" stroke-width="8" stroke-linejoin="round"/>')
    if fs.get("moustache"):
        c = fs["moustache"]
        s.append(f'<path d="M226,428 C262,392 326,394 372,418 C418,394 482,392 520,428 C484,452 420,448 372,436 C324,450 262,452 226,428Z" fill="{c}" {SO(10)}/>')
    if e == "panic": s.append(drop(170, 300, 1.1) + drop(590, 262, 0.9))
    s.append(fs.get("extra_svg", "") + "</svg>")
    return "".join(s)

def face_atlas(spec, tile):
    skin = spec.get("skin", SKIN); fs = spec.get("face", {})
    row = Image.new("RGBA", (tile * len(FACES), tile), skin)
    for i, e in enumerate(FACES):
        row.paste(rsvg(face_svg(e, fs, skin), tile, tile), (i * tile, 0))
    return row.convert("RGB")

# ------------------------------------------------------------------ torso wrap (1024 x 512 design units, front centre x=512)
def _pat(p, base):
    t = p["type"]; c = p.get("color", INK); W, H = 1024, 512
    if t == "stripes":
        n = p.get("count", 5); h = p.get("width", 30); top, bot = p.get("top", 70), p.get("bottom", 420)
        step = (bot - top) / max(1, n)
        return "".join(f'<rect x="0" y="{top + i * step:.0f}" width="{W}" height="{h}" fill="{c}"/>' for i in range(n))
    if t == "bottom":       # trousers / hem band at the bottom of the bean
        y = p.get("top", 430)
        return f'<rect x="0" y="{y}" width="{W}" height="{H - y}" fill="{c}"/><path d="M0,{y} H{W}" stroke="{INK}" stroke-width="8"/>'
    if t == "collar":       # band round the neck
        h = p.get("height", 34)
        return f'<rect x="0" y="0" width="{W}" height="{h}" fill="{c}"/><path d="M0,{h} H{W}" stroke="{INK}" stroke-width="7"/>'
    if t == "buttons":
        n = p.get("rows", 3); cols = p.get("cols", 2); y0, y1 = p.get("top", 170), p.get("bottom", 370)
        xs = (512 - 64, 512 + 64) if cols == 2 else (512,)
        out = ""
        for i in range(n):
            y = y0 + (y1 - y0) * (i / max(1, n - 1))
            for x in xs:
                out += f'<circle cx="{x}" cy="{y:.0f}" r="17" fill="{c}" {SO(6)}/><circle cx="{x - 5}" cy="{y - 5:.0f}" r="5" fill="#FFFFFF" opacity="0.8"/>'
        return out
    if t == "placket": return f'<path d="M512,{p.get("top", 30)} V{p.get("bottom", 430)}" stroke="{c}" stroke-width="{p.get("width", 8)}"/>'
    if t == "lapels":
        return (f'<path d="M430,0 L476,{p.get("bottom", 430)} M594,0 L548,{p.get("bottom", 430)}" stroke="{c}" stroke-width="12" fill="none"/>')
    if t == "belt":
        y = p.get("y", 400); h = p.get("height", 44); b = p.get("buckle", "#E8B84A")
        return (f'<rect x="0" y="{y}" width="{W}" height="{h}" fill="{c}"/><path d="M0,{y} H{W} M0,{y + h} H{W}" stroke="{INK}" stroke-width="6"/>'
                f'<rect x="482" y="{y - 6}" width="60" height="{h + 12}" rx="8" fill="{b}" {SO(7)}/><rect x="498" y="{y + 8}" width="28" height="{h - 16}" rx="4" fill="none" stroke="{INK}" stroke-width="5"/>')
    if t == "apron":
        return (f'<path d="M370,90 L654,90 L668,440 Q512,490 356,440Z" fill="{c}" {SO(9)}/>'
                f'<path d="M400,90 L380,0 M624,90 L644,0" stroke="{c}" stroke-width="16"/><path d="M450,250 h124 v80 h-124Z" fill="none" stroke="{INK}" stroke-width="6" opacity="0.6"/>')
    if t == "vest":
        return (f'<path d="M330,0 L470,0 L500,420 L330,430Z" fill="{c}" {SO(8)}/><path d="M694,0 L554,0 L524,420 L694,430Z" fill="{c}" {SO(8)}/>')
    if t == "tie":
        return (f'<path d="M494,8 L530,8 L520,40 L548,250 L512,300 L476,250 L504,40Z" fill="{c}" {SO(7)}/>')
    if t == "kerchief":
        return (f'<path d="M392,0 L512,118 L632,0Z" fill="{c}" {SO(9)}/><path d="M512,118 L490,196 L534,186Z" fill="{c}" {SO(7)}/>')
    if t == "vneck":
        return f'<path d="M440,0 L512,110 L584,0Z" fill="{c}" {SO(8)}/>'
    if t == "pockets":
        return "".join(f'<path d="M{x},{p.get("y", 250)} h96 v80 q0,8 -8,8 h-80 q-8,0 -8,-8Z" fill="#000" fill-opacity="0.12" stroke="{c}" stroke-width="6"/>'
                       f'<path d="M{x},{p.get("y", 250) + 20} h96" stroke="{c}" stroke-width="5"/>' for x in (512 - 150, 512 + 54))
    if t == "sash":
        return f'<path d="M300,0 L380,0 L760,430 L680,430Z" fill="{c}" {SO(8)}/>'
    if t == "cross":
        return f'<path d="M490,90 h44 v80 h70 v44 h-70 v140 h-44 v-140 h-70 v-44 h70Z" fill="{c}" {SO(7)}/>'
    if t == "emblem":
        return f'<circle cx="512" cy="{p.get("y", 190)}" r="{p.get("r", 46)}" fill="{c}" {SO(8)}/>' + (
            f'<circle cx="512" cy="{p.get("y", 190)}" r="{p.get("r", 46) * 0.45:.0f}" fill="{p["inner"]}"/>' if p.get("inner") else "")
    if t == "svg": return p["svg"]           # raw SVG in wrap units for anything custom
    raise ValueError(f"unknown torso pattern {t!r}")

def torso_svg(spec):
    to = spec.get("torso", {}); base = to.get("color", "#4766BC")
    s = [f'<svg xmlns="http://www.w3.org/2000/svg" width="1024" height="512" viewBox="0 0 1024 512"><rect width="1024" height="512" fill="{base}"/>']
    s += [_pat(p, base) for p in to.get("patterns", [])]
    # soft vertical sheen (the 2D cards' glossy highlight, kept subtle: the engine does the real shading)
    s.append('<defs><linearGradient id="sh" x1="0" x2="1"><stop offset="0" stop-color="#000" stop-opacity="0.10"/><stop offset="0.38" stop-color="#fff" stop-opacity="0.10"/>'
             '<stop offset="0.5" stop-color="#fff" stop-opacity="0"/><stop offset="1" stop-color="#000" stop-opacity="0.10"/></linearGradient></defs><rect width="1024" height="512" fill="url(#sh)"/>')
    s.append("</svg>")
    return "".join(s)

# ------------------------------------------------------------------ swatches
def swatch_colors(spec):
    hat = spec.get("hat", {}) or {}; hair = spec.get("hair", {}) or {}; to = spec.get("torso", {})
    c = dict(ink=INK, skin=spec.get("skin", SKIN), hair=hair.get("color", "#3A2A22"),
             hat=hat.get("color", "#C8382E"), hat2=hat.get("band", hat.get("color2", INK)), hat3=hat.get("brim", hat.get("color3", "#1E1A26")),
             shoes=spec.get("shoes", INK), limbs=spec.get("limbs", INK), beard=spec.get("beard") or "#A7A2AE",
             torso=to.get("color", "#4766BC"), white="#FFFFFF", gold="#E8B84A")
    for i, ex in enumerate(spec.get("extras", [])):
        c[f"extra{i}"] = ex.get("color", "#E8B84A")
        if ex.get("color2"): c[f"extra{i}b"] = ex["color2"]
    if len(c) > SW_COLS * SW_ROWS: raise ValueError("too many colours for the swatch grid")
    return c

def build(spec, out_dir, face_tile=256, body_res=512):
    os.makedirs(out_dir, exist_ok=True); name = spec["name"]; seed = spec.get("seed", 7)
    # body atlas
    body = Image.new("RGBA", (body_res, body_res), INK)
    wrap = rsvg(torso_svg(spec), body_res, body_res // 2)
    body.paste(paint(wrap, seed, spec.get("grain", 1.0)), (0, 0))
    cell = body_res // 2 // SW_ROWS; cols = swatch_colors(spec); uv = {}
    for i, (k, col) in enumerate(cols.items()):
        cx, cy = i % SW_COLS, i // SW_COLS
        x0, y0 = cx * cell, body_res // 2 + cy * cell
        body.paste(Image.new("RGBA", (cell, cell), col), (x0, y0))
        uv[k] = [(x0 + cell / 2) / body_res, 1 - (y0 + cell / 2) / body_res]   # Blender UV (origin bottom-left)
    body.convert("RGB").save(f"{out_dir}/{name}_body.png", optimize=True)
    face_atlas(spec, face_tile).save(f"{out_dir}/{name}_face.png", optimize=True)
    meta = dict(name=name, body=f"{name}_body.png", face=f"{name}_face.png", faces=FACES, face_tile=face_tile,
                body_res=body_res, swatch=uv, torso_v=[0.5, 1.0])
    json.dump(meta, open(f"{out_dir}/{name}_atlas.json", "w"), indent=1)
    return meta

if __name__ == "__main__":
    if len(sys.argv) < 3: sys.exit(__doc__)
    sp = json.load(open(sys.argv[1]))
    m = build(sp, sys.argv[2], sp.get("face_tile", 256), sp.get("body_res", 512))
    print("textures:", m["body"], m["face"])
