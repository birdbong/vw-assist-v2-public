# vwa/cables.py: cable objects (ConnectCAD / Spotlight CableObject): the path
# a cable is drawn along, and the parts list it carries.
# Source: vpower.py:492-582 (pick_bates, parts_strings, path_pts, loc3,
# make_curve, drop_temp, set_path, set_parts).
#
# What the old script learned about cables (see docs/vectorworks-gotchas.md):
#   - a cable's path is local: world point minus the cable's insertion point
#   - a path is set from a temporary NURBS curve, which may be left behind
#   - a reset rebuilds the parts unless RebuildCableParts is 'False'
import re
import math
import vs
from vwa.base import ok, mm, nums, changing, FT_MM

REC = 'CableObject'
T_NURBS, T_POLY3D, T_LAYER = 111, 25, 31


def ftv(s):
    """A length field like 12.5' as a number of feet. 0.0 if it is empty or odd."""
    try:
        return float(str(s).replace("'", '').strip() or 0)
    except Exception:
        return 0.0


def plen3(pts):
    """Length of a 3D polyline."""
    return sum([math.dist(a, b) for a, b in zip(pts[:-1], pts[1:])])


def loc(h):
    """Insertion point in mm, not rounded: (x, y, z)."""
    u = mm()
    return tuple([v / u for v in nums(vs.GetSymLoc3D(h))[:3]])


def path_pts(h):
    """The cable's path as local points in mm: [(x, y, z), ...]. Reads only."""
    u = mm()
    p = vs.GetCustomObjectPath(h)
    n = vs.GetVertNum(p)
    return [tuple([v / u for v in nums(vs.GetPolyPt3D(p, i))[-3:]]) for i in range(n)]


def to_local(h, world):
    """World points (mm) as points local to the cable's insertion point."""
    L = loc(h)
    return [(x - L[0], y - L[1], z - L[2]) for x, y, z in world]


def same_path(a, b, tol=2.0):
    """True when two point lists are the same path within tol mm."""
    return len(a) == len(b) and all([math.dist(p, q) < tol for p, q in zip(a, b)])


def pick_parts(need, stock, penalty, max_pieces=3):
    """The cheapest set of stock lengths that covers `need` feet.
    Cost = feet left over + penalty for each piece after the first (fewer
    connections on a run). Returns (cost, pieces longest first, total feet),
    or None when max_pieces of the longest stock is still too short."""
    import itertools
    best = None
    for n in range(1, max_pieces + 1):
        for combo in itertools.combinations_with_replacement(stock, n):
            tot = sum(combo)
            if tot + 1e-6 < need:
                continue
            cost = (tot - need) + penalty * (n - 1)
            if best is None or cost < best[0] - 1e-9:
                best = (cost, sorted(combo, reverse=True), tot)
    return best


def parts_strings(pcs, part_name, part_short):
    """The two texts a cable holds for its parts: UsedParts and UsedPartsOrdered.
    part_name and part_short are formats with {ft}, for example
    'Bates 100A Cable {ft}ft' and 'Bates100-{ft}ft'."""
    cnt = {}
    for L in pcs:
        cnt[L] = cnt.get(L, 0) + 1
    used = '; '.join(['%s : %d' % (part_name.format(ft=L), cnt[L]) for L in sorted(cnt)])
    ordered = ', '.join([part_short.format(ft=L) for L in pcs])
    return used, ordered


def parts_txt(ordered):
    """The lengths in a cable's UsedPartsOrdered text, as one short text:
    'Soca12/14-50ft, Soca12/14-10ft' gives '50 + 10 ft'. A part with no
    length in it is kept as it is written. '' for no parts.
    Source: oneline.py:46."""
    out = []
    for p in [x.strip() for x in str(ordered or '').split(',') if x.strip()]:
        m = re.search(r'(\d+)\s*ft', p)
        out.append(m.group(1) if m else p)
    return ' + '.join(out) + ' ft' if out else ''


def plan_parts(h, world, stock, penalty, spare_default, part_name, part_short, max_pieces=3):
    """What set_parts would write for this cable on this route. Reads only.
    The cable's own Spare is used, or spare_default when it has none. Swag is added."""
    m = plen3(world)
    spare = ftv(vs.GetRField(h, REC, 'Spare')) or spare_default
    swag = ftv(vs.GetRField(h, REC, 'Swag'))
    need = m / FT_MM + spare + swag
    best = pick_parts(need, stock, penalty, max_pieces)
    if best is None:
        raise ValueError('no stock cable set covers %.1f ft (stock %r, %d pieces at most)' % (need, stock, max_pieces))
    cost, pcs, tot = best
    used, ordered = parts_strings(pcs, part_name, part_short)
    return {'route_ft': round(m / FT_MM, 2), 'spare': spare, 'swag': swag, 'need': round(need, 2),
            'parts': ordered, 'total': tot, 'used': used, 'length': "%.6f'" % (m / FT_MM)}


