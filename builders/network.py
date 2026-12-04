# builders/network.py
# The signal and network set: the signal plan on its design layer (FOH run,
# racks, the etherCON snake, the SDI lines, with a Signal Run record on every
# run), the signal flow schematic on its own design layer, the two typed
# patch tables, the Signal Runs table, and sheets NET-1 (signal route), NET-2
# (stage signal plan), NET-3 (signal flow) and NET-4 (snake + SDI patch).
# Port of net_build.py, with what these scripts did to its output afterwards
# built in: a4_sheets.py (the four A4 sheets), a4_build.py and a4_ws_fix.py
# (the Signal Runs database table), a4_layout.py (scales, crops, where the
# tables sit), a4_labels2.py (Drawing Labels under or beside the crop),
# sides_swap.py (stage right wording), exc_text.py (event name, worksheet
# names), exc_sheetfix3.py (wrapped columns), exc_audio_live.py (the audio
# layer in the plan viewports).
#
# THREE THINGS THAT ARE NOT LIKE net_build.py, because the rev2 file is not:
#   1. Units. net_build.py drew its design layers in mm and its three sheets
#      in INCHES (36 x 24 in pages). The rev2 file has four A4 sheets laid out
#      in mm, made by the a4 scripts. This builder makes what rev2 has, so it
#      works in mm everywhere, like every other builder. No geometry was
#      converted: the design layer geometry was mm in the old script already,
#      and the inch sheet layout is not in the rev2 file at all.
#   2. Title block. net_build.py DREW its own title block (lines and text in
#      inches, with the event typed in). NET-1 to NET-4 in rev2 each hold a
#      Title Block Border object, like every other sheet. This builder copies
#      that from the template sheet and sets title and number. Nothing of the
#      drawn title block is kept.
#   3. Built from typed values only. It reads nothing from the model: every
#      position, name, cable, length allowance and word is in the data file or
#      in show.json. If the stage, the racks or FOH move, the data file has to
#      be changed by hand. The event name and date come from show.json "event".
#
# What it does, in this order (step "build", the default):
#   reads   the data file and what is in the file now (the two layers, the
#           classes, the record, the three worksheets, the four sheets, the
#           title block it copies). Reads only.
#   plans   every run's drawn length, route (length + allowances), need
#           (route x slack) and pull (the first stock length that covers it),
#           the three Ethernet link lengths, every object on the two layers,
#           every cell of the three worksheets, and the four sheets.
#   1 classes    the twelve signal classes: made if missing, and pen colour,
#                line weight and fill set every time
#   2 record     the Signal Run record format, if missing
#   3 plan       the plan layer is made if missing, set to its scale, CLEARED,
#                and drawn: FOH riser and gear, racks, the runs with their
#                records, the dimension, the labels
#   4 schematic  the schematic layer the same way: cleared and drawn
#   5 hide       both layers are hidden in the layer list (viewports still
#                show them) and in every viewport that is not on a NET sheet
#   6 tables     the three worksheets are deleted with their images and built
#                again
#   7 NET-1      cleared and built: title block, the route viewport with its
#                Drawing Label beside it, the Signal Runs table
#   8 NET-2      cleared and built: title block, the stage viewport, label under
#   9 NET-3      cleared and built: title block, the schematic viewport, label
#                under it, marked not to scale
#  10 NET-4      cleared and built: title block, the two patch tables
#  11 order      a sheet it had to make is moved to its place in the sheet order
#
# Other steps, chosen with args (current.json "args": {"step": "model"}):
#   "model"   parts 1 to 5 only: the two design layers. The worksheets and
#             sheets are left alone, so texts in the typed tables that quote a
#             length can go stale. The Signal Runs table is recalculated.
#   "sheets"  parts 6 to 11 only. The two layers must be there already.
#   "labels"  sets and places the three Drawing Labels again. Use it if a
#             label is not where it should be after a build.
#
# dry changes nothing in the drawing: no layer switch, no class, no object, no
# record, no worksheet. It reads, plans, and logs the lines of the old log in
# the same format ("cleared plan objects N" becomes "would clear plan objects
# N", the "lengths {...}" line is word for word), the objects it would draw
# on each layer as a count per type and class (the format of the dump's
# census), one "would ..." line for everything apply does, and the cells where
# the worksheets in the file differ from the plan today.
# Both modes write the old net_build.json content (lengths and run points) to
# dumps/network_plan.json. No other builder reads that file.
#
# Re-run: safe, and it rebuilds. What apply clears first:
#   - EVERY object on the plan layer and on the schematic layer, whoever drew
#     it (as net_build.py did). Nothing else may live on these two layers
#   - the three worksheets with their images (steps build and sheets)
#   - EVERYTHING on NET-1, NET-2, NET-3 and NET-4, whoever drew it. The sheets
#     themselves are kept, so their place in the sheet order and their page
#     numbers stay
#   The classes and the record format are kept (the class attributes are set
#   again). Nothing on any other layer is touched, except that the two signal
#   layers are hidden in viewports on other sheets.
#
# Later passes it wipes. Run these again after an apply, in this order:
#   - led_data: its own Signal Run row (R7) sits on the video data layer and
#     survives, but it recalculates "Signal Runs - A4" and the signal pull
#     list. On a file where the record format was missing, led_data could not
#     write that row before this builder ran
#   - pull_lists: nothing to rebuild. Its signal list reads the Signal Run
#     records live and only needs recalculating
#   - cable_tags: the new NET-1 and NET-2 viewports show every class that is
#     not in "sheets.hide_class_prefixes", so the four cable tag classes show
#     there until cable_tags hides them again
#   - step "labels", only if a label is out of place
#   - marks (builders/marks.py): every check marker on NET-1 to NET-4 goes
#     with the sheet. Its boxes there are read from the viewports and from
#     the two patch tables BY WORKSHEET NAME, so the names in show.json
#     "network.worksheets" + "worksheets.suffix" and in "marks.list" must stay
#     the same
#   - anything typed or drawn by hand on the two layers or the four sheets,
#     and hand edits to cells, column widths or image positions of the three
#     worksheets: gone. Wording belongs in the data file
#
# Depends on earlier builders:
#   - event_text: it renames "Snake Patch - Vendor" and "SDI Lines -
#     Vendor" in a file carried over from the last show, and fixes the event
#     name typed in the schematic title. This builder makes the worksheets
#     under the show's own names and types the title from show.json, so after
#     it event_text finds nothing to do here. On a file that still has the old
#     names it would leave those behind as a second pair, and it logs a line
#     when it sees a worksheet with the same stem and another suffix.
#   - sfx: a new NET-1 goes after "sheets.after" (SFX-2), which sfx makes.
#   - nothing else. It reads no other builder's output.
# Read by later builders: ballast (BAL-1 goes after NET-4), pull_lists and
#   led_data (the Signal Run record), cable_tags (NET-1, NET-2), marks.
#
# Steps build and sheets end on the route sheet (NET-1), as net_build.py did.
# Step model and step labels go back to the layer they started on. The active
# class is left as it was found.
#
# Settings: show.json "network". Also read from the show: "event" (name, venue,
# date: the schematic title), "worksheets.suffix" (the two patch tables are
# "<stem> <suffix>"), "title_block.template_sheet" (the title block is copied
# from it, unless "sheets.title_block_from" is set here) and
# "video_power.sheet.label_style" (unless "sheets.label_style" is set here).
#   data        the data file (read with ctx.data_file)
#   layers      plan, schematic (design layer names), scale (48 = 1:48)
#   record      the Signal Run record format
#   classes     {key: {name, pen [r, g, b], weight, optional fill [r, g, b]}}.
#               The data file names classes by key. Keys equipment, zones,
#               labels_small and labels_large must be there
#   worksheets  snake_patch, sdi_lines (stems), signal_runs (the whole name)
#   sheets      after (a new NET-1 goes after this sheet), hide_class_prefixes
#               (hidden in the three viewports), label_offsets_mm {below,
#               right}: from the crop's bottom left / bottom right corner to
#               the label's insertion point, and
#               route   number, title, viewport_title, drawing_no, scale,
#                       world [x1, y1, x2, y2], layers {layer: visibility, 2 =
#                       grey}, hide_labels (class key), label (below or
#                       right), table {gap from the crop, max_scale, min_scale}
#               stage   as route, without table
#               flow    as stage, without layers; scale_text is what the label
#                       shows instead of a scale
#               patch   number, title, snake {max_h, max_scale, min_scale},
#                       sdi {drop: its top, in mm under the top of the drawing
#                       area, max_scale, min_scale}
# The data file: see its "_notes".
import os
import math
import time
import json
import vs
from vwa.base import ok, tbs, safe, dig, c16, FT_MM
from vwa import draw, layers, viewports, labels, objects, worksheets, records

