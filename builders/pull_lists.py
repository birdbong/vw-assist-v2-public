# builders/pull_lists.py
# Pull lists: the six "Pull ... - A4" worksheets (rigging + ballast, staging +
# video, lighting + lasers + SFX, audio, power, signal) and the three sheets
# they sit on (PULL-1, PULL-2, PULL-3). Port of pull_build.py, with what
# pull_page.py, pull_widths.py, pull_wrap.py, clip_fix.py and the later wording
# scripts changed built in. Every show value is in show.json "pull_lists" and
# in the data file it names (data/pull_lists.json: every row of every list).
#
# What it does, in this order (step "build", the default; the old script had
# no modes and always built):
#   reads   the data file, and the six worksheets and three sheets as they are
#           now. Reads only.
#   plans   every row of every worksheet: titles, section heads, column heads,
#           database rows (the live counts), typed rows ("not modelled" items,
#           vendor rows), notes, and the cable blocks of the power list.
#   1 worksheets  each worksheet is deleted with its image and built again:
#                 cells, text formats, column widths, wrapped columns
#   2 sheets      each pull sheet is deleted with everything on it and made
#                 again: A4 landscape, title, title block copied from another
#                 sheet, put back in its place in the sheet order
#   3 place       the six worksheet images go on their sheets, two per sheet,
#                 each scaled to fit its half of the page
#   4 cover note  one line on the cover sheet, only if its anchor line is there
#   5 recalc      the drawing index
#
# Other steps, chosen with args (current.json "args": {"step": "place"}):
#   "place"  puts the six images back on their sheets and fits them again.
#            Rebuilds nothing. The second half of pull_widths.py / pull_wrap.py.
#   "check"  logs every value of the six worksheets and every object on the
#            three sheets (pull_check.py), and the cells that look too wide
#            for their column (the estimate of pull_widths.py). Changes
#            nothing in dry or in apply.
#
# dry changes nothing in the drawing: no layer switch, no class, no object, no
# worksheet. It reads, plans, and logs one "would" line for every row apply
# writes, the cells where the file differs from the plan today, and the lines
# of the old pull_build_log.txt ("db row 4 subrows 10" is read from the
# worksheet as it is now). The old script wrote no json file, so this writes
# no plan file.
#
# Re-run: safe, and it rebuilds. What apply clears first, as the old script did:
#   - the six worksheets and their images. Every cell goes, whoever typed it
#   - the three pull sheets, with EVERYTHING on them, whoever drew it
#   It never makes a second worksheet, image or sheet.
#
# Later passes it wipes. Run these again after an apply, in this order:
#   - video_power: the VIDEO STINGERS section of "Pull Power - A4" is that
#     builder's (it needs the Video Power Circuit records). It is gone after
#     a rebuild here until video_power runs. video_power also refits the table
#   - led_data: nothing to redo. Its pull fix (the Total modules formula) and
#     its recalculation find the lists as they should be and say "already right"
#   - event_text: nothing to redo. The vendor title is written with the wording
#     of today's file, so its one pull list cell edit finds nothing
#   - marks (builders/marks.py): every check marker on the three sheets goes
#     with the sheet. Its boxes are placed by ROW NUMBER in these worksheets,
#     and the power list only has today's row numbers after video_power has
#     put its section back. So: pull_lists, video_power, marks
#   - anything typed into a cell or drawn on a pull sheet by hand: gone
#   - hand edits to column widths and image positions: gone
#
# Depends on earlier builders: none. The lists are live formulas, so they
# follow whatever the model holds. It comes after event_text only so the title
# block it copies already carries the event name and dates.
#
# It ends on the first pull sheet, as the old script did. The active class is
# left as it was found (the old script set it to None).
#
# Settings: show.json "pull_lists". Keys:
#   data               the data file with the worksheets (read with ctx.data_file)
#   font               optional, Arial
#   title_block_from   the sheet a new pull sheet's title block is copied from
#   image_class        optional: the class the six images are put in
#   sheets             [{number, title, after}] in build order. "after" is the
#                      sheet it must follow in the sheet order
#   place              second_column (mm from the left edge of the drawing area
#                      to the second table), max_w, max_h (the space one table
#                      may fill), max_scale, min_scale
#   cover_note         optional: sheet, anchor (the text line it goes under),
#                      find (it is there already if a text starts with this),
#                      text, drop_in (inches under the anchor's top), size
#   recalc             optional: worksheets recalculated at the end
# The data file: {"cable_blocks": {...}, "worksheets": [...]}, see
# shows/example-show/data/README.md and docs/builders.md.
# Text sizes of the row kinds (title 9 bold, section 7 bold, head 6 bold with a
# line under it, row 7, note 6) are the list's own and stay in vwa.worksheets.
import re
import time
import json
import vs
from vwa.base import ok, mm, inch, tbs, safe, dig
from vwa import draw, layers, viewports, worksheets, objects