def set_parts(ctx, h, world, stock, penalty, spare_default, part_name, part_short, max_pieces=3):
    """Write the length and parts for a route onto a cable, and stop Vectorworks
    rebuilding them at the next reset. Returns the plan_parts dict without the
    two long texts."""
    changing(ctx, 'cables.set_parts')
    p = plan_parts(h, world, stock, penalty, spare_default, part_name, part_short, max_pieces)
    vs.SetRField(h, REC, 'Length', p['length'])
    vs.SetRField(h, REC, 'UsedParts', p['used'])
    vs.SetRField(h, REC, 'UsedPartsOrdered', p['parts'])
    vs.SetRField(h, REC, 'LengthPartsTotal', "%d'" % p['total'])
    vs.SetRField(h, REC, 'RebuildCableParts', 'False')
    vs.SetRField(h, 'EntEquipUniversal', 'Short Name', p['parts'])
    return dict([(k, p[k]) for k in ('route_ft', 'spare', 'swag', 'need', 'parts', 'total')])


def _drop_temp(c):
    """Delete the temporary curve if Vectorworks left it on a layer."""
    try:
        if ok(c) and vs.GetTypeN(c) in (T_NURBS, T_POLY3D) and vs.GetTypeN(vs.GetParent(c)) == T_LAYER:
            vs.DelObject(c)
            return 'deleted'
        return 'kept'
    except Exception:
        return 'check failed'


def set_path(ctx, h, world):
    """Run a cable along world points (mm). Returns (ok, temp, same, got):
    what SetCustomObjectPath returned, what happened to the temporary curve
    ('deleted', 'kept', 'check failed'), whether the path read back matches,
    and the path read back (local mm).
    The curve is drawn on the active layer: be on the cable's layer first."""
    changing(ctx, 'cables.set_path')
    u = mm()
    local = to_local(h, world)
    x, y, z = local[0]
    c = vs.CreateNurbsCurve(x * u, y * u, z * u, True, 1)
    for x, y, z in local[1:]:
        vs.AddVertex3D(c, x * u, y * u, z * u)
    okp = vs.SetCustomObjectPath(h, c)
    t = _drop_temp(c)
    got = path_pts(h)
    return okp, t, same_path(got, local), got


# ------------------------------------------------------------ added with builders/cable_tags.py
# Source: cabread.py:79 (rd_cable), cabread.py:97 (snap_cable), cabread.py:351
# (style_cable), cabread_plan.py:53 (parts_ft).
PARTS_FIELDS = (('UsedPartsOrdered', 'parts'), ('UsedParts', 'used'), ('Length', 'len'), ('LengthPartsTotal', 'tot'))


def world_pts(h):
    """The cable's path as world points in mm: its local path plus its
    insertion point. [(x, y, z), ...]. Reads only."""
    L = loc(h)
    return [(L[0] + p[0], L[1] + p[1], L[2] + p[2]) for p in path_pts(h)]


def parts_ft(ordered):
    """The lengths in a cable's UsedPartsOrdered text as whole feet:
    'Soca12/14-50ft, Soca12/14-10ft' gives [50, 10]. A part with no length in
    it is left out. The number before 'ft' is taken, so 12/14 is not a length."""
    out = []
    for p in [x.strip() for x in str(ordered or '').split(',') if x.strip()]:
        m = re.search(r'(\d+)\s*ft', p)
        if m:
            out.append(int(m.group(1)))
    return out


def snapshot(h):
    """What a reset must not change on a cable: parts, lengths, ends, path,
    insertion point and class. Reads only. Compare two of these with ==."""
    u = mm()
    f = lambda k: vs.GetRField(h, REC, k)
    return {'parts': f('UsedPartsOrdered'), 'used': f('UsedParts'), 'len': f('Length'), 'tot': f('LengthPartsTotal'),
            'start': f('StartObjectUUID'), 'end': f('EndObjectUUID'),
            'pts': [[round(v, 1) for v in p] for p in path_pts(h)],
            'loc': [round(v / u, 1) for v in nums(vs.GetSymLoc3D(h))[:3]], 'cls': vs.GetClass(h)}


def restyle(ctx, h, pen, weight, line_style=None):
    """Colour, line weight and (optionally) line type of a cable. The pen goes
    on the object, weight and line type are record fields (LineWeight in mils,
    LineStyle a negative line type ref, both as text), and the cable is reset
    to draw them. A reset can rebuild the parts: the cable is read before and
    after, and if anything differs the parts and lengths are written back and
    RebuildCableParts is set to 'False' (no second reset).
    Returns {} when the reset left the cable as it was, or {key: (before, after)}."""
    changing(ctx, 'cables.restyle')
    before = snapshot(h)
    vs.SetPenFore(h, pen)
    vs.SetRField(h, REC, 'LineWeight', str(weight))
    if line_style is not None:
        vs.SetRField(h, REC, 'LineStyle', str(line_style))
    vs.ResetObject(h)
    after = snapshot(h)
    diff = dict([(k, (before[k], after[k])) for k in before if before[k] != after[k]])
    if diff:
        for fld, key in PARTS_FIELDS:
            vs.SetRField(h, REC, fld, before[key])
        vs.SetRField(h, REC, 'RebuildCableParts', 'False')
    return diff