STEPS = ('build', 'model', 'sheets', 'labels')
ORIENT = 'L'                  # every sheet in the set is A4 landscape
FT_M = 0.3048
T_RECT, T_POLY, T_TEXT = 3, 5, 10
RUN_FIELDS = ('Run', 'System', 'Cable', 'Qty', 'From', 'To', 'Route m', 'Pull', 'Notes')
ROLE_KEYS = ('equipment', 'zones', 'labels_small', 'labels_large')
VP_PARTS = ('route', 'stage', 'flow')
BOLD_SIZE = 10
MAX_DIFF_LINES = 12
REQUIRED = (
    'data', 'layers.plan', 'layers.schematic', 'layers.scale', 'record', 'classes',
    'worksheets.snake_patch', 'worksheets.sdi_lines', 'worksheets.signal_runs',
    'sheets.after', 'sheets.hide_class_prefixes', 'sheets.label_offsets_mm.below', 'sheets.label_offsets_mm.right',
    'sheets.route.number', 'sheets.route.title', 'sheets.route.viewport_title', 'sheets.route.drawing_no',
    'sheets.route.scale', 'sheets.route.world', 'sheets.route.layers', 'sheets.route.hide_labels', 'sheets.route.label',
    'sheets.route.table.gap', 'sheets.route.table.max_scale', 'sheets.route.table.min_scale',
    'sheets.stage.number', 'sheets.stage.title', 'sheets.stage.viewport_title', 'sheets.stage.drawing_no',
    'sheets.stage.scale', 'sheets.stage.world', 'sheets.stage.layers', 'sheets.stage.hide_labels', 'sheets.stage.label',
    'sheets.flow.number', 'sheets.flow.title', 'sheets.flow.viewport_title', 'sheets.flow.drawing_no',
    'sheets.flow.scale', 'sheets.flow.world', 'sheets.flow.hide_labels', 'sheets.flow.label',
    'sheets.patch.number', 'sheets.patch.title', 'sheets.patch.snake.max_h', 'sheets.patch.snake.max_scale',
    'sheets.patch.snake.min_scale', 'sheets.patch.sdi.drop', 'sheets.patch.sdi.max_scale', 'sheets.patch.sdi.min_scale',
)
DATA_REQUIRED = (
    'plan.slack', 'plan.stock_ft', 'plan.bundle_offset_mm', 'plan.spine', 'plan.equipment', 'plan.runs', 'plan.labels',
    'links.snake_m', 'links.snake_run', 'links.foh_patch_ft', 'links.limit_m', 'links.list',
    'schematic.origin', 'schematic.arrow_size_mm', 'schematic.items',
    'tables.snake_patch.rows_total', 'tables.snake_patch.widths', 'tables.snake_patch.rows',
    'tables.sdi_lines.rows_total', 'tables.sdi_lines.widths', 'tables.sdi_lines.rows',
    'tables.signal_runs.title', 'tables.signal_runs.head', 'tables.signal_runs.fields',
    'tables.signal_runs.route_formula', 'tables.signal_runs.widths',
)


# ---------------------------------------------------------------- the plan (no vs in here)
def plen(pts):
    """Length of a path in metres. Points are mm."""
    return sum([math.hypot(pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1]) for i in range(len(pts) - 1)]) / 1000.0


def stock(need_m, opts_ft):
    """The first stock length (ft) that covers need_m, or the longest there is."""
    for f in opts_ft:
        if f * FT_M >= need_m:
            return f
    return opts_ft[-1]


def offset_path(pts, d):
    """A path moved d mm to its right (negative: to its left), mitred at the
    corners so the two stay parallel. A sharp corner's mitre is capped at four
    times the offset. As net_build.py:75."""
    res = []
    n = len(pts)

    def unit(v):
        length = math.hypot(v[0], v[1])
        return (v[0] / length, v[1] / length)

    def rn(t):
        return (t[1], -t[0])
    for i in range(n):
        if i == 0 or i == n - 1:
            a, b = (pts[0], pts[1]) if i == 0 else (pts[-2], pts[-1])
            nn = rn(unit((b[0] - a[0], b[1] - a[1])))
            s = 1.0
        else:
            n1 = rn(unit((pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1])))
            n2 = rn(unit((pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1])))
            bx, by = n1[0] + n2[0], n1[1] + n2[1]
            bl = math.hypot(bx, by)
            nn = (bx / bl, by / bl) if bl > 1e-6 else n1
            s = 1.0 / max(0.25, nn[0] * n1[0] + nn[1] * n1[1])
        res.append((pts[i][0] + nn[0] * d * s, pts[i][1] + nn[1] * d * s))
    return res


