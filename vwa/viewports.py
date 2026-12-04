# vwa/viewports.py: sheet layer viewports and worksheet images on sheets.
# Source: a4lib.py (copy_vis, place_vp, ws_to_sheet).
import vs
from vwa.base import ok, mm, changing
from vwa import objects, layers


def layer_visibility(vp, layer_handle):
    """A viewport's visibility for one design layer: -1 means hidden.
    GetVPLayerVisibility returns (ok, value) in some builds and a value in others."""
    r = vs.GetVPLayerVisibility(vp, layer_handle)
    if isinstance(r, (list, tuple)):
        return r[1] if r[0] else -1
    return r


def copy_vis(ctx, src, dst):
    """Copy layer and class visibility from one viewport to another."""
    changing(ctx, 'viewports.copy_vis')
    for ln in layers.design_layers():
        lh = vs.GetObject(ln)
        vs.SetVPLayerVisibility(dst, lh, layer_visibility(src, lh))
    for c in layers.classes():
        try:
            v = vs.GetVPClassVisibility(src, c)
            if isinstance(v, tuple):
                v = v[-1]
            vs.SetVPClassVisibility(dst, c, v)
        except Exception:
            pass


def crop_rect(scale, world, centre=None, left_top=None):
    """Where place_vp puts a crop on the sheet: (left, bottom, right, top) in mm.
    The same arithmetic as place_vp's return value. Reads nothing and changes
    nothing, so a dry run can plan a sheet round a viewport it has not made."""
    x1, y1, x2, y2 = world
    w, h = (x2 - x1) / scale, (y2 - y1) / scale
    if left_top is not None:
        cx, cy = left_top[0] + w / 2, left_top[1] - h / 2
    else:
        cx, cy = centre
    return (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)


def place_vp(ctx, vp, scale, world, centre=None, left_top=None):
    """Set a viewport's scale, crop it to a world rectangle, and place it on the sheet.
    world is (x1, y1, x2, y2) in mm in the viewport's view plane.
    Give centre or left_top: where the crop's centre or top-left goes, in sheet mm.
    Mapping: sheet = position + world / scale.
    Returns the crop's rectangle on the sheet (left, bottom, right, top) in mm."""
    changing(ctx, 'viewports.place_vp')
    u = mm()
    x1, y1, x2, y2 = world
    w, h = (x2 - x1) / scale, (y2 - y1) / scale
    if left_top is not None:
        cx, cy = left_top[0] + w / 2, left_top[1] - h / 2
    else:
        cx, cy = centre
    vs.SetObjectVariableReal(vp, 1003, scale)
    # crop while the world origin sits on the sheet origin, then slide the whole viewport
    p0x, p0y = vs.GetObjectVariableReal(vp, 1024), vs.GetObjectVariableReal(vp, 1025)
    if abs(p0x) > 1e-6 or abs(p0y) > 1e-6:
        vs.HMove(vp, -p0x * u, -p0y * u)
    vs.Rect(x1 / scale * u, y2 / scale * u, x2 / scale * u, y1 / scale * u)
    r = vs.LNewObj()
    vs.SetFPat(r, 0)
    vs.SetVPCropObject(vp, r)
    dx, dy = cx - (x1 + x2) / 2 / scale, cy - (y1 + y2) / 2 / scale
    vs.HMove(vp, dx * u, dy * u)
    vs.UpdateVP(vp)
    ctx.log('vp placed', 'scale', scale, 'pos mm', round(vs.GetObjectVariableReal(vp, 1024), 1),
            round(vs.GetObjectVariableReal(vp, 1025), 1), 'want', round(dx, 1), round(dy, 1))
    return (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)


def _bbmm(h):
    l, b, r, t = objects.bb(h)
    return l, b, r, t


def ws_to_sheet(ctx, ws_name, sheet, left, top, max_w, max_h, max_scale=1.0, min_scale=0.5):
    """Put a worksheet's image on a sheet, scaled to fit, top-left at (left, top) in sheet mm.
    A worksheet has ONE image. If it is on another sheet it is moved here, not copied.
    Returns the image, or None if there is no such worksheet."""
    changing(ctx, 'viewports.ws_to_sheet')
    u = mm()
    ws = vs.GetObject(ws_name)
    if not ok(ws):
        ctx.log('no worksheet', ws_name)
        return None
    img = None
    try:
        img = vs.GetWSImage(ws)
    except Exception:
        img = None
    lay = vs.GetObject(sheet)
    if ok(img):
        vs.SetParent(img, lay)
    else:
        vs.Layer(sheet)
        vs.CreateWSImage(ws, (left * u, top * u))
        img = vs.GetWSImage(ws)
    vs.SetWSImageScaleF(img, 1.0, True)
    vs.ResetObject(img)
    l, b, r, t = _bbmm(img)
    w1, h1 = r - l, t - b
    s = min(max_scale, max_w / w1 if w1 else 1, max_h / h1 if h1 else 1)
    if s < min_scale:
        ctx.log('WARN', ws_name, 'needs scale', round(s, 2), 'below', min_scale)
    vs.SetWSImageScaleF(img, s, True)
    vs.ResetObject(img)
    l, b, r, t = _bbmm(img)
    vs.HMove(img, (left - l) * u, (top - t) * u)
    ctx.log('ws', ws_name, '->', sheet, 'scale', round(s, 3), 'size mm', round(w1 * s, 1), round(h1 * s, 1))
    return img


