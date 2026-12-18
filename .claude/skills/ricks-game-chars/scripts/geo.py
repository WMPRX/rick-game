"""Procedural Ricks character mesh (Blender bmesh). Imported by build.py.

Everything is authored in card-pixel space (x right, y DOWN, d = depth, + is behind the body)
and converted with Space.P(). The character faces -Y (Blender front), its left side is +X.
Head parts go through Space.H() first: scaled about the neck pivot like the 2D cast (heads 1.2x).

Each vertex carries bone weights (MB.W) and each face may ask for an ink hull (inverted shell,
added at the end by MB.add_hull) so engines get outlines with no extra pass and no post effect.
"""
import math
import bmesh
from mathutils import Vector
from style import CX, FEET_Y, NECK, FACE_WIN, FACES

TAU = 2 * math.pi

class Space:
    def __init__(self, height=1.0, head_scale=1.2):
        self.k = head_scale
        top = NECK[1] - (NECK[1] - 170) * head_scale          # top of the head after scaling
        self.S = height / (FEET_Y - top)                      # metres per card pixel
    def P(self, x, y, d=0.0): return Vector(((x - CX) * self.S, d * self.S, (FEET_Y - y) * self.S))
    def H(self, x, y, d=0.0):
        k = self.k; return self.P(NECK[0] + (x - NECK[0]) * k, NECK[1] + (y - NECK[1]) * k, d * k)

def blend(t, pts):
    """piecewise-linear bone weights along a parameter: pts = [(t0, bone0), (t1, bone1), ...] ascending"""
    if t <= pts[0][0]: return {pts[0][1]: 1.0}
    for (ta, ba), (tb, bb) in zip(pts, pts[1:]):
        if t <= tb:
            u = (t - ta) / max(1e-9, tb - ta)
            if ba == bb: return {ba: 1.0}
            return {ba: 1 - u, bb: u}
    return {pts[-1][1]: 1.0}