STEPS = ('build', 'place', 'check')
REQUIRED = ('data', 'title_block_from', 'sheets', 'place.second_column', 'place.max_w', 'place.max_h',
            'place.max_scale', 'place.min_scale')
ROW_KINDS = ('title', 'section', 'head', 'db', 'row', 'note', 'blank', 'cables')
CABLE = 'CableObject'
EQUIP = 'EntEquipUniversal'
CABLE_PARTS = 3          # helper columns: the first three pieces of a cable's parts text
ORIENT = 'L'             # every sheet in the set is A4 landscape
TOKEN = re.compile(r'\{([A-Za-z_][A-Za-z0-9_]*)\}')
# text size and bold of each row kind, as vwa.worksheets.Sheet sets them
FORMATS = {'title': (9, True), 'section': (7, True), 'head': (6, True), 'note': (6, False)}
MAX_DIFF_LINES = 12


# ---------------------------------------------------------------- the plan (no vs in here)
def cable_rows(block, cb, n_cols):
    """The five rows of one cable block of the power list: section, column
    heads, one database row (one subrow per cable, a 1 in the column of each
    stock length it is built from), totals, a blank.
    The lengths are read from the cable's parts text ("Soca12/14-50ft,
    Soca12/14-10ft") in three hidden helper columns at the right."""
    lengths = [int(v) for v in cb['lengths_ft']]
    n = len(lengths)
    c_pcs, c_feet, c_mark, c_help = n + 2, n + 3, n + 4, n + 5
    if n_cols < c_help + CABLE_PARTS - 1:
        raise ValueError('a cable block needs %d columns (run, %d lengths, pieces, feet, mark, %d helpers), '
                         'the worksheet has %d' % (c_help + CABLE_PARTS - 1, n, CABLE_PARTS, n_cols))
    head = cb['head']
    helpers = [worksheets.col(c_help + k) for k in range(CABLE_PARTS)]
    cells = [worksheets.rf(CABLE, 'EndObjectName')]
    for L in lengths:
        cells.append('=' + '+'.join(['IF(%s{r}=%d, 1, 0)' % (h, L) for h in helpers]))
    cells.append('=' + '+'.join(['%s{r}' % worksheets.col(c) for c in range(2, n + 2)]))
    cells.append("=ROUND(('%s'.'LengthPartsTotal'))" % CABLE)
    cells.append(cb['mark'])
    for k in range(1, CABLE_PARTS + 1):
        cells.append("=VALUE(CONCAT('0', SUBSTRING(SUBSTRING(SUBSTRING(('%s'.'UsedPartsOrdered'), ',', %d), '-', 2), "
                     "'f', 1)))" % (CABLE, k))
    tag = block.get('id') or '_cable_%s' % re.sub(r'[^A-Za-z0-9]', '_', block['symbol'])
    return [
        {'section': block['label']},
        {'head': [head['run']] + [str(L) for L in lengths] + [head['pcs'], head['feet'], head['pulled']]},
        {'db': "((PON='%s') & ('%s'.'Symbol Name'='%s'))" % (CABLE, EQUIP, block['symbol']), 'cells': cells,
         'sort': [1, 0, 0], 'id': tag},
        {'row': [cb['total']] + ['=%s{%s}' % (worksheets.col(c), tag) for c in range(2, c_feet + 1)], 'bold': True},
        {'blank': 1},
    ]


