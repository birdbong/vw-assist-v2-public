# builders/ballast.py
# The ballast set: ballast blocks, kicker ties and X bracing for the
# ground-supported video arrays, the wire-rope X bracing of the roof, the two
# worksheets, and sheets BAL-1 (ballast plan), BAL-2 (schedule + wind action
# plan) and BAL-3 (roof bracing). Port of ballast_build.py, roof_brace_build.py
# (run together by ballast_both.py), ballast_sheets.py and ballast_sheet3.py,
# with what ballast_fix1.py, ballast_fix2.py, fixes_1109.py, exc_sheetfix.py,
# exc_sheetfix2.py and clip_fix.py changed afterwards built in.
#
# STRUCTURAL SAFETY CONTENT. This builder draws and types what the data file
# says. It checks nothing and designs nothing. Every weight, demand, wind
# figure and note is in shows/<show>/data/ballast.json, word for word.
#
# What it does, in this order (step "build", the default):
#   reads   the data file, what is in the file now (its old objects, the two
#           worksheets, the three sheets) and the title block and viewport it
#           copies. Reads only.
#   plans   every block (weight in kg from lb, margin = weight / demand), every
#           kicker tie and X brace pipe with its couplers, every roof cable
#           with its come-along and two slings, every cell of the two
#           worksheets, and where everything goes on the three sheets.
#   1 ballast   its classes, the two record formats and the block symbols if
#               they are missing, then it clears its old objects and places
#               the blocks with their Ballast records and labels, the kicker
#               ties and the X braces                       [ballast_build.py]
#   2 bracing   the wire rope class and the two hardware symbols if missing,
#               then it clears its old cables and draws the eight cables with
#               come-along and slings                    [roof_brace_build.py]
#   3 tables    the two worksheets are deleted with their images and built
#               again from the data file
#   4 BAL-1     the sheet is cleared and built: title block, plan viewport,
#               three notes                                [ballast_sheets.py]
#   5 BAL-2     cleared and built: title block, the schedule table, the wind
#               action plan                                [ballast_sheets.py]
#   6 BAL-3     cleared and built: title block, plan viewport, the bracing
#               table, four notes                          [ballast_sheet3.py]
#   7 order     a sheet it had to make is moved to its place in the sheet order
#
# Other steps, chosen with args (current.json "args": {"step": "model"}):
#   "model"   parts 1 and 2 only: what ballast_both.py did. The schedule
#             worksheet is kept and recalculated when it is there (its image
#             sits on BAL-2), and built when it is not.
#   "sheets"  parts 3 to 7 only: the two worksheets and the three sheets.
#   "labels"  the Drawing Labels on the BAL-1 and BAL-3 viewports. Press it
#             TWICE in apply after a build: a label that is new has no size
#             until the run that made it ends.
#
# dry changes nothing in the drawing: no layer switch, no class, no object, no
# record, no worksheet. It reads, plans, and logs the lines of the old logs in
# the same format (ballast_log.txt: BLOCKS, KICKER TIES, X BRACING, COUNTS;
# roof_brace_log.txt: one line per cable, COUNTS; the "vp rect" lines of the
# two sheet logs), one "would ..." line for everything apply does, and the
# cells where the worksheets in the file differ from the data file today.
# The old scripts wrote no json file, so this writes no plan file.
#
# Re-run: safe, and it rebuilds. What apply clears first:
#   - every object in the ballast class on its two layers ("layers.stacks" and
#     "layers.plot"), whoever drew it: blocks and their labels
#   - every object on those two layers whose part record says Notes =
#     "tags.ballast": the tie and brace pipes and their couplers
#   - every object on "layers.bracing" whose part record says Notes =
#     "tags.bracing": cables, come-alongs, slings
#   - the two worksheets with their images (steps build and sheets)
#   - EVERYTHING on BAL-1, BAL-2 and BAL-3, whoever drew it. The sheets
#     themselves are kept, so their place in the sheet order and their page
#     numbers stay
#   The classes, the record formats and the symbols are made once and kept.
#   Nothing else on the rigging layers or the roof layer is touched.
#
# Later passes it wipes. Run these again after an apply, in this order:
#   - step "labels", twice: the Drawing Labels on the BAL-1 and BAL-3
#     viewports go with the sheets. The new viewports are copies, so each
#     carries the label of the viewport it was copied from until this step
#     sets its title and position
#   - pull_lists: nothing to rebuild. Its rigging list reads the Ballast and
#     part records live. It only needs recalculating, which its own run or
#     opening the worksheet does
#   - marks (builders/marks.py): every check marker on BAL-1, BAL-2 and BAL-3
#     goes with the sheet. Its box on BAL-2 is placed by ROW NUMBER (rows 7 to
#     13 of the schedule: the notes). The tests hold the two together
#   - anything typed or drawn by hand on the three sheets, and hand edits to
#     cells, column widths or image positions of the two worksheets: gone.
#     Wording belongs in the data file
#   - hand moves of blocks, pipes or cables: gone. They are drawn where the
#     data file says
#
# Depends on earlier builders:
#   - event_text: it renames "Ballast Schedule - Vendor" and "Roof Bracing -
#     Vendor" in a file carried over from the last show. This builder makes
#     the worksheets under the show's own names, so on a file that still has
#     the old names it would leave those behind as a second pair. It logs a
#     line when it sees a worksheet with the same stem and another suffix.
#   - nothing else. It reads no other builder's output. The geometry is typed
#     in the data file (from vidstack_dump.json and the roof model), not read
#     from the drawing, so it does NOT follow the model if the video stacks or
#     the roof towers move.
# Read by later builders: pull_lists (the Ballast record, the part record, and
#   BAL-3 is the sheet its first sheet sits after), marks.
#
# Steps build and sheets end on the bracing sheet, as ballast_sheet3.py did.
# Step model and step labels go back to the layer they started on. The active
# class is left as it was found.
#
# Settings: show.json "ballast". Also read from the show: "worksheets.suffix"
# (the worksheet names are "<stem> <suffix>") and "video_power.sheet.label_style"
# (the Drawing Label style, unless "sheets.label_style" is set here). Keys:
#   data          the data file (read with ctx.data_file)
#   layers        stacks (video blocks, ties, braces), plot (blocks marked
#                 "layer": "plot" in the data file), bracing (the roof cables)
#   classes       ballast, pipe, hardware, wire_rope
#   records       part (the rigging part record), ballast
#   tags          ballast, bracing: the Notes text that marks an object as
#                 this builder's. pull_lists reads the bracing one
#   symbols       coupler (must be in the file), come_along {name, size_mm},
#                 sling {name, size_mm} (made as plain boxes if missing)
#   draw          rope_radius_mm (drawn, not real), block_fill (16 bit),
#                 block_line_weight, label_size, label_gap_mm
#   worksheets    schedule, bracing: the stems of the two worksheet names
#   sheets        source_sheet (the title block and the first viewport are
#                 copied from it), after (a new BAL sheet goes after this
#                 one), inset {viewport, table, top} in mm from the drawing
#                 area, hide_class_prefixes, optional label_style, and
#                 plan      number, title, viewport_title, drawing_no, scale,
#                           world [x1, y1, x2, y2], layers, classes (shown),
#                           notes {gap under the crop, pitch, size}
#                 schedule  number, title, table {max_h, max_scale, min_scale},
#                           wind_plan {gap, heading_size, first, pitch, size}
#                 bracing   as plan, plus table {gap under the crop, max_h,
#                           max_scale, min_scale}; notes.gap is under the table
# The data file: see its "_notes" and docs/builders.md.
import math
import time
import json
import vs
from vwa.base import ok, mm, tbs, safe, dig, changing, FT_MM
from vwa import draw, layers, viewports, labels, objects, worksheets, records

