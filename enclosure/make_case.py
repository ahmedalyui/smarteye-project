"""
make_case.py - generates a 3D-printable case for the SmartEye camera
(AI-Thinker ESP32-CAM stacked on its ESP32-CAM-MB USB board).

    pip install manifold3d numpy matplotlib
    python make_case.py            -> stl/*.stl + quote/ (files for the print shop)
    python make_case.py --preview  -> also renders preview images

STEP 1 - MEASURE YOUR OWN BOARDS FIRST (clones differ by a millimetre or two).
Hold the stacked camera so the lens faces you and the antenna (zig-zag end of the
metal can) points UP, USB connector at the BOTTOM. Measure with a ruler/caliper
and edit the numbers in the "MEASUREMENTS" block below.

STEP 2 - print stl/fit_test_plate.stl first (10 minutes, ~2 g). Lay it on the
camera: if the lens and flash LED line up with the holes, print the real case.

Both parts print flat with NO supports:
    body  - open side up (the back is flat; the tripod nut pocket is inside the thick back)
    lid   - outer face down (logo, label and lens bezel are engraved, not raised)

Two-colour trick for the print shop: pause/swap filament after the first 0.6 mm of
the LID. The face is then colour A and the engraved logo/text show colour B.
"""
import os
import sys
import zipfile

import numpy as np
from manifold3d import CrossSection, FillRule, Manifold, set_circular_segments

set_circular_segments(72)  # smooth circles

# ============================ MEASUREMENTS (mm) ==============================
BOARD_W = 27.0      # width of the ESP32-CAM / MB boards
BOARD_L = 40.5      # length of the boards (antenna end to USB end)
STACK_H = 21.0      # bottom of the MB board -> top of the camera lens
LENS_X = 13.5       # lens centre, from the LEFT edge of the board
LENS_Y = 24.5       # lens centre, from the BOTTOM (USB) edge of the board
FLASH_X = 5.5       # flash LED centre, from the LEFT edge
FLASH_Y = 7.0       # flash LED centre, from the BOTTOM (USB) edge
USB_X = 13.5        # micro-USB socket centre, from the LEFT edge
USB_Z = 3.0         # micro-USB socket centre, height above the bottom of the MB board

# ============================ DESIGN OPTIONS ================================
CLEAR = 0.6         # air gap around the boards (increase if too tight)
WALL = 2.0          # wall thickness
FLOOR = 2.0         # back thickness (becomes 7 mm when TRIPOD_NUT is on)
LID_T = 2.4         # front cover thickness
RADIUS = 3.5        # roundness of the box corners
RIB_H = 1.5         # small ribs under the MB so solder joints don't sit on the floor
LENS_HOLE_D = 10.0  # hole for the lens (lens barrel is ~8 mm)
FLASH_HOLE_D = 6.0  # hole for the flash LED (set 0 to cover it)
USB_HOLE = (12.0, 8.0)  # width, height of the USB plug opening
TRIPOD_NUT = True   # hex pocket in the back for a standard 1/4"-20 camera-tripod nut
ENGRAVE = 0.6       # depth of logo / text / bezel ring
LABEL = "SmartEye"  # engraved on the cover (set "" to disable)
LABEL_Y = 36.8      # label baseline, measured from the bottom edge of the board
LABEL_SIZE = 3.8    # text height
LOGO = True         # engraved "eye + WiFi" logo in the lower-right corner of the cover
LOGO_W = 13.0       # logo width
LOGO_X = 19.4       # logo centre, from the LEFT edge of the board
LOGO_Y = 5.0        # eye centre, from the BOTTOM edge of the board
# =============================================================================

FLOOR_T = 7.0 if TRIPOD_NUT else FLOOR
INNER_W = BOARD_W + 2 * CLEAR
INNER_L = BOARD_L + 2 * CLEAR + 1.0        # +1 mm: the USB socket often sticks out
OUTER_W = INNER_W + 2 * WALL
OUTER_L = INNER_L + 2 * WALL
BODY_H = FLOOR_T + RIB_H + STACK_H + 0.4   # lens ends just under the cover
OX = WALL + CLEAR                           # board origin inside the box (x)
OY = WALL + CLEAR + 1.0                     # board origin inside the box (y, USB end)
HERE = os.path.dirname(os.path.abspath(__file__))


# ------------------------------------------------------------------ helpers
def rounded_rect(w, l, r):
    r = max(0.4, min(r, w / 2 - 0.01, l / 2 - 0.01))
    return CrossSection.square((w - 2 * r, l - 2 * r)).translate((r, r)).offset(r)


def rounded_box(w, l, h, r):
    """A box with rounded vertical edges, corner at the origin."""
    return rounded_rect(w, l, r).extrude(h)


def cyl(d, h, x, y, z=0.0):
    return Manifold.cylinder(h, d / 2).translate((x, y, z))