def plan_ws(w, cable_blocks):
    """One worksheet's rows from its settings. Returns a dict:
    ops    one per row that holds something, in order: {r, kind, cells, ...}
    cells  {(row, col): text} as they will read back; col 0 is a database row's criteria
    fmt    {row: (size, bold)}
    n      the number of rows
    Raises ValueError with a plain message when the settings do not make sense."""
    widths = list(w['widths'])
    n_cols = len(widths)
    rows = []
    for i, row in enumerate(w['rows'], 1):
        kinds = [k for k in ROW_KINDS if k in row]
        if len(kinds) != 1:
            raise ValueError('row %d of the settings must be one of %s: %r' % (i, ', '.join(ROW_KINDS), row))
        if kinds[0] == 'cables':
            if not isinstance(cable_blocks, dict):
                raise ValueError('a "cables" row needs "cable_blocks" in the data file')
            block = dict(row['cables'])
            if row.get('id'):
                block['id'] = row['id']
            rows.extend(cable_rows(block, cable_blocks, n_cols))
        else:
            rows.append(row)
    # first pass: row numbers, and the row of every database row that has an id
    ids, r, placed = {}, 1, []
    for row in rows:
        if 'blank' in row:
            r += max(1, int(row['blank']))
            continue
        if row.get('id'):
            if row['id'] in ids or row['id'] == 'r':
                raise ValueError('row id %r is used twice (or is "r")' % row['id'])
            ids[row['id']] = r
        placed.append((r, row))
        r += 1
    last = placed[-1][0] if placed else 0

    def sub(text, here):
        def one(m):
            key = m.group(1)
            if key == 'r':
                return str(here)
            if key not in ids:
                raise ValueError('row %d names {%s}, and no row has that id' % (here, key))
            return str(ids[key])
        return TOKEN.sub(one, str(text))

    ops, cells, fmt = [], {}, {}
    for r, row in placed:
        kind = [k for k in ROW_KINDS if k in row][0]
        op = {'r': r, 'kind': kind}
        if kind in ('title', 'section', 'note'):
            vals = [sub(row[kind], r)]
        elif kind == 'head':
            vals = [sub(v, r) for v in row['head']]
        elif kind == 'row':
            vals = [None if v in (None, '') else sub(v, r) for v in row['row']]
            op['bold'] = bool(row.get('bold'))
        else:
            vals = [None if v in (None, '') else sub(v, r) for v in row.get('cells', [])]
            op['criteria'] = sub(row['db'], r)
            op['sort'] = tuple(row.get('sort', (0, 0, 0)))
            op['sum'] = tuple(row.get('sum', (0, 0, 0)))
            cells[(r, 0)] = '=DATABASE(%s)' % op['criteria']
        if len(vals) > n_cols:
            raise ValueError('row %d has %d cells, the worksheet has %d columns' % (r, len(vals), n_cols))
        op['cells'] = vals
        for c, v in enumerate(vals, 1):
            if v not in (None, ''):
                cells[(r, c)] = v
        fmt[r] = FORMATS.get(kind, (7, bool(op.get('bold'))))
        ops.append(op)
    wrap = [int(c) for c in w.get('wrap', [])]
    bad = [c for c in wrap if c < 1 or c > n_cols]
    if bad:
        raise ValueError('"wrap" names columns %s, the worksheet has %d' % (bad, n_cols))
    return {'name': w['name'], 'key': w.get('key') or w['name'], 'sheet': w['sheet'], 'column': int(w.get('column', 1)),
            'widths': widths, 'wrap': wrap, 'ops': ops, 'cells': cells, 'fmt': fmt, 'n': last,
            'db': [op['r'] for op in ops if op['kind'] == 'db'], 'later': list(w.get('added_later', []))}


# The width estimate of pull_widths.py: a rough width of a text in points.
def char_w(ch):
    if ch == ' ':
        return 0.28
    if ch.isdigit():
        return 0.56
    if ch.isupper():
        return 0.70
    if ch in 'ijl.,:;\'|!':
        return 0.28
    if ch in 'mw':
        return 0.83
    if ch in '()[]-/':
        return 0.35
    return 0.54


def width_pt(text, size, bold, pad=6.0):
    return sum([char_w(c) for c in text]) * size * (1.08 if bold else 1.0) + pad


SLACK_PT = 2.0     # the estimate is rough: a point or two over is not called a risk


def clip_risks(row_values, fmt, widths, wrap):
    """Cells that look wider than their column: [(row, col, need pt, column pt)].
    row_values is [(row, [text per column])]. A text in column 1 with nothing to
    its right spills over the empty cells and is left out, as are wrapped and
    hidden columns. The rule of pull_widths.py."""
    out = []
    for r, vals in row_values:
        size, bold = fmt.get(r, (7, False))
        for c in range(1, len(widths) + 1):
            t = (vals[c - 1] if c - 1 < len(vals) else '') or ''
            t = str(t).strip()
            if not t or t.startswith('='):
                continue
            if c == 1 and not [v for v in vals[c:] if v not in (None, '') and str(v).strip()]:
                continue
            if c in wrap or not widths[c - 1]:
                continue
            need = width_pt(t, size, bold)
            if need > widths[c - 1] + SLACK_PT:
                out.append((r, c, round(need), widths[c - 1]))
    return out


