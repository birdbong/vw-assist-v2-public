# builders/marks.py
# Check markers: a magenta box and tag on every sheet area that is typed by
# hand, hard-coded or script-built, so each one gets checked before publishing.
# Port of template_marks.py with the per-event list from exc_marks.py.
#
# Changes the drawing in apply only. In dry it reads the same geometry and logs
# every box it would draw, in the same form as the old log:
#   would <sheet> <kind> <info> [left, bottom, right, top] | <tag>
#
# Re-run: safe. It deletes every object in the marker class first, then draws
# them all again. It wipes nothing made by another builder, and it edits no
# existing object. It does switch the active layer while it draws, and puts
# the layer and class back at the end.
#
# Settings: show.json "marks":
#   class         marker class, default "Sheet-Manual Check"
#   follow_class  the marker class takes this class's visibility in every sheet viewport
#   right_limit   a viewport box is cut off at this x (sheet mm), default the A4 landscape drawing area
#   top_limit     the tag tab moves inside the box above this y (sheet mm), default 97
#   legend        {"sheet", "x", "y", "size", "lines": [...]}  note on the cover
#   callout       {"layer", "starts", "tag"}  the typed power callout on a design layer
#   list          the marks, in order. Each is one of:
#     {"sheet", "kind": "ws", "ws", "tag"}                    the whole worksheet image
#     {"sheet", "kind": "wsrows", "ws", "rows": [a, b], "tag"} rows a to b of a worksheet image
#     {"sheet", "kind": "wscols", "ws", "cols": [a, b], "tag"} columns a to b
#     {"sheet", "kind": "vp", "tag"}                           the first viewport's crop
#     {"sheet", "kind": "rect", "rect": [l, b, r, t], "tag"}   a fixed rectangle, sheet mm
#     {"sheet", "kind": "texts", "match": ..., "tag"}          the texts that match
#     {"kind": "rects_file", "file", "key"}                    rectangles from a data file: [[sheet, l, b, r, t, tag], ...]
#     {"kind": "texts_file", "file", "tag"}                    {sheet: [texts]} from a data file, one mark per sheet
#     any mark can have "optional": true: skipped without a warning when its worksheet is not in the file
#   match is "all", or {"starts": [...]} and/or {"not_starts": [...]}, or {"in": [...]},
#   or {"file": "<data file>", "key": "<key>"} for a list of exact texts.
#   Data files are in the show's data/ folder (ctx.data_file: the pressed show's own
#   copy first, then the copy next to the settings).
import os
import json
import vs
from vwa.base import ok, mm, tbs
from vwa import draw, layers

PT = 25.4 / 72.0
MAG = (65535, 0, 65535)
WHITE = (65535, 65535, 65535)
DEFAULT_CLASS = 'Sheet-Manual Check'
TOP_LIMIT = 97.0


def bbmm(o):
    (a, b), (c, d) = vs.GetBBox(o)
    u = mm()
    return [a / u, d / u, c / u, b / u]     # l, b, r, t


def sheet_objs(sn, typ, cls):
    out = []
    lay = vs.GetObject(sn)
    o = vs.FInLayer(lay) if ok(lay) else None
    while ok(o):
        if vs.GetTypeN(o) == typ and vs.GetClass(o) != cls:
            out.append(o)
        o = vs.NextObj(o)
    return out


def ws_geo(nm):
    """Where a worksheet's image is on its sheet, and its row and column sizes."""
    ws = vs.GetObject(nm)
    img = vs.GetWSImage(ws)
    l, b, r, t = bbmm(img)
    s = vs.GetWSImageScaleF(img)
    nr, nc = vs.GetWSRowColumnCount(ws)
    hs, subs = [], []
    for k in range(1, nr + 1):
        hs.append(vs.GetWSRowHeight(ws, k))
        subs.append(vs.GetWSSubrowCount(ws, k) if vs.IsWSDatabaseRow(ws, k) else None)
    nondb = sum([h for h, sb in zip(hs, subs) if sb is None])
    nsub = sum([sb for sb in subs if sb is not None])
    total = (t - b) / (s * PT)
    subh = (total - nondb) / nsub if nsub else 0.0
    eff = [h if sb is None else sb * subh for h, sb in zip(hs, subs)]
    cols = [vs.GetWSColumnWidth(ws, k) for k in range(1, nc + 1)]
    return {'sheet': vs.GetLName(vs.GetLayer(img)), 'l': l, 'b': b, 'r': r, 't': t, 's': s, 'eff': eff,
            'cols': cols, 'subh': subh, 'hs': hs, 'subs': subs}