def box(sx, sy, sz, x, y, z):
    return Manifold.cube((sx, sy, sz)).translate((x, y, z))


def ring_arc(r_in, r_out, a0, a1, n=48):
    """2D arc band between two radii, from angle a0 to a1 (degrees), round ends."""
    a = np.radians(np.linspace(a0, a1, n))
    outer = np.c_[r_out * np.cos(a), r_out * np.sin(a)]
    inner = np.c_[r_in * np.cos(a[::-1]), r_in * np.sin(a[::-1])]
    band = CrossSection([np.vstack([outer, inner])])
    t, rm = (r_out - r_in) / 2, (r_out + r_in) / 2
    for ang in (a[0], a[-1]):                     # rounded ends
        band += CrossSection.circle(t).translate((rm * np.cos(ang), rm * np.sin(ang)))
    return band


def logo_section(width):
    """The SmartEye logo: an almond-shaped eye with a pupil, and WiFi waves above it.
    Returned centred on the eye, scaled to `width` mm. Line weight ~0.9 mm."""
    R, d, t = 1.0, 0.6, 0.11                      # unit design: eye is 1.6 wide
    vesica = CrossSection.circle(R).translate((0, -d)) ^ CrossSection.circle(R).translate((0, d))
    eye = vesica - vesica.offset(-t)
    eye += CrossSection.circle(0.24)              # pupil
    eye += CrossSection.circle(0.36) - CrossSection.circle(0.30)   # iris ring
    waves = ring_arc(0.60, 0.60 + t, 58, 122) + ring_arc(0.84, 0.84 + t, 62, 118)
    eye += waves.translate((0, 0.12))
    eye += CrossSection.circle(0.065).translate((0, 0.47))          # WiFi "dot"
    return eye.scale((width / 1.6, width / 1.6))


def text_section(text, height_mm):
    """Text outline from matplotlib's built-in DejaVu font, left-bottom at (0,0)."""
    from matplotlib.font_manager import FontProperties
    from matplotlib.textpath import TextPath
    path = TextPath((0, 0), text, size=height_mm,
                    prop=FontProperties(family="DejaVu Sans", weight="bold"))
    polys = [p for p in path.to_polygons() if len(p) > 2]
    pts = np.vstack(polys)
    lo, hi = pts.min(0), pts.max(0)
    return CrossSection(polys, FillRule.EvenOdd).translate((-lo[0], -lo[1])), hi - lo


# ------------------------------------------------------------------ parts
def make_body():
    body = rounded_box(OUTER_W, OUTER_L, BODY_H, RADIUS)
    body -= rounded_box(INNER_W, INNER_L, BODY_H, RADIUS - WALL).translate((WALL, WALL, FLOOR_T))

    # ribs under the MB board (kept away from the pin rows along the long edges)
    for y in (OY + 6, OY + BOARD_L - 8):
        body += box(BOARD_W - 10, 2.0, RIB_H, OX + 5, y, FLOOR_T - 0.01)

    # micro-USB opening in the bottom end wall
    uw, uh = USB_HOLE
    zc = FLOOR_T + RIB_H + USB_Z
    body -= box(uw, WALL * 3, uh, OX + USB_X - uw / 2, -WALL, zc - uh / 2)

    # ventilation slots on both long sides (the ESP32 gets warm)
    for i in range(4):
        y = OY + 8 + i * 7
        z = FLOOR_T + RIB_H + 4
        body -= box(WALL * 3, 2.0, 10, -WALL, y, z)
        body -= box(WALL * 3, 2.0, 10, OUTER_W - WALL * 2, y, z)

    # 1/4"-20 tripod nut pocket inside the thick, flat back (nut: 11.1 mm AF, 5.5 mm)
    if TRIPOD_NUT:
        cx, cy = OUTER_W / 2, OUTER_L / 2
        hex_r = (11.5 / 2) / np.cos(np.pi / 6)              # 11.5 mm across flats (+clearance)
        body -= Manifold.cylinder(5.6, hex_r, circular_segments=6).translate((cx, cy, -0.01))
        body -= cyl(6.8, 0.8, cx, cy, 5.59)                  # room for the screw tip
    return body


def cover_engraving():
    """Everything engraved into the cover face, as one 2D shape (cover coordinates)."""
    lx, ly = OX + LENS_X, OY + LENS_Y
    art = CrossSection.circle((LENS_HOLE_D + 9.0) / 2) - CrossSection.circle((LENS_HOLE_D + 7.6) / 2)
    art = art.translate((lx, ly))                             # bezel ring around the lens
    if LOGO:
        art += logo_section(LOGO_W).translate((OX + LOGO_X, OY + LOGO_Y))
    if LABEL:
        try:
            txt, (tw, th) = text_section(LABEL, LABEL_SIZE)
            art += txt.translate((OUTER_W / 2 - tw / 2, OY + LABEL_Y))
        except Exception as exc:                              # matplotlib missing
            print("Label skipped:", exc)
    return art


