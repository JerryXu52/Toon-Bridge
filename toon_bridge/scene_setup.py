"""Scene setup: make a new scene render like an earlier one, and put several assets in one scene.

A recipe is everything that makes two renders look like the same picture, apart from the
objects themselves: lights, background, line and print settings, and image size. Every
render already writes these to shot.json, so any earlier render can be used as a recipe.

    recipe = read_recipe(".../current_frame/shot.json")
    apply_recipe(recipe)                        # this scene now renders with that setup
    combine(character_file, vehicle_file, 1.8, 4.46, recipe)   # both, one scale, one light rig
"""
import json
import os

import maya.cmds as cmds

from . import exporter, looks, styles

RIG = "toonRecipe_LGT_GRP"          # the light rig a recipe builds (rebuilt, never duplicated)
LIGHT_NODES = {"directional": "directionalLight", "ambient": "ambientLight", "point": "pointLight",
               "spot": "spotLight", "area": "areaLight"}
PRINT_KEYS = ("outlines", "outline_scale", "line_mode", "line_px", "line_color", "misregister_px", "offset_by_depth", "paper", "dots_on", "reference_height", "style_strength",
              "on_twos", "transparent", "layers")


def read_recipe(shot_json):
    """The setup of an earlier render, from its shot.json (or the folder that holds one)."""
    if os.path.isdir(shot_json):
        shot_json = os.path.join(shot_json, "shot.json")
    with open(shot_json) as f:
        shot = json.load(f)
    st = shot.get("settings", {})
    lights = []
    for L in shot.get("lights", []):
        v = L["frames"][min(L["frames"], key=int)]
        if v.get("visible", True) and L["type"] in LIGHT_NODES:
            lights.append(dict(v, name=L["name"], type=L["type"], color=v.get("color", L["color"]),
                               decay=L.get("decay", 0)))
    settings = {k: st[k] for k in PRINT_KEYS if k in st}
    if not settings.get("reference_height") and shot.get("resolution"):
        settings["reference_height"] = shot["resolution"][1]
    return {"source": shot_json, "lights": lights, "background": st.get("background"),
            "light_ref": st.get("light_ref"), "settings": settings, "resolution": shot.get("resolution")}


def style_of(recipe):
    """The style whose line and print settings match the recipe best ("pop", "cel", ...)."""
    st = recipe["settings"]
    if st.get("line_mode") == "ink" and (st.get("misregister_px") or st.get("on_twos")):
        return "pop"
    return next((k for k in styles.ORDER
                 if all(st.get(a) == b for a, b in styles.STYLES[k]["settings"].items())), None)


SETTINGS_ATTR = "defaultRenderGlobals.toonRecipe"


def save_settings(settings):
    """Keep a recipe's line and print settings in the scene, so the panel finds them when it reopens."""
    if not cmds.objExists(SETTINGS_ATTR):
        cmds.addAttr("defaultRenderGlobals", longName="toonRecipe", dataType="string")
    cmds.setAttr(SETTINGS_ATTR, json.dumps(settings) if settings else "", type="string")


def scene_settings():
    """The line and print settings a recipe left in this scene, or {}."""
    text = cmds.getAttr(SETTINGS_ATTR) if cmds.objExists(SETTINGS_ATTR) else ""
    return json.loads(text) if text else {}


def last_render_of(scene_path):
    """shot.json of the newest Toon Bridge render of a Maya file, or None."""
    name = os.path.splitext(os.path.basename(scene_path))[0]
    roots = [os.path.join(os.path.dirname(scene_path), "toon_bridge", name)]
    images = exporter.project_images_dir()                # Render settings > Save to > Maya project
    if images:
        roots.append(os.path.join(images, "toon_bridge", name))
    found = [p for root in roots for p in (os.path.join(root, "current_frame", "shot.json"),
                                            os.path.join(root, "shot.json")) if os.path.isfile(p)]
    return max(found, key=os.path.getmtime) if found else None


def hide_lights(keep=RIG):
    """Hide every light outside the recipe rig, so light brought in by several assets does not add up.

    Returns (hidden, stuck); stuck lights have locked or driven visibility.
    """
    hidden, stuck = [], []
    for s in cmds.ls(lights=True, long=True) or []:
        if ("|" + keep + "|") in s or not cmds.ls(s, visible=True):
            continue
        t = cmds.listRelatives(s, parent=True, fullPath=True)[0]
        try:
            cmds.setAttr(t + ".visibility", False)
            hidden.append(t)
        except RuntimeError:
            stuck.append(t)
    return hidden, stuck