STEPS = ('build', 'model', 'sheets', 'labels')
LB_KG = 0.45359237
ORIENT = 'L'                 # every sheet in the set is A4 landscape
F_NUM, F_TEXT = 3, 4
PART_FIELDS = (('Part No', F_TEXT), ('Description', F_TEXT), ('Category', F_TEXT), ('Length mm', F_NUM),
               ('Weight kg (est)', F_NUM), ('WLL kg', F_NUM), ('Assembly Location', F_TEXT), ('Notes', F_TEXT))
BALLAST_FIELDS = (('ID', F_TEXT), ('Type', F_TEXT), ('Weight lb', F_NUM), ('Weight kg', F_NUM), ('Serves', F_TEXT),
                  ('Demand kg 40mph', F_NUM), ('Margin', F_TEXT), ('Strap', F_TEXT), ('Notes', F_TEXT))
# the eight columns of the schedule, in order: fields of the Ballast record
SCHEDULE_FIELDS = ('ID', 'Type', 'Weight lb', 'Weight kg', 'Serves', 'Demand kg 40mph', 'Margin', 'Strap')
SCHEDULE_DB_ROW, SCHEDULE_TOTAL_ROW, SCHEDULE_FIRST_NOTE = 3, 5, 7
BAYS = ('side', 'rear', 'plan')
MAX_DIFF_LINES = 12
REQUIRED = (
    'data', 'layers.stacks', 'layers.plot', 'layers.bracing', 'classes.ballast', 'classes.pipe', 'classes.hardware',
    'classes.wire_rope', 'records.part', 'records.ballast', 'tags.ballast', 'tags.bracing', 'symbols.coupler',
    'symbols.come_along.name', 'symbols.come_along.size_mm', 'symbols.sling.name', 'symbols.sling.size_mm',
    'draw.rope_radius_mm', 'draw.block_fill', 'draw.block_line_weight', 'draw.label_size', 'draw.label_gap_mm',
    'worksheets.schedule', 'worksheets.bracing', 'sheets.source_sheet', 'sheets.after', 'sheets.inset.viewport',
    'sheets.inset.table', 'sheets.inset.top', 'sheets.hide_class_prefixes',
    'sheets.plan.number', 'sheets.plan.title', 'sheets.plan.viewport_title', 'sheets.plan.drawing_no',
    'sheets.plan.scale', 'sheets.plan.world', 'sheets.plan.layers', 'sheets.plan.classes', 'sheets.plan.notes.gap',
    'sheets.plan.notes.pitch', 'sheets.plan.notes.size',
    'sheets.schedule.number', 'sheets.schedule.title', 'sheets.schedule.table.max_h', 'sheets.schedule.table.max_scale',
    'sheets.schedule.table.min_scale', 'sheets.schedule.wind_plan.gap', 'sheets.schedule.wind_plan.heading_size',
    'sheets.schedule.wind_plan.first', 'sheets.schedule.wind_plan.pitch', 'sheets.schedule.wind_plan.size',
    'sheets.bracing.number', 'sheets.bracing.title', 'sheets.bracing.viewport_title', 'sheets.bracing.drawing_no',
    'sheets.bracing.scale', 'sheets.bracing.world', 'sheets.bracing.layers', 'sheets.bracing.classes',
    'sheets.bracing.table.gap', 'sheets.bracing.table.max_h', 'sheets.bracing.table.max_scale',
    'sheets.bracing.table.min_scale', 'sheets.bracing.notes.gap', 'sheets.bracing.notes.pitch', 'sheets.bracing.notes.size',
)
DATA_REQUIRED = (
    'wording.stacked', 'wording.ballast_notes', 'units', 'arrays', 'blocks', 'ballast_part.part_no', 'ballast_part.category',
    'kicker.top_dy', 'kicker.top_dz', 'kicker.foot_dy', 'kicker.foot_z', 'kicker.location',
    'x_brace.face_dy', 'x_brace.inset', 'x_brace.tiers', 'x_brace.stock_ft', 'x_brace.location',
    'pipe.radius_mm', 'pipe.kg_per_m', 'pipe.part_no', 'pipe.description', 'pipe.category',
    'coupler.part_no', 'coupler.description', 'coupler.category', 'coupler.kg', 'coupler.wll_kg',
    'roof.towers', 'roof.offset', 'roof.z_low', 'roof.z_high', 'roof.z_grid', 'roof.grid_inset', 'roof.ropes',
    'roof.rope_category', 'roof.come_along.part_no', 'roof.come_along.description', 'roof.come_along.category',
    'roof.come_along.kg', 'roof.come_along.from_top_mm', 'roof.sling.part_no', 'roof.sling.description',
    'roof.sling.category', 'roof.sling.kg', 'roof.cables',
    'schedule.title', 'schedule.head', 'schedule.total', 'schedule.notes', 'schedule.widths',
    'bracing_table.title', 'bracing_table.head', 'bracing_table.rows', 'bracing_table.totals', 'bracing_table.widths',
    'sheet_notes.plan', 'sheet_notes.wind_plan.heading', 'sheet_notes.wind_plan.lines', 'sheet_notes.bracing',
)


# ---------------------------------------------------------------- the plan (no vs in here)
def plan_blocks(data):
    """One dict per ballast block, in the data file's order.
    kg = lb x 0.45359237. demand = towers x the array's demand per tower at a
    kicker foot or a tower base, or the typed kg. margin = kg / demand to one
    decimal, or the 'stacked' wording when the demand is 0."""
    arrays = dict([(a['name'], a) for a in data['arrays']])
    out = []
    for b in data['blocks']:
        u = data['units'][b['unit']]
        sx, sy, sz = [float(v) for v in u['size_mm']]
        lb = u['weight_lb']
        kg = lb * LB_KG
        d = b['demand']
        if 'kg' in d:
            demand = d['kg']
        else:
            demand = d['towers'] * arrays[d['array']]['demand_%s_kg' % d['at']]
        margin = ('%.1fx' % (kg / demand)) if demand else data['wording']['stacked']
        label = b['label'] if 'label' in b else b['id']
        out.append({'id': b['id'], 'symbol': u['symbol'], 'size': (sx, sy, sz), 'x': b['x'], 'y': b['y'], 'z': b['z'],
                    'lb': lb, 'kg': kg, 'type': u['type'], 'serves': b['serves'], 'demand': demand, 'margin': margin,
                    'strap': b['strap'], 'layer': b.get('layer', 'stacks'), 'label': label,
                    'label_at': (b['x'] + sx / 2.0, b['y'])})
    return out


