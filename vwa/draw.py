# vwa/draw.py: page constants and ONE set of drawing helpers.
# Replaces five copies in the old project: text/rect/line (a4lib.py),
# wtxt/wrect/wpoly (vpower.py:670), stext/srect/sline (exc_flames.py:132),
# txt/box (oneline.py:107, net_build.py:195) and d_text/d_rect.
#
# Coordinates are mm. On a sheet the page is centred on the origin.
# On a design layer they are world mm (+y upstage, -x stage left).
# Pass unit=base.inch() to work in inches (net_build.py does).
# Every helper draws on the active layer and returns the new object.
import vs
from vwa.base import mm, changing, BLACK

A4 = {'L': (297.0, 210.0), 'P': (210.0, 297.0)}
MARGIN = 7.0      # border inset from the paper edge
TB_H = 17.0       # title strip height
GAP = 3.0         # clear space above the title strip


def area(orient, page=None):
    """Drawing area (left, bottom, right, top) in sheet mm. orient 'L' or 'P'."""
    w, h = page or A4[orient]
    return (-w / 2 + MARGIN + 2, -h / 2 + MARGIN + TB_H + GAP, w / 2 - MARGIN - 2, h / 2 - MARGIN - 2)


def style(h, cls=None, pen=None, lw=None, fill=None, opacity=None, filled=True):
    """Class, pen colour, line weight and fill on one object.
    fill=None means no fill. fill=(r, g, b) from c16() means a solid fill.
    filled=False leaves the fill alone (lines and text have none)."""
    if cls:
        vs.SetClass(h, cls)
    if pen is not None:
        vs.SetPenFore(h, pen)
    if lw is not None:
        vs.SetLW(h, lw)
    if filled:
        if fill is None:
            vs.SetFPat(h, 0)
        else:
            vs.SetFPat(h, 1)
            # the old scripts disagree: SetFillBack (exc_flames, oneline) and
            # SetFillFore (vpower). Setting both gives the colour either way.
            vs.SetFillBack(h, fill)
            vs.SetFillFore(h, fill)
    if opacity is not None:
        try:
            vs.SetOpacity(h, opacity)
        except Exception:
            pass
    return h


def text(ctx, x, y, s, size, bold=False, just=1, va=1, cls=None, pen=None, font='Arial', unit=None,
         keep_defaults=False):
    """Text at (x, y). just 1 left, 2 centre, 3 right. va 1 top, 3 centre, 5 bottom.
    keep_defaults=True sets font, size and style on the new text object only, and
    leaves the document's default text settings alone (template_marks.py did this)."""
    changing(ctx, 'draw.text')
    u = unit or mm()
    if keep_defaults:
        s = str(s)
        vs.TextOrigin(x * u, y * u)
        vs.CreateText(s)
        h = vs.LNewObj()
        n = len(s)
        try:
            vs.SetTextFont(h, 0, n, vs.GetFontID(font))
            vs.SetTextSize(h, 0, n, size)
            vs.SetTextStyle(h, 0, n, 1 if bold else 0)
            vs.SetTextJust(h, just)
            vs.SetTextVerticalAlign(h, va)
        except Exception as ex:
            ctx.log('  text attr problem', repr(ex))
        return style(h, cls, pen, filled=False)
    vs.TextOrigin(x * u, y * u)
    vs.TextFont(vs.GetFontID(font))
    vs.TextSize(size)
    vs.TextFace(1 if bold else 0)
    vs.TextJust(just)
    vs.TextVerticalAlign(va)
    vs.CreateText(str(s))
    return style(vs.LNewObj(), cls, pen, filled=False)


def line(ctx, x1, y1, x2, y2, cls=None, pen=None, lw=None, unit=None):
    changing(ctx, 'draw.line')
    u = unit or mm()
    vs.MoveTo(x1 * u, y1 * u)
    vs.LineTo(x2 * u, y2 * u)
    return style(vs.LNewObj(), cls, pen, lw, filled=False)


def rect(ctx, x1, y1, x2, y2, cls=None, pen=None, lw=None, fill=None, opacity=None, unit=None):
    """Rectangle between two corners, given in any order."""
    changing(ctx, 'draw.rect')
    u = unit or mm()
    vs.Rect(min(x1, x2) * u, max(y1, y2) * u, max(x1, x2) * u, min(y1, y2) * u)
    return style(vs.LNewObj(), cls, pen, lw, fill, opacity)


