"""Shared constants for the Ricks game-character pipeline (no Blender import here).

All character geometry is authored in the 2D "card pixel" space of the Ricks Clips kit
(740 x 1600 card, feet at y=1563, head pivot / neck at (370, 716)) and converted to metres
in build.py, so the 3D characters keep the proportions of the 2D cast.
"""
INK = "#2B1F2D"            # every outline, the noodle limbs, the hands
SKIN = "#FEF9F6"           # default Ricks head colour (pale, lavender-shaded by the toon shader)
SHADE = "#B9AECB"          # toon shadow tint used by the engine shaders and the previews

# Expressions, in atlas order (one row of square tiles). Engines address a face by index.
FACES = ["deadpan", "blink", "sus", "smug", "shock", "happy", "panic", "talk"]

# Card-space landmarks (from kit/gen.py + castlib.py)
CX = 372                   # body centre line
FEET_Y = 1563              # ground
NECK = (372, 716)          # head scale pivot
FACE_WIN = (96, 130, 552)  # face tile window in head space: x0, y0, size (covers the whole head front)

# Mobile budgets checked by check.py
MAX_TRIS = 8000
MAX_BONES = 32
MAX_INFLUENCES = 4
MAX_TEXTURE = 2048

# Body atlas layout (body texture, square): top half = torso wrap, bottom half = 8 x 4 flat swatches
SW_COLS, SW_ROWS = 8, 4

# Animation set (30 fps). loop = engines should loop the clip.
ANIMS = {
    "Idle":  dict(frames=60, loop=True),
    "Walk":  dict(frames=32, loop=True),
    "Run":   dict(frames=20, loop=True),
    "Jump":  dict(frames=30, loop=False),
    "Wave":  dict(frames=40, loop=True),
    "Point": dict(frames=24, loop=False),
    "Cheer": dict(frames=30, loop=True),
    "Hit":   dict(frames=20, loop=False),
    "Talk":  dict(frames=40, loop=True),
}
# Face changes the engine scripts apply while a clip plays: (frame, face). "talk": flap the mouth.
FACE_EVENTS = {
    "Idle":  [(0, "deadpan")],
    "Walk":  [(0, "deadpan")],
    "Run":   [(0, "sus")],
    "Jump":  [(0, "deadpan"), (5, "sus"), (10, "happy"), (26, "deadpan")],
    "Wave":  [(0, "happy")],
    "Point": [(0, "deadpan"), (8, "smug")],
    "Cheer": [(0, "happy")],
    "Hit":   [(0, "shock"), (12, "panic")],
    "Talk":  [(0, "deadpan")],
}
TALK_ANIMS = ["Talk"]
FPS = 30
