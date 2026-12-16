"""A zip with everything needed to look into a problem: versions, checks, settings, log, shot.json.

No geometry, textures or pictures. The home folder is written as ~ in every file, so the report does not
carry the user's name that way.
"""
import os
import platform
import re
import subprocess
import zipfile

from . import launcher


def version():
    with open(os.path.join(launcher.REPO, "plug-ins", "toonBridge.py")) as f:
        return re.search(r'^VERSION = "([^"]+)"', f.read(), re.M).group(1)


def without_home(text):
    home = os.path.expanduser("~")
    for h in {home, home.replace("\\", "/"), home.replace("\\", "\\\\")}:
        text = text.replace(h, "~")
    return text


def blender_version(path):
    if not path:
        return "not found"
    try:
        out = subprocess.run([path, "--version"], capture_output=True, text=True, timeout=30, env=launcher._clean_env())
        return out.stdout.splitlines()[0]
    except (OSError, subprocess.SubprocessError, IndexError) as exc:
        return "could not start: %s" % exc


def save(path, log="", results=(), settings=None, shot_json=None, maya=""):
    """Write the report. `results` are the scene check's results. Returns the path."""
    blender = launcher.find_blender()
    lines = ["Toon Bridge " + version(), "Maya " + (maya or "?"), "System " + platform.platform(),
             "Blender %s (%s)" % (blender_version(blender), blender), "", "Scene check"]
    lines += ["  %-5s %s: %s" % (r.status, r.title, r.summary) for r in results] or ["  not run"]
    lines += ["", "Settings"] + ["  %s = %r" % kv for kv in sorted((settings or {}).items())]
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("report.txt", without_home("\n".join(lines) + "\n"))
        z.writestr("log.txt", without_home(log))
        if shot_json and os.path.isfile(shot_json):
            with open(shot_json) as f:
                z.writestr("shot.json", without_home(f.read()))
    return path
