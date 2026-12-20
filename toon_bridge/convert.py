"""Maya -> Blender conversion math.

Pure Python on purpose: no maya.cmds and no bpy here, so the same file is
imported by the Maya exporter, by blender/render.py, and by the unit tests.

Maya:    Y-up, centimetres, film back in inches, light intensity is unitless.
Blender: Z-up, metres,      sensor in millimetres, sun strength is W/m^2.
"""
import math

CM_TO_M = 0.01
INCH_TO_MM = 25.4

# Rotating the world +90 degrees about X turns Maya's Y-up into Blender's Z-up:
#   Maya (x, y, z)  ->  Blender (x, -z, y)
# Maya "up" (0,1,0) becomes Blender "up" (0,0,1), and Maya +Z (towards the
# front camera) becomes Blender -Y (towards Blender's front view).
# This is the same conversion Blender's Alembic importer applies to meshes,
# so cameras and lights built from it line up with the imported geometry.


def axis(v):
    """Convert a direction (no unit change)."""
    x, y, z = v
    return (x, -z, y)


def point(p):
    """Convert a position: axis swap plus cm -> m."""
    x, y, z = axis(p)
    return (x * CM_TO_M, y * CM_TO_M, z * CM_TO_M)


def matrix(m):
    """Convert a Maya world matrix to Blender rows for mathutils.Matrix.

    `m` is the 16 floats from getAttr('.worldMatrix'). Maya stores matrices
    row-major with row vectors: rows 0-2 are the object's X/Y/Z axes in world
    space, row 3 is the translation. Blender's mathutils uses column vectors,
    so the axes become columns.

    Cameras and lights look down their local -Z in BOTH programs, so only the
    world frame changes; local axes are carried across unchanged.
    """
    ax = [axis(m[0:3]), axis(m[4:7]), axis(m[8:11])]
    t = point(m[12:15])
    return [
        [ax[0][0], ax[1][0], ax[2][0], t[0]],
        [ax[0][1], ax[1][1], ax[2][1], t[1]],
        [ax[0][2], ax[1][2], ax[2][2], t[2]],
        [0.0, 0.0, 0.0, 1.0],
    ]


# Maya camera.filmFit enum
FIT_FILL, FIT_HORIZONTAL, FIT_VERTICAL, FIT_OVERSCAN = 0, 1, 2, 3


def sensor(h_aperture_in, v_aperture_in, film_fit, res_w, res_h):
    """Return (sensor_fit, sensor_width_mm, sensor_height_mm) for Blender.

    Maya fits the film back to the render resolution in four ways; Blender
    only has HORIZONTAL / VERTICAL, so Fill and Overscan are resolved here by
    comparing the film-back aspect with the image aspect.
      Fill:     the image sits inside the film back  -> fit the tighter side
      Overscan: the film back sits inside the image  -> fit the looser side
    """
    w_mm = h_aperture_in * INCH_TO_MM
    h_mm = v_aperture_in * INCH_TO_MM
    film_aspect = w_mm / h_mm
    image_aspect = float(res_w) / float(res_h)
    if film_fit == FIT_HORIZONTAL:
        fit = "HORIZONTAL"
    elif film_fit == FIT_VERTICAL:
        fit = "VERTICAL"
    elif film_fit == FIT_FILL:
        fit = "HORIZONTAL" if image_aspect >= film_aspect else "VERTICAL"
    else:  # overscan
        fit = "VERTICAL" if image_aspect >= film_aspect else "HORIZONTAL"
    return fit, w_mm, h_mm