# ---------------------------------------------------------------- the job
class Job(object):
    def __init__(self, ctx, cfg, data, step):
        self.ctx = ctx
        self.cfg = cfg
        self.step = step
        self.apply = ctx.apply
        self.warnings = 0
        self.FONT = cfg.get('font') or 'Arial'
        self.TEMPLATE = cfg['title_block_from']
        self.IMG_CLASS = cfg.get('image_class') or ''
        self.SHEETS = [(s['number'], s['title'], s.get('after') or '') for s in cfg['sheets']]
        pl = cfg['place']
        self.COL2, self.MAX_W, self.MAX_H = float(pl['second_column']), float(pl['max_w']), float(pl['max_h'])
        self.MAX_S, self.MIN_S = float(pl['max_scale']), float(pl['min_scale'])
        self.L0, self.B0, self.R0, self.T0 = draw.area(ORIENT)
        self.PLANS = [plan_ws(w, data.get('cable_blocks')) for w in data['worksheets']]
        self.DIFF = 0

    def log(self, *parts):
        text = ' '.join([str(p) for p in parts])
        if '!!' in text:
            self.warnings += 1
        self.ctx.log(*parts)

    def left_of(self, P):
        return self.L0 + (self.COL2 if P['column'] == 2 else 0.0)

    # ------------------------------------------------------------ reading what is there
    def read_ws(self, P):
        """The worksheet as it is now, with the rows other builders added later
        taken out, so its rows line up with the plan's. None if there is none."""
        ws = vs.GetObject(P['name'])
        if not ok(ws):
            return None
        nr, nc = vs.GetWSRowColumnCount(ws)
        raw, isdb = {}, {}
        for r in range(1, nr + 1):
            try:
                isdb[r] = bool(vs.IsWSDatabaseRow(ws, r))
            except Exception:
                isdb[r] = False
            for c in range(0 if isdb[r] else 1, nc + 1):
                try:
                    f = vs.GetWSCellFormulaN(ws, r, c)
                except Exception:
                    f = ''
                if f not in ('', None):
                    raw[(r, c)] = str(f)
        skip, found = {}, []
        for L in P['later']:
            for r in range(1, nr + 1):
                if raw.get((r, 1), '').startswith(L['starts']):
                    for k in range(int(L['rows'])):
                        skip[r + k] = L
                    found.append((L, r))
                    break
        rowmap, pr = {}, 0
        for r in range(1, nr + 1):
            if r in skip:
                continue
            pr += 1
            rowmap[pr] = r
        back = dict([(er, k) for k, er in rowmap.items()])
        cells = dict([((back[r], c), f) for (r, c), f in raw.items() if r not in skip])
        return {'ws': ws, 'nr': nr, 'nc': nc, 'rows': pr, 'cells': cells, 'rowmap': rowmap, 'later': found, 'isdb': isdb}

    def image_now(self, ws):
        """(sheet, scale, box in mm) of a worksheet's image, or None."""
        try:
            img = vs.GetWSImage(ws)
        except Exception:
            img = None
        if not ok(img):
            return None
        try:
            sc = round(vs.GetWSImageScaleF(img), 3)
        except Exception:
            sc = '?'
        return objects.lname(img), sc, objects.bb(img)

    def census(self, sheet):
        c = {}
        for o in objects.objs(sheet):
            key = '%d|%s' % (vs.GetTypeN(o), vs.GetClass(o))
            c[key] = c.get(key, 0) + 1
        return sum(c.values()), ', '.join(['%s %d' % (k, c[k]) for k in sorted(c)]) or 'none'

    def existing(self):
        """Dry: what is in the file now, against the plan."""
        for P in self.PLANS:
            now = self.read_ws(P)
            if now is None:
                self.log('existing: no worksheet', P['name'])
                continue
            img = self.image_now(now['ws'])
            self.log('existing:', P['name'], '%d x %d' % (now['nr'], now['nc']),
                     ('on %s scale %s box %s' % img) if img else 'no image on a sheet')
            for L, r in now['later']:
                self.log('   rows %d to %d are the %s section of %s. A rebuild here removes them: run %s after it'
                         % (r, r + int(L['rows']) - 1, L['starts'], L.get('builder', 'another builder'),
                            L.get('builder', 'that builder')))
            keys = sorted(set(now['cells']) | set(P['cells']))
            diff = [k for k in keys if now['cells'].get(k, '') != P['cells'].get(k, '')]
            self.DIFF += len(diff)
            if not diff and now['rows'] == P['n'] and now['nc'] == len(P['widths']):
                self.log('   cells: same as planned (%d cells, %d rows)' % (len(P['cells']), P['n']))
            else:
                self.log('   cells: %d differ from the plan (rows now %d, planned %d; columns now %d, planned %d)'
                         % (len(diff), now['rows'], P['n'], now['nc'], len(P['widths'])))
                for r, c in diff[:MAX_DIFF_LINES]:
                    self.log('      r%d c%d now %r planned %r' % (r, c, now['cells'].get((r, c), ''), P['cells'].get((r, c), '')))
                if len(diff) > MAX_DIFF_LINES:
                    self.log('      ... and %d more' % (len(diff) - MAX_DIFF_LINES))
            for r in P['db']:
                er = now['rowmap'].get(r)
                if er and now['cells'].get((r, 0)) == P['cells'][(r, 0)]:
                    try:
                        self.log('   db row', r, 'subrows', vs.GetWSSubrowCount(now['ws'], er), '(as the worksheet is now)')
                    except Exception:
                        self.log('   db row', r, 'subrow count failed')
        for num, title, after in self.SHEETS:
            if not ok(vs.GetObject(num)):
                self.log('existing: no sheet', num)
                continue
            n, what = self.census(num)
            self.log('existing: sheet', num, repr(vs.GetObjectVariableString(vs.GetObject(num), 159)),
                     '| objects (type|class count):', what)

    # ------------------------------------------------------------ 1. worksheets
    def op_line(self, op):
        if op['kind'] == 'db':
            body = ' | '.join(['=DATABASE(%s)' % op['criteria']] + [v or '' for v in op['cells']])
            tail = '  sort %s sum %s' % (list(op['sort']), list(op['sum']))
        else:
            body, tail = ' | '.join([v or '' for v in op['cells']]), ''
        return '   r%-2d %-7s %s%s' % (op['r'], op['kind'] + (' bold' if op.get('bold') else ''), body.rstrip(' |'), tail)

    def clip_plan(self, P):
        rows = [(op['r'], op['cells']) for op in P['ops'] if op['kind'] != 'db']
        return clip_risks(rows, P['fmt'], P['widths'], P['wrap'])

    def ws_would(self, P):
        there = ok(vs.GetObject(P['name']))
        self.log('would %s worksheet %s: %d rows x %d columns, widths %s, wrapped columns %s, database rows %s'
                 % ('delete and rebuild' if there else 'make', P['name'], P['n'], len(P['widths']), P['widths'],
                    P['wrap'] or 'none', P['db']))
        for op in P['ops']:
            self.log(self.op_line(op))
        for r, c, need, width in self.clip_plan(P):
            self.log('   may be cut off: r%d c%d needs about %d pt, the column is %s pt' % (r, c, need, width))
        self.later_line(P)

    def later_line(self, P):
        for L in P['later']:
            self.log('   %s: the %s section is not built here. Run %s next'
                     % (P['name'], L['starts'], L.get('builder', 'the builder that owns it')))

    def build_ws(self, P):
        ctx = self.ctx
        S = worksheets.Sheet(ctx, P['name'], P['n'], P['widths'], font_name=self.FONT)
        for op in P['ops']:
            while S.r < op['r']:
                S.blank()
            kind = op['kind']
            if kind == 'title':
                S.title(op['cells'][0])
            elif kind == 'section':
                S.section(op['cells'][0])
            elif kind == 'note':
                S.note(op['cells'][0])
            elif kind == 'head':
                S.head(op['cells'])
            elif kind == 'row':
                S.row(op['cells'], bold=op['bold'])
            else:
                S.db(op['criteria'], op['cells'], sort=op['sort'], summ=op['sum'])
        ws = S.finish()
        if P['wrap']:
            done = worksheets.wrap_columns(ctx, ws, P['wrap'])
            self.log(P['name'], 'wrapped columns', done)
        self.later_line(P)
        return ws

    # ------------------------------------------------------------ 2. sheets
    def order_ok(self, num, after):
        o = layers.sheet_order()
        return bool(after) and num in o and after in o and o.index(num) == o.index(after) + 1

    def sheets_would(self):
        has_tb = ok(vs.GetObject(self.TEMPLATE)) and bool(layers.title_blocks_on(self.TEMPLATE))
        for num, title, after in self.SHEETS:
            if ok(vs.GetObject(num)):
                n, what = self.census(num)
                self.log('would delete sheet %s with its %d objects and make it again: A4 landscape, title %r'
                         % (num, n, title))
            else:
                self.log('would make sheet %s: A4 landscape, title %r' % (num, title))
            if has_tb:
                self.log('   would copy the title block from', self.TEMPLATE, 'to', num)
            else:
                self.log('   !! no title block on', self.TEMPLATE, 'to copy to', num)
            if after:
                self.log('   would check that', num, 'sits straight after', after, 'and move it if not')

    def build_sheets(self):
        ctx = self.ctx
        size = draw.A4[ORIENT]
        for num, title, after in self.SHEETS:
            if ok(vs.GetObject(num)):
                n = len(objects.objs(num))
                layers.delete_sheet(ctx, num)
                self.log('sheet deleted', num, 'with', n, 'objects')
            layers.ensure_sheet(ctx, num, title, size)
            if ok(layers.title_block_copy(ctx, num, title, num, self.TEMPLATE)):
                self.log('title block copied to', num)
            else:
                self.log('!! NO title block on', self.TEMPLATE)
            if after and not self.order_ok(num, after):
                if not layers.move_after(ctx, num, after):
                    self.log('!!', num, 'is not straight after', after)
        # a title block's page number follows the sheet order: reset them now the order is final
        for num, title, after in self.SHEETS:
            for o in layers.title_blocks_on(num):
                vs.ResetObject(o)

    # ------------------------------------------------------------ 3. place
    def place_would(self):
        for P in self.PLANS:
            self.log('would put %s on %s: left %.1f top %.1f, to fit %.1f x %.1f mm, scale %s to %s%s'
                     % (P['name'], P['sheet'], self.left_of(P), self.T0, self.MAX_W, self.MAX_H, self.MIN_S, self.MAX_S,
                        (', class %s' % self.IMG_CLASS) if self.IMG_CLASS else ''))

    def place_all(self):
        ctx = self.ctx
        for P in self.PLANS:
            img = viewports.ws_to_sheet(ctx, P['name'], P['sheet'], self.left_of(P), self.T0, self.MAX_W, self.MAX_H,
                                        self.MAX_S, self.MIN_S)
            if ok(img) and self.IMG_CLASS:
                vs.SetClass(img, self.IMG_CLASS)
            if not ok(img):
                self.log('!!', P['name'], 'is not on', P['sheet'])

    # ------------------------------------------------------------ 4. cover note
    def cover_note(self):
        cn = self.cfg.get('cover_note')
        if not cn:
            return
        sheet = cn['sheet']
        anchor, have = None, False
        for o in objects.objs(sheet, objects.T_TEXT):
            t = vs.GetText(o)
            if t.startswith(cn['anchor']):
                anchor = o
            if t.startswith(cn['find']):
                have = True
        if have:
            self.log(sheet, 'note already there')
            return
        if not ok(anchor):
            self.log(sheet, 'anchor not found (%r): no cover note %s' % (cn['anchor'], 'added' if self.apply else 'would be added'))
            return
        if not self.apply:
            self.log(sheet, 'note would be added under %r:' % cn['anchor'], cn['text'])
            return
        (a, b), (c, d) = vs.GetBBox(anchor)
        vs.Layer(sheet)
        u = mm()
        draw.text(self.ctx, a / u, (b - float(cn.get('drop_in', 0.14)) * inch()) / u, cn['text'], cn.get('size', 7),
                  cls=vs.GetClass(anchor), font=self.FONT)
        self.log(sheet, 'note added')

    # ------------------------------------------------------------ 5. recalc
    def recalc(self):
        names = list(self.cfg.get('recalc') or [])
        there = [nm for nm in names if ok(vs.GetObject(nm))]
        if not self.apply:
            self.log('would recalculate', there)
            return
        for nm in there:
            vs.RecalculateWS(vs.GetObject(nm))
        self.log('recalculated', there)

    # ------------------------------------------------------------ the steps
    def step_build(self):
        ctx = self.ctx
        if self.apply:
            for P in self.PLANS:
                safe(ctx, P['key'], self.build_ws, P)
            for nm, fn in (('sheets', self.build_sheets), ('place', self.place_all), ('cover note', self.cover_note),
                           ('recalc', self.recalc)):
                safe(ctx, nm, fn)
            try:
                vs.NameClass(self.orig_class)
                if ok(vs.GetObject(self.SHEETS[0][0])):
                    vs.Layer(self.SHEETS[0][0])
            except Exception as ex:
                self.log('!! restore', repr(ex))
            self.log('APPLY done, errors', len(ctx.failures))
            return
        self.existing()
        self.log('APPLY WOULD, in this order:')
        for nm, fn in ([('ws', lambda P=P: self.ws_would(P)) for P in self.PLANS]
                       + [('sheets', self.sheets_would), ('place', self.place_would), ('cover note', self.cover_note),
                          ('recalc', self.recalc)]):
            try:
                fn()
            except Exception as ex:
                ctx.fail('step %s (dry): %s' % (nm, tbs(ex)[-1800:]))
        self.log('DRY, nothing changed')

    def step_place(self):
        ctx = self.ctx
        missing = [s for s, t, a in self.SHEETS if not ok(vs.GetObject(s))]
        if missing:
            self.log('!! no sheet', ', '.join(missing), '(build the pull lists first)')
            return
        for P in self.PLANS:
            ws = vs.GetObject(P['name'])
            img = self.image_now(ws) if ok(ws) else None
            self.log('existing:', P['name'], ('on %s scale %s box %s' % img) if img else
                     ('no image on a sheet' if ok(ws) else 'NO WORKSHEET'))
        if self.apply:
            safe(ctx, 'place', self.place_all)
            try:
                vs.NameClass(self.orig_class)
                vs.Layer(self.orig_layer)
            except Exception as ex:
                self.log('!! restore', repr(ex))
        else:
            self.place_would()
        self.log('PLACE %s, errors' % ('done' if self.apply else 'dry'), len(ctx.failures))

    def step_check(self):
        """pull_check.py: every value, every object on the sheets. Reads only, in dry and in apply."""
        risks = 0
        for P in self.PLANS:
            ws = vs.GetObject(P['name'])
            if not ok(ws):
                self.log('MISSING', P['name'])
                continue
            nr, nc = vs.GetWSRowColumnCount(ws)
            self.log('== %s %dx%d' % (P['name'], nr, nc))
            now = self.read_ws(P)
            back = dict([(er, pr) for pr, er in now['rowmap'].items()])
            try:
                widths = [vs.GetWSColumnWidth(ws, c) for c in range(1, nc + 1)]
            except Exception:
                widths = []
            rows, fmt = [], {}
            for r in range(1, nr + 1):
                fmt[r] = P['fmt'].get(back.get(r), (7, False))
                if now['isdb'].get(r):
                    for s in range(1, vs.GetWSSubrowCount(ws, r) + 1):
                        vals = [str(vs.GetWSSubrowCellString(ws, r, c, s)).strip() for c in range(1, nc + 1)]
                        self.log('  db ' + ' | '.join(vals))
                        rows.append((r, vals))
                else:
                    vals = [str(vs.GetWSCellStringN(ws, r, c)).strip() for c in range(1, nc + 1)]
                    if [v for v in vals if v]:
                        self.log('  ' + ' | '.join(vals))
                        rows.append((r, vals))
            if widths:
                self.log('  widths', widths)
                worst = {}
                for r, c, need, width in clip_risks(rows, fmt, widths, P['wrap']):
                    worst[(r, c)] = (max(need, worst.get((r, c), (0, 0))[0]), width)      # one line per cell, not per subrow
                for (r, c), (need, width) in sorted(worst.items()):
                    risks += 1
                    self.log('  may be cut off: r%d c%d needs about %d pt, the column is %s pt' % (r, c, need, width))
        for num, title, after in self.SHEETS:
            if not ok(vs.GetObject(num)):
                self.log('MISSING sheet', num)
                continue
            self.log('== sheet %s' % num)
            for o in objects.objs(num):
                self.log('  type %d class %s bbox mm %s' % (vs.GetTypeN(o), vs.GetClass(o), objects.bb(o)))
        self.log('CHECK done, nothing changed. Cells that may be cut off:', risks)

    def run(self):
        ctx = self.ctx
        self.orig_layer = vs.GetLName(vs.ActLayer())
        self.orig_class = vs.ActiveClass()
        self.log('start', ctx.mode if self.step == 'build' else '%s %s' % (ctx.mode, self.step), time.strftime('%H:%M:%S'),
                 'doc', ctx.document, 'layer', self.orig_layer)
        self.log('plan:', len(self.PLANS), 'worksheets', [(P['name'], P['n']) for P in self.PLANS], 'on sheets',
                 [s[0] for s in self.SHEETS])
        if self.step == 'place':
            self.step_place()
        elif self.step == 'check':
            self.step_check()
        else:
            self.step_build()
        if self.warnings:
            self.ctx.log('PROBLEMS', self.warnings, '(lines with !!)')
        self.log('end', time.strftime('%H:%M:%S'))
        if ctx.failures:
            return None
        word = 'applied' if self.apply else 'dry'
        if self.step == 'place':
            return 'PULL LISTS place %s, problems %d' % (word, self.warnings)
        if self.step == 'check':
            return 'PULL LISTS check, nothing changed, problems %d' % self.warnings
        rows = sum([P['n'] for P in self.PLANS])
        if self.apply:
            return 'PULL LISTS applied: %d worksheets, %d rows, %d sheets, problems %d' % (
                len(self.PLANS), rows, len(self.SHEETS), self.warnings)
        return 'PULL LISTS dry: %d worksheets, %d rows, %d sheets, cells that differ from the file now %d, problems %d' % (
            len(self.PLANS), rows, len(self.SHEETS), self.DIFF, self.warnings)


