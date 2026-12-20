"""python3 tests/batch_smoke.py : the command line on real scene files, as a user would run it.

Needs mayapy (MAYAPY, the mayapy running it, or Maya 2026 in its usual macOS place) and Blender.
"""
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAYAPY = os.environ.get("MAYAPY") or (sys.executable if "mayapy" in os.path.basename(sys.executable).lower()
                                      else "/Applications/Autodesk/maya2026/Maya.app/Contents/bin/mayapy")
TMP = tempfile.mkdtemp(prefix="toon_batch_")
failed = []


def check(label, good, note=""):
    print("%-4s %s %s" % ("OK" if good else "FAIL", label, note), flush=True)
    if not good:
        failed.append(label)


def run(*args):
    p = subprocess.run([MAYAPY, os.path.join(REPO, "toon_bridge", "batch.py"), *args], stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, cwd=TMP)
    return p.returncode, p.stdout.decode("utf-8", "replace")


def digest(p):
    with open(p, "rb") as f:
        return hashlib.md5(f.read()).hexdigest()


good = os.path.join(TMP, "good shot.ma")                    # a space, as real file names have
shutil.copy(os.path.join(REPO, "demo", "toon_demo.ma"), good)
before = digest(good)
out = os.path.join(TMP, "out")
code, text = run(good, "missing.ma", "--out", out, "--frames", "10-13", "--preview", "--layers")
frames = os.path.join(out, "good shot", "frames")
check("renders the good scene", os.path.isdir(frames) and len(os.listdir(frames)) == 4, text[-300:] if not os.path.isdir(frames) else "")
check("a bad scene fails without stopping the rest", code == 1 and "no such file" in text and "1 of 2 scene(s)" in text)
check("the scene file is untouched", digest(good) == before)
layers = sorted(os.listdir(os.path.join(out, "good shot", "layers")))
check("layers for every frame, held ones too", "mattes.json" in layers and all(
    n % f in layers for f in range(10, 14) for n in ("colour.%04d.png", "ink.%04d.png", "distance.%04d.exr", "mattes.%04d.png")),
    "%d files for 4 frames" % len(layers))
check("log is kept", os.path.isfile(os.path.join(out, "good shot", "render.log")))
os.remove(os.path.join(frames, "toon.0013.png"))
kept = os.path.getmtime(os.path.join(frames, "toon.0010.png"))
code, text = run(good, "--out", out, "--resume")
check("--resume makes only what is missing", code == 0 and "3 of 4" in text and len(os.listdir(frames)) == 4 and
      os.path.getmtime(os.path.join(frames, "toon.0010.png")) == kept, text[-300:] if code else "")
code, text = run(good, "--camera", "nobody")
check("an unknown camera is explained", code == 1 and "no camera named nobody" in text)
code, text = run(good, "--frames", "9-3")
check("bad frames are explained", code == 2 and "last frame comes before" in text)
planted = os.path.join(REPO, "demo", "presentation.ma")
code, text = run(planted, "--out", out, "--frames", "5", "--preview", "--fix")
check("a saved scene with looks renders", code == 0, text[-300:] if code else "")
shutil.rmtree(TMP)
print("BATCH:", "PASS" if not failed else "FAIL %s" % failed, flush=True)
sys.exit(1 if failed else 0)