def resolve_path(path, spine, off):
    """A run's path as points. An item is [x, y], or 'spine left' / 'spine right'
    (the spine moved `off` mm to that side), with a number after it for only
    the first so many points."""
    out = []
    for item in path:
        if isinstance(item, str):
            parts = item.split()
            if len(parts) not in (2, 3) or parts[0] != 'spine' or parts[1] not in ('left', 'right'):
                raise ValueError('path item %r: use "spine left" or "spine right", with a count after it if needed' % item)
            pts = offset_path(spine, -off if parts[1] == 'left' else off)
            out += pts[:int(parts[2])] if len(parts) == 3 else pts
        else:
            out.append((float(item[0]), float(item[1])))
    return out


def plan_lengths(data):
    """(raw, rounded, paths, names).
    raw: every length as worked out. rounded: the same, lengths to 0.1 m, in
    the key order of net_build.json. paths: the points of each run, in the
    data file's order. names: {the run's name in the plan file: its index}."""
    p, lk = data['plan'], data['links']
    spine = [(float(a), float(b)) for a, b in p['spine']]
    raw, order, paths, names = {}, [], [], {}
    for i, run in enumerate(p['runs']):
        pts = resolve_path(run['path'], spine, float(p['bundle_offset_mm']))
        paths.append(pts)
        key = run.get('key')
        if not key:
            continue
        names[run.get('name', key)] = i
        r = plen(pts)
        for a in run.get('allow_m', []):
            r += a
        raw['route_%s_m' % key] = r
        order.append('route_%s_m' % key)
        if key == lk['snake_run']:
            raw['flake_m'] = lk['snake_m'] - r
            order.append('flake_m')
        if run.get('stock'):
            need = r * p['slack']
            raw['need_%s_m' % key] = need
            raw['pull_%s_ft' % key] = stock(need, p['stock_ft'][run['stock']])
            order += ['need_%s_m' % key, 'pull_%s_ft' % key]
    foh = lk['foh_patch_ft'] * FT_MM / 1000.0
    for name, link in lk['list'].items():
        tail_ft = raw['pull_%s_ft' % link['tail_of']] if 'tail_of' in link else link['tail_ft']
        raw['link_%s_m' % name] = foh + lk['snake_m'] + tail_ft * FT_M
        order.append('link_%s_m' % name)
    rounded = {}
    for k in order:
        rounded[k] = round(raw[k], 1) if k.endswith('_m') else raw[k]
    return raw, rounded, paths, names


def m_ft(m):
    return '%.0f m (%.0f ft)' % (m, m / FT_M)


def table_values(data, rounded):
    """What the typed table rows can name: the rounded lengths, each also as
    '84 m (276 ft)', and the wording for each link against the limit."""
    lk = data['links']
    vals = dict(rounded)
    for k, v in rounded.items():
        if k.endswith('_m'):
            vals[k + '_ft'] = m_ft(v)
    for name, words in (lk.get('link_notes') or {}).items():
        length = rounded['link_%s_m' % name]
        if length <= lk['limit_m']:
            vals['link_%s_note' % name] = words['ok'].format(under=lk['limit_m'] - length)
        else:
            vals['link_%s_note' % name] = words['over']
    return vals


def event_values(show):
    ev = show.get('event') if isinstance(show.get('event'), dict) else {}
    name = str(ev.get('name', ''))
    return {'event': name, 'Event': name.title(), 'venue': str(ev.get('venue', '')), 'date': str(ev.get('date', ''))}


def fill(template, vals):
    try:
        return str(template).format(**vals)
    except Exception as ex:
        raise ValueError('text %r: %r' % (template, ex))


def expand(items, origin, vals, arrow):
    """Data file items as drawing operations, in order:
    ('rect', class key, x1, y1, x2, y2, filled)
    ('text', class key, x, y, text, size, bold, just, va)
    ('poly', class key, [points], None)"""
    ox, oy = origin
    ops = []
    for it in items:
        t = it.get('t')
        if t in ('zone', 'box'):
            x1, y1, x2, y2 = [float(v) for v in it['rect']]
            ops.append(('rect', 'zones' if t == 'zone' else 'equipment', ox + x1, oy + y1, ox + x2, oy + y2, t == 'box'))
            if t == 'box' and it.get('label'):
                ops.append(('text', 'labels_small', ox + (x1 + x2) / 2.0, oy + (y1 + y2) / 2.0, fill(it['label'], vals),
                            it.get('size', 8), False, 2, 3))
        elif t == 'line':
            ops.append(('poly', it['class'], [(ox + float(a), oy + float(b)) for a, b in it['pts']], None))
        elif t == 'arrow':
            x, y, d = ox + float(it['at'][0]), oy + float(it['at'][1]), it['dir']
            ops.append(('poly', it['class'], [(x - d * arrow, y + arrow * 0.55), (x, y), (x - d * arrow, y - arrow * 0.55)], None))
        elif t == 'text':
            ops.append(('text', it['class'], ox + float(it['at'][0]), oy + float(it['at'][1]), fill(it['s'], vals),
                        it['size'], bool(it.get('bold')), it.get('just', 1), it.get('va', 1)))
        else:
            raise ValueError('item %r: "t" must be zone, box, line, arrow or text' % (it,))
    return ops


def plan_ops(data, raw, paths, show):
    """(plan layer operations, schematic operations). A run is a 'poly' whose
    last part is its Signal Run record as {field: text}."""
    vals = dict(raw)
    vals.update(event_values(show))
    p, s = data['plan'], data['schematic']
    arrow = float(s['arrow_size_mm'])
    plan = expand(p['equipment'], (0.0, 0.0), vals, arrow)
    for run, pts in zip(p['runs'], paths):
        rec = dict([(f, fill(v, vals)) for f, v in run['record'].items()])
        plan.append(('poly', run['class'], pts, rec))
    plan += expand(p['labels'], (0.0, 0.0), vals, arrow)
    sch = expand(s['items'], (float(s['origin'][0]), float(s['origin'][1])), vals, arrow)
    return plan, sch


def plan_typed(table, vals):
    """(rows, cols, [(row, col, text)], bold rows) of a typed table."""
    cells = []
    for r, row in enumerate(table['rows'], 1):
        for c, t in enumerate(row, 1):
            t = fill(t, vals)
            if t != '':
                cells.append((r, c, t))
    return int(table['rows_total']), len(table['widths']), cells, list(table.get('bold_rows') or [])


def plan_runs_table(table, rec):
    """(rows, cols, [(row, col, formula)]) of the Signal Runs table: title,
    heads, one database row over the record."""
    cells = [(1, 1, table['title'])]
    for c, t in enumerate(table['head'], 1):
        cells.append((2, c, t))
    cells.append((3, 0, "=DATABASE(((R IN ['%s'])))" % rec))
    for c, f in enumerate(table['fields'], 1):
        cells.append((3, c, worksheets.rf(rec, f) if f else table['route_formula']))
    return 3, len(table['head']), cells