def plan_pipes(data):
    """(ties, braces): each a list of {'loc', 'pipes': [(p1, p2)], 'clamps': [(x, y, z)]}.
    A tie runs level from the tower to the middle of its kicker, a coupler at
    each end. An X brace is two pipes crossing in one tier of one bay, on the
    front face of the towers, a coupler at each end and one where they cross."""
    k, xb = data['kicker'], data['x_brace']
    ties, braces = [], []
    for a in data['arrays']:
        ty, zb = a['tower_y'], a['wall_bottom_z']
        ky0, kz0 = ty + k['top_dy'], zb + k['top_dz']
        ky1, kz1 = ty + k['foot_dy'], k['foot_z']
        ymid, zmid = (ky0 + ky1) / 2, (kz0 + kz1) / 2
        for tn, tx in a['towers']:
            loc = k['location'].format(array=a['name'], tower=tn)
            ties.append({'loc': loc, 'pipes': [((tx, ky0, zmid), (tx, ymid, zmid))],
                         'clamps': [(tx, ky0, zmid), (tx, ymid, zmid)]})
    for a in data['arrays']:
        yf = a['tower_y'] + xb['face_dy']
        ins = xb['inset']
        for (na, xa), (nb, xb_x) in zip(a['towers'][:-1], a['towers'][1:]):
            for z0, z1 in xb['tiers']:
                loc = xb['location'].format(array=a['name'], a=na, b=nb)
                l, r = xa + ins, xb_x - ins
                braces.append({'loc': loc,
                               'pipes': [((l, yf, z0), (r, yf, z1)), ((l, yf, z1), (r, yf, z0))],
                               'clamps': [(l, yf, z0), (r, yf, z1), (l, yf, z1), (r, yf, z0),
                                          ((xa + xb_x) / 2, yf, (z0 + z1) / 2)]})
    return ties, braces


def cable_end(roof, tower, bay, top):
    """Where one end of a roof cable is, in mm.
    side: on the tower, moved 'offset' outward in x. rear: outward in y.
    plan: at grid height, moved grid_inset towards the middle of the roof in x and y."""
    T = roof['towers']
    cx = sum([p[0] for p in T.values()]) / len(T)
    cy = sum([p[1] for p in T.values()]) / len(T)
    x, y = T[tower]
    if bay == 'side':
        return (x + (roof['offset'] if x > cx else -roof['offset']), y, roof['z_high'] if top else roof['z_low'])
    if bay == 'rear':
        return (x, y + (roof['offset'] if y > cy else -roof['offset']), roof['z_high'] if top else roof['z_low'])
    g = roof['grid_inset']
    return (x + (-g if x > cx else g), y + (-g if y > cy else g), roof['z_grid'])


def plan_cables(data):
    """One dict per roof cable: both ends, the span, where the come-along sits
    (from_top_mm in from the top end, along the cable)."""
    roof = data['roof']
    out = []
    for c in roof['cables']:
        p1 = cable_end(roof, c['bottom'], c['bay'], False)
        p2 = cable_end(roof, c['top'], c['bay'], True)
        span = math.dist(p1, p2)
        d = [(a - b) / span for a, b in zip(p1, p2)]
        pc = tuple([p2[i] + d[i] * roof['come_along']['from_top_mm'] for i in range(3)])
        out.append({'id': c['id'], 'p1': p1, 'p2': p2, 'span': span, 'come_along': pc, 'rope': c['rope'],
                    'paid': c['paid_out_mm'], 'lbf': c['design_lbf'], 'loc': c['location']})
    return out


def plan_schedule(data, rec):
    """(rows, cols, [(row, col, formula)]) of the ballast schedule worksheet.
    Row 1 title, 2 heads, 3 the database row (one subrow per Ballast record),
    5 totals of the two weight columns, 7 on the typed notes."""
    s = data['schedule']
    cells = [(1, 1, s['title'])]
    for c, t in enumerate(s['head'], 1):
        cells.append((2, c, t))
    r = SCHEDULE_DB_ROW
    cells.append((r, 0, "=DATABASE((R IN ['%s']))" % rec))
    for c, f in enumerate(SCHEDULE_FIELDS, 1):
        cells.append((r, c, worksheets.rf(rec, f)))
    t = SCHEDULE_TOTAL_ROW
    cells += [(t, 1, s['total']), (t, 3, '=%s%d' % (worksheets.col(3), r)), (t, 4, '=%s%d' % (worksheets.col(4), r))]
    for i, text in enumerate(s['notes']):
        cells.append((SCHEDULE_FIRST_NOTE + i, 1, text))
    return SCHEDULE_FIRST_NOTE - 1 + len(s['notes']), len(SCHEDULE_FIELDS), cells


def plan_bracing_table(data):
    """(rows, cols, [(row, col, text)]) of the roof bracing worksheet: title,
    heads, one typed row per cable, a totals line, and one empty row."""
    b = data['bracing_table']
    cells = [(1, 1, b['title'])]
    for c, t in enumerate(b['head'], 1):
        cells.append((2, c, t))
    for i, row in enumerate(b['rows'], 3):
        for c, t in enumerate(row, 1):
            cells.append((i, c, t))
    cells.append((3 + len(b['rows']), 1, b['totals']))
    return 2 + len(b['rows']) + 2, len(b['head']), cells


def check_data(data):
    """Problems in the data file, as plain lines. [] when it holds together."""
    bad = ['%s is missing' % p for p in DATA_REQUIRED if not dig(data, p)[0]]
    if bad:
        return bad
    arrays = dict([(a.get('name'), a) for a in data['arrays']])
    for a in data['arrays']:
        for key in ('name', 'tower_y', 'wall_bottom_z', 'towers', 'demand_foot_kg', 'demand_base_kg'):
            if key not in a:
                bad.append('array %r: "%s" is missing' % (a.get('name'), key))
    for name, u in data['units'].items():
        for key in ('symbol', 'size_mm', 'weight_lb', 'type'):
            if key not in u:
                bad.append('unit %r: "%s" is missing' % (name, key))
    ids = []
    for b in data['blocks']:
        bid = b.get('id')
        for key in ('id', 'unit', 'x', 'y', 'z', 'serves', 'demand', 'strap'):
            if key not in b:
                bad.append('block %r: "%s" is missing' % (bid, key))
        if bid in ids:
            bad.append('block %r is listed twice' % bid)
        ids.append(bid)
        if b.get('unit') not in data['units']:
            bad.append('block %r: no unit %r' % (bid, b.get('unit')))
        if b.get('layer', 'stacks') not in ('stacks', 'plot'):
            bad.append('block %r: "layer" must be "plot" or left out' % bid)
        d = b.get('demand')
        if not isinstance(d, dict) or not ('kg' in d or ('towers' in d and 'array' in d and 'at' in d)):
            bad.append('block %r: "demand" must be {"kg": n} or {"towers", "array", "at"}' % bid)
        elif 'kg' not in d and (d['array'] not in arrays or d['at'] not in ('foot', 'base')):
            bad.append('block %r: demand names array %r at %r' % (bid, d['array'], d['at']))
    roof = data['roof']
    for c in roof['cables']:
        cid = c.get('id')
        for key in ('id', 'bay', 'bottom', 'top', 'rope', 'paid_out_mm', 'design_lbf', 'location'):
            if key not in c:
                bad.append('cable %r: "%s" is missing' % (cid, key))
        if c.get('bay') not in BAYS:
            bad.append('cable %r: bay must be one of %s' % (cid, ', '.join(BAYS)))
        for end in ('bottom', 'top'):
            if c.get(end) not in roof['towers']:
                bad.append('cable %r: no roof tower %r' % (cid, c.get(end)))
        if c.get('rope') not in roof['ropes']:
            bad.append('cable %r: no rope %r' % (cid, c.get('rope')))
    if len(data['schedule']['head']) != len(SCHEDULE_FIELDS):
        bad.append('schedule.head needs %d column heads' % len(SCHEDULE_FIELDS))
    if len(data['schedule']['widths']) != len(SCHEDULE_FIELDS):
        bad.append('schedule.widths needs %d widths' % len(SCHEDULE_FIELDS))
    n = len(data['bracing_table']['head'])
    if len(data['bracing_table']['widths']) != n or [r for r in data['bracing_table']['rows'] if len(r) != n]:
        bad.append('bracing_table: every row and the widths need %d columns' % n)
    return bad