def make_lid(thickness=LID_T, with_rim=True, engraved=True):
    """Front cover, modelled face UP (z = thickness is the outside face)."""
    lid = rounded_box(OUTER_W, OUTER_L, thickness, RADIUS)
    if with_rim:   # a rim that pushes into the box (friction fit)
        g = 0.25   # clearance between rim and walls
        rim = rounded_box(INNER_W - 2 * g, INNER_L - 2 * g, 3.0, RADIUS - WALL)
        rim -= rounded_box(INNER_W - 2 * g - 2.4, INNER_L - 2 * g - 2.4, 3.0, RADIUS - WALL - 1.2)
        lid += rim.translate((WALL + g, WALL + g, -3.0 + 0.01))
    lx, ly = OX + LENS_X, OY + LENS_Y
    lid -= cyl(LENS_HOLE_D, thickness + 8, lx, ly, -5)
    # 45-degree countersink: makes the lens opening look like a camera bezel
    cs = 1.6
    lid -= Manifold.cylinder(cs + 0.01, LENS_HOLE_D / 2, LENS_HOLE_D / 2 + cs).translate(
        (lx, ly, thickness - cs))
    if FLASH_HOLE_D > 0:
        lid -= cyl(FLASH_HOLE_D, thickness + 8, OX + FLASH_X, OY + FLASH_Y, -5)
    inlay = Manifold()
    if engraved:
        cut = cover_engraving().extrude(ENGRAVE + 0.01).translate((0, 0, thickness - ENGRAVE))
        inlay = cut ^ lid           # what was removed (used to show the 2-colour look)
        lid -= cut
    return lid, inlay


# ------------------------------------------------------------------ export
def mesh_arrays(manifold):
    mesh = manifold.to_mesh()
    return np.asarray(mesh.vert_properties)[:, :3], np.asarray(mesh.tri_verts)