def film(cam, res_w, res_h):
    """Everything about a Maya camera's film that changes the picture, as Blender camera settings.

    `cam` holds the raw Maya values (exporter.camera_data). Returns a dict with sensor_fit,
    sensor_width / sensor_height (mm), shift_x / shift_y, and for orthographic cameras ortho_scale (m).
    Older shots without the extra keys convert exactly as before.

      lensSqueezeRatio  widens the horizontal film back
      cameraScale       scales the whole film back (a bigger camera sees more)
      postScale         zooms the picture after the fit (2 = everything twice as big)
      filmOffset        inches; moves the film like Blender's lens shift
      filmTranslate     normalized: 1 = half the picture's width, on both axes (measured: tests/camera_cases.py)
      device aspect     Maya fits the film to the device aspect, not to the pixel counts
    """
    squeeze = cam.get("squeeze", 1.0)
    cscale = cam.get("camera_scale", 1.0)
    post = cam.get("post_scale", 1.0) or 1.0
    h_ap = cam["h_aperture"] * squeeze * cscale / post
    v_ap = cam["v_aperture"] * cscale / post
    aspect = cam.get("device_aspect") or float(res_w) / float(res_h)
    fit, w_mm, h_mm = sensor(h_ap, v_ap, cam["film_fit"], aspect, 1.0)
    # Blender's shift is a fraction of the fitted side, for x and y alike
    fitted_in = h_ap if fit == "HORIZONTAL" else v_ap
    view_w_in = fitted_in if fit == "HORIZONTAL" else fitted_in * aspect     # the picture's width on the film
    off_h, off_v = cam.get("film_offset", (0.0, 0.0))
    tr_h, tr_v = cam.get("film_translate", (0.0, 0.0))
    shift_x = off_h / fitted_in + tr_h * 0.5 * view_w_in / fitted_in
    shift_y = off_v / fitted_in + tr_v * 0.5 * view_w_in / fitted_in
    out = {"sensor_fit": fit, "sensor_width": w_mm, "sensor_height": h_mm, "shift_x": shift_x, "shift_y": shift_y}
    if cam.get("ortho"):
        width = cam.get("ortho_width", 30.0) * CM_TO_M * cscale / post
        out["ortho_scale"] = width if fit == "HORIZONTAL" else width / aspect
    return out


def pixel_aspect(res_w, res_h, device_aspect):
    """(x, y) for Blender's pixel aspect. Maya's device aspect wider than the pixel counts means wide pixels."""
    pa = device_aspect / (float(res_w) / float(res_h)) if device_aspect else 1.0
    return (pa, 1.0) if pa >= 1.0 else (1.0, 1.0 / pa)


def sun_strength(intensity):
    """Maya directional light intensity -> Blender sun strength (W/m^2).

    A Maya Lambert lit head-on by intensity 1.0 returns its own colour.
    Blender's diffuse BSDF returns colour * strength / pi, so strength must be
    intensity * pi to give the same brightness (checked by tests/light_match_blender).
    """
    return intensity * math.pi


def point_power(intensity, decay_rate, subject_cm=100.0):
    """Maya point/spot intensity -> Blender point/spot power in watts.

    Maya:    brightness = I / d^decay      (d in cm; decay 0 none, 1 linear, 2 quadratic, 3 cubic)
    Blender: brightness = P / (4 pi^2 d^2) (d in m; real lights always fall off with d^2)
    Quadratic matches at every distance. The others are matched at the subject's distance, so the
    subject is as bright as in Maya and only things much nearer or farther differ.
    (measured against Maya Software by tests/light_types.py)
    """
    d = max(subject_cm, 1.0)
    return intensity * 4 * math.pi ** 2 * d ** (2 - decay_rate) / 10000.0


def area_power(intensity, decay_rate, subject_cm=100.0, size_cm2=1.0):
    """Maya area light intensity -> Blender area light power in watts.

    Maya:    brightness = pi^2 I size / d^(2 + decay), where size is the area in cm^2 with the
             light's Normalize off and 1 with it on (the default)
    Blender: brightness = P / (pi^2 d^2)
    """
    d = max(subject_cm, 1.0)
    return intensity * size_cm2 * math.pi ** 4 / d ** decay_rate / 10000.0


def arnold_area_power(intensity, size_cm2=1.0):
    """Arnold quad/disk/cylinder light (intensity x 2^exposure) -> watts. Approximate: from Arnold's
    documented units (radiance = intensity / area when normalized), not measured."""
    return intensity * size_cm2 * math.pi / 10000.0


def clip(near_cm, far_cm):
    return near_cm * CM_TO_M, far_cm * CM_TO_M