class Job(object):
    def __init__(self, ctx, cfg, data, step, extra):
        self.ctx, self.cfg, self.data, self.step = ctx, cfg, data, step
        self.apply = ctx.apply
        self.would = '' if ctx.apply else 'would '
        self.warnings = 0
        L, C, R = cfg['layers'], cfg['classes'], cfg['records']
        self.LAY = {'stacks': L['stacks'], 'plot': L['plot']}
        self.CLEAR = [L['stacks']] + ([L['plot']] if L['plot'] != L['stacks'] else [])
        self.ROOF = L['bracing']
        self.C_BAL, self.C_PIPE, self.C_HW, self.C_ROPE = C['ballast'], C['pipe'], C['hardware'], C['wire_rope']
        self.REC, self.BREC = R['part'], R['ballast']
        self.TAG, self.RTAG = cfg['tags']['ballast'], cfg['tags']['bracing']
        sy = cfg['symbols']
        self.SYM_CLAMP = sy['coupler']
        self.SYM_CA, self.SYM_SL = sy['come_along'], sy['sling']
        self.DRAW = cfg['draw']
        self.WS_SCHED = '%s %s' % (cfg['worksheets']['schedule'], extra['suffix'])
        self.WS_BRACE = '%s %s' % (cfg['worksheets']['bracing'], extra['suffix'])
        self.STYLE = extra['label_style']
        self.SH = cfg['sheets']
        self.P1, self.P2, self.P3 = self.SH['plan'], self.SH['schedule'], self.SH['bracing']
        self.SHEETS = [self.P1['number'], self.P2['number'], self.P3['number']]
        self.L0, self.B0, self.R0, self.T0 = draw.area(ORIENT)
        ins = self.SH['inset']
        self.X_VP, self.X_TAB, self.TOP = self.L0 + ins['viewport'], self.L0 + ins['table'], self.T0 - ins['top']
        self.TAB_W = self.R0 - self.L0 - 2 * ins['table']
        self.blocks = plan_blocks(data)
        self.ties, self.braces = plan_pipes(data)
        self.cables = plan_cables(data)
        self.sched = plan_schedule(data, self.BREC)
        self.brace_tab = plan_bracing_table(data)
        self.COUNT, self.RCOUNT = {}, {}
        self.made = []

    def log(self, *parts):
        text = ' '.join([str(p) for p in parts])
        if '!!' in text:
            self.warnings += 1
        self.ctx.log(text)

    # ------------------------------------------------------------ reading what is there
    def on_layers(self, names, test):
        """Handles on these layers that pass test(h), with the count per layer. Reads only."""
        out, per = [], []
        for ln in names:
            got = []

            def cb(h):
                try:
                    if test(h):
                        got.append(h)
                except Exception:
                    pass
            if ok(vs.GetObject(ln)):
                vs.ForEachObject(cb, "(L='%s')" % ln)
            out += got
            per.append('%s %d' % (ln, len(got)))
        return out, ', '.join(per)

    def tagged(self, tag):
        return lambda h: vs.GetRField(h, self.REC, 'Notes') == tag

    def census(self, layer):
        c = {}
        for o in objects.objs(layer):
            key = '%d|%s' % (vs.GetTypeN(o), vs.GetClass(o))
            c[key] = c.get(key, 0) + 1
        return ', '.join(['%s %d' % (k, c[k]) for k in sorted(c)]) or 'nothing'

    def ws_cells(self, name):
        """{(row, col): formula} of a worksheet as it is now, with its size. Reads only."""
        ws = vs.GetObject(name)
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
        return (nr, nc), got

    def ws_diff(self, name, plan):
        """Log how a worksheet in the file differs from the data file. Reads only."""
        nrows, ncols, cells = plan
        if not ok(vs.GetObject(name)):
            self.log('existing: no worksheet', repr(name))
            return
        size, got = self.ws_cells(name)
        want = dict([((r, c), str(f)) for r, c, f in cells])
        diff = [k for k in sorted(set(got) | set(want)) if got.get(k, '') != want.get(k, '')]
        img = vs.GetWSImage(vs.GetObject(name))
        self.log('existing: worksheet', repr(name), 'rows x cols', list(size), 'plan', [nrows, ncols],
                 '| image on', objects.lname(img) if ok(img) else 'no sheet', '| cells that differ from the data file:', len(diff))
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
            for ln in self.CLEAR + [self.ROOF]:
                self.log('existing:', ln, 'objects (type|class count):', self.census(ln))
            for u in self.data['units'].values():
                self.log('existing: block symbol', repr(u['symbol']), 'in the file:', ok(vs.GetObject(u['symbol'])))
            for s in (self.SYM_CA['name'], self.SYM_SL['name']):
                self.log('existing: symbol', repr(s), 'in the file:', ok(vs.GetObject(s)))
            for r in (self.REC, self.BREC):
                self.log('existing: record format', repr(r), 'in the file:', records.has_record(r))
        if sheets:
            self.ws_diff(self.WS_SCHED, self.sched)
            self.ws_diff(self.WS_BRACE, self.brace_tab)
            order = layers.sheet_order()
            for sn in self.SHEETS:
                if sn in order:
                    self.log('existing: sheet', sn, 'objects (type|class count):', self.census(sn))
                else:
                    self.log('existing: no sheet', sn)
        for stem, name in ((self.cfg['worksheets']['schedule'], self.WS_SCHED), (self.cfg['worksheets']['bracing'], self.WS_BRACE)):
            for other in self.other_suffix(stem, name):
                self.log('!! worksheet', repr(other), 'is in the file beside', repr(name) + '.',
                         'Run event_text first, or it stays as a second copy')

    def missing_inputs(self, model, sheets):
        """What has to be in the file before anything is built. Reads only."""
        bad = []
        if model:
            for ln in self.CLEAR + [self.ROOF]:
                if ln not in layers.design_layers():
                    bad.append('design layer %r is not in this file' % ln)
            if not ok(vs.GetObject(self.SYM_CLAMP)):
                bad.append('symbol %r is not in this file' % self.SYM_CLAMP)
        if sheets:
            src = self.SH['source_sheet']
            if not ok(vs.GetObject(src)):
                bad.append('sheet %r (the title block and viewport are copied from it) is not in this file' % src)
            else:
                if not layers.title_blocks_on(src):
                    bad.append('no title block on %r to copy' % src)
                if not objects.viewports_on(src):
                    bad.append('no viewport on %r to copy' % src)
        return bad

    # ------------------------------------------------------------ records and symbols
    def part_tag(self, h, pid, desc, cat, L, kg, loc, wll, notes):
        """The rigging part record on one object, written the way the old tag() wrote it."""
        records.tag(self.ctx, h, self.REC, {
            'Part No': pid, 'Description': desc, 'Category': cat, 'Length mm': '%d' % round(L),
            'Weight kg (est)': '%.2f' % kg, 'WLL kg': '%d' % wll, 'Assembly Location': loc, 'Notes': notes})

    def make_block_symbol(self, name, sx, sy, sz):
        """A ballast block symbol: in plan a filled square with an X, in 3D the block."""
        changing(self.ctx, 'ballast.make_block_symbol')
        u = mm()
        vs.BeginSym(name)
        vs.Rect(-sx / 2 * u, sy / 2 * u, sx / 2 * u, -sy / 2 * u)
        r = vs.LNewObj()
        vs.SetFPat(r, 1)
        vs.SetFillBack(r, tuple(self.DRAW['block_fill']))
        vs.SetLW(r, self.DRAW['block_line_weight'])
        for x0, y0, x1, y1 in ((-sx / 2, -sy / 2, sx / 2, sy / 2), (-sx / 2, sy / 2, sx / 2, -sy / 2)):
            vs.MoveTo(x0 * u, y0 * u)
            vs.LineTo(x1 * u, y1 * u)
        draw.box3d(self.ctx, -sx / 2, -sy / 2, 0, sx / 2, sy / 2, sz)
        vs.EndSym()

    def make_box_symbol(self, name, size):
        """A plain box symbol centred on its insertion point (come-along, sling)."""
        changing(self.ctx, 'ballast.make_box_symbol')
        sx, sy, sz = [float(v) for v in size]
        vs.BeginSym(name)
        draw.box3d(self.ctx, -sx / 2, -sy / 2, -sz / 2, sx / 2, sy / 2, sz / 2)
        vs.EndSym()

    def count(self, k, n=1, roof=False):
        c = self.RCOUNT if roof else self.COUNT
        c[k] = c.get(k, 0) + n

    def go(self, layer):
        """Switch to a design layer, only when it is not the active one."""
        if vs.GetLName(vs.ActLayer()) != layer:
            vs.Layer(layer)

    # ------------------------------------------------------------ 1. ballast, ties, braces
    def pipe(self, p1, p2, loc):
        P = self.data['pipe']
        L = math.dist(p1, p2)
        self.count('Sch40 pipe pieces')
        self.COUNT['Sch40 pipe total m'] = round(self.COUNT.get('Sch40 pipe total m', 0) + L / 1000.0, 2)
        self.log('  pipe %s L=%d from (%d,%d,%d) to (%d,%d,%d)'
                 % ((loc, round(L)) + tuple([round(v) for v in p1]) + tuple([round(v) for v in p2])))
        if self.apply:
            h = draw.tube(self.ctx, p1, p2, P['radius_mm'])
            vs.SetClass(h, self.C_PIPE)
            self.part_tag(h, P['part_no'], P['description'], P['category'], L, L / 1000.0 * P['kg_per_m'], loc, 0, self.TAG)
        return L

    def clamp(self, p, loc):
        K = self.data['coupler']
        self.count('Double couplers')
        if self.apply:
            u = mm()
            h = draw.symbol(self.ctx, self.SYM_CLAMP, p[0], p[1])
            vs.Move3DObj(h, 0, 0, p[2] * u)
            vs.SetClass(h, self.C_HW)
            self.part_tag(h, K['part_no'], K['description'], K['category'], 0, K['kg'], loc, K['wll_kg'], self.TAG)

    def build_ballast(self):
        ctx, data = self.ctx, self.data
        self.COUNT = {}
        old, per = self.on_layers(self.CLEAR, lambda h: vs.GetClass(h) == self.C_BAL)
        oldp, perp = self.on_layers(self.CLEAR, self.tagged(self.TAG))
        if self.apply:
            for c in (self.C_BAL, self.C_PIPE, self.C_HW):
                vs.NameClass(c)
            vs.NameClass('None')
            for name, fields in ((self.REC, PART_FIELDS), (self.BREC, BALLAST_FIELDS)):
                if records.ensure_record(ctx, name, fields):
                    self.log('record format made:', name)
            for u in data['units'].values():
                if not ok(vs.GetObject(u['symbol'])):
                    self.make_block_symbol(u['symbol'], *[float(v) for v in u['size_mm']])
                    self.log('symbol made:', u['symbol'])
            self.go(self.LAY['stacks'])
            for h in old:
                vs.DelObject(h)
            self.log('removed previous %s objects: %d (%s)' % (self.C_BAL, len(old), per))
            # read again: the blocks carried the tag too and are gone now
            oldp, perp = self.on_layers(self.CLEAR, self.tagged(self.TAG))
            for h in oldp:
                vs.DelObject(h)
            self.log('removed previous %s pipes/clamps: %d (%s)' % (self.TAG, len(oldp), perp))
        else:
            for name in (self.C_BAL, self.C_PIPE, self.C_HW):
                if name not in layers.classes():
                    self.log('would make class', name)
            for name in (self.REC, self.BREC):
                if not records.has_record(name):
                    self.log('would make record format', name)
            for u in data['units'].values():
                if not ok(vs.GetObject(u['symbol'])):
                    self.log('would make symbol', repr(u['symbol']), 'size mm', u['size_mm'])
            self.log('would remove previous %s objects: %d (%s)' % (self.C_BAL, len(old), per))
            only = [h for h in oldp if h not in old]
            self.log('would remove previous %s pipes/clamps: %d (after the %s objects are gone; %s with them)'
                     % (self.TAG, len(only), self.C_BAL, perp))
        # ---- blocks
        self.log('BLOCKS')
        tot_kg = 0.0
        part = data['ballast_part']
        for b in self.blocks:
            tot_kg += b['kg']
            self.log('  %-3s %-45s at (%d, %d, z %d)  %s  demand %d kg  margin %s'
                     % (b['id'], b['symbol'], b['x'], b['y'], b['z'], b['serves'], b['demand'], b['margin']))
            if not self.apply:
                continue
            self.go(self.LAY[b['layer']])
            h = draw.symbol(ctx, b['symbol'], b['x'], b['y'], b['z'])
            vs.SetClass(h, self.C_BAL)
            records.tag(ctx, h, self.BREC, {
                'ID': b['id'], 'Type': b['type'], 'Weight lb': '%d' % b['lb'], 'Weight kg': '%.0f' % b['kg'],
                'Serves': b['serves'], 'Demand kg 40mph': '%d' % b['demand'], 'Margin': b['margin'],
                'Strap': b['strap'], 'Notes': data['wording']['ballast_notes']})
            self.part_tag(h, part['part_no'].format(id=b['id']), b['type'], part['category'], 0, b['kg'], b['serves'], 0,
                          self.TAG)
            if b['label']:
                draw.text(ctx, b['label_at'][0] + self.DRAW['label_gap_mm'], b['label_at'][1], b['label'],
                          self.DRAW['label_size'], bold=True, just=2, va=3, cls=self.C_BAL)
        self.log('  total ballast %.0f kg (%.0f lb)' % (tot_kg, tot_kg / LB_KG))
        on = {}
        for b in self.blocks:
            on.setdefault(self.LAY[b['layer']], []).append(b['id'])
        self.log('  %splace on' % self.would, '; '.join(['%s: %s' % (k, ' '.join(on[k])) for k in sorted(on)]),
                 '| labels', len([b for b in self.blocks if b['label']]))
        # ---- kicker ties, X braces
        if self.apply:
            self.go(self.LAY['stacks'])
        for title, group in (('KICKER TIES', self.ties), ('X BRACING', self.braces)):
            self.log(title)
            last = 0
            for g in group:
                for p1, p2 in g['pipes']:
                    last = self.pipe(p1, p2, g['loc'])
                for p in g['clamps']:
                    self.clamp(p, g['loc'])
        stock = data['x_brace']['stock_ft']
        if self.braces:
            first = self.braces[0]['pipes'][-1]
            self.log('  X brace pipe length each: %d mm (cut from %d ft / %d mm)'
                     % (round(math.dist(first[0], first[1])), stock, round(stock * FT_MM)))
        self.log('  %sdraw the %d pipes and %d couplers on' % (self.would, self.COUNT.get('Sch40 pipe pieces', 0),
                                                              self.COUNT.get('Double couplers', 0)), self.LAY['stacks'])
        self.log('COUNTS', sorted(self.COUNT.items()))
        if self.apply:
            vs.DSelectAll()
            vs.ReDrawAll()

    # ------------------------------------------------------------ 2. roof bracing
    def place_part(self, sym, p, part, desc, loc):
        h = draw.symbol(self.ctx, sym, p[0], p[1])
        vs.Move3DObj(h, 0, 0, p[2] * mm())
        vs.SetClass(h, self.C_ROPE)
        self.part_tag(h, part['part_no'], desc, part['category'], 0, part['kg'], loc, 0, self.RTAG)
        return h

    def build_bracing(self):
        ctx, roof = self.ctx, self.data['roof']
        self.RCOUNT = {}
        old, per = self.on_layers([self.ROOF], self.tagged(self.RTAG))
        syms = (self.SYM_CA, self.SYM_SL)
        if self.apply:
            vs.NameClass(self.C_ROPE)
            vs.NameClass('None')
            if records.ensure_record(ctx, self.REC, PART_FIELDS):
                self.log('record format made:', self.REC)
            for s in syms:
                if not ok(vs.GetObject(s['name'])):
                    self.make_box_symbol(s['name'], s['size_mm'])
                    self.log('symbol made:', s['name'])
            self.go(self.ROOF)
            for h in old:
                vs.DelObject(h)
            self.log('removed previous %s objects: %d' % (self.RTAG, len(old)))
        else:
            if self.C_ROPE not in layers.classes():
                self.log('would make class', self.C_ROPE)
            for s in syms:
                if not ok(vs.GetObject(s['name'])):
                    self.log('would make symbol', repr(s['name']), 'size mm', s['size_mm'])
            self.log('would remove previous %s objects: %d' % (self.RTAG, len(old)))
        ca, sl = roof['come_along'], roof['sling']
        for c in self.cables:
            self.log('%s span %d mm (%.0f ft): %s + come-along %d mm paid out, design %d lbf  [%s]'
                     % (c['id'], c['span'], c['span'] / FT_MM, c['rope'], c['paid'], c['lbf'], c['loc']))
            self.count(c['rope'], roof=True)
            self.count('come-along', roof=True)
            self.count('round sling + 1/2 shackle', 2, roof=True)
            if not self.apply:
                continue
            rope = roof['ropes'][c['rope']]
            h = draw.tube(ctx, c['p1'], c['p2'], self.DRAW['rope_radius_mm'])
            vs.SetClass(h, self.C_ROPE)
            self.part_tag(h, c['rope'], rope['description'] + ' (%s)' % c['id'], roof['rope_category'], c['span'],
                          rope['kg'], c['loc'], 0, self.RTAG)
            self.place_part(self.SYM_CA['name'], c['come_along'], ca, ca['description'].format(id=c['id']), c['loc'])
            self.place_part(self.SYM_SL['name'], c['p1'], sl, sl['description'].format(id=c['id'], end='bottom'), c['loc'])
            self.place_part(self.SYM_SL['name'], c['p2'], sl, sl['description'].format(id=c['id'], end='top'), c['loc'])
        zs = sorted(set([round(c['p1'][2], 1) for c in self.cables] + [round(c['p2'][2], 1) for c in self.cables]))
        self.log('%sdraw %d cables, %d come-alongs, %d slings on' % (self.would, len(self.cables), len(self.cables),
                                                                    2 * len(self.cables)), self.ROOF, '| end heights mm', zs)
        self.log('COUNTS', sorted(self.RCOUNT.items()))
        if self.apply:
            vs.DSelectAll()
            vs.ReDrawAll()

    # ------------------------------------------------------------ 3. the worksheets
    def write_ws(self, name, plan, widths, wrap=(), sort_row=0):
        """Delete a worksheet with its image and build it again from its plan."""
        nrows, ncols, cells = plan
        if not self.apply:
            self.log('would delete worksheet' if ok(vs.GetObject(name)) else 'would make worksheet', repr(name),
                     'and build it: rows', nrows, 'cols', ncols, 'widths pt', list(widths), 'wrapped columns', list(wrap))
            for r, c, f in cells:
                self.log('   would write row %d col %d %s' % (r, c, f))
            return None
        ctx = self.ctx
        self.log('worksheet', repr(name), 'deleted' if worksheets.del_ws(ctx, name) else 'was not in the file')
        ws = vs.CreateWS(name, nrows, ncols)
        for r, c, f in cells:
            worksheets.put(ctx, ws, r, c, f)
        if sort_row:
            try:
                vs.SetWSColumnOperators(ws, sort_row, 1, 0, 0, 0, 0, 0)
            except Exception as ex:
                self.log('!! sort by the first column not set:', repr(ex))
        for c, w in enumerate(widths, 1):
            try:
                vs.SetWSColumnWidth(ws, c, c, w)
            except Exception as ex:
                self.log('!! column', c, 'width not set:', repr(ex))
        if wrap:
            worksheets.wrap_columns(ctx, ws, list(wrap))
        else:
            vs.RecalculateWS(ws)
        self.log('worksheet built', repr(name), 'rows x cols', list(vs.GetWSRowColumnCount(ws)))
        return ws

    def subrows(self, ws):
        try:
            self.log('   %s database row %d subrows %s' % (self.WS_SCHED, SCHEDULE_DB_ROW,
                                                           vs.GetWSSubrowCount(ws, SCHEDULE_DB_ROW)))
        except Exception:
            self.log('   database row subrow count failed')

    def build_tables(self):
        s, b = self.data['schedule'], self.data['bracing_table']
        self.log('WORKSHEET', self.WS_SCHED)
        ws = self.write_ws(self.WS_SCHED, self.sched, s['widths'], s.get('wrap') or (), SCHEDULE_DB_ROW)
        if ws is not None:
            self.subrows(ws)
        self.log('WORKSHEET', self.WS_BRACE)
        self.write_ws(self.WS_BRACE, self.brace_tab, b['widths'])

    def keep_schedule(self):
        """Step model, as ballast_build.py: an existing schedule is kept and
        recalculated (its rows are live), a missing one is built."""
        self.log('WORKSHEET', self.WS_SCHED)
        ws = vs.GetObject(self.WS_SCHED)
        if ok(ws):
            if self.apply:
                vs.RecalculateWS(ws)
                self.log('worksheet kept and recalculated')
                self.subrows(ws)
            else:
                self.log('would keep the worksheet and recalculate it')
            return
        s = self.data['schedule']
        ws = self.write_ws(self.WS_SCHED, self.sched, s['widths'], s.get('wrap') or (), SCHEDULE_DB_ROW)
        if ws is not None:
            self.subrows(ws)
        self.log('   it has no image on a sheet until step "sheets" or "build" runs')

    # ------------------------------------------------------------ 4 to 6. the sheets
    def sheet_start(self, P):
        """Make the sheet if it is missing, clear it, copy the title block. Returns the title block."""
        ctx, num = self.ctx, P['number']
        src = self.SH['source_sheet']
        there = ok(vs.GetObject(num))
        if not self.apply:
            if there:
                self.log('would clear sheet', num, '(%d objects) and set its title' % len(objects.objs(num)), repr(P['title']))
            else:
                self.log('would make sheet', num, repr(P['title']), 'A4 landscape')
            self.log('would copy the title block from', src, 'to', num)
            return None
        if not there:
            self.made.append(num)
        layers.ensure_sheet(ctx, num, P['title'], draw.A4[ORIENT])
        n = layers.clear_layer(ctx, num)
        self.log('sheet', num, 'made' if not there else 'cleared (%d objects)' % n)
        return layers.title_block_copy(ctx, num, P['title'], num, src)

    def viewport(self, P, source_vp, source_name):
        """A copy of a viewport on the sheet, aimed: layers, classes, 2D projection,
        title, drawing number, scale, crop, position. Returns (viewport, crop rect on the sheet)."""
        ctx, num = self.ctx, P['number']
        world = [float(v) for v in P['world']]
        sc = float(P['scale'])
        left_top = (self.X_VP, self.TOP)
        rect = viewports.crop_rect(sc, world, left_top=left_top)
        design = layers.design_layers()
        gone = [ln for ln in P['layers'] if ln not in design]
        if gone:
            self.log('!!', num, 'viewport: layers not in this file:', gone)
        hide = tuple(self.SH['hide_class_prefixes'])
        if not self.apply:
            self.log('would copy the viewport from', source_name, 'to', num, 'and show layers', [ln for ln in P['layers'] if ln in design])
            self.log('would show classes', list(P['classes']), 'and hide classes that start with', list(hide))
            self.log('would set its title', repr(P['viewport_title']), 'drawing number', repr(P['drawing_no']))
            self.log('would place the', num, 'viewport: scale', sc, 'want',
                     round(rect[0] - world[0] / sc, 1), round(rect[1] - world[1] / sc, 1))
            self.log(num, 'vp rect', [round(v, 1) for v in rect])
            return None, rect
        lay = vs.GetObject(num)
        vp = vs.CreateDuplicateObject(source_vp, lay)
        for ln in design:
            vs.SetVPLayerVisibility(vp, vs.GetObject(ln), 0 if ln in P['layers'] else -1)
        for c in layers.classes():
            try:
                if c.startswith(hide):
                    vs.SetVPClassVisibility(vp, c, -1)
                elif c in P['classes']:
                    vs.SetVPClassVisibility(vp, c, 0)
            except Exception:
                pass
        vs.SetObjectVariableBoolean(vp, 1005, True)
        vs.SetObjectVariableString(vp, 1032, P['viewport_title'])
        vs.SetObjectVariableString(vp, 1033, P['drawing_no'])
        rect = viewports.place_vp(ctx, vp, sc, world, left_top=left_top)
        self.log(num, 'vp rect', [round(v, 1) for v in rect])
        return vp, rect

    def lines(self, num, x, y, texts, pitch, size, what):
        """Typed lines, one text each, top left at (x, y), going down by pitch. Returns the y of the last."""
        for i, s in enumerate(texts):
            yy = y - i * pitch
            if self.apply:
                draw.text(self.ctx, x, yy, s, size)
            else:
                self.log('would type on %s at (%.1f, %.1f) %s pt %s: %s' % (num, x, yy, size, what, s))
        last = y - (len(texts) - 1) * pitch if texts else y
        if last - size * 0.3528 < self.B0:
            self.log('!!', num, what, 'run under the drawing area: last line at', round(last, 1), 'area bottom', self.B0)
        return last

    def table(self, name, num, top, T, hide_db_header=False):
        """Put a worksheet's image on a sheet. Returns the image (None in dry)."""
        if not self.apply:
            self.log('would put', repr(name), 'on', num, 'top left (%.1f, %.1f)' % (self.X_TAB, top), 'in at most',
                     round(self.TAB_W, 1), 'x', T['max_h'], 'mm, scale', T['min_scale'], 'to', T['max_scale'])
            return None
        img = viewports.ws_to_sheet(self.ctx, name, num, self.X_TAB, top, self.TAB_W, T['max_h'],
                                    max_scale=T['max_scale'], min_scale=T['min_scale'])
        if ok(img) and hide_db_header:
            try:
                vs.SetWSImgShowDBHeader(img, False, True)
            except Exception as ex:
                self.log('!! database header row not hidden:', repr(ex))
        if not ok(img):
            self.log('!! no table', repr(name), 'on', num)
        return img

    def source(self):
        src = self.SH['source_sheet']
        return objects.viewports_on(src)[0]

    def build_plan_sheet(self):
        P, N = self.P1, self.P1['notes']
        tb = self.sheet_start(P)
        vp, rect = self.viewport(P, self.source() if self.apply else None, self.SH['source_sheet'])
        self.vp1 = vp
        self.lines(P['number'], self.X_VP, rect[1] - N['gap'], self.data['sheet_notes']['plan'], N['pitch'], N['size'], 'note')
        if self.apply and ok(tb):
            vs.ResetObject(tb)

    def build_schedule_sheet(self):
        P, T, W = self.P2, self.P2['table'], self.P2['wind_plan']
        notes = self.data['sheet_notes']['wind_plan']
        tb = self.sheet_start(P)
        self.table(self.WS_SCHED, P['number'], self.TOP, T, hide_db_header=True)
        # the heading sits under the space kept for the table, not under the table:
        # it stays where it is when the table changes height (as in rev2)
        y = self.TOP - T['max_h'] - W['gap']
        if self.apply:
            draw.text(self.ctx, self.X_TAB, y, notes['heading'], W['heading_size'], bold=True)
        else:
            self.log('would type on %s at (%.1f, %.1f) %s pt bold heading: %s'
                     % (P['number'], self.X_TAB, y, W['heading_size'], notes['heading']))
        self.lines(P['number'], self.X_TAB, y - W['first'], notes['lines'], W['pitch'], W['size'], 'wind plan line')
        if self.apply and ok(tb):
            vs.ResetObject(tb)

    def build_bracing_sheet(self):
        P, T, N = self.P3, self.P3['table'], self.P3['notes']
        tb = self.sheet_start(P)
        if self.apply:
            src = getattr(self, 'vp1', None)
            if not ok(src):
                src = (objects.viewports_on(self.P1['number']) or [None])[0]
            if not ok(src):
                raise ValueError('no viewport on %s to copy for %s' % (self.P1['number'], P['number']))
        else:
            src = None
        vp, rect = self.viewport(P, src, self.P1['number'])
        top = rect[1] - T['gap']
        img = self.table(self.WS_BRACE, P['number'], top, T)
        if self.apply:
            # under the table as placed; with no table, where the old script put them
            y = objects.bbmm(img)[1] - N['gap'] if ok(img) else top - 2.0
        else:
            y = top - T['max_h'] - N['gap']
            self.log('   the notes go %s mm under the table. Lowest they can start (table %s mm high): %.1f'
                     % (N['gap'], T['max_h'], y))
        self.lines(P['number'], self.X_TAB, y, self.data['sheet_notes']['bracing'], N['pitch'], N['size'], 'note')
        if self.apply and ok(tb):
            vs.ResetObject(tb)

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
        except Exception as ex:
            self.log('!! restore', repr(ex))

    def run_steps(self, steps, end_layer, model, sheets):
        ctx = self.ctx
        bad = self.missing_inputs(model, sheets)
        if bad:
            ctx.fail('ballast: %s. Nothing done.' % '; '.join(bad))
            return
        if self.apply:
            if sheets:
                vs.NameClass('None')       # the notes and tables go in class None, as in rev2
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
        for P in (self.P1, self.P3):
            num = P['number']
            v = objects.viewports_on(num) if ok(vs.GetObject(num)) else []
            if not v:
                self.log('!! no viewport on', num, '(build the sheets first)')
            elif self.apply:
                safe(ctx, 'label ' + num, labels.label, ctx, v[0], num, P['viewport_title'], self.STYLE)
            elif ok(labels.find_label(v[0])):
                self.log('would set and place the Drawing Label on', num, repr(P['viewport_title']))
            else:
                self.log('would make the Drawing Label on', num, repr(P['viewport_title']), 'style', repr(self.STYLE),
                         '(then run labels again to place it)')
        if self.apply:
            self.restore(self.orig_layer)
        self.log('LABELS %s, errors' % ('done' if self.apply else 'dry'), len(ctx.failures))

    def run(self):
        ctx, step = self.ctx, self.step
        self.orig_layer = vs.GetLName(vs.ActLayer())
        self.orig_class = vs.ActiveClass()
        self.log('start', ctx.mode if step == 'build' else '%s %s' % (ctx.mode, step), time.strftime('%H:%M:%S'),
                 'doc', ctx.document, 'layer', self.orig_layer)
        model = (('ballast', self.build_ballast), ('bracing', self.build_bracing))
        sheets = (('tables', self.build_tables), (self.P1['number'], self.build_plan_sheet),
                  (self.P2['number'], self.build_schedule_sheet), (self.P3['number'], self.build_bracing_sheet),
                  ('order', self.order))
        if step == 'labels':
            self.step_labels()
        elif step == 'model':
            self.run_steps(model + (('schedule', self.keep_schedule),), self.orig_layer, True, False)
        elif step == 'sheets':
            self.run_steps(sheets, self.P3['number'], False, True)
        else:
            self.run_steps(model + sheets, self.P3['number'], True, True)
        if self.warnings:
            ctx.log('PROBLEMS %d (lines with !!)' % self.warnings)
        self.log('end', time.strftime('%H:%M:%S'))
        if ctx.failures:
            return None
        done = 'applied' if self.apply else 'dry'
        if step == 'labels':
            return 'BALLAST labels %s, problems %d' % (done, self.warnings)
        tot = sum([b['kg'] for b in self.blocks])
        parts = []
        if step in ('build', 'model'):
            parts.append('%d blocks %.0f kg, %d pipes, %d couplers, %d roof cables' % (
                len(self.blocks), tot, self.COUNT.get('Sch40 pipe pieces', 0), self.COUNT.get('Double couplers', 0),
                len(self.cables)))
        if step in ('build', 'sheets'):
            parts.append('worksheets %r + %r, sheets %s' % (self.WS_SCHED, self.WS_BRACE, ' '.join(self.SHEETS)))
        return 'BALLAST %s%s: %s, problems %d' % ('' if step == 'build' else step + ' ', done, '; '.join(parts),
                                                  self.warnings)