def row_span(g, r1, r2):
    """Top and bottom (mm) of worksheet rows r1..r2 on the sheet.
    Subrow heights vary when cells wrap, so:
    no database row below the span: measure up from the bottom (exact);
    no database row above: measure down from the top (exact);
    otherwise assume the standard 9 pt subrow for the database rows above."""
    k = g['s'] * PT
    hs, subs = g['hs'], g['subs']
    span = sum(hs[r1 - 1:r2])
    if not [sb for sb in subs[r2:] if sb is not None]:
        bot = g['b'] + k * sum(hs[r2:])
        return bot + k * span, bot, 'from bottom'
    if not [sb for sb in subs[:r1 - 1] if sb is not None]:
        top = g['t'] - k * sum(hs[:r1 - 1])
        return top, top - k * span, 'from top'
    above = sum([h if sb is None else sb * 9.0 for h, sb in zip(hs[:r1 - 1], subs[:r1 - 1])])
    top = g['t'] - k * above
    return top, top - k * span, '9 pt subrows above'


def matcher(spec, data):
    """A function text -> bool from a "match" setting."""
    if spec in (None, 'all'):
        return lambda s: True
    if isinstance(spec, dict) and 'file' in spec:
        items = set(data(spec['file']).get(spec.get('key'), []))
        return lambda s: s in items
    if isinstance(spec, dict) and 'in' in spec:
        items = set(spec['in'])
        return lambda s: s in items
    if isinstance(spec, dict):
        starts = tuple(spec.get('starts', []))
        nots = tuple(spec.get('not_starts', []))
        return lambda s: (not starts or s.startswith(starts)) and not (nots and s.startswith(nots))
    raise ValueError('marks: do not understand match %r' % (spec,))


def expand(marks, data):
    """The list from show.json with the file-driven marks written out."""
    out = []
    for m in marks:
        kind = m.get('kind')
        if kind == 'rects_file':
            for sn, l, b, r, t, tag in data(m['file']).get(m.get('key', 'rects'), []):
                out.append({'sheet': sn, 'kind': 'rect', 'rect': [l, b, r, t], 'tag': tag})
        elif kind == 'texts_file':
            d = data(m['file'])
            everything = set([s for v in d.values() for s in v])
            for sn in sorted(d):
                out.append({'sheet': sn, 'kind': 'texts', 'match': {'in': sorted(everything)}, 'tag': m['tag']})
        else:
            out.append(m)
    return out