def build_lights(recipe):
    """The recipe's lights under RIG. Re-running replaces the rig."""
    if cmds.objExists(RIG):
        cmds.delete(RIG)
    grp = cmds.group(empty=True, name=RIG)
    for L in recipe["lights"]:
        kind = L["type"]
        shape = cmds.createNode(LIGHT_NODES[kind], parent=cmds.createNode(
            "transform", name="toonRecipe_%s_LGT" % L["name"].replace("_LGT", "").replace("Shape", ""), parent=grp))
        t = cmds.listRelatives(shape, parent=True, fullPath=True)[0]
        cmds.xform(t, worldSpace=True, matrix=L["matrix"])
        cmds.setAttr(shape + ".color", *L["color"], type="double3")
        values = {"intensity": L["intensity"], "emitDiffuse": L.get("emit_diffuse"), "emitSpecular": L.get("emit_specular"),
                  "useRayTraceShadows": L.get("shadows"), "lightAngle": L.get("light_angle_deg"),
                  "lightRadius": L.get("light_radius"), "coneAngle": L.get("cone_deg"),
                  "penumbraAngle": L.get("penumbra_deg"), "dropoff": L.get("dropoff"),
                  "ambientShade": L.get("ambient_shade"), "decayRate": L.get("decay")}
        for a, v in values.items():
            if v is not None and cmds.attributeQuery(a, node=shape, exists=True):
                cmds.setAttr(shape + "." + a, v)
        # createNode skips what the Create menu does: without this the viewport ignores the light
        if not cmds.listConnections(t + ".instObjGroups", type="objectSet"):
            cmds.connectAttr(t + ".instObjGroups", "defaultLightSet.dagSetMembers", nextAvailable=True)
    return grp


def apply_recipe(recipe, resolution=True):
    """Lights, background and image size of an earlier render, in this scene.

    The scene's own lights are hidden, not deleted. Returns (hidden, stuck) lights.
    """
    save_settings(recipe["settings"])
    if "style_strength" in recipe["settings"]:
        exporter.set_scene_strength(recipe["settings"]["style_strength"])
    if recipe["lights"]:
        build_lights(recipe)
        result = hide_lights()
        exporter.set_light_ref(recipe.get("light_ref"))
    else:
        result = ([], [])
    if recipe.get("background"):
        exporter.set_scene_background(recipe["background"])
    if resolution and recipe.get("resolution"):
        cmds.setAttr("defaultResolution.width", recipe["resolution"][0])
        cmds.setAttr("defaultResolution.height", recipe["resolution"][1])
    return result


# ---------------------------------------------------------------- several assets, one scene
def measure(nodes):
    """World bounding box of the meshes that will render (those with a look, else all)."""
    meshes = looks.mesh_transforms(nodes)
    meshes = [m for m in meshes if looks.get_look(m)] or meshes
    if not meshes:
        raise RuntimeError("No visible meshes in %s" % nodes)
    boxes = [cmds.exactWorldBoundingBox(m) for m in meshes]
    return [min(b[i] for b in boxes) for i in range(3)] + [max(b[i] for b in boxes) for i in range(3, 6)]


def bring_in(path, namespace):
    """Reference a Maya file under one group. The asset keeps its own file: edits there show up here."""
    group = namespace + "_ROOT"
    cmds.file(path, reference=True, namespace=namespace, groupReference=True, groupName=group,
              ignoreVersion=True, prompt=False)
    return "|" + group


GROUND = "toonGround_GEO"


def add_ground(y, size):
    """A floor in the background colour: only the shadows on it show, so objects stand instead of float."""
    if cmds.objExists(GROUND):
        cmds.delete(GROUND)
    plane = cmds.polyPlane(name=GROUND, width=size, height=size, subdivisionsX=1, subdivisionsY=1,
                           constructionHistory=False)[0]
    cmds.setAttr(plane + ".translateY", y)
    mat, sg = "toonGround_MTL", "toonGround_SG"
    if not cmds.objExists(mat):
        cmds.shadingNode("lambert", asShader=True, name=mat)
        cmds.sets(renderable=True, noSurfaceShader=True, empty=True, name=sg)
        cmds.connectAttr(mat + ".outColor", sg + ".surfaceShader")
    cmds.setAttr(mat + ".color", *(exporter.scene_background() or exporter.DEFAULT_SETTINGS["background"]), type="double3")
    cmds.sets(plane, edit=True, forceElement=sg)
    looks.assign("pop_backdrop", [plane])
    return plane


def combine(character, vehicle, character_m=1.8, vehicle_m=4.46, recipe=None, gap=0.35, ground=True):
    """Reference a character and a vehicle into the open scene at one real-world scale.

    character_m is the character's height and vehicle_m the vehicle's length, in metres. Only
    the vehicle is scaled: scaling a skinned rig from outside moves its mesh twice. The vehicle
    is set on the character's ground, beside the character, `gap` metres away.
    Returns {"character", "vehicle", "scale", "units_per_metre"}.
    """
    char, veh = bring_in(character, "char"), bring_in(vehicle, "car")
    c, v = measure(char), measure(veh)
    upm = (c[4] - c[1]) / character_m
    scale = upm * vehicle_m / max(v[3] - v[0], v[5] - v[2])
    cmds.setAttr(veh + ".scale", scale, scale, scale)
    v = measure(veh)
    cmds.move(c[3] + gap * upm - v[0], c[1] - v[1], (c[2] + c[5] - v[2] - v[5]) / 2.0, veh,
              relative=True, worldSpace=True)
    if recipe:
        apply_recipe(recipe)
    if ground:
        add_ground(c[1], 60 * upm)
    return {"character": char, "vehicle": veh, "scale": scale, "units_per_metre": upm}