def read_data(ctx, name):
    f = open(ctx.data_file(name), encoding='utf-8')
    try:
        return json.loads(f.read())
    finally:
        f.close()


def run(ctx):
    show = ctx.show if isinstance(ctx.show, dict) else {}
    cfg = show.get('ballast')
    if not isinstance(cfg, dict):
        ctx.fail('show.json has no "ballast" settings. Nothing done.')
        return None
    missing = [p for p in REQUIRED if not dig(cfg, p)[0] or dig(cfg, p)[1] in ('', None)]
    extra = {}
    found, suffix = dig(show, 'worksheets.suffix')
    if not found or not suffix:
        missing.append('worksheets.suffix (at the top of show.json, not under "ballast")')
    extra['suffix'] = suffix
    found, style = dig(cfg, 'sheets.label_style')
    if not found:
        found, style = dig(show, 'video_power.sheet.label_style')
    if not found or not style:
        missing.append('sheets.label_style (or video_power.sheet.label_style)')
    extra['label_style'] = style
    if missing:
        ctx.fail('show.json "ballast" is missing: %s. Nothing done.' % ', '.join(missing))
        return None
    args = ctx.args if isinstance(ctx.args, dict) else {}
    step = args.get('step', 'build')
    if step not in STEPS:
        ctx.fail('ballast: unknown step %r. Use one of %s. Nothing done.' % (step, ', '.join(STEPS)))
        return None
    try:
        data = read_data(ctx, cfg['data'])
    except Exception as ex:
        ctx.fail('ballast: the data file %r could not be read: %r. Nothing done.' % (cfg['data'], ex))
        return None
    bad = check_data(data) if isinstance(data, dict) else ['it is not an object']
    if bad:
        ctx.fail('ballast: the data file %r does not hold together: %s. Nothing done.' % (cfg['data'], '; '.join(bad)))
        return None
    numbers = [cfg['sheets'][k]['number'] for k in ('plan', 'schedule', 'bracing')]
    if len(set(numbers + [cfg['sheets']['source_sheet']])) != 4:
        ctx.fail('ballast: the three sheets and the source sheet must be four different sheets (%s, source %s). Nothing done.'
                 % (', '.join(numbers), cfg['sheets']['source_sheet']))
        return None
    try:
        job = Job(ctx, cfg, data, step, extra)
    except Exception as ex:
        ctx.fail('ballast: the settings could not be read: %s' % tbs(ex))
        return None
    return job.run()