def read_data(ctx, name):
    path = ctx.data_file(name)
    f = open(path, encoding='utf-8')
    try:
        return json.loads(f.read())
    finally:
        f.close()


def check_data(cfg, data):
    """Problems in the settings and the data file, as plain lines. [] when they hold together."""
    bad = []
    sheets = cfg.get('sheets')
    if not isinstance(sheets, list) or not sheets:
        return ['"sheets" must be a list of {number, title, after}']
    for s in sheets:
        if not isinstance(s, dict) or not s.get('number') or not s.get('title'):
            bad.append('a sheet needs "number" and "title": %r' % (s,))
    numbers = [s.get('number') for s in sheets if isinstance(s, dict)]
    if not isinstance(data, dict) or not isinstance(data.get('worksheets'), list) or not data['worksheets']:
        return bad + ['the data file needs a "worksheets" list']
    cb = data.get('cable_blocks')
    if cb is not None:
        for key in ('lengths_ft', 'head.run', 'head.pcs', 'head.feet', 'head.pulled', 'total', 'mark'):
            if not dig(cb, key)[0]:
                bad.append('cable_blocks.%s is missing' % key)
    cb_ok = not bad
    seen, slots = [], []
    for i, w in enumerate(data['worksheets'], 1):
        n0 = len(bad)
        if not isinstance(w, dict):
            bad.append('worksheet %d is not an object' % i)
            continue
        label = w.get('name') or 'worksheet %d' % i
        for key in ('name', 'sheet', 'widths', 'rows'):
            if not w.get(key):
                bad.append('%s: "%s" is missing' % (label, key))
        if w.get('name') in seen:
            bad.append('%s: named twice' % label)
        seen.append(w.get('name'))
        if w.get('sheet') and w['sheet'] not in numbers:
            bad.append('%s: sheet %r is not in "sheets"' % (label, w['sheet']))
        if w.get('column', 1) not in (1, 2):
            bad.append('%s: "column" must be 1 or 2' % label)
        slot = (w.get('sheet'), w.get('column', 1))
        if slot in slots:
            bad.append('%s: %s column %s already holds another table' % (label, slot[0], slot[1]))
        slots.append(slot)
        for L in w.get('added_later', []) or []:
            if not isinstance(L, dict) or not L.get('starts') or not L.get('rows'):
                bad.append('%s: an "added_later" entry needs "starts" and "rows"' % label)
        if len(bad) > n0 or not isinstance(w.get('rows'), list):
            continue
        if not cb_ok and [x for x in w['rows'] if isinstance(x, dict) and 'cables' in x]:
            continue        # its cable blocks cannot be planned until cable_blocks is whole
        try:
            plan_ws(w, cb)
        except Exception as ex:
            bad.append('%s: %s' % (label, ex if isinstance(ex, ValueError) else tbs(ex)))
    return bad