def refit_ws(ctx, name, max_w, max_h):
    """Keep a worksheet image's present scale and top-left corner, and shrink it
    only if it has outgrown max_w x max_h (sheet mm). For a table that gained rows.
    Returns the new scale, or None if the worksheet has no image.
    Source: vpower.py:1205 (refit)."""
    changing(ctx, 'viewports.refit_ws')
    u = mm()
    ws = vs.GetObject(name)
    img = vs.GetWSImage(ws) if ok(ws) else None
    if not ok(img):
        ctx.log('refit: no image', name)
        return None
    l, b, r, t = _bbmm(img)
    vs.SetWSImageScaleF(img, 1.0, True)
    vs.ResetObject(img)
    l1, b1, r1, t1 = _bbmm(img)
    w1, h1 = r1 - l1, t1 - b1
    s_cur = (r - l) / w1 if w1 else 1.0
    s = min(s_cur, max_w / w1 if w1 else s_cur, max_h / h1 if h1 else s_cur)
    vs.SetWSImageScaleF(img, s, True)
    vs.ResetObject(img)
    l2, b2, r2, t2 = _bbmm(img)
    vs.HMove(img, (l - l2) * u, (t - t2) * u)
    ctx.log('refit', name, 'scale was %.3f now %.3f' % (s_cur, s), 'image', [round(v, 1) for v in _bbmm(img)])
    return s


# ------------------------------------------------------------ added with builders/cable_tags.py
# Source: cabread.py:490 (visible_world), cabread.py:441 (vp_setup), cabread.py:474 (update_vps).
def visible_world(vp):
    """The world rectangle a cropped viewport shows, in mm: (left, bottom, right, top).
    The crop reads back as sheet mm times the viewport scale, and
    sheet = position + world / scale, so world = (crop / scale - position) * scale.
    None when the viewport has no crop. Reads only."""
    crop = vs.GetVPCropObject(vp)
    if not ok(crop):
        return None
    sc = vs.GetObjectVariableReal(vp, 1003)
    px, py = vs.GetObjectVariableReal(vp, 1024), vs.GetObjectVariableReal(vp, 1025)
    (x1, y1), (x2, y2) = vs.GetBBox(crop)
    u = mm()
    l, b, r, t = min(x1, x2) / u, min(y1, y2) / u, max(x1, x2) / u, max(y1, y2) / u
    return ((l / sc - px) * sc, (b / sc - py) * sc, (r / sc - px) * sc, (t / sc - py) * sc)


def override_layer(ctx, vp, layer_handle, pen, opacity=100):
    """A layer override in one viewport: pen colour (16 bit) and opacity.
    Returns the pen the viewport reports afterwards. In the old log of 11/9
    that was (0, 0, 0): the override was made but the colour did not take."""
    changing(ctx, 'viewports.override_layer')
    vs.CreateVPLrOvrd(vp, layer_handle)
    vs.SetVPLrOvrdPenFore(vp, layer_handle, pen[0], pen[1], pen[2])
    vs.SetVPLrOvrdOpty(vp, layer_handle, opacity)
    return vs.GetVPLrOvrdPenFore(vp, layer_handle)


def override_class(ctx, vp, cls, pen, weight):
    """A class override in one viewport: pen colour (16 bit) and line weight in mils.
    Returns (pen, weight) as the viewport reports them afterwards."""
    changing(ctx, 'viewports.override_class')
    vs.CreateVPClOvrd(vp, cls)
    vs.SetVPClOvrdPenFore(vp, cls, pen[0], pen[1], pen[2])
    vs.SetVPClOvrdLnWeight(vp, cls, weight)
    return vs.GetVPClOvrdPenFore(vp, cls), vs.GetVPClOvrdLnWeight(vp, cls)


def update_on(ctx, sheets):
    """Update every viewport on these sheets. Sheets that are not in the file
    are skipped. Returns how many viewports were updated."""
    changing(ctx, 'viewports.update_on')
    n = 0
    for sn in sheets:
        if not ok(vs.GetObject(sn)):
            continue
        for v in objects.viewports_on(sn):
            vs.UpdateVP(v)
            n += 1
    return n
