"""Runs the engine probe (build/probe) in parts, side by side, and joins the loudness lists.

    python tools/run_probe.py [--wav]        after the probe is built (tools/build_all.py does both)

The speed part runs alone at the end, so the others do not disturb its timing.
"""
import concurrent.futures as cf, os, pathlib, subprocess, sys

root = pathlib.Path(__file__).resolve().parents[1]
os.chdir(root)
PROBE = str(root / "build" / ("probe.exe" if os.name == "nt" else "probe"))
PARTS = max(1, min(6, (os.cpu_count() or 2) - 3))


def go(args):
    r = subprocess.run([PROBE] + args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    return r.returncode, r.stdout.decode(errors="replace")


def main():
    wav = ["--wav"] if "--wav" in sys.argv else []
    (root / "build/demo").mkdir(parents=True, exist_ok=True)
    jobs = [["core"], ["live"], ["bends"]] + [["stress", str(r)] for r in (44100, 48000, 96000)] + [["programs", str(k), str(PARTS)] + wav for k in range(PARTS)]
    with cf.ThreadPoolExecutor(PARTS + 2) as pool:
        done = list(pool.map(go, jobs))
    done.append(go(["speed"]))
    for code, text in done:
        print(text)
    (root / "build/levels.txt").write_text("".join((root / ("build/levels_%d.txt" % k)).read_text() for k in range(PARTS)))
    if any(code for code, _ in done):
        sys.exit("probe: FAILED")
    print("probe: every part passed")


if __name__ == "__main__":
    main()