def run(ctx):
    show = ctx.show if isinstance(ctx.show, dict) else {}
    cfg = show.get('pull_lists')
    if not isinstance(cfg, dict):
        ctx.fail('show.json has no "pull_lists" settings. Nothing done.')
        return None
    missing = [p for p in REQUIRED if not dig(cfg, p)[0] or dig(cfg, p)[1] in ('', None)]
    cn = cfg.get('cover_note')
    if cn:
        missing += ['cover_note.' + k for k in ('sheet', 'anchor', 'find', 'text') if not (isinstance(cn, dict) and cn.get(k))]
    if missing:
        ctx.fail('show.json "pull_lists" is missing: %s. Nothing done.' % ', '.join(missing))
        return None
    args = ctx.args if isinstance(ctx.args, dict) else {}
    step = args.get('step', 'build')
    if step not in STEPS:
        ctx.fail('pull lists: unknown step %r. Use one of %s. Nothing done.' % (step, ', '.join(STEPS)))
        return None
    try:
        data = read_data(ctx, cfg['data'])
    except Exception as ex:
        ctx.fail('pull lists: the data file %r could not be read: %r. Nothing done.' % (cfg['data'], ex))
        return None
    bad = check_data(cfg, data)
    if bad:
        ctx.fail('pull lists: the settings do not hold together: %s. Nothing done.' % '; '.join(bad))
        return None
    try:
        job = Job(ctx, cfg, data, step)
    except Exception as ex:
        ctx.fail('pull lists: the settings could not be read: %s' % tbs(ex))
        return None
    return job.run()