class MB:
    def __init__(self, sp, swatch):
        self.sp = sp; self.sw = swatch
        self.bm = bmesh.new()
        self.uv = self.bm.loops.layers.uv.new("UVMap")
        self.col = self.bm.loops.layers.float_color.new("Col")
        self.W = {}          # BMVert -> {bone: weight}
        self.hull = []       # (BMFace, ink width in metres)
        self.PX = {}         # head verts -> unscaled head-space (x, y, cos_front) for face / hair selection

    def v(self, co, w):
        vt = self.bm.verts.new(co); self.W[vt] = w; return vt

    def f(self, vs, uvs, mat=0, ink=0.0):
        fc = self.bm.faces.new(vs); fc.material_index = mat; fc.smooth = True
        for lp, uv in zip(fc.loops, uvs):
            lp[self.uv].uv = uv; lp[self.col] = (1.0, 1.0, 1.0, 1.0)
        if ink: self.hull.append((fc, ink))
        return fc

    # ------------------------------------------------------------------ generic loft
    def loft(self, rings, segs, to3d, weight, uvfn, ink=0.0, cap_top=False, cap_bot=False, mat=0):
        """rings: [(y, rx, rd, cx, cd)] top to bottom (rx == 0 -> pole). uvfn(ring_i, k, ring) -> uv.
        Front of every ring (k = segs/2) faces -Y. Returns the ring vertex lists."""
        R = []
        for i, (y, rx, rd, cx, cd) in enumerate(rings):
            if rx <= 1e-6:
                p = (cx, y, cd); R.append(("pole", self.v(to3d(*p), weight(p, 1.0))))
                continue
            vs = []
            for k in range(segs):
                a = -math.pi + TAU * k / segs                 # k = 0 at the back, segs/2 at the front
                p = (cx + rx * math.sin(a), y, cd - rd * math.cos(a))
                vt = self.v(to3d(*p), weight(p, math.cos(a))); vs.append(vt)
                if self.PX is not None and getattr(self, "_record", False): self.PX[vt] = (p[0], p[1], math.cos(a))
            R.append(("ring", vs))
        for i in range(len(R) - 1):
            (ta, A), (tb, B) = R[i], R[i + 1]
            for k in range(segs):
                k1 = (k + 1) % segs
                ua, ub = uvfn(i, k, rings[i]), uvfn(i + 1, k, rings[i + 1])
                ua1 = uvfn(i, k + 1, rings[i]); ub1 = uvfn(i + 1, k + 1, rings[i + 1])
                # winding: rings go back -> right -> front -> left (CCW seen from above), so top-then-bottom
                # ordering A[k], B[k], B[k1], A[k1] gives outward normals (engines cull back faces)
                if ta == "pole":   self.f([A, B[k], B[k1]], [ua, ub, ub1], mat, ink)
                elif tb == "pole": self.f([A[k], B, A[k1]], [ua, ub, ua1], mat, ink)
                else:              self.f([A[k], B[k], B[k1], A[k1]], [ua, ub, ub1, ua1], mat, ink)
        for cap, idx in ((cap_top, 0), (cap_bot, len(R) - 1)):
            if cap and R[idx][0] == "ring":
                y, rx, rd, cx, cd = rings[idx]; p = (cx, y, cd)
                c = self.v(to3d(*p), weight(p, 1.0)); ring = R[idx][1]; u = uvfn(idx, 0, rings[idx])
                for k in range(segs):
                    k1 = (k + 1) % segs
                    if idx == 0: self.f([c, ring[k], ring[k1]], [u, u, u], mat, ink)
                    else:        self.f([c, ring[k1], ring[k]], [u, u, u], mat, ink)
        return R

    def flat(self, name):
        u = tuple(self.sw[name]); return lambda *a: u

    def ellipsoid(self, c, r, to3d, weight, swatch, segs=12, rings=7, ink=0.0, tilt=0.0):
        """c = (x, y, d) centre, r = (rx, ry, rd) radii, all in card pixels of the given space.
        tilt (deg) pitches the front edge down (visors, brims)."""
        if tilt:
            t = math.radians(tilt); base = to3d
            def to3d(x, y, d):
                dy, dd = y - c[1], d - c[2]
                return base(x, c[1] + dy * math.cos(t) - dd * math.sin(t), c[2] + dd * math.cos(t) + dy * math.sin(t))
        rr = []
        for i in range(rings + 1):
            ph = math.pi * i / rings; z = math.cos(ph); s = math.sin(ph)
            rr.append((c[1] - r[1] * z, r[0] * s, r[2] * s, c[0], c[2]))
        return self.loft(rr, segs, to3d, weight, self.flat(swatch), ink)

    def tube(self, pts, radii, segs, to3d, weight, swatch, ink=0.0, cap0=True, cap1=False):
        """tube along a straight-ish polyline of (x, y, d) points; weight gets (point, t along tube)"""
        P = [Vector(p) for p in pts]; n = len(P); uv = tuple(self.sw[swatch])
        rings = []
        for i, p in enumerate(P):
            t = (P[min(i + 1, n - 1)] - P[max(i - 1, 0)]).normalized()
            ref = Vector((0, 0, 1)) if abs(t.z) < 0.9 else Vector((1, 0, 0))
            a = t.cross(ref).normalized(); b = t.cross(a).normalized()
            ring = []
            for k in range(segs):
                ang = TAU * k / segs; q = p + (a * math.cos(ang) + b * math.sin(ang)) * radii[i]
                ring.append(self.v(to3d(*q), weight(tuple(q), i / (n - 1))))
            rings.append(ring)
        for i in range(n - 1):
            A, B = rings[i], rings[i + 1]
            for k in range(segs):
                k1 = (k + 1) % segs; self.f([A[k], A[k1], B[k1], B[k]], [uv] * 4, 0, ink)
        for cap, i, sgn in ((cap0, 0, 1), (cap1, n - 1, -1)):
            if not cap: continue
            t = (P[min(i + 1, n - 1)] - P[max(i - 1, 0)]).normalized() * sgn
            q = P[i] - t * radii[i] * 0.8; c = self.v(to3d(*q), weight(tuple(q), i / (n - 1))); R = rings[i]
            for k in range(segs):
                k1 = (k + 1) % segs
                self.f([c, R[k1], R[k]] if sgn > 0 else [c, R[k], R[k1]], [uv] * 3, 0, ink)

    # ------------------------------------------------------------------ outline hull
    def add_hull(self, ink_uv):
        """inverted shell: copy every flagged face, push along vertex normals, flip, colour alpha = 0"""
        self.bm.normal_update(); vmap = {}
        for fc, w in self.hull:
            for vt in fc.verts:
                if vt not in vmap:
                    nv = self.bm.verts.new(vt.co + vt.normal * w); self.W[nv] = self.W[vt]; vmap[vt] = (nv, w)
                else:
                    vmap[vt] = (vmap[vt][0], max(vmap[vt][1], w))
        for vt, (nv, w) in vmap.items(): nv.co = vt.co + vt.normal * w
        for fc, w in self.hull:
            vs = [vmap[vt][0] for vt in reversed(fc.verts)]
            try: nf = self.bm.faces.new(vs)
            except ValueError: continue
            nf.material_index = 0; nf.smooth = True
            for lp in nf.loops: lp[self.uv].uv = ink_uv; lp[self.col] = (1.0, 1.0, 1.0, 0.0)