def run(ctx):
    cfg = ctx.show.get('marks') if isinstance(ctx.show, dict) else None
    if not isinstance(cfg, dict) or not isinstance(cfg.get('list'), list):
        ctx.fail('show.json has no "marks" settings with a "list". Nothing to mark.')
        return None
    CLS = cfg.get('class', DEFAULT_CLASS)
    right_limit = cfg.get('right_limit', draw.area('L')[2])
    top_limit = cfg.get('top_limit', TOP_LIMIT)
    word = 'ok' if ctx.apply else 'would'
    cache = {}

    def data(name):
        if name not in cache:
            path = ctx.data_file(name)
            if os.path.isfile(path):
                f = open(path, encoding='utf-8')
                try:
                    cache[name] = json.loads(f.read())
                finally:
                    f.close()
            else:
                ctx.log('!! data file not found, treated as empty:', name)
                cache[name] = {}
        return cache[name]

    orig_layer = vs.GetLName(vs.ActLayer())
    orig_class = vs.ActiveClass()
    ctx.log('doc', ctx.document, 'layer', orig_layer, 'class', orig_class)
    note = {'opacity': None}
    count = [0]
    problems = [0]

    def rect(l, b, r, t, pen, lw, fill=None):
        return draw.rect(ctx, l, b, r, t, cls=CLS, pen=pen, lw=lw, fill=fill)

    def box(l, b, r, t, tag, k=1.0, pad=1.2, toplimit=top_limit):
        """Tinted magenta box, and a white tab with the tag at the top right corner.
        mm. k is the layer scale on a design layer."""
        count[0] += 1
        if not ctx.apply:
            return
        p = pad * k
        l, r, b, t = l - p, r + p, b - p, t + p
        h = rect(l, b, r, t, MAG, 1, MAG)                    # tint
        try:
            vs.SetOpacity(h, 12)
            note['opacity'] = 'ok'
        except Exception as ex:
            note['opacity'] = repr(ex)
            vs.SetFPat(h, 0)                                 # no opacity: an outline, not a solid block
        rect(l, b, r, t, MAG, 14)                            # outline
        size = 5.0
        w = len(tag) * 0.56 * size * PT * k                  # estimated tab width
        hh = 2.6 * k
        cy = t
        if toplimit is not None and t + hh / 2 > toplimit:
            cy = t - hh / 2 - 0.2 * k
        x2 = r - 1.0 * k
        x1 = x2 - w - 1.2 * k
        rect(x1, cy - hh / 2, x2, cy + hh / 2, MAG, 7, WHITE)   # tab
        draw.text(ctx, x2 - 0.6 * k, cy, tag, size, True, 3, 3, cls=CLS, pen=MAG, keep_defaults=True)

    # 1. clear old markers
    old = []
    vs.ForEachObject(old.append, "(C='%s')" % CLS)
    if ctx.apply:
        for h in old:
            vs.DelObject(h)
        ctx.log('cleared', len(old))
        vs.NameClass(CLS)
        vs.NameClass(orig_class)
    else:
        ctx.log('would clear', len(old))

    # 2. sheet markers
    try:
        marks = expand(cfg['list'], data)
    except Exception as ex:
        ctx.fail('marks list could not be read: ' + tbs(ex))
        return None
    cur = None
    for m in marks:
        sn, kind, tag = m.get('sheet'), m.get('kind'), m.get('tag', '')
        try:
            how = ''
            if kind in ('ws', 'wsrows', 'wscols'):
                nm = m['ws']
                if not ok(vs.GetObject(nm)):
                    if m.get('optional'):
                        continue
                    ctx.log('!! SKIP', sn, 'no worksheet', nm)
                    problems[0] += 1
                    continue
                g = ws_geo(nm)
                if g['sheet'] != sn:
                    ctx.log('!! SKIP', sn, nm, 'is on', g['sheet'])
                    problems[0] += 1
                    continue
                l, b, r, t = g['l'], g['b'], g['r'], g['t']
                if kind == 'wsrows':
                    t, b, how = row_span(g, m['rows'][0], m['rows'][1])
                elif kind == 'wscols':
                    c1, c2 = m['cols']
                    k = g['s'] * PT
                    rr = l + k * sum(g['cols'][:c2])
                    l = l + k * sum(g['cols'][:c1 - 1])
                    r = rr
                pad = 0.3 if kind != 'ws' else 0.8
                info = '%s subh %.2f %s' % (nm, g['subh'], how)
            elif kind == 'rect':
                l, b, r, t = m['rect']
                pad = 0.0
                info = 'rect'
            elif kind == 'vp':
                vps = sheet_objs(sn, 122, CLS)
                if not vps:
                    ctx.log('!! SKIP no viewport on', sn)
                    problems[0] += 1
                    continue
                l, b, r, t = bbmm(vps[0])
                try:
                    # a re-cropped viewport can report a stale bbox: read the crop instead
                    # (crop bbox / scale = sheet mm). The box is the crop only. The drawing
                    # label under it is filled in by Vectorworks, not typed.
                    sc = vs.GetObjectVariableReal(vps[0], 1003)
                    (ca, cb), (cc, cd) = vs.GetBBox(vs.GetVPCropObject(vps[0]))
                    u = mm()
                    l, b, r, t = ca / u / sc, cd / u / sc, min(cc / u / sc, right_limit), cb / u / sc
                except Exception:
                    pass
                pad = 0.0
                info = 'viewport'
            elif kind == 'texts':
                want = matcher(m.get('match'), data)
                bbs = [bbmm(o) for o in sheet_objs(sn, 10, CLS) if want(vs.GetText(o))]
                if not bbs:
                    ctx.log('!! SKIP no matching text on', sn, tag)
                    problems[0] += 1
                    continue
                l, b = min([x[0] for x in bbs]), min([x[1] for x in bbs])
                r, t = max([x[2] for x in bbs]), max([x[3] for x in bbs])
                pad = 1.2
                info = '%d texts' % len(bbs)
            else:
                ctx.log('!! SKIP', sn, 'unknown kind', kind)
                problems[0] += 1
                continue
            if ctx.apply and cur != sn:
                vs.Layer(sn)
                cur = sn
            box(l, b, r, t, tag, 1.0, pad)
            ctx.log(word, sn, kind, info, [round(v, 1) for v in (l, b, r, t)], '|', tag)
        except Exception as ex:
            problems[0] += 1
            ctx.log('!! FAILED', sn, kind, tag, tbs(ex).replace('\n', ' |'))

    # 3. legend on the cover
    leg = cfg.get('legend')
    if leg:
        try:
            count[0] += 1
            if ctx.apply:
                vs.Layer(leg['sheet'])
                draw.text(ctx, leg.get('x', 0.5), leg.get('y', 28.0), '\r'.join(leg['lines']), leg.get('size', 6.0),
                          True, 1, 1, cls=CLS, pen=MAG, keep_defaults=True)
            ctx.log(word, leg['sheet'], 'legend')
        except Exception as ex:
            problems[0] += 1
            ctx.log('!! FAILED legend', repr(ex))

    # 4. typed callout on a design layer (shows on every sheet that shows that layer)
    co = cfg.get('callout')
    if co:
        try:
            found = []

            def _p(h):
                if vs.GetLName(vs.GetLayer(h)) == co['layer'] and vs.GetRField(h, 'Callout', 'Text').startswith(co['starts']):
                    found.append(h)
            vs.ForEachObject(_p, "(PON='Callout')")
            if found:
                lay = vs.GetObject(co['layer'])
                k = vs.GetLScale(lay)
                l, b, r, t = bbmm(found[0])
                if ctx.apply:
                    vs.Layer(co['layer'])
                box(l, b, r, t, co['tag'], k, 1.0, None)
                ctx.log(word, co['layer'], 'callout scale', k, [round(v) for v in (l, b, r, t)])
            else:
                problems[0] += 1
                ctx.log('!! no callout found on', co['layer'], 'starting', co['starts'])
        except Exception as ex:
            problems[0] += 1
            ctx.log('!! FAILED callout', tbs(ex).replace('\n', ' |'))

    # 5. the marker class follows another class in every sheet viewport
    follow = cfg.get('follow_class')
    n = 0
    if follow:
        for sn in layers.sheet_layers():
            for vp in sheet_objs(sn, 122, CLS):
                try:
                    rr = vs.GetVPClassVisibility(vp, follow)
                    v = rr[1] if isinstance(rr, (list, tuple)) else rr
                    if ctx.apply:
                        vs.SetVPClassVisibility(vp, CLS, v)
                    n += 1
                except Exception as ex:
                    ctx.log('!! vp class vis', sn, repr(ex))
        ctx.log('viewport class visibility', 'set on' if ctx.apply else 'would be set on', n)

    # 6. leave nothing selected, put the layer and class back
    if ctx.apply:
        made = []
        vs.ForEachObject(made.append, "(C='%s')" % CLS)
        for h in made:
            try:
                vs.SetDSelect(h)
            except Exception:
                pass
        try:
            vs.Layer(orig_layer)
            vs.NameClass(orig_class)
        except Exception as ex:
            ctx.log('!! restore', repr(ex))
        ctx.log('opacity', note['opacity'])
    ctx.log('MARKERS', count[0])
    if problems[0]:
        ctx.log('PROBLEMS', problems[0], '(lines starting !!)')
    ctx.log('DONE')
    return 'MARKS %s %d, problems %d' % ('drawn' if ctx.apply else 'would draw', count[0], problems[0])