def oval(ctx, x1, y1, x2, y2, cls=None, pen=None, lw=None, fill=None, opacity=None, unit=None):
    """Oval inside the box between two corners, given in any order. A circle of
    radius r at (x, y) is oval(ctx, x - r, y - r, x + r, y + r).
    Source: exc_flames.py:256, sfx_plan.py:150 (vs.Oval for the safety zones)."""
    changing(ctx, 'draw.oval')
    u = unit or mm()
    vs.Oval(min(x1, x2) * u, max(y1, y2) * u, max(x1, x2) * u, min(y1, y2) * u)
    return style(vs.LNewObj(), cls, pen, lw, fill, opacity)


def poly(ctx, pts, cls=None, pen=None, lw=None, fill=None, closed=False, unit=None):
    """Polyline through pts [(x, y), ...]. closed=True closes it."""
    changing(ctx, 'draw.poly')
    u = unit or mm()
    if closed:
        vs.ClosePoly()
    else:
        vs.OpenPoly()
    vs.BeginPoly()
    for px, py in pts:
        vs.AddPoint(px * u, py * u)
    vs.EndPoly()
    return style(vs.LNewObj(), cls, pen, lw, fill if closed else None)


def notes(ctx, x, y, head, lines, size=6.5, cls=None, head_size=7.5, head_gap=4.2):
    """A column of note text: a bold heading, then one text per line.
    Returns the y under the last line. Line pitch is size * 0.5 mm.
    head_gap is the step from the heading down to the first line, in mm
    (led_data.py used an 8 pt heading with 4.6 mm under it)."""
    changing(ctx, 'draw.notes')
    yy = y
    if head:
        text(ctx, x, yy, head, head_size, True, cls=cls)
        yy -= head_gap
    for s in lines:
        text(ctx, x, yy, s, size, cls=cls)
        yy -= size * 0.50
    return yy


T_LINE_TYPE = 96


def line_type(prefer=()):
    """A dashed line type that is already in the file: (ref, name).
    The first name in `prefer` that the file has, or else the first line type
    with 'ash' in its name and no 'ot' (Dashed, not Dash Dot). The ref is the
    NEGATIVE of the resource's index: that is what SetLSN and a cable's
    LineStyle field take. (None, name or None) when there is none. Reads only.
    Source: cabread.py:189 (find_dash)."""
    try:
        lid, n = vs.BuildResourceList(T_LINE_TYPE, 0, '')
        names = [vs.GetNameFromResourceList(lid, i) for i in range(1, n + 1)]
    except Exception:
        names = []
    pick = None
    for want in prefer:
        if want in names:
            pick = want
            break
    if pick is None:
        for nm in names:
            if 'ash' in nm and 'ot' not in nm:
                pick = nm
                break
    if pick is not None:
        try:
            i = vs.Name2Index(pick)
            if i:
                return -abs(int(i)), pick
        except Exception:
            pass
    return None, pick


class Pen(object):
    """Draws in apply. In dry it only counts what it would draw, by type and class.
    For a builder that draws a map: the same calls run in both modes, and
    summary() gives 'type|class count' the way the dump's census counts a layer.
    First written in builders/video_power.py, moved here for builders/led_data.py."""

    def __init__(self, ctx):
        self.ctx = ctx
        self.counts = {}

    def _count(self, t, cls):
        key = '%d|%s' % (t, cls)
        self.counts[key] = self.counts.get(key, 0) + 1

    def rect(self, x1, y1, x2, y2, cls, pen=BLACK, lw=7, fill=None):
        self._count(3, cls)
        if self.ctx.apply:
            return rect(self.ctx, x1, y1, x2, y2, cls=cls, pen=pen, lw=lw, fill=fill)
        return None

    def text(self, x, y, s, size, cls, bold=False, just=1, va=1, color=None):
        self._count(10, cls)
        if self.ctx.apply:
            return text(self.ctx, x, y, s, size, bold, just, va, cls=cls, pen=color)
        return None

    def poly(self, pts, cls, pen=BLACK, lw=14, closed=False, fill=None):
        self._count(5, cls)
        if self.ctx.apply:
            return poly(self.ctx, pts, cls=cls, pen=pen, lw=lw, fill=fill, closed=closed)
        return None

    def summary(self):
        return ', '.join(['%s %d' % (k, self.counts[k]) for k in sorted(self.counts)])