# ==================================================================== the character
HEADS = {  # top y, widest y, chin y, half width, depth ratio, superellipse exponents (upper, lower)
    "round": dict(y0=170, yw=384, y1=668, hw=281, dr=0.86, nU=2.2, nL=2.0),
    "egg":   dict(y0=196, yw=384, y1=652, hw=279, dr=0.84, nU=3.0, nL=1.75),
    "wide":  dict(y0=190, yw=400, y1=640, hw=300, dr=0.80, nU=2.6, nL=2.4),
}
TORSO = [(583, 0), (588, 70), (598, 120), (615, 155), (650, 180), (720, 200), (800, 214), (880, 220), (960, 218),
         (1030, 205), (1075, 182), (1102, 150), (1116, 100), (1121, 40), (1122, 0)]

def build_character(sp, swatch, height=1.0):
    head = sp.get("head", {}); hs = HEADS[head.get("shape", "round")]
    sc = Space(height, head.get("scale", 1.2)); S = sc.S; k = sc.k
    mb = MB(sp, swatch); INKW = sp.get("ink", 1.0) * 11.0 * S                          # hull thickness (card px -> m)
    HEADW = {"Head": 1.0}; tilesN = len(FACES)
    x0, y0, n = FACE_WIN

    def head_r(y):
        """head half-width / half-depth at height y (unscaled head space)"""
        if y <= hs["yw"]: z = (hs["yw"] - y) / (hs["yw"] - hs["y0"]); e = hs["nU"]
        else: z = (y - hs["yw"]) / (hs["y1"] - hs["yw"]); e = hs["nL"]
        z = min(1.0, max(0.0, z)); f = (1 - z ** e) ** (1 / e)
        return hs["hw"] * f, hs["hw"] * hs["dr"] * f

    # ---------------- head (face polygons -> material 1 with tile-0 UVs)
    rings = []; NR, SEG = 16, 24
    for i in range(NR + 1):
        ph = math.pi * i / NR; z = math.cos(ph)
        y = hs["yw"] - z * (hs["yw"] - hs["y0"]) if z >= 0 else hs["yw"] - z * (hs["y1"] - hs["yw"])
        rx, rd = head_r(y); rings.append((y, rx, rd, CX, 0.0))
    skin = tuple(swatch["skin"]); mb._record = True
    mb.loft(rings, SEG, sc.H, lambda p, c: HEADW, lambda *a: skin, ink=INKW * k)
    mb._record = False
    for fc in [f for f in mb.bm.faces]:
        px = [mb.PX.get(vt) for vt in fc.verts]
        if any(p is None for p in px): continue
        if all(p[2] > 0.18 and x0 <= p[0] <= x0 + n and y0 <= p[1] <= y0 + n for p in px):
            fc.material_index = 1
            for lp, p in zip(fc.loops, px):
                lp[mb.uv].uv = (((p[0] - x0) / n) / tilesN, 1 - (p[1] - y0) / n)

    # ---------------- hair shell (selected head faces pushed out, sides closed)
    hair = sp.get("hair") or {}; style = hair.get("style", "none")
    PRED = {
        "short": lambda x, y, c: y < 262 or (c < 0.05 and y < 520),
        "sides": lambda x, y, c: (c < 0.42 and 236 < y < 470) or (c < -0.2 and 200 < y < 520),
        "bob":   lambda x, y, c: y < 258 or (c < 0.30 and y < 600),
        "top":   lambda x, y, c: y < 250,
        "long":  lambda x, y, c: y < 258 or (c < 0.38 and y < 660),
    }
    if style in PRED:
        sel = []
        for fc in mb.bm.faces:
            px = [mb.PX.get(vt) for vt in fc.verts]
            if any(p is None for p in px): continue
            cxp = sum(p[0] for p in px) / len(px); cy = sum(p[1] for p in px) / len(px); cc = sum(p[2] for p in px) / len(px)
            if PRED[style](cxp, cy, cc): sel.append(fc)
        shell(mb, sel, 13 * S * k, tuple(swatch["hair"]), INKW * k)
        if hair.get("bun"):
            mb.ellipsoid((CX, 190, 210), (80, 74, 70), sc.H, lambda p, c: HEADW, "hair", ink=INKW * k)

    # ---------------- beard (3D, covers the mouth like the 2D captain)
    if sp.get("beard"):
        r_front = head_r(600)[1]
        mb.ellipsoid((CX, 596, -r_front * 0.62), (216, 156, 128), sc.H, lambda p, c: HEADW, "beard", segs=16, rings=9, ink=INKW * k)

    # ---------------- hat
    hat = sp.get("hat") or {}
    if hat.get("type", "none") != "none":
        build_hat(mb, hat["type"], head_r, sc, HEADW, INKW * k)

    # ---------------- torso (cylindrical UVs into the top half of the body atlas)
    TW = lambda p, c: blend(-p[1], [(-1045, "Hips"), (-950, "Spine"), (-820, "Spine"), (-730, "Chest")])
    v0, v1 = 0.5, 1.0; yt, yb = TORSO[0][0], TORSO[-1][0]; SEGT = 20
    trings = [(y, r, r * 0.8, CX, 0.0) for y, r in TORSO]
    def tuv(i, kk, ring): return (kk / SEGT, v1 - (ring[0] - yt) / (yb - yt) * (v1 - v0))
    mb.loft(trings, SEGT, sc.P, TW, tuv, ink=INKW)

    # ---------------- arms: ink noodles, T-pose, start inside the torso
    limbs = "limbs"; AY = 655; AS, AL = 140, 430; AR = 19
    for s, side in ((1, "Left"), (-1, "Right")):
        pts = [(CX + s * (AS - 30 + (AL + 30) * t / 13), AY, 0) for t in range(14)]
        rad = [AR * (1 - 0.12 * t / 13) for t in range(14)]
        def aw(p, t, side=side):
            u = (abs(p[0] - CX) - AS) / AL
            return blend(u, [(-0.02, f"{side}Shoulder"), (0.1, f"{side}UpperArm"), (0.42, f"{side}UpperArm"),
                             (0.58, f"{side}LowerArm")])
        mb.tube(pts, rad, 8, sc.P, aw, limbs, cap0=True)
        mb.ellipsoid((CX + s * (AS + AL + 16), AY, 0), (32, 32, 32), sc.P, lambda p, c, side=side: {f"{side}Hand": 1.0},
                     "limbs", segs=10, rings=6)

    # ---------------- legs + shoes
    LX, LT, LB, LR = 76, 1080, 1532, 16
    for s, side in ((1, "Left"), (-1, "Right")):
        pts = [(CX + s * LX, LT + (LB - LT) * t / 11, 0) for t in range(12)]
        def lw(p, t, side=side):
            u = (p[1] - 1095) / 435
            return blend(u, [(0.42, f"{side}UpperLeg"), (0.58, f"{side}LowerLeg")])
        mb.tube(pts, [LR] * 12, 8, sc.P, lw, limbs, cap0=True)
        shoe_ink = INKW if sp.get("shoes", "#2B1F2D").upper() != "#2B1F2D" else 0.0
        mb.ellipsoid((CX + s * (LX + 4), 1538, -24), (38, 26, 58), sc.P, lambda p, c, side=side: {f"{side}Foot": 1.0},
                     "shoes", segs=10, rings=6, ink=shoe_ink)

    # ---------------- extras
    CW = lambda p, c: {"Chest": 1.0}
    for i, ex in enumerate(sp.get("extras", [])):
        t = ex["type"]; sw = f"extra{i}"
        if t == "epaulettes":
            for s in (1, -1):
                mb.ellipsoid((CX + s * 150, 628, 0), (62, 16, 52), sc.P, CW, sw, ink=INKW)
        elif t == "scarf":
            mb.loft([(586, 150, 124, CX, 0), (600, 178, 146, CX, 0), (628, 196, 160, CX, 0), (648, 190, 156, CX, 0)],
                    16, sc.P, CW, mb.flat(sw), ink=INKW, cap_top=False)
            mb.ellipsoid((CX + 60, 700, -150), (34, 60, 16), sc.P, CW, sw, segs=8, rings=5, ink=INKW)
        elif t == "backpack":
            mb.ellipsoid((CX, 820, 175), (150, 170, 70), sc.P, CW, sw, segs=12, rings=7, ink=INKW)
            if ex.get("color2"): mb.ellipsoid((CX, 880, 236), (90, 70, 22), sc.P, CW, sw + "b", segs=10, rings=5, ink=INKW)
        elif t == "collar":
            mb.loft([(590, 190, 150, CX, 0), (606, 236, 190, CX, 0), (620, 200, 160, CX, 0)], 16, sc.P, CW, mb.flat(sw), ink=INKW)
        elif t == "belly":
            mb.ellipsoid((CX, 900, -120), (160, 150, 110), sc.P, lambda p, c: {"Spine": 1.0}, sw, ink=INKW)
        else:
            raise ValueError(f"unknown extra {t!r}")

    mb.add_hull(tuple(swatch["ink"]))
    return mb, sc

