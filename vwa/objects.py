# vwa/objects.py: reading objects. Nothing in here changes the drawing.
# Sources: exc_dump.py:46-117 (bb, loc3, box3, pio, lname, rec_fields),
# a4lib.py (bbmm, objs).
import vs
from vwa.base import ok, mm

# object type numbers used across the project
T_LINE, T_RECT, T_POLY, T_TEXT, T_GROUP, T_SYMBOL, T_SYMDEF = 2, 3, 5, 10, 11, 15, 16
T_WORKSHEET, T_WS_IMAGE, T_PIO, T_FOLDER, T_VIEWPORT = 18, 56, 86, 92, 122


def bb(o):
    """Bounding box in mm as [left, bottom, right, top], or None."""
    try:
        (a, b), (c, d) = vs.GetBBox(o)
        u = mm()
        return [round(a / u, 1), round(d / u, 1), round(c / u, 1), round(b / u, 1)]
    except Exception:
        return None


def bbmm(h):
    """Bounding box in mm, NOT rounded: (left, bottom, right, top).
    bb() rounds to 0.1 mm for the dump. A layout worked out from a table's
    box needs the exact numbers. Source: a4lib.py (bbmm)."""
    (x1, y1), (x2, y2) = vs.GetBBox(h)
    u = mm()
    return (x1 / u, y2 / u, x2 / u, y1 / u)


def loc3(h):
    """Insertion point in mm as [x, y, z], whatever shape GetSymLoc3D returns."""
    try:
        r = vs.GetSymLoc3D(h)
        if len(r) == 4:
            r = (r[1], r[2], r[3])
        elif len(r) == 2:
            r = (r[0][0], r[0][1], r[1])
        u = mm()
        return [round(r[0] / u, 1), round(r[1] / u, 1), round(r[2] / u, 1)]
    except Exception:
        return None


def box3(h):
    """3D centre and size in mm: [cx, cy, cz, height, width, depth], or None."""
    u = mm()
    try:
        (cx, cy), cz = vs.Get3DCntr(h)
        out = [round(cx / u, 1), round(cy / u, 1), round(cz / u, 1)]
    except Exception:
        return None
    try:
        hh, ww, dd = vs.Get3DInfo(h)
        out += [round(hh / u, 1), round(ww / u, 1), round(dd / u, 1)]
    except Exception:
        pass
    return out


def pio(h):
    """The plug-in object name ('Lighting Device', 'Title Block Border'), or ''."""
    try:
        p = vs.GetParametricRecord(h)
        return vs.GetName(p) if ok(p) else ''
    except Exception:
        return ''


def lname(h):
    """The name of the layer an object is on."""
    try:
        return vs.GetLName(vs.GetLayer(h))
    except Exception:
        return '?'


def rec_fields(h, maxf=80):
    """Every filled record field on an object: {record: {field: value}}."""
    out = {}
    try:
        for i in range(1, vs.NumRecords(h) + 1):
            r = vs.GetRecord(h, i)
            rn = vs.GetName(r)
            d = {}
            for j in range(1, min(vs.NumFields(r), maxf) + 1):
                fn = vs.GetFldName(r, j)
                try:
                    v = vs.GetRField(h, rn, fn)
                except Exception:
                    v = '?'
                if v not in ('', None):
                    d[fn] = str(v)[:240]
            out[rn] = d
    except Exception as ex:
        out['_err'] = repr(ex)
    return out


def objs(layer_name, t=None):
    """Handles of the objects on a layer, optionally of one type."""
    lh = vs.GetObject(layer_name)
    res = []
    o = vs.FInLayer(lh) if ok(lh) else None
    while ok(o):
        if t is None or vs.GetTypeN(o) == t:
            res.append(o)
        o = vs.NextObj(o)
    return res


def kids(group):
    """Handles of the objects inside a group."""
    res = []
    o = vs.FInGroup(group) if ok(group) else None
    while ok(o):
        res.append(o)
        o = vs.NextObj(o)
    return res


def viewports_on(sheet):
    return objs(sheet, T_VIEWPORT)


def in_classes(names):
    """Handles of every object in these classes, on any layer. Reads only.
    Source: cabread.py:324 (clear_tags), the criteria (C='class')."""
    out = []

    def cb(h):
        out.append(h)
    for c in names:
        vs.ForEachObject(cb, "(C='%s')" % c)
    return out