# ------------------------------------------------------------ added with builders/ballast.py
# Source: lib.py:7 (tube), lib.py:27 (box), ballast_build.py:126 and
# roof_brace_build.py:51 (a symbol placed at a height).
def box3d(ctx, x0, y0, z0, x1, y1, z1, unit=None):
    """A box between two corners, given in any order: a rectangle extruded
    from the lower z to the upper z. Drawn where it is called: on the active
    layer, or inside a symbol definition between BeginSym and EndSym."""
    changing(ctx, 'draw.box3d')
    u = unit or mm()
    vs.BeginXtrd(min(z0, z1) * u, max(z0, z1) * u)
    vs.Rect(min(x0, x1) * u, max(y0, y1) * u, max(x0, x1) * u, min(y0, y1) * u)
    vs.EndXtrd()
    return vs.LNewObj()


def tube(ctx, p1, p2, r, unit=None):
    """A round bar of radius r from p1 to p2 (3D points): a circle extruded
    to the length, turned to the direction, moved to p1. None when the two
    points are less than 0.5 apart."""
    changing(ctx, 'draw.tube')
    import math
    u = unit or mm()
    x1, y1, z1 = p1
    x2, y2, z2 = p2
    dx, dy, dz = x2 - x1, y2 - y1, z2 - z1
    L = math.sqrt(dx * dx + dy * dy + dz * dz)
    if L < 0.5:
        return None
    vs.BeginXtrd(0, L * u)
    vs.Oval(-r * u, r * u, r * u, -r * u)
    vs.EndXtrd()
    h = vs.LNewObj()
    theta = math.degrees(math.acos(max(-1, min(1, dz / L))))
    phi = math.degrees(math.atan2(dy, dx))
    if abs(theta) > 1e-9:
        vs.Set3DRot(h, 0, theta, 0, 0, 0, 0)
        if abs(phi) > 1e-9:
            vs.Set3DRot(h, 0, 0, phi, 0, 0, 0)
    vs.Move3DObj(h, x1 * u, y1 * u, z1 * u)
    return h


def symbol(ctx, name, x, y, z=0.0, rot=0.0, unit=None):
    """A symbol instance at (x, y), lifted to z. Stops with ValueError when the
    file has no symbol of that name, or when nothing was placed: the old
    scripts took LNewObj() after vs.Symbol whatever happened, and with a
    missing symbol that is the object made BEFORE it, which then got the
    class and the records meant for the symbol."""
    changing(ctx, 'draw.symbol')
    u = unit or mm()
    if vs.GetObject(name) in (None, 0):
        raise ValueError('symbol %r is not in this file' % name)
    before = vs.LNewObj()
    vs.Symbol(name, (x * u, y * u), rot)
    h = vs.LNewObj()
    if h in (None, 0) or h == before:
        raise ValueError('symbol %r was not placed' % name)
    if z:
        vs.Move3DObj(h, 0, 0, z * u)
    return h


def by_class(ctx, h, fill=True):
    """Make an object take its pen colour, line weight and line type from its
    class, and its fill too when fill=True; fill=False gives it no fill.
    A plain line (type 2) has no fill attributes and is left alone there.
    Each call is tried on its own, as in the old script: a build that lacks
    one of them still gets the others. Source: net_build.py:154 (bycls)."""
    changing(ctx, 'draw.by_class')
    for f in ('SetPenColorByClass', 'SetLWByClass', 'SetLSByClass'):
        try:
            getattr(vs, f)(h)
        except Exception:
            pass
    if vs.GetTypeN(h) == 2:
        return h
    if fill:
        for f in ('SetFillColorByClass', 'SetFPatByClass'):
            try:
                getattr(vs, f)(h)
            except Exception:
                pass
    else:
        try:
            vs.SetFPat(h, 0)
        except Exception:
            pass
    return h
