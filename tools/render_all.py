"""Bakes every page's plate with Blender, two at a time (they share one graphics card).

    python tools/panel_paint.py && python tools/render_all.py [--draft] [PAGE ...]

Blender: $BLENDER, or the newest one in Program Files, or `blender` on the path.
"""
import concurrent.futures as cf, glob, os, pathlib, shutil, subprocess, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import panel_geom as G

found = sorted(glob.glob(r"C:\Program Files\Blender Foundation\*\blender.exe"))
BLENDER = os.environ.get("BLENDER") or (found[-1] if found else shutil.which("blender"))
SCRIPT = str(pathlib.Path(__file__).resolve().parent / "render_plates.py")
draft = [a for a in sys.argv[1:] if a == "--draft"]
pages = [a for a in sys.argv[1:] if a != "--draft"] or G.PAGES + ["SEND"]


def bake(page):
    r = subprocess.run([BLENDER, "-b", "-P", SCRIPT, "--", "--page", page] + draft, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    text = r.stdout.decode(errors="replace")
    bad = r.returncode or "Traceback" in text
    print("%s: %s" % (page, "FAILED\n" + text[-2500:] if bad else "baked"), flush=True)
    return bad


with cf.ThreadPoolExecutor(2) as pool:
    sys.exit(1 if any(list(pool.map(bake, pages))) else 0)
