"""One command per character: textures -> Blender build (+ preview) -> validation.

    python3 make.py specs/captain.json [specs/sailor.json ...] --out out [--no-fbx] [--no-preview] [--blender PATH]

Blender: uses the `bpy` module if the running Python has it, else `--blender PATH`, $BLENDER, or `blender` on PATH.
Each character lands in out/<name>/ : <name>.glb .fbx .json _body.png _face.png _preview.png .blend
"""
import argparse, json, os, shutil, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import textures

def runner(blender):
    try:
        import bpy  # noqa: F401
        return lambda script, *a: [sys.executable, os.path.join(HERE, script), *a]
    except ImportError:
        pass
    exe = blender or os.environ.get("BLENDER") or shutil.which("blender")
    if not exe: sys.exit("No Blender: install Blender 4.2+ (or `pip install bpy` on Python 3.11/3.13) or pass --blender")
    return lambda script, *a: [exe, "-b", "--factory-startup", "-P", os.path.join(HERE, script), "--", *a]

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("specs", nargs="+"); ap.add_argument("--out", default="out")
    ap.add_argument("--no-fbx", action="store_true"); ap.add_argument("--no-preview", action="store_true")
    ap.add_argument("--blender")
    a = ap.parse_args(); cmd = runner(a.blender); results = []
    for sp_path in a.specs:
        sp = json.load(open(sp_path)); name = sp["name"]; out = os.path.join(a.out, name)
        print(f"== {name}")
        textures.build(sp, out, sp.get("face_tile", 256), sp.get("body_res", 512))
        flags = [f for f, on in (("--no-fbx", a.no_fbx), ("--no-preview", a.no_preview)) if on]
        r = subprocess.run(cmd("build.py", sp_path, out, *flags), capture_output=True, text=True)
        lines = [l for l in (r.stdout + r.stderr).splitlines() if l.startswith(("BUILT", "PREVIEW", "Traceback", "  File", "Error", "ValueError", "KeyError"))]
        print("\n".join(lines))
        if r.returncode or not any(l.startswith("BUILT") for l in lines):
            print(r.stdout[-3000:], r.stderr[-3000:]); results.append((name, "BUILD FAILED")); continue
        c = subprocess.run(cmd("check.py", os.path.join(out, name + ".glb")), capture_output=True, text=True)
        for l in c.stdout.splitlines():
            if l.startswith(("FAIL", "CHECK")): print(l)
        results.append((name, "ok" if c.returncode == 0 else "CHECK FAILED"))
    print("\n".join(f"{n}: {s}" for n, s in results))
    sys.exit(0 if all(s == "ok" for _, s in results) else 1)

if __name__ == "__main__":
    main()
