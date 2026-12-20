"""Render Maya scenes from a terminal, without opening Maya.

    mayapy toon_bridge/batch.py shotA.ma shotB.ma [options]

    --out DIR         output folder; every scene gets its own subfolder (default: next to each scene's renders)
    --frames 1-48     frames to render (default: the scene's playback range); 12 renders one frame
    --camera NAME     default: the scene's first render camera
    --style NAME      pop, manga, cel or flat, for objects without a look (default: the scene's style)
    --fix             let the scene check fix what it can (in memory)
    --preview         quick quality
    --layers          also write colour, distance and object mattes
    --resume          go on with a render that stopped, if the scene has not been saved since

Scenes are never saved. Script nodes in them do not run. The exit code is 0 only if every scene rendered.
"""
import argparse
import os
import sys
import time

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def frame_range(text):
    """"12" -> (12, 12); "1-48" -> (1, 48); "-5-10" -> (-5, 10)."""
    import re
    m = re.match(r"^(-?\d+)(?:-(-?\d+))?$", text.strip())
    if not m:
        raise argparse.ArgumentTypeError("frames look like 12 or 1-48")
    a, b = int(m.group(1)), int(m.group(2) or m.group(1))
    if b < a:
        raise argparse.ArgumentTypeError("the last frame comes before the first")
    return a, b


def parse(argv=None):
    p = argparse.ArgumentParser(prog="batch.py", description="Render Maya scenes with Toon Bridge.")
    p.add_argument("scenes", nargs="+")
    p.add_argument("--out")
    p.add_argument("--frames", type=frame_range)
    p.add_argument("--camera")
    p.add_argument("--style")
    for flag in ("fix", "preview", "layers", "resume"):
        p.add_argument("--" + flag, action="store_true")
    return p.parse_args(argv)


def scene_settings(style):
    """What the panel would use: the style's settings, then the choices kept in the scene."""
    from toon_bridge import scene_setup, styles
    st = dict(styles.STYLES[style]["settings"])
    st.update({k: v for k, v in scene_setup.scene_settings().items() if k in scene_setup.PRINT_KEYS})
    return st


def render_scene(path, o):
    """Returns "" if the scene rendered, else what went wrong."""
    import maya.cmds as cmds
    from toon_bridge import exporter, launcher, looks, preflight, styles
    if not os.path.isfile(path):
        return "no such file"
    name = os.path.splitext(os.path.basename(path))[0]
    out = os.path.join(os.path.abspath(o.out), name) if o.out else None
    if not (o.resume and out and launcher.unfinished(out) and
            os.path.getmtime(path) < os.path.getmtime(os.path.join(out, "shot.json"))):
        try:
            cmds.file(path, open=True, force=True, ignoreVersion=True, prompt=False, executeScriptNodes=False)
        except RuntimeError as exc:                  # a missing plug-in, say: Maya still opens what it can
            print("  opened with a warning: %s" % str(exc).strip().splitlines()[0])
            if not looks.mesh_transforms():
                return "could not open the scene"
        out = out or exporter.default_shot_dir()
        cams = exporter.render_cameras()
        wanted = [c for c in cams + (cmds.ls(o.camera, long=True) or [] if o.camera else [])
                  if not o.camera or exporter.short_name(c) == o.camera or c == o.camera]
        if not wanted:
            return "no camera named %s" % o.camera if o.camera else "no render camera"
        style = o.style or (cmds.getAttr("defaultRenderGlobals.toonStyle")
                            if cmds.objExists("defaultRenderGlobals.toonStyle") else "") or "pop"
        if style not in styles.STYLES:
            return "no style named %s (there are: %s)" % (style, ", ".join(styles.STYLES))
        styles.apply(style, [m for m in looks.mesh_transforms() if not looks.get_look(m)])
        matched = styles.follow_materials(looks.mesh_transforms())
        if matched:
            print("  %d part(s) now use their material's look: %s" % (
                len(matched), ", ".join(exporter.short_name(t) for t in matched)), flush=True)
        for attempt in range(4):                     # one fix can uncover the next problem
            results = preflight.run_all(camera=wanted[0])
            fixes = [r for r in preflight.blocking(results) if r.fix]
            if not (o.fix and fixes):
                break
            for r in fixes:
                r.fix()
        bad = preflight.blocking(results)
        if bad:
            return "; ".join("%s: %s" % (r.title, r.summary) for r in bad) + ("" if o.fix else " (try --fix)")
        a, b = o.frames or tuple(int(cmds.playbackOptions(q=True, **{k: True})) for k in ("minTime", "maxTime"))
        st = scene_settings(style)
        st["layers"] = o.layers or st.get("layers", False)
        try:
            shot = exporter.export_shot(wanted[0], a, b, out, st)
        except Exception as exc:
            return "export failed: %s" % exc
        cmd = launcher.build_command(shot, preview=o.preview)
    else:
        print("  going on with %d of %d frames done" % launcher.unfinished(out))
        shot = os.path.join(out, "shot.json")
        cmd = launcher.build_command(shot, resume=True)
    code, lines = launcher.run_blocking(cmd)
    with open(os.path.join(out, "render.log"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    frames = [l for l in lines if l.startswith("TOONBRIDGE FRAME")]
    if code:
        why = [l for l in lines if "TOONBRIDGE ERROR" in l] or lines[-1:]
        return "Blender stopped after %d frames: %s" % (len(frames), why[-1])
    print("  %d frame(s) in %s" % (len(frames), os.path.join(out, "frames")))
    return ""


def main(argv=None):
    o = parse(argv)
    sys.path.insert(0, REPO)
    import maya.standalone
    maya.standalone.initialize()
    failed = []
    for path in o.scenes:
        t = time.time()
        print(path, flush=True)
        try:
            why = render_scene(os.path.abspath(path), o)
        except Exception as exc:                     # one bad scene must not stop the others
            import traceback
            traceback.print_exc()
            why = "%s: %s" % (type(exc).__name__, exc)
        print("  %s in %.0f s" % ("FAILED: " + why if why else "done", time.time() - t), flush=True)
        if why:
            failed.append(path)
    print("%d of %d scene(s) rendered" % (len(o.scenes) - len(failed), len(o.scenes)), flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    code = main()
    sys.stdout.flush()
    from toon_bridge.standalone import quit_mayapy     # run as a script: no package-relative import
    quit_mayapy(code)  # shuts Maya down first: os._exit alone crashes it (standalone.py)