def ops_census(ops):
    """Planned objects as 'type|class key' counts."""
    c = {}
    code = {'rect': T_RECT, 'poly': T_POLY, 'text': T_TEXT}
    for op in ops:
        k = (code[op[0]], op[1])
        c[k] = c.get(k, 0) + 1
    return c


def check_data(data, class_keys):
    """Problems in the data file, as plain lines. [] when it holds together."""
    bad = ['%s is missing' % p for p in DATA_REQUIRED if not dig(data, p)[0]]
    if bad:
        return bad
    p = data['plan']
    used = set()
    for where, items in (('plan.equipment', p['equipment']), ('plan.labels', p['labels']),
                         ('schematic.items', data['schematic']['items'])):
        for it in items:
            t = it.get('t') if isinstance(it, dict) else None
            need = {'zone': ('rect',), 'box': ('rect',), 'line': ('class', 'pts'), 'arrow': ('class', 'at', 'dir'),
                    'text': ('class', 'at', 's', 'size')}.get(t)
            if need is None:
                bad.append('%s: item %r has no known "t"' % (where, it))
                continue
            for key in need:
                if key not in it:
                    bad.append('%s: %s item %r: "%s" is missing' % (where, t, it.get('s', it.get('label', '')), key))
            if 'class' in it:
                used.add(it['class'])
    keys = []
    for run in p['runs']:
        rid = dig(run, 'record.Run')[1]
        for key in ('class', 'path', 'record'):
            if key not in run:
                bad.append('run %r: "%s" is missing' % (rid, key))
        if 'class' in run:
            used.add(run['class'])
        for f in (run.get('record') or {}):
            if f not in RUN_FIELDS:
                bad.append('run %r: %r is not a field of the record' % (rid, f))
        if run.get('key'):
            if run['key'] in keys:
                bad.append('run key %r is used twice' % run['key'])
            keys.append(run['key'])
        if run.get('stock') and run['stock'] not in p['stock_ft']:
            bad.append('run %r: no stock list %r' % (rid, run['stock']))
        if run.get('stock') and not run.get('key'):
            bad.append('run %r: a run with "stock" needs a "key"' % rid)
    if data['links']['snake_run'] not in keys:
        bad.append('links.snake_run %r is not the key of a run' % data['links']['snake_run'])
    for name, link in data['links']['list'].items():
        if 'tail_of' in link:
            if link['tail_of'] not in keys or not [r for r in p['runs'] if r.get('key') == link['tail_of'] and r.get('stock')]:
                bad.append('link %r: tail_of %r is not a run with a stock length' % (name, link.get('tail_of')))
        elif 'tail_ft' not in link:
            bad.append('link %r needs tail_ft or tail_of' % name)
    for name in (data['links'].get('link_notes') or {}):
        if name not in data['links']['list']:
            bad.append('links.link_notes: no link %r' % name)
    for k in sorted(used):
        if k not in class_keys:
            bad.append('class key %r is not in show.json network.classes' % k)
    for name in ('snake_patch', 'sdi_lines'):
        t = data['tables'][name]
        n = len(t['widths'])
        if [r for r in t['rows'] if len(r) > n]:
            bad.append('tables.%s: a row has more than %d cells' % (name, n))
        if len(t['rows']) > t['rows_total']:
            bad.append('tables.%s: %d rows do not fit in rows_total %s' % (name, len(t['rows']), t['rows_total']))
    t = data['tables']['signal_runs']
    if not (len(t['head']) == len(t['fields']) == len(t['widths'])):
        bad.append('tables.signal_runs: head, fields and widths need the same number of columns')
    for f in t['fields']:
        if f and f not in RUN_FIELDS:
            bad.append('tables.signal_runs: %r is not a field of the record' % f)
    return bad


