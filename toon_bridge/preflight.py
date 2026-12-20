"""Pre-flight: scene checks that run before anything is sent to Blender.

This is Idea 2 from the proposal, scoped to what the bridge needs. Each check
returns a Result with a status (ok / warn / error), the offending nodes so
the UI can select them, and an optional fix. A fix must be safe: it only
touches what the check reported and never edits referenced nodes.

Titles are English keys (the panel matches on them and shows tr(title));
summaries and fix labels are already in the user's language.
"""
import maya.cmds as cmds

from . import exporter, launcher
from . import looks as looks_mod
from .i18n import tr

OK, WARN, ERROR = "ok", "warn", "error"


class Result(object):
    def __init__(self, title, status, summary, nodes=None, fix=None, fix_label=None):
        self.title = title
        self.status = status
        self.summary = summary
        self.nodes = nodes or []
        self.fix = fix
        self.fix_label = fix_label

    def __repr__(self):
        return "<%s %s: %s>" % (self.status, self.title, self.summary)


def check_blender():
    path = launcher.find_blender()
    if path:
        return Result("Blender found", OK, path)
    return Result("Blender found", ERROR, tr("Set the Blender path in Settings."))


def check_camera(camera):
    if not camera or not cmds.objExists(camera):
        return Result("Render camera", ERROR, tr("No camera chosen."))
    if camera.split("|")[-1] == "persp":
        return Result("Render camera", WARN, tr("Rendering the persp camera; a shot camera is safer."), [camera])
    return Result("Render camera", OK, camera.split("|")[-1])


def check_unique_names(meshes):
    """Looks are re-applied in Blender by object name, so names must be unique."""
    seen = {}
    for t in meshes:
        seen.setdefault(exporter.short_name(t), []).append(t)
    dupes = [t for ts in seen.values() if len(ts) > 1 for t in ts]
    if not dupes:
        return Result("Unique object names", OK, tr("%d meshes") % len(meshes))

    def fix():
        groups = {}
        for t in dupes:
            groups.setdefault(exporter.short_name(t), []).append(t)
        for name, ts in groups.items():
            # rename deepest paths first so parent renames do not break child paths
            for i, t in enumerate(sorted(ts, key=lambda p: -p.count("|"))[1:], 1):
                if cmds.referenceQuery(t, isNodeReferenced=True):
                    continue
                cmds.rename(t, "%s_%d" % (name.split(":")[-1], i))
    return Result("Unique object names", ERROR,
                  tr("%d meshes share a name; Blender would not know which look goes where.") % len(dupes),
                  dupes, fix, tr("Rename with suffix"))


def check_looks(meshes):
    library = looks_mod.load_looks()
    tags = {t: looks_mod.get_look(t) for t in meshes}            # read once: the check runs on every refresh
    untagged = [t for t in meshes if not tags[t]]
    unknown = [t for t in meshes if tags[t] and tags[t] not in library]
    if unknown:
        return Result("Looks assigned", ERROR, tr("%d meshes use a look that is not in the library.") % len(unknown),
                      unknown, lambda: looks_mod.assign(looks_mod.DEFAULT_LOOK, unknown, source="auto"),
                      tr("Set to toon_auto"))
    if untagged:
        return Result("Looks assigned", WARN, tr("%d meshes have no look; they will use toon_auto.") % len(untagged),
                      untagged, lambda: looks_mod.assign(looks_mod.DEFAULT_LOOK, untagged, source="auto"),
                      tr("Tag as toon_auto"))
    return Result("Looks assigned", OK, tr("every mesh has a look"))


def check_material_looks(meshes):
    """Parts painted with one Maya material but given different looks render in different colours
    (a white panel with a cyan rim beside white panels without)."""
    odd = looks_mod.material_mismatches(meshes)
    if not odd:
        return Result("Same material, same look", OK, tr("parts that share a material share a look"))

    def fix():
        by_look = {}
        for t, look in odd.items():
            by_look.setdefault(look, []).append(t)
        for look, ts in by_look.items():
            looks_mod.assign(look, ts, source="auto")
    return Result("Same material, same look", WARN,
                  tr("%d part(s) have a different look from the other parts with their material, so they "
                     "render in other colours.") % len(odd),
                  sorted(odd), fix, tr("Match their material"))


def check_negative_scale(meshes):
    """Mirrored meshes. They render correctly (tests/limits_smoke.py), so this only informs."""
    bad = []
    for t in meshes:
        m = cmds.xform(t, query=True, worldSpace=True, matrix=True)
        x, y, z = m[0:3], m[4:7], m[8:11]
        det = (x[0] * (y[1] * z[2] - y[2] * z[1]) - x[1] * (y[0] * z[2] - y[2] * z[0])
               + x[2] * (y[0] * z[1] - y[1] * z[0]))
        if det < 0:
            bad.append(t)
    if bad:
        return Result("No negative scale", OK, tr("%d mirrored meshes: fine, they render like the others") % len(bad), bad)
    return Result("No negative scale", OK, "")


def check_lights():
    kinds = {}
    for s in exporter.light_shapes():
        kinds.setdefault(cmds.nodeType(s), []).append(cmds.listRelatives(s, parent=True, fullPath=True)[0])
    other = exporter.unread_lights()
    if not any(kinds.get(k) for k in exporter.LIGHT_TYPES if exporter.LIGHT_TYPES[k] != "ambient") and not other:
        def fix():
            l = cmds.directionalLight(name="toonKeyLightShape", intensity=1.0)
            t = cmds.listRelatives(l, parent=True)[0]
            cmds.rotate(-50, -40, 0, t)
        return Result("Key light", WARN, tr("No light that casts shadows: Blender will add a default sun."),
                      fix=fix, fix_label=tr("Add directional light"))
    approx = [t for k in ("pointLight", "spotLight", "areaLight", "aiAreaLight") for t in kinds.get(k, [])]
    if other:
        return Result("Key light", WARN, tr("%d lights are not converted (e.g. Arnold lights).") % len(other), other)
    if approx:
        return Result("Key light", WARN, tr("Point, spot and area lights match Maya at the subject; far from it they can differ."), approx)
    return Result("Key light", OK, tr("%d directional") % len(kinds.get("directionalLight", [])))


def check_textures(meshes):
    """Textured meshes send their colour map; a map we can't find falls back to grey."""
    used, missing = [], []
    for t in meshes:
        sg = looks_mod.shading_engine(t)
        shaders = cmds.listConnections(sg + ".surfaceShader") if sg else None
        if not shaders:
            continue
        has_tex = cmds.listHistory(shaders[0]) or []
        has_tex = [n for n in has_tex if cmds.nodeType(n) in ("file", "aiImage")]
        if not has_tex:
            continue
        (used if looks_mod.object_texture(t) else missing).append(t)
    if missing:
        return Result("Textures", WARN, tr("%d textured meshes: colour map not found; they use grey.") % len(missing),
                      missing)
    if used:
        return Result("Textures", OK, tr("%d meshes send their colour map") % len(used))
    return Result("Textures", OK, tr("flat colours"))


def run_all(camera=None, objects=None):
    meshes = looks_mod.mesh_transforms(objects)
    if not meshes:
        return [Result("Meshes to send", ERROR, tr("No visible meshes."))]
    return [
        check_blender(),
        check_camera(camera),
        check_unique_names(meshes),
        check_looks(meshes),
        check_material_looks(meshes),
        check_negative_scale(meshes),
        check_lights(),
        check_textures(meshes),
    ]


def blocking(results):
    return [r for r in results if r.status == ERROR]