def write_stl(manifold, path):
    v, t = mesh_arrays(manifold)
    tri = v[t].astype(np.float32)
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    rec = np.zeros(len(t), dtype=[("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])
    rec["n"], rec["v"] = n, tri
    with open(path, "wb") as f:
        f.write(b"SmartEye case - generated by make_case.py".ljust(80, b" "))
        f.write(np.uint32(len(t)).tobytes())
        f.write(rec.tobytes())


def write_3mf(objects, path):
    """objects = [(name, manifold), ...] -> one 3MF 'plate' (units: millimetres)."""
    res, items = [], []
    for i, (name, m) in enumerate(objects, start=1):
        v, t = mesh_arrays(m)
        verts = "".join(f'<vertex x="{x:.4f}" y="{y:.4f}" z="{z:.4f}"/>' for x, y, z in v)
        tris = "".join(f'<triangle v1="{a}" v2="{b}" v3="{c}"/>' for a, b, c in t)
        res.append(f'<object id="{i}" name="{name}" type="model"><mesh><vertices>{verts}'
                   f'</vertices><triangles>{tris}</triangles></mesh></object>')
        items.append(f'<item objectid="{i}"/>')
    model = ('<?xml version="1.0" encoding="UTF-8"?>\n'
             '<model unit="millimeter" xml:lang="en-US" '
             'xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">'
             '<metadata name="Title">SmartEye camera case</metadata>'
             f'<resources>{"".join(res)}</resources><build>{"".join(items)}</build></model>')
    types = ('<?xml version="1.0" encoding="UTF-8"?>\n<Types xmlns="http://schemas.openxmlformats.org/'
             'package/2006/content-types"><Default Extension="rels" ContentType="application/'
             'vnd.openxmlformats-package.relationships+xml"/><Default Extension="model" '
             'ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>')
    rels = ('<?xml version="1.0" encoding="UTF-8"?>\n<Relationships xmlns="http://schemas.'
            'openxmlformats.org/package/2006/relationships"><Relationship Target="/3D/3dmodel.model"'
            ' Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>'
            '</Relationships>')
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", types)
        z.writestr("_rels/.rels", rels)
        z.writestr("3D/3dmodel.model", model)


def on_bed(m, x=0.0, y=0.0):
    """Moves a part so it sits on z=0 with its corner at (x, y)."""
    (x0, y0, z0, _, _, _) = m.bounding_box()
    return m.translate((x - x0, y - y0, -z0))


# ------------------------------------------------------------------ preview
def render_preview(scenes, path, elev=34, azim=-62):
    """Shaded render with matplotlib. scenes = [(title, [(manifold, rgb), ...]), ...]"""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from mpl_toolkits.mplot3d.art3d import Poly3DCollection

    view = np.array([np.cos(np.radians(elev)) * np.cos(np.radians(azim)),
                     np.cos(np.radians(elev)) * np.sin(np.radians(azim)),
                     np.sin(np.radians(elev))])
    light = np.array([0.25, -0.65, 0.72]); light /= np.linalg.norm(light)
    fig = plt.figure(figsize=(4.2 * len(scenes), 4.4), dpi=200)
    for i, (title, parts) in enumerate(scenes):
        ax = fig.add_subplot(1, len(scenes), i + 1, projection="3d")
        tris, cols = [], []
        for manifold, rgb in parts:
            if manifold.is_empty():
                continue
            v, t = mesh_arrays(manifold.refine_to_length(2.0))
            tri = v[t]
            n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
            n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
            keep = n @ view > 0.0                               # hide faces turned away
            shade = 0.42 + 0.58 * np.clip(n[keep] @ light, 0, 1)
            tris.append(tri[keep])
            cols.append(np.clip(np.outer(shade, rgb), 0, 1))
        tris, cols = np.vstack(tris), np.vstack(cols)
        ax.add_collection3d(Poly3DCollection(tris, facecolors=cols, edgecolors=cols, linewidths=0.15))
        allv = tris.reshape(-1, 3)
        mid, span = (allv.max(0) + allv.min(0)) / 2, (allv.max(0) - allv.min(0)).max() / 2
        for setter, m in zip((ax.set_xlim, ax.set_ylim, ax.set_zlim), mid):
            setter(m - span * 0.8, m + span * 0.8)
        ax.set_box_aspect((1, 1, 1))
        ax.view_init(elev=elev, azim=azim)
        ax.set_axis_off()
        ax.set_title(title, fontsize=11, color="#334155", y=0.02)
    fig.subplots_adjust(0, 0, 1, 1, wspace=0)
    fig.savefig(path, transparent=True)
    plt.close(fig)


def grams(m, infill_factor=1.0):
    return m.volume() / 1000 * 1.24 * infill_factor   # PLA density 1.24 g/cm3


def main():
    stl_dir, quote_dir = os.path.join(HERE, "stl"), os.path.join(HERE, "quote")
    os.makedirs(stl_dir, exist_ok=True)
    os.makedirs(quote_dir, exist_ok=True)

    body = make_body()
    lid, inlay = make_lid()
    test, _ = make_lid(1.2, with_rim=False, engraved=False)
    lid_print = on_bed(lid.mirror((0, 0, 1)))                # outer face down on the bed
    body_print = on_bed(body)

    for name, part in (("case_body.stl", body_print), ("case_lid.stl", lid_print),
                       ("fit_test_plate.stl", on_bed(test))):
        write_stl(part, os.path.join(stl_dir, name))

    # quote package: both parts on one build plate + separate STLs
    plate = [("SmartEye_body", on_bed(body, 0, 0)),
             ("SmartEye_cover", on_bed(lid.mirror((0, 0, 1)), OUTER_W + 10, 0))]
    write_3mf(plate, os.path.join(quote_dir, "SmartEye_case_plate.3mf"))
    write_stl(body_print, os.path.join(quote_dir, "SmartEye_case_body.stl"))
    write_stl(lid_print, os.path.join(quote_dir, "SmartEye_case_cover.stl"))

    total_h = BODY_H + LID_T
    print(f"outer size (closed): {OUTER_W:.1f} x {OUTER_L:.1f} x {total_h:.1f} mm")
    for name, part in (("body", body), ("cover", lid)):
        print(f"  {name:5s}: {part.volume() / 1000:5.1f} cm3 solid -> ~{grams(part):4.1f} g if 100% "
              f"solid, ~{grams(part, 0.55):4.1f} g with 3 walls / 20% infill")

    if "--preview" in sys.argv:
        dark, light, teal = np.array([.16, .21, .30]), np.array([.93, .95, .97]), np.array([.10, .60, .62])
        closed = lid.translate((0, 0, BODY_H))
        open_ = lid.translate((0, 0, BODY_H + 18))
        render_preview([
            ("closed", [(body, dark), (closed, light), (inlay.translate((0, 0, BODY_H)), teal)]),
            ("open", [(body, dark), (open_, light), (inlay.translate((0, 0, BODY_H + 18)), teal)]),
        ], os.path.join(HERE, "preview.png"))
        # top view of the cover only, to check the logo and text
        render_preview([("cover (2-colour option)", [(lid, light), (inlay, teal)])],
                       os.path.join(quote_dir, "cover_top_view.png"), elev=90, azim=-90)
        render_preview([("closed", [(body, dark), (closed, light), (inlay.translate((0, 0, BODY_H)), teal)]),
                        ("print layout (no supports)", [(plate[0][1], dark), (plate[1][1], light)])],
                       os.path.join(quote_dir, "preview.png"))
        print("wrote preview images")


if __name__ == "__main__":
    main()