class Job(object):
    def __init__(self, ctx, cfg, data, step, extra):
        self.ctx, self.cfg, self.data, self.step = ctx, cfg, data, step
        self.apply = ctx.apply
        self.would = '' if ctx.apply else 'would '
        self.warnings = 0
        L = cfg['layers']
        self.PLAN, self.SCH, self.SCALE = L['plan'], L['schematic'], L['scale']
        self.REC = cfg['record']
        self.CLS = cfg['classes']
        self.CNAME = dict([(k, v['name']) for k, v in self.CLS.items()])
        W = cfg['worksheets']
        self.WS_SNAKE = '%s %s' % (W['snake_patch'], extra['suffix'])
        self.WS_SDI = '%s %s' % (W['sdi_lines'], extra['suffix'])
        self.WS_RUNS = W['signal_runs']
        self.STYLE, self.TEMPLATE = extra['label_style'], extra['template']
        self.SH = cfg['sheets']
        self.P = dict([(k, self.SH[k]) for k in VP_PARTS + ('patch',)])
        self.SHEETS = [self.P[k]['number'] for k in VP_PARTS + ('patch',)]
        self.L0, self.B0, self.R0, self.T0 = draw.area(ORIENT)
        self.raw, self.R, self.paths, self.names = plan_lengths(data)
        self.plan_ops, self.sch_ops = plan_ops(data, self.raw, self.paths, ctx.show)
        vals = table_values(data, self.R)
        T = data['tables']
        self.t_snake = plan_typed(T['snake_patch'], vals)
        self.t_sdi = plan_typed(T['sdi_lines'], vals)
        self.t_runs = plan_runs_table(T['signal_runs'], self.REC)
        self.rects = dict([(k, viewports.crop_rect(float(self.P[k]['scale']), [float(v) for v in self.P[k]['world']],
                                                   left_top=(self.L0, self.T0))) for k in VP_PARTS])
        self.made = []
        self.vps = {}

    def log(self, *parts):
        text = ' '.join([str(p) for p in parts])
        if '!!' in text:
            self.warnings += 1
        self.ctx.log(text)

    # ------------------------------------------------------------ reading what is there
    def census(self, layer):
        c = {}
        for o in objects.objs(layer):
            key = '%d|%s' % (vs.GetTypeN(o), vs.GetClass(o))
            c[key] = c.get(key, 0) + 1
        return ', '.join(['%s %d' % (k, c[k]) for k in sorted(c)]) or 'nothing'

    def planned(self, ops):
        c = ops_census(ops)
        return ', '.join(sorted(['%d|%s %d' % (t, self.CNAME[k], n) for (t, k), n in c.items()]))

    def ws_diff(self, name, plan):
        """Log how a worksheet in the file differs from the plan. Reads only."""
        nrows, ncols, cells = plan[0], plan[1], plan[2]
        ws = vs.GetObject(name)
        if not ok(ws):
            self.log('existing: no worksheet', repr(name))
            return
        nr, nc = vs.GetWSRowColumnCount(ws)
        got = {}
        for r in range(1, nr + 1):
            for c in range(0, nc + 1):
                try:
                    f = vs.GetWSCellFormulaN(ws, r, c)
                except Exception:
                    f = ''
                if f not in ('', None):
                    got[(r, c)] = str(f)
        want = dict([((r, c), str(f)) for r, c, f in cells])
        diff = [k for k in sorted(set(got) | set(want)) if got.get(k, '') != want.get(k, '')]
        img = vs.GetWSImage(ws)
        self.log('existing: worksheet', repr(name), 'rows x cols', [nr, nc], 'plan', [nrows, ncols],
                 '| image on', objects.lname(img) if ok(img) else 'no sheet', '| cells that differ from the plan:', len(diff))
        for k in diff[:MAX_DIFF_LINES]:
            self.log('   row %d col %d now %r plan %r' % (k[0], k[1], got.get(k, ''), want.get(k, '')))
        if len(diff) > MAX_DIFF_LINES:
            self.log('   ... and', len(diff) - MAX_DIFF_LINES, 'more')

    def other_suffix(self, stem, name):
        """Worksheets named '<stem> - something else': the file was carried over and not renamed."""
        out = []
        try:
            lid, n = vs.BuildResourceList(objects.T_WORKSHEET, 0, '')
            for i in range(1, n + 1):
                nm = vs.GetNameFromResourceList(lid, i)
                if nm != name and nm.startswith(stem + ' '):
                    out.append(nm)
        except Exception:
            pass
        return out

    def existing(self, model, sheets):
        if model:
            for ln in (self.PLAN, self.SCH):
                if ok(vs.GetObject(ln)):
                    self.log('existing:', ln, 'objects (type|class count):', self.census(ln))
                else:
                    self.log('existing: no layer', ln)
            self.log('existing: record format', repr(self.REC), 'in the file:', records.has_record(self.REC))
        if sheets:
            for name, plan in ((self.WS_SNAKE, self.t_snake), (self.WS_SDI, self.t_sdi), (self.WS_RUNS, self.t_runs)):
                self.ws_diff(name, plan)
            order = layers.sheet_order()
            for sn in self.SHEETS:
                if sn in order:
                    self.log('existing: sheet', sn, 'objects (type|class count):', self.census(sn))
                else:
                    self.log('existing: no sheet', sn)
        W = self.cfg['worksheets']
        for stem, name in ((W['snake_patch'], self.WS_SNAKE), (W['sdi_lines'], self.WS_SDI)):
            for other in self.other_suffix(stem, name):
                self.log('!! worksheet', repr(other), 'is in the file beside', repr(name) + '.',
                         'Run event_text first, or it stays as a second copy')

    def missing_inputs(self, model, sheets):
        """What has to be in the file before anything is built. Reads only."""
        bad = []
        if sheets:
            src = self.TEMPLATE
            if not ok(vs.GetObject(src)):
                bad.append('sheet %r (the title block is copied from it) is not in this file' % src)
            elif not layers.title_blocks_on(src):
                bad.append('no title block on %r to copy' % src)
            if not model:
                design = layers.design_layers()
                for ln in (self.PLAN, self.SCH):
                    if ln not in design:
                        bad.append('design layer %r is not in this file (run step "model" or "build" first)' % ln)
        return bad

    # ------------------------------------------------------------ 1, 2. classes and record
    def build_classes(self):
        have = layers.classes()
        new = [v['name'] for v in self.CLS.values() if v['name'] not in have]
        if not self.apply:
            self.log('would make classes', new)
            self.log('would set pen colour, line weight and fill on the', len(self.CLS), 'signal classes')
            return
        for v in self.CLS.values():
            layers.set_class(self.ctx, v['name'], c16(*v['pen']), v['weight'],
                             c16(*v['fill']) if v.get('fill') else None, log=self.log)
        vs.NameClass(self.orig_class)
        self.log('classes made', new, '| attributes set on', len(self.CLS))

    def build_record(self):
        if not self.apply:
            if not records.has_record(self.REC):
                self.log('would make record format', self.REC, 'fields', list(RUN_FIELDS))
            return
        if records.ensure_record(self.ctx, self.REC, [(f, records.F_TEXT) for f in RUN_FIELDS]):
            self.log('record created', self.REC)

    # ------------------------------------------------------------ 3, 4. the two layers
    def draw_ops(self, ops):
        ctx = self.ctx
        n = 0
        for op in ops:
            cls = self.CNAME[op[1]]
            if op[0] == 'rect':
                h = draw.rect(ctx, op[2], op[3], op[4], op[5], cls=cls)
                draw.by_class(ctx, h, op[6])
            elif op[0] == 'poly':
                h = draw.poly(ctx, op[2], cls=cls)
                draw.by_class(ctx, h, False)
                if op[3]:
                    records.tag(ctx, h, self.REC, op[3])
            else:
                draw.text(ctx, op[2], op[3], op[4], op[5], bold=op[6], just=op[7], va=op[8], cls=cls)
            n += 1
        return n

    def build_layer(self, layer, what, ops):
        ctx = self.ctx
        lay = vs.GetObject(layer)
        if not self.apply:
            if not ok(lay):
                self.log('would make design layer', layer, 'scale', self.SCALE)
            self.log('would clear %s objects' % what, len(objects.objs(layer)) if ok(lay) else 0)
            self.log('would draw on', layer + ':', len(ops), 'objects (type|class count):', self.planned(ops))
            return
        if not ok(lay):
            lay = vs.CreateLayer(layer, 1)
            self.log('created design layer', layer)
        vs.Layer(layer)
        try:
            vs.SetLScale(lay, self.SCALE)
        except Exception as ex:
            self.log('!! SetLScale', layer, repr(ex))
        self.log('cleared %s objects' % what, layers.clear_layer(ctx, layer))
        self.log('drawn on', layer + ':', self.draw_ops(ops), 'objects (type|class count):', self.census(layer))

    def build_plan(self):
        self.build_layer(self.PLAN, 'plan', self.plan_ops)
        for run, op in zip(self.data['plan']['runs'], [o for o in self.plan_ops if o[0] == 'poly' and o[3]]):
            rec = op[3]
            self.log('  run %s' % ' | '.join([rec.get(f, '') for f in RUN_FIELDS]), '| class', self.CNAME[run['class']],
                     '| drawn %.1f m' % plen(op[2]))
        self.log('lengths', json.dumps(self.R))

    def build_schematic(self):
        self.build_layer(self.SCH, 'schematic', self.sch_ops)

    def write_plan_file(self):
        """The old net_build.json: the lengths and the points of the measured runs."""
        out = dict(self.R)
        out['pts'] = dict([(name, [list(p) for p in self.paths[i]]) for name, i in self.names.items()])
        try:
            if not os.path.isdir(self.ctx.dumps_dir):
                os.makedirs(self.ctx.dumps_dir)
            f = open(os.path.join(self.ctx.dumps_dir, 'network_plan.json'), 'w', encoding='utf-8')
            try:
                f.write(json.dumps(out, indent=1))
            finally:
                f.close()
            self.log('plan written to dumps/network_plan.json: %d lengths, %d runs with points' % (len(self.R), len(self.names)))
        except Exception as ex:
            self.log('!! plan file not written:', repr(ex))

    # ------------------------------------------------------------ 5. hide
    def build_hide(self):
        ctx = self.ctx
        if not self.apply:
            for ln in (self.PLAN, self.SCH):
                self.log('would hide layer', ln, 'in the layer list, and in every viewport that is not on',
                         ' '.join(self.SHEETS))
            return
        for ln in (self.SCH, self.PLAN):
            try:
                vs.Layer(ln)
                vs.HideLayer()
            except Exception as ex:
                self.log('!! HideLayer', ln, repr(ex))
            layers.hide_elsewhere(ctx, ln, self.SHEETS)

    # ------------------------------------------------------------ 6. the worksheets
    def log_cells(self, cells):
        for r, c, f in cells:
            self.log('   would write row %d col %d %s' % (r, c, f))

    def write_typed(self, name, plan, widths):
        nrows, ncols, cells, bold = plan
        self.log('WORKSHEET', name)
        if not self.apply:
            self.log('would delete worksheet' if ok(vs.GetObject(name)) else 'would make worksheet', repr(name),
                     'and build it: rows', nrows, 'cols', ncols, 'widths pt', list(widths), 'bold rows', bold)
            self.log_cells(cells)
            return
        ctx = self.ctx
        self.log('worksheet', repr(name), 'deleted' if worksheets.del_ws(ctx, name) else 'was not in the file')
        ws = vs.CreateWS(name, nrows, ncols)
        for r, c, f in cells:
            worksheets.put(ctx, ws, r, c, f)
        for r in bold:
            vs.SetWSCellTextFormat(ws, r, 1, r, ncols, worksheets.font(), BOLD_SIZE, 1)
        for c, w in enumerate(widths, 1):
            vs.SetWSColumnWidth(ws, c, c, w)
        vs.RecalculateWS(ws)
        self.log('worksheet built', repr(name), 'rows x cols', list(vs.GetWSRowColumnCount(ws)))

    def write_runs(self):
        T = self.data['tables']['signal_runs']
        name = self.WS_RUNS
        nrows, ncols, cells = self.t_runs
        wrap = list(T.get('wrap') or [])
        sort_col = int(T.get('sort_column') or 0)
        self.log('WORKSHEET', name)
        if not self.apply:
            self.log('would delete worksheet' if ok(vs.GetObject(name)) else 'would make worksheet', repr(name),
                     'and build it: rows', nrows, 'cols', ncols, 'widths pt', list(T['widths']), 'wrapped columns', wrap,
                     'sorted by column', sort_col)
            self.log_cells(cells)
            return
        ctx = self.ctx
        self.log('worksheet', repr(name), 'deleted' if ok(vs.GetObject(name)) else 'was not in the file')
        sh = worksheets.Sheet(ctx, name, 6, T['widths'])
        sh.title(T['title'])
        sh.head(T['head'])
        sh.db("((R IN ['%s']))" % self.REC, [c[2] for c in cells if c[0] == 3 and c[1] > 0], sort=(sort_col, 0, 0))
        ws = sh.finish()
        if wrap:
            worksheets.wrap_columns(ctx, ws, wrap)
        self.log('worksheet built', repr(name), 'rows x cols', list(vs.GetWSRowColumnCount(ws)))

    def build_tables(self):
        T = self.data['tables']
        self.write_typed(self.WS_SNAKE, self.t_snake, T['snake_patch']['widths'])
        self.write_typed(self.WS_SDI, self.t_sdi, T['sdi_lines']['widths'])
        self.write_runs()

    def recalc_runs(self):
        """Step model: the Signal Runs table is kept and recalculated."""
        ws = vs.GetObject(self.WS_RUNS)
        if not ok(ws):
            self.log('no worksheet', repr(self.WS_RUNS), 'to recalculate: it is made by step "sheets" or "build"')
        elif self.apply:
            vs.RecalculateWS(ws)
            self.log('worksheet', repr(self.WS_RUNS), 'recalculated')
        else:
            self.log('would recalculate worksheet', repr(self.WS_RUNS))
        self.log('   the two typed tables are not rebuilt by this step. They quote lengths: run step "sheets" if a length changed')

    # ------------------------------------------------------------ 7 to 10. the sheets
    def sheet_start(self, P):
        """Make the sheet if it is missing, clear it, copy the title block. Returns the title block."""
        ctx, num = self.ctx, P['number']
        there = ok(vs.GetObject(num))
        if not self.apply:
            if there:
                self.log('would clear sheet', num, '(%d objects) and set its title' % len(objects.objs(num)), repr(P['title']))
            else:
                self.log('would make sheet', num, repr(P['title']), 'A4 landscape')
            self.log('would copy the title block from', self.TEMPLATE, 'to', num)
            return None
        if not there:
            self.made.append(num)
        layers.ensure_sheet(ctx, num, P['title'], draw.A4[ORIENT])
        n = layers.clear_layer(ctx, num)
        self.log('sheet', num, 'made' if not there else 'cleared (%d objects)' % n)
        return layers.title_block_copy(ctx, num, P['title'], num, self.TEMPLATE)

    def vp_layers(self, part):
        """{design layer: visibility} of one viewport: its own layer shown, the rest as the settings say."""
        if part == 'flow':
            return {self.SCH: 0}
        vis = {self.PLAN: 0}
        vis.update(self.P[part]['layers'])
        return vis

    def label_at(self, part):
        """Where the label's insertion point goes, in sheet mm."""
        P, (l, b, r, t) = self.P[part], self.rects[part]
        off = self.SH['label_offsets_mm'][P['label']]
        return ((r if P['label'] == 'right' else l) + off[0], b + off[1])

    def place_label(self, part, vp):
        P = self.P[part]
        at = self.label_at(part)
        if not self.apply:
            self.log('would %s the Drawing Label on' % ('set and move' if ok(vp) and ok(labels.find_label(vp)) else 'make'),
                     P['number'], repr(P['viewport_title']), 'drawing', repr(P['drawing_no']), 'style', repr(self.STYLE),
                     P['label'], 'the crop, insertion point (%.1f, %.1f)' % at,
                     ('scale shown as %r' % P['scale_text']) if P.get('scale_text') else '')
            return
        labels.label_at(self.ctx, vp, P['number'], P['viewport_title'], self.STYLE, at, drawing=P['drawing_no'],
                        scale_text=P.get('scale_text'))

    def viewport(self, part):
        """A new viewport on the sheet: layers, classes, title, drawing number,
        scale, crop, position, Drawing Label. Returns the crop's rectangle on the sheet."""
        ctx, P = self.ctx, self.P[part]
        num, sc, world, rect = P['number'], float(P['scale']), [float(v) for v in P['world']], self.rects[part]
        vis = self.vp_layers(part)
        design = layers.design_layers()
        gone = [ln for ln in vis if ln not in design and not (not self.apply and ln in (self.PLAN, self.SCH))]
        if gone:
            self.log('!!', num, 'viewport: layers not in this file:', gone)
        hide = tuple(self.SH['hide_class_prefixes'])
        hide_cls = self.CNAME[P['hide_labels']]
        if not self.apply:
            self.log('would make a viewport on', num, 'and show layers', dict([(k, v) for k, v in vis.items()]),
                     '(0 shown, 2 grey), every other layer hidden')
            self.log('would show every class except', hide_cls, 'and those that start with', list(hide))
            self.log('would set its title', repr(P['viewport_title']), 'drawing number', repr(P['drawing_no']))
            self.log('would place the', num, 'viewport: scale', sc, 'want',
                     round(rect[0] - world[0] / sc, 1), round(rect[1] - world[1] / sc, 1))
            self.log(num, 'vp rect', [round(v, 1) for v in rect])
            self.place_label(part, None)
            return rect
        lay = vs.GetObject(num)
        vs.Layer(num)
        vp = vs.CreateVP(lay)
        for ln in design:
            vs.SetVPLayerVisibility(vp, vs.GetObject(ln), vis.get(ln, -1))
        for c in layers.classes():
            try:
                vs.SetVPClassVisibility(vp, c, -1 if (c == hide_cls or c.startswith(hide)) else 0)
            except Exception:
                pass
        vs.SetObjectVariableBoolean(vp, 1005, True)
        vs.SetObjectVariableString(vp, 1032, P['viewport_title'])
        vs.SetObjectVariableString(vp, 1033, P['drawing_no'])
        rect = viewports.place_vp(ctx, vp, sc, world, left_top=(self.L0, self.T0))
        self.log(num, 'vp rect', [round(v, 1) for v in rect])
        self.vps[part] = vp
        self.place_label(part, vp)
        return rect

    def table(self, name, num, left, top, max_w, max_h, T):
        """Put a worksheet's image on a sheet. Returns the image (None in dry)."""
        if not self.apply:
            self.log('would put', repr(name), 'on', num, 'top left (%.1f, %.1f)' % (left, top), 'in at most',
                     round(max_w, 1), 'x', round(max_h, 1), 'mm, scale', T['min_scale'], 'to', T['max_scale'])
            return None
        img = viewports.ws_to_sheet(self.ctx, name, num, left, top, max_w, max_h, max_scale=T['max_scale'],
                                    min_scale=T['min_scale'])
        if not ok(img):
            self.log('!! no table', repr(name), 'on', num)
            return None
        try:
            vs.SetWSImgShowDBHeader(img, False, True)
        except Exception as ex:
            self.log('!! database header row not hidden:', repr(ex))
        self.log(num, 'table', repr(name), 'box', [round(v, 1) for v in objects.bbmm(img)])
        return img

    def finish_sheet(self, tb):
        if self.apply and ok(tb):
            vs.ResetObject(tb)

    def build_route_sheet(self):
        P = self.P['route']
        tb = self.sheet_start(P)
        rect = self.viewport('route')
        left = rect[2] + P['table']['gap']
        self.table(self.WS_RUNS, P['number'], left, self.T0, self.R0 - left, self.T0 - self.B0, P['table'])
        self.finish_sheet(tb)

    def build_stage_sheet(self):
        tb = self.sheet_start(self.P['stage'])
        self.viewport('stage')
        self.finish_sheet(tb)

    def build_flow_sheet(self):
        tb = self.sheet_start(self.P['flow'])
        self.viewport('flow')
        self.finish_sheet(tb)

    def build_patch_sheet(self):
        P = self.P['patch']
        tb = self.sheet_start(P)
        W, H = self.R0 - self.L0, self.T0 - self.B0
        self.table(self.WS_SNAKE, P['number'], self.L0, self.T0, W, P['snake']['max_h'], P['snake'])
        self.table(self.WS_SDI, P['number'], self.L0, self.T0 - P['sdi']['drop'], W, H - P['sdi']['drop'], P['sdi'])
        self.finish_sheet(tb)

    def order(self):
        """A sheet made in this run goes to its place: the first after sheets.after, each next one after the one before."""
        want = [(self.SHEETS[0], self.SH['after'])] + list(zip(self.SHEETS[1:], self.SHEETS[:-1]))
        order = layers.sheet_order()
        if not self.apply:
            for num, after in want:
                if num not in order:
                    self.log('would move', num, 'to sit after', after)
                    if after not in order and after not in self.SHEETS:
                        self.log('!!', after, 'is not a sheet in this file:', num, 'would stay where it is made')
            return
        for num, after in want:
            if num not in self.made:
                continue
            if after not in layers.sheet_order():
                self.log('!!', num, 'not moved:', after, 'is not a sheet in this file')
            elif not layers.move_after(self.ctx, num, after):
                self.log('!!', num, 'is not straight after', after)
        if self.made:
            for sn in self.SHEETS:
                for o in layers.title_blocks_on(sn):
                    vs.ResetObject(o)

    # ------------------------------------------------------------ the steps
    def restore(self, layer):
        try:
            vs.NameClass(self.orig_class)
            vs.DSelectAll()
            vs.Layer(layer)
            vs.ReDrawAll()
        except Exception as ex:
            self.log('!! restore', repr(ex))

    def run_steps(self, steps, end_layer, model, sheets):
        ctx = self.ctx
        bad = self.missing_inputs(model, sheets)
        if bad:
            ctx.fail('network: %s. Nothing done.' % '; '.join(bad))
            return
        if model:
            self.write_plan_file()
        if self.apply:
            if sheets:
                vs.NameClass('None')       # viewports, labels and tables go in class None, as in rev2
            for nm, fn in steps:
                safe(ctx, nm, fn)
            self.restore(end_layer)
            self.log('APPLY done, errors', len(ctx.failures))
            return
        self.existing(model, sheets)
        self.log('APPLY WOULD, in this order:')
        for nm, fn in steps:
            try:
                fn()
            except Exception as ex:
                ctx.fail('step %s (dry): %s' % (nm, tbs(ex)[-1800:]))
        self.log('DRY, nothing changed')

    def step_labels(self):
        ctx = self.ctx
        for part in VP_PARTS:
            num = self.P[part]['number']
            v = objects.viewports_on(num) if ok(vs.GetObject(num)) else []
            if not v:
                self.log('!! no viewport on', num, '(build the sheets first)')
            elif self.apply:
                safe(ctx, 'label ' + num, self.place_label, part, v[0])
            else:
                self.place_label(part, v[0])
        if self.apply:
            self.restore(self.orig_layer)
        self.log('LABELS %s, errors' % ('done' if self.apply else 'dry'), len(ctx.failures))

    def run(self):
        ctx, step = self.ctx, self.step
        self.orig_layer = vs.GetLName(vs.ActLayer())
        self.orig_class = vs.ActiveClass()
        self.log('start', ctx.mode if step == 'build' else '%s %s' % (ctx.mode, step), time.strftime('%H:%M:%S'),
                 'doc', ctx.document, 'layer', self.orig_layer, 'class', self.orig_class)
        model = (('classes', self.build_classes), ('record', self.build_record), ('plan', self.build_plan),
                 ('schematic', self.build_schematic), ('hide', self.build_hide))
        sheets = (('worksheets', self.build_tables), (self.SHEETS[0], self.build_route_sheet),
                  (self.SHEETS[1], self.build_stage_sheet), (self.SHEETS[2], self.build_flow_sheet),
                  (self.SHEETS[3], self.build_patch_sheet), ('order', self.order))
        if step == 'labels':
            self.step_labels()
        elif step == 'model':
            self.run_steps(model + (('signal runs', self.recalc_runs),), self.orig_layer, True, False)
        elif step == 'sheets':
            self.run_steps(sheets, self.SHEETS[0], False, True)
        else:
            self.run_steps(model + sheets, self.SHEETS[0], True, True)
        if self.warnings:
            ctx.log('PROBLEMS %d (lines with !!)' % self.warnings)
        self.log('end', time.strftime('%H:%M:%S'))
        if ctx.failures:
            return None
        done = 'applied' if self.apply else 'dry'
        if step == 'labels':
            return 'NETWORK labels %s, problems %d' % (done, self.warnings)
        parts = []
        if step in ('build', 'model'):
            parts.append('%d objects on %s, %d on %s, %d runs' % (len(self.plan_ops), self.PLAN, len(self.sch_ops), self.SCH,
                                                                 len(self.data['plan']['runs'])))
        if step in ('build', 'sheets'):
            parts.append('worksheets %r + %r + %r, sheets %s' % (self.WS_SNAKE, self.WS_SDI, self.WS_RUNS, ' '.join(self.SHEETS)))
        return 'NETWORK %s%s: %s, problems %d' % ('' if step == 'build' else step + ' ', done, '; '.join(parts), self.warnings)