def shell(mb, faces, t, uv, ink):
    """hair: offset copy of the selected faces, closed to the head along the region border"""
    mb.bm.normal_update(); fs = set(faces); vout, vin = {}, {}
    for fc in faces:
        for vt in fc.verts:
            if vt not in vout:
                vout[vt] = mb.v(vt.co + vt.normal * t, mb.W[vt]); vin[vt] = mb.v(vt.co - vt.normal * t * 0.3, mb.W[vt])
    for fc in faces:
        mb.f([vout[vt] for vt in fc.verts], [uv] * len(fc.verts), 0, ink)
    for fc in faces:
        cen = fc.calc_center_median()
        for e in fc.edges:
            if sum(1 for lf in e.link_faces if lf in fs) != 1: continue
            a, b = e.verts
            # order a->b as in this face's loop so the side faces outward
            for lp in fc.loops:
                if lp.vert == a and lp.link_loop_next.vert == b: break
                if lp.vert == b and lp.link_loop_next.vert == a: a, b = b, a; break
            mb.f([vout[b], vout[a], vin[a], vin[b]], [uv] * 4, 0, ink)

def build_hat(mb, kind, head_r, sc, W, ink):
    """hats in unscaled head space (y down from the head top at ~170); all rigid on the Head bone"""
    hw = lambda p, c: W
    def ring(y, add=0.0, mul=1.0):
        rx, rd = head_r(y); return (y, rx * mul + add, rd * mul + add, CX, 0.0)
    def L(rings, sw, cap_top=False, cap_bot=False, segs=20):
        mb.loft(rings, segs, sc.H, hw, mb.flat(sw), ink, cap_top, cap_bot)
    E = lambda c, r, sw, **kw: mb.ellipsoid(c, r, sc.H, hw, sw, ink=ink, **kw)
    if kind == "captain":
        r262, r215 = head_r(262), head_r(215)
        L([(215, r215[0] + 12, r215[1] + 12, CX, 0), (262, r262[0] + 10, r262[1] + 10, CX, 0)], "hat2")
        L([(96, 0, 0, CX, 0), (104, 220, 196, CX, -8), (118, 292, 256, CX, -8), (150, 304, 266, CX, -6),
           (206, r215[0] + 24, r215[1] + 24, CX, 0), (218, r215[0] + 12, r215[1] + 12, CX, 0)], "hat")
        E((CX, 258, -head_r(258)[1] * 0.84), (204, 14, 126), "hat3", segs=16, rings=6, tilt=14)
        E((CX, 168, -282), (36, 36, 12), "gold", segs=10, rings=6)
    elif kind == "beanie":
        L([(150, 0, 0, CX, 0)] + [ring(y, 16) for y in (172, 186, 206, 232, 262)], "hat")
        L([ring(244, 28), ring(296, 28)], "hat2")
        E((CX, 134, 0), (50, 50, 50), "hat2", segs=10, rings=6)
    elif kind == "crown":
        r = head_r(240); n = 16; base = []
        top_y = [146 if i % 2 == 0 else 200 for i in range(n)]
        # zig-zag crown: bottom ring + spiked top ring (custom loft)
        A = []; B = []
        for kk in range(n):
            a = -math.pi + TAU * kk / n
            pa = (CX + (r[0] + 14) * math.sin(a), 246, -(r[1] + 14) * math.cos(a))
            pb = (CX + (r[0] + 30) * math.sin(a), top_y[kk], -(r[1] + 30) * math.cos(a))
            A.append(mb.v(sc.H(*pa), W)); B.append(mb.v(sc.H(*pb), W))
        u = tuple(mb.sw["gold"])
        for kk in range(n):
            k1 = (kk + 1) % n; mb.f([B[kk], A[kk], A[k1], B[k1]], [u] * 4, 0, ink)
        for kk in (n // 2 - 2, n // 2, n // 2 + 2):
            a = -math.pi + TAU * kk / n
            E((CX + (r[0] + 34) * math.sin(a), 214, -(r[1] + 34) * math.cos(a)), (18, 18, 10), "hat", segs=8, rings=5)
    elif kind == "chef":
        r = head_r(250)
        L([(170, r[0] + 14, r[1] + 14, CX, 0), (256, r[0] + 10, r[1] + 10, CX, 0)], "white")
        E((CX, 110, 0), (250, 100, 214), "white", segs=16, rings=7)
        for dx in (-130, 0, 130): E((CX + dx, 70, 0), (110, 70, 110), "white", segs=10, rings=6)
    elif kind == "straw":
        r = head_r(232)
        E((CX, 236, 0), (430, 14, 390), "hat", segs=24, rings=6)
        L([(120, 0, 0, CX, 0), (130, 210, 184, CX, 0), (150, r[0] + 6, r[1] + 6, CX, 0), (236, r[0] + 8, r[1] + 8, CX, 0)], "hat")
        L([(200, r[0] + 12, r[1] + 12, CX, 0), (230, r[0] + 12, r[1] + 12, CX, 0)], "hat2")
    elif kind == "helmet":
        L([(150, 0, 0, CX, 0)] + [ring(y, 18) for y in (168, 182, 205, 240, 290, 350)], "hat")
        L([ring(330, 22), ring(362, 22)], "hat2")
        E((CX, 360, -head_r(360)[1] - 24), (16, 80, 10), "hat2", segs=8, rings=5)
        E((CX, 112, 30), (26, 60, 100), "hat3", segs=8, rings=6)
    elif kind == "bandana":
        L([ring(226, 12), ring(272, 12)], "hat")
        E((CX + 40, 250, head_r(250)[1] + 20), (40, 30, 20), "hat", segs=8, rings=5)
        E((CX + 80, 300, head_r(300)[1] + 10), (24, 60, 12), "hat", segs=8, rings=5)
    elif kind == "tophat":
        r = head_r(230)
        E((CX, 236, 0), (330, 12, 300), "hat", segs=20, rings=6)
        L([(0, 0, 0, CX, 0), (6, 230, 200, CX, 0), (230, 214, 186, CX, 0)], "hat", segs=20)
        L([(176, 218, 190, CX, 0), (220, 218, 190, CX, 0)], "hat2", segs=20)
    else:
        raise ValueError(f"unknown hat {kind!r}")
