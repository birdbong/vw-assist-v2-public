# vwa/layers.py: layers, sheets, classes, sheet order, title blocks.
# Sources: a4lib.py (design_layers, sheet_layers, classes, ensure_sheet),
# exc_flames.py:150 / sfx_plan.py:77 / vpower.py:717 (clear_layer,
# delete_sheet), oneline.py:306 / vpower.py:1024 (sheet_order, move_after),
# sfx_plan.py:424 (hide_elsewhere), vpower.py:1008 (title_block_copy).
import vs
from vwa.base import ok, mm, changing
from vwa import objects

TITLE_BLOCK = 'Title Block Border'


# ------------------------------------------------------------ reading
def _layers(kind):
    out = []
    h = vs.FLayer()
    while ok(h):
        if vs.GetObjectVariableInt(h, 154) == kind:
            out.append(vs.GetLName(h))
        h = vs.NextLayer(h)
    return out


def design_layers():
    return _layers(1)


def sheet_layers():
    return _layers(2)


sheet_order = sheet_layers


def sheets_with_titles():
    """[[sheet number, sheet title], ...] in stacking order."""
    out = []
    h = vs.FLayer()
    while ok(h):
        if vs.GetObjectVariableInt(h, 154) == 2:
            out.append([vs.GetLName(h), vs.GetObjectVariableString(h, 159)])
        h = vs.NextLayer(h)
    return out


def classes():
    return [vs.ClassList(i) for i in range(1, vs.ClassNum() + 1)]


def title_blocks_on(sheet):
    return [o for o in objects.objs(sheet, objects.T_PIO) if objects.pio(o) == TITLE_BLOCK]


# ------------------------------------------------------------ changing
def clear_layer(ctx, name):
    """Delete every object on a layer. Returns how many. 0 if there is no such layer."""
    changing(ctx, 'clear_layer')
    lay = vs.GetObject(name)
    if not ok(lay):
        return 0
    hs = objects.objs(name)     # collect first, then delete: deleting while walking skips objects
    for o in hs:
        vs.DelObject(o)
    return len(hs)


def delete_sheet(ctx, name):
    """Delete a sheet layer and everything on it. False if there is no such layer."""
    changing(ctx, 'delete_sheet')
    lay = vs.GetObject(name)
    if not ok(lay):
        return False
    clear_layer(ctx, name)
    vs.DelObject(lay)
    return True


def ensure_sheet(ctx, num, title, size_mm):
    """Make sheet layer `num` if it is not there, set its title and page size.
    size_mm is (width, height). New sheets default to A4 portrait in Vectorworks,
    so the size is always set."""
    changing(ctx, 'ensure_sheet')
    h = vs.GetObject(num)
    if not ok(h):
        h = vs.CreateLayer(num, 2)
    vs.SetObjectVariableString(h, 159, title)
    vs.Layer(num)
    vs.SetDrawingRect(size_mm[0] * mm(), size_mm[1] * mm())
    return h


def move_after(ctx, name, after, tries=90):
    """Move sheet `name` so it sits straight after sheet `after` in the sheet order.
    Which way HMoveBackward moves a layer in the list is found by trying it,
    as the old scripts do. Returns True when the order is right."""
    changing(ctx, 'move_after')
    lay = vs.GetObject(name)
    o = sheet_order()
    if name not in o or after not in o:
        return False
    i0 = o.index(name)
    vs.HMoveBackward(lay, False)
    i1 = sheet_order().index(name)
    if i1 == i0:
        # v2 fix: at the end of the list the first try moves nothing, and the old
        # scripts then guessed the direction. Try the other way before deciding.
        vs.HMoveForward(lay, False)
        i1 = sheet_order().index(name)
        earlier = vs.HMoveForward if i1 < i0 else vs.HMoveBackward
    else:
        earlier = vs.HMoveBackward if i1 < i0 else vs.HMoveForward
    later = vs.HMoveForward if earlier is vs.HMoveBackward else vs.HMoveBackward
    for _ in range(tries):
        o = sheet_order()
        i, j = o.index(name), o.index(after)
        if i == j + 1:
            break
        if i > j + 1:
            earlier(lay, False)
        else:
            later(lay, False)
    o = sheet_order()
    good = o.index(name) == o.index(after) + 1
    ctx.log('sheet order around', name, o[max(0, o.index(name) - 2):o.index(name) + 2],
            '' if good else 'NOT IN PLACE')
    return good


def hide_elsewhere(ctx, layer, keep_sheets):
    """Hide a design layer in every viewport except those on keep_sheets.
    Returns how many viewports were changed."""
    changing(ctx, 'hide_elsewhere')
    if isinstance(keep_sheets, str):
        keep_sheets = [keep_sheets]
    n = [0]
    lh = vs.GetObject(layer)
    if not ok(lh):
        return 0

    def cb(h):
        if vs.GetLName(vs.GetLayer(h)) in keep_sheets:
            return
        vs.SetVPLayerVisibility(h, lh, -1)
        n[0] += 1
    vs.ForEachObject(cb, "(T=VIEWPORT)")
    ctx.log(layer, 'layer hidden in', n[0], 'other viewports')
    return n[0]


def title_block_copy(ctx, sheet, title, num, template):
    """Copy the title block from the `template` sheet onto `sheet` and set its
    title and number. `template` has no default: it comes from show.json
    (title_block.template_sheet). Returns the new title block, or None."""
    changing(ctx, 'title_block_copy')
    lay = vs.GetObject(sheet)
    src = title_blocks_on(template) if ok(vs.GetObject(template)) else []
    if not src or not ok(lay):
        ctx.log('no title block on', template)
        return None
    h = vs.CreateDuplicateObject(src[0], lay)
    vs.SetRField(h, 'Title Block Sheet Data', 'Sheet Title', title)
    vs.SetRField(h, 'Title Block Sheet Data', 'Sheet Number', num)
    vs.ResetObject(h)
    return h


def clear_classes(ctx, names):
    """Delete every object in these classes, on any layer. Returns how many.
    Collects first, then deletes. Source: cabread.py:324 (clear_tags)."""
    changing(ctx, 'clear_classes')
    hs = objects.in_classes(names)
    for o in hs:
        vs.DelObject(o)
    return len(hs)


def set_class(ctx, name, pen=None, weight=None, fill=None, log=None):
    """Make class `name` if it is not there and set what its objects get "by
    class": pen colour and fill colour (r, g, b from c16()), line weight in
    mils. fill=None means no fill. NameClass makes the class AND makes it the
    active class, so the caller puts the active class back afterwards.
    The class colour calls take one tuple in some builds and three numbers in
    others: both are tried. A call that fails is logged and the rest still runs.
    Returns True when the class was made here. Source: net_build.py:117, 130."""
    changing(ctx, 'layers.set_class')
    say = log or ctx.log
    new = name not in classes()
    vs.NameClass(name)

    def colour(fn, c):
        try:
            fn(name, tuple(c))
        except Exception:
            try:
                fn(name, c[0], c[1], c[2])
            except Exception as ex:
                say('!! class', name, 'colour not set:', repr(ex))
    if pen is not None:
        colour(vs.SetClPenFore, pen)
    if weight is not None:
        try:
            vs.SetClLW(name, weight)
        except Exception as ex:
            say('!! class', name, 'line weight not set:', repr(ex))
    try:
        if fill is not None:
            vs.SetClFPat(name, 1)
            colour(vs.SetClFillFore, fill)
        else:
            vs.SetClFPat(name, 0)
    except Exception as ex:
        say('!! class', name, 'fill not set:', repr(ex))
    return new