def read_data(ctx, name):
    f = open(ctx.data_file(name), encoding='utf-8')
    try:
        return json.loads(f.read())
    finally:
        f.close()


def run(ctx):
    show = ctx.show if isinstance(ctx.show, dict) else {}
    cfg = show.get('network')
    if not isinstance(cfg, dict):
        ctx.fail('show.json has no "network" settings. Nothing done.')
        return None
    missing = [p for p in REQUIRED if not dig(cfg, p)[0] or dig(cfg, p)[1] in ('', None)]
    classes = cfg.get('classes') if isinstance(cfg.get('classes'), dict) else {}
    for k in ROLE_KEYS:
        if k not in classes:
            missing.append('classes.%s' % k)
    for k, v in classes.items():
        for key in ('name', 'pen', 'weight'):
            if not isinstance(v, dict) or key not in v:
                missing.append('classes.%s.%s' % (k, key))
    extra = {}
    found, suffix = dig(show, 'worksheets.suffix')
    if not found or not suffix:
        missing.append('worksheets.suffix (at the top of show.json, not under "network")')
    extra['suffix'] = suffix
    found, style = dig(cfg, 'sheets.label_style')
    if not found:
        found, style = dig(show, 'video_power.sheet.label_style')
    if not found or not style:
        missing.append('sheets.label_style (or video_power.sheet.label_style)')
    extra['label_style'] = style
    found, template = dig(cfg, 'sheets.title_block_from')
    if not found:
        found, template = dig(show, 'title_block.template_sheet')
    if not found or not template:
        missing.append('sheets.title_block_from (or title_block.template_sheet)')
    extra['template'] = template
    for k in ('name', 'date'):
        if not dig(show, 'event.' + k)[1]:
            missing.append('event.%s (at the top of show.json)' % k)
    if missing:
        ctx.fail('show.json "network" is missing: %s. Nothing done.' % ', '.join(missing))
        return None
    args = ctx.args if isinstance(ctx.args, dict) else {}
    step = args.get('step', 'build')
    if step not in STEPS:
        ctx.fail('network: unknown step %r. Use one of %s. Nothing done.' % (step, ', '.join(STEPS)))
        return None
    bad = []
    for part in VP_PARTS:
        P = cfg['sheets'][part]
        if P['label'] not in ('below', 'right'):
            bad.append('sheets.%s.label must be "below" or "right"' % part)
        if P['hide_labels'] not in classes:
            bad.append('sheets.%s.hide_labels %r is not a key of classes' % (part, P['hide_labels']))
    numbers = [cfg['sheets'][k]['number'] for k in VP_PARTS + ('patch',)]
    if len(set(numbers + [template])) != 5:
        bad.append('the four sheets and the title block sheet must be five different sheets (%s, title block from %s)'
                   % (', '.join(numbers), template))
    if cfg['layers']['plan'] == cfg['layers']['schematic']:
        bad.append('layers.plan and layers.schematic must be two layers')
    if bad:
        ctx.fail('show.json "network": %s. Nothing done.' % '; '.join(bad))
        return None
    try:
        data = read_data(ctx, cfg['data'])
    except Exception as ex:
        ctx.fail('network: the data file %r could not be read: %r. Nothing done.' % (cfg['data'], ex))
        return None
    bad = check_data(data, list(classes)) if isinstance(data, dict) else ['it is not an object']
    if bad:
        ctx.fail('network: the data file %r does not hold together: %s. Nothing done.' % (cfg['data'], '; '.join(bad)))
        return None
    try:
        job = Job(ctx, cfg, data, step, extra)
    except Exception as ex:
        ctx.fail('network: the plan could not be worked out: %s. Nothing done.' % tbs(ex))
        return None
    return job.run()
