# builders/oneline.py
# Power one-line: a diagram drawn from the model, on its own design layer,
# shown on its own sheet (PWR-3). Port of oneline.py. Every show value is in
# show.json "oneline".
#
# What it does, in this order (step "build", the default; the old MODE 'apply'):
#   reads   every DistributorObject (ID, Name, class), every CableObject (start,
#           end, symbol name, parts), the circuits on the Lighting Devices
#           (count, watts, tails, positions) and the "Video Power Box" records.
#           Reads only.
#   plans   the trunk (generator and distros, in feed order), one block per
#           distro with one row per output cable, the thru chain of each row
#           (lunch box to lunch box), the load text of each row, the feeders
#           between the trunk boxes, the note line, and the crop that holds it.
#   1 setup  its three classes, its design layer at its scale, then it clears
#            that layer
#   2 draw   boxes, cables and labels on its design layer
#   3 page   if its sheet or the sheet's viewport is missing it makes them:
#            sheet, title block, viewport, sheet moved to sit after its neighbour
#   4 vp     the viewport shows only its layer and its classes, is cropped to
#            the drawing and put at the top left of the page; then its layer
#            is hidden in every viewport on other sheets
#
# Other step, chosen with args (current.json "args": {"step": "labels"}; the
# old MODE 'labels'):
#   "labels"  the Drawing Label on the sheet's viewport. On a NEW sheet press
#             it TWICE in apply: a new label has no size until the run that
#             made it ends. When the label is already there, once.
#
# dry changes nothing in the drawing: no layer switch, no class, no object.
# It reads, plans, and logs the same lines as the old oneline_apply_log.txt
# ("distributors 26 cables 25 ...", "trunk order [...]", "... rows to y ...
# extent mm (...)", "PWR-3 vp rect [...]"), one "would draw" line for every
# row of the diagram, and one "would ..." line for everything else apply does.
# The old script wrote no json file, so this writes no plan file.
#
# Re-run: safe, and it rebuilds. What apply clears first:
#   - EVERY object on its design layer ("layer"), whoever drew it
#   It does not delete its sheet. If the sheet and its viewport are there it
#   keeps both and only sets the viewport again: layer and class visibility,
#   scale, crop and position. It never makes a second viewport or sheet.
#   It does not touch the old ConnectCAD drawing ("untouched_layer").
#
# Later passes it wipes or makes stale. Run these again after an apply:
#   - anything typed or drawn by hand on its design layer: gone
#   - the Drawing Label: kept, but it sits where the old crop was. If the
#     log says the crop changed (rows added or removed), run step "labels"
#   - check markers (builders/marks.py): the box round the viewport on its
#     sheet is measured from the crop. If the crop changed, run marks again
#   - notes under the viewport on its sheet (the two audio lines of
#     exc_audio_power.py in rev2) are not moved. If the one-line grew, look
#   - its layer is hidden again in every viewport on other sheets, and every
#     other design layer is hidden in its own viewport
#   - when the sheet had to be made: page numbers move. The drawing index
#     and the other title blocks need a later run (event_text recalculates
#     the index), then marks, then step "labels" twice
#
# Depends on earlier builders:
#   - video_power: it reads the "Video Power Box" records that video_power
#     writes on the lunch boxes (Fed From, Leg, Amps). Without them the video
#     rows show the box name only and no leg or amps. Run video_power first.
#   - event_text: nothing. No event name or date is drawn.
#
# It leaves the view on the layer it started on and the active class as it
# found it, as the old script did.
#
# Settings: show.json "oneline". Also read from the show:
# "title_block.template_sheet" (the title block for a new sheet, unless
# "sheet.title_block_from" is set), and from "video_power": "records.box"
# (the record it reads), "power.whip_amps" (the 100 in "A of 100") and
# "sheet.label_style" (the Drawing Label style). Each of those three can be
# set here instead: "video_box_record", "whip_amps", "sheet.label_style". Keys:
#   layer, layer_scale   its design layer and that layer's scale (48 = 1:48)
#   untouched_layer      the old ConnectCAD one-line. Never changed. It is only
#                        counted for the log, and "layer" may not be this layer
#   classes              boxes, cable, labels (its own three)
#   trunk                classes [...] of the distributors drawn as the trunk,
#                        generator_class (drawn as the source, at the left)
#   sheet                number, title, after, viewport_title, view_like_sheet
#                        (a new viewport copies visibility and view from the
#                        first viewport on that sheet), label_space (mm kept
#                        free under the crop for the Drawing Label)
#   cables               kinds [{name, symbol_has [...], label, line, fill,
#                        weight, video_whip}] first match on the cable's symbol
#                        name wins; other {label, line, fill, weight};
#                        trunk {line, weight}; thru_weight
#   colours              trunk_fill, note, warning
#   layout               sheet mm: row, block_gap, min_rows, x_gen, gen_box
#                        [w, h], x_trunk [l, r], x_out [l, r], x_chain,
#                        chain_box_w, chain_pitch, load_gap, thru_x [...],
#                        name_wrap, name_lines, extent {left, right, top,
#                        bottom_pad}
#   wording              output, whip, thru, gen_feeder, cam_thru, no_outputs,
#                        video_load, video_box, circuit_load, tails, note,
#                        not_connected. Texts hold {names}, see WORDS below.
# Text sizes and the small offsets inside a box are the diagram's own and
# stay in this file.
import re
import time
import vs
from vwa.base import ok, mm, c16, tbs, safe, dig, natkey, BLACK
from vwa import draw, layers, viewports, labels, objects, cables

STEPS = ('build', 'labels')
DISTR = 'DistributorObject'
CABLE = 'CableObject'
DEVICE = 'Lighting Device'
EQUIP = 'EntEquipUniversal'
NO_CABLE = {'sym': '', 'parts': ''}
REQUIRED = (
    'layer', 'layer_scale', 'classes.boxes', 'classes.cable', 'classes.labels', 'trunk.classes',
    'trunk.generator_class', 'sheet.number', 'sheet.title', 'sheet.after', 'sheet.viewport_title',
    'sheet.label_space', 'cables.kinds', 'cables.other.label', 'cables.other.line', 'cables.other.fill',
    'cables.other.weight', 'cables.trunk.line', 'cables.trunk.weight', 'cables.thru_weight',
    'colours.trunk_fill', 'colours.note', 'colours.warning',
    'layout.row', 'layout.block_gap', 'layout.min_rows', 'layout.x_gen', 'layout.gen_box', 'layout.x_trunk',
    'layout.x_out', 'layout.x_chain', 'layout.chain_box_w', 'layout.chain_pitch', 'layout.load_gap',
    'layout.thru_x', 'layout.name_wrap', 'layout.name_lines', 'layout.extent.left', 'layout.extent.right',
    'layout.extent.top', 'layout.extent.bottom_pad',
    'wording.output', 'wording.whip', 'wording.thru', 'wording.gen_feeder', 'wording.cam_thru',
    'wording.no_outputs', 'wording.video_load', 'wording.video_box', 'wording.circuit_load', 'wording.tails',
    'wording.note', 'wording.not_connected',
)
# The {names} each wording text can hold:
#   output         {kind} the kind's label, {parts} the pieces to pull ("50 + 10 ft")
#   whip           {fed} the box record's Fed From, {parts}
#   thru           {parts}
#   gen_feeder, cam_thru   {parts}
#   video_load     {leg}, {amps} of the whole chain, {whip_amps}, {boxes}
#   video_box      {box}, {amps}
#   circuit_load   {units}, {kw}, {tails}, {positions}
#   tails          {list} ("1-3, 5")
#   not_connected  {ids}


def tails_txt(ts, wording):
    """The tail numbers of a circuit as runs: {'1', '2', '3', '5'} gives 'tails 1-3, 5'."""
    v = sorted([int(t) for t in ts if t.isdigit()])
    if not v:
        return ''
    runs, a, b = [], v[0], v[0]
    for x in v[1:]:
        if x == b + 1:
            b = x
        else:
            runs.append((a, b))
            a = b = x
    runs.append((a, b))
    return wording.format(list=', '.join([str(a) if a == b else '%d-%d' % (a, b) for a, b in runs]))


def wrap(text, width, most):
    """Words of a name on lines of at most `width` characters, `most` lines kept."""
    lines, cur = [], ''
    for w in text.split():
        if len(cur) + len(w) + 1 > width and cur:
            lines.append(cur)
            cur = w
        else:
            cur = (cur + ' ' + w).strip()
    if cur:
        lines.append(cur)
    return lines[:most]


class Job(object):
    def __init__(self, ctx, cfg, step, extra):
        self.ctx = ctx
        self.cfg = cfg
        self.step = step
        self.apply = ctx.apply
        self.would = '' if ctx.apply else 'would '
        self.warnings = 0
        self.LAY = cfg['layer']
        self.S = float(cfg['layer_scale'])
        self.OLD = cfg.get('untouched_layer') or ''
        cl = cfg['classes']
        self.C_BOX, self.C_LINE, self.C_LBL = cl['boxes'], cl['cable'], cl['labels']
        self.MYCLS = [self.C_BOX, self.C_LINE, self.C_LBL]
        self.TRUNK = tuple(cfg['trunk']['classes'])
        self.GEN_CLS = cfg['trunk']['generator_class']
        sh = cfg['sheet']
        self.SHEET, self.TITLE, self.AFTER, self.VPTTL = sh['number'], sh['title'], sh['after'], sh['viewport_title']
        self.STYLE, self.REC, self.WHIP_AMPS = extra['label_style'], extra['record'], extra['whip_amps']
        self.TEMPLATE = extra['template']
        ck = cfg['cables']
        self.KINDS = [self._kind(k, ck['other']) for k in ck['kinds']]
        self.OTHER = self._kind(dict(ck['other'], name='Other', symbol_has=[]), ck['other'])
        self.TRUNK_LINE = c16(*ck['trunk']['line'])
        self.TRUNK_LW = int(ck['trunk']['weight'])
        self.THRU_LW = int(ck['thru_weight'])
        col = cfg['colours']
        self.TRUNK_FILL, self.GREY, self.RED = c16(*col['trunk_fill']), c16(*col['note']), c16(*col['warning'])
        self.L0, self.B0, self.R0, self.T0 = draw.area('L')
        self.D, self.CAB, self.LOADS, self.VBOX = {}, [], {}, {}
        self.OPS, self.EXT, self.ROWS = [], None, []

    @staticmethod
    def _kind(k, other):
        return {'name': k['name'], 'has': [str(w).lower() for w in k.get('symbol_has', [])],
                'label': k.get('label', ''), 'line': c16(*k.get('line', other['line'])),
                'fill': c16(*k.get('fill', other['fill'])), 'weight': int(k.get('weight', other['weight'])),
                'whip': bool(k.get('video_whip'))}

    # ------------------------------------------------------------ small things
    def log(self, *parts):
        text = ' '.join([str(p) for p in parts])
        if '!!' in text:
            self.warnings += 1
        self.ctx.log(*parts)

    def word(self, key, **names):
        text = self.cfg['wording'][key]
        try:
            return str(text).format(**names)
        except Exception as ex:
            self.log('!! wording.%s has a {name} this builder does not know:' % key, repr(text), repr(ex))
            return str(text)

    def kind(self, sym):
        """The cable kind for a symbol name: the first kind one of whose words is in it."""
        s = str(sym).lower()
        for k in self.KINDS:
            if [w for w in k['has'] if w in s]:
                return k
        return self.OTHER

    def vp_on_sheet(self):
        return objects.viewports_on(self.SHEET) if ok(vs.GetObject(self.SHEET)) else []

    # ------------------------------------------------------------ read the model
    def read_model(self):
        """False (after ctx.fail) when the model holds nothing to draw."""
        D, CAB, LOADS, VBOX = self.D, self.CAB, self.LOADS, self.VBOX
        twice = []

        def cd(h):
            i = vs.GetRField(h, DISTR, 'ID')
            if i in D:
                twice.append(i)
            D[i] = {'name': vs.GetRField(h, DISTR, 'Name'), 'cls': vs.GetClass(h)}
        vs.ForEachObject(cd, "(PON='%s')" % DISTR)

        def cc(h):
            CAB.append({'a': vs.GetRField(h, CABLE, 'StartObjectName'), 'b': vs.GetRField(h, CABLE, 'EndObjectName'),
                        'sym': vs.GetRField(h, EQUIP, 'Symbol Name'), 'parts': vs.GetRField(h, CABLE, 'UsedPartsOrdered')})
        vs.ForEachObject(cc, "(PON='%s')" % CABLE)

        def cl(h):
            cn = vs.GetRField(h, DEVICE, 'Circuit Name')
            if not cn:
                return
            e = LOADS.setdefault(cn, {'n': 0, 'w': 0.0, 'tails': set(), 'pos': {}})
            e['n'] += 1
            try:
                e['w'] += float(''.join([ch for ch in vs.GetRField(h, DEVICE, 'Wattage') if ch in '0123456789.']) or 0)
            except Exception:
                pass
            e['tails'].add(vs.GetRField(h, DEVICE, 'Circuit Number'))
            p = vs.GetRField(h, DEVICE, 'Position')
            e['pos'][p] = e['pos'].get(p, 0) + 1
        vs.ForEachObject(cl, "(PON='%s')" % DEVICE)

        def cv(h):
            g = lambda f: vs.GetRField(h, self.REC, f)
            VBOX[g('Box')] = {'fed': g('Fed From'), 'leg': g('Leg'), 'cab': g('Cab'), 'amps': g('Amps'),
                              'watts': g('Watts')}
        vs.ForEachObject(cv, "(R IN ['%s'])" % self.REC)
        self.log('distributors', len(D), 'cables', len(CAB), 'circuits', len(LOADS), 'video boxes', len(VBOX))
        if twice:
            self.log('!! more than one distributor has the ID', sorted(set(twice), key=natkey),
                     '(only one of each is drawn)')
        if not D:
            self.ctx.fail('one-line: no distributors (%s) in the drawing. Nothing done.' % DISTR)
            return False
        if not [i for i in D if D[i]['cls'] in self.TRUNK]:
            self.log('!! no distributor is in the trunk classes', list(self.TRUNK),
                     '(classes in the file: %s). Nothing but the note line would be drawn.'
                     % sorted(set([d['cls'] for d in D.values()])))
        if not VBOX:
            self.log('note: no', repr(self.REC), 'records. Video rows show no leg or amps. Run video_power first.')
        return True

    # ------------------------------------------------------------ the plan (sheet mm, no vs calls)
    def plan(self):
        D, VBOX, LOADS, L = self.D, self.VBOX, self.LOADS, self.cfg['layout']
        ops = self.OPS

        def box(x1, y1, x2, y2, fill, lw=10, pen=BLACK):
            ops.append(('rect', x1, y1, x2, y2, fill, lw, pen))

        def wire(pts, color, lw):
            ops.append(('poly', pts, color, lw))

        def txt(x, y, s, size, bold=False, just=1, va=3, pen=BLACK):
            ops.append(('text', x, y, s, size, bold, just, va, pen))

        kids, parent, cab = {}, {}, {}
        for c in self.CAB:
            kids.setdefault(c['a'], []).append(c['b'])
            parent[c['b']] = c['a']
            cab[(c['a'], c['b'])] = c
        trunk = [i for i in D if D[i]['cls'] in self.TRUNK]
        roots = [i for i in trunk if i not in parent]
        order = []

        def walk(i):
            if i in order:          # a loop of feeders: the old script would not have come back
                return
            order.append(i)
            for k in sorted([k for k in kids.get(i, []) if k in trunk], key=natkey):
                walk(k)
        for r in sorted(roots, key=natkey):
            walk(r)
        for i in sorted(trunk, key=natkey):
            if i not in order:
                order.append(i)
        self.ORDER = order
        self.log('trunk order', order)

        def whip_no(b):
            m = re.search(r'(\d+)', VBOX.get(b, {}).get('fed', ''))
            return int(m.group(1)) if m else 999

        ROW, GAP = float(L['row']), float(L['block_gap'])
        XG = float(L['x_gen'])
        GW, GH = [float(v) for v in L['gen_box']]
        XT1, XT2 = [float(v) for v in L['x_trunk']]
        XO1, XO2 = [float(v) for v in L['x_out']]
        XC1, CW, CP = float(L['x_chain']), float(L['chain_box_w']), float(L['chain_pitch'])
        LG = float(L['load_gap'])
        y = 0.0
        tb = {}          # trunk boxes: id -> (top, bottom)
        used = set(order)
        for t in order:
            outs = [k for k in kids.get(t, []) if k not in trunk]
            if D[t]['cls'] == self.GEN_CLS:
                continue
            if outs and all([k in VBOX for k in outs]):
                outs.sort(key=lambda k: (whip_no(k), natkey(k)))
            else:
                outs.sort(key=natkey)
            n = max(len(outs), int(L['min_rows']))
            top, bot = y, y - n * ROW
            tb[t] = (top, bot)
            box(XT1, top - 0.6, XT2, bot + 0.6, self.TRUNK_FILL, 14)
            txt((XT1 + XT2) / 2, (top + bot) / 2 + 2.6, t, 9, True, 2, 3)
            for k, s in enumerate(wrap(D[t]['name'], int(L['name_wrap']), int(L['name_lines']))):
                txt((XT1 + XT2) / 2, (top + bot) / 2 - 1.4 - k * 2.6, s, 6, False, 2, 3)
            self.ROWS.append('block %s | %s | outputs %d' % (t, D[t]['name'], len(outs)))
            for r, o in enumerate(outs):
                used.add(o)
                yc = top - (r + 0.5) * ROW
                c = cab.get((t, o), NO_CABLE)
                kd = self.kind(c['sym'])
                wire([(XT2, yc), (XO1, yc)], kd['line'], kd['weight'])
                lab = cables.parts_txt(c['parts'])
                fed = VBOX.get(o, {}).get('fed', '')
                if kd['whip']:
                    if fed:
                        lab = self.word('whip', fed=fed, parts=lab)
                else:
                    lab = self.word('output', kind=kd['label'], parts=lab)
                txt((XT2 + XO1) / 2, yc + 0.5, lab, 5.5, False, 2, 5, kd['line'])
                box(XO1, yc + 2.6, XO2, yc - 2.6, kd['fill'])
                txt((XO1 + XO2) / 2, yc, o, 7, True, 2, 3)
                # chain (thru boxes)
                chain, cur_id, xa = [o], o, XO2
                xc1 = XC1
                said = '%s > %s | %s' % (t, o, lab)
                while True:
                    nxt = [k for k in kids.get(cur_id, []) if k not in trunk]
                    if not nxt:
                        break
                    k = sorted(nxt, key=natkey)[0]
                    if k in chain:
                        self.log('!! the cables from', o, 'come back to', k, '. The chain is cut there.')
                        break
                    used.add(k)
                    c2 = cab.get((cur_id, k), NO_CABLE)
                    k2 = self.kind(c2['sym'])
                    wire([(xa, yc), (xc1, yc)], k2['line'], self.THRU_LW)
                    thru = self.word('thru', parts=cables.parts_txt(c2['parts']))
                    txt((xa + xc1) / 2, yc + 0.5, thru, 5, False, 2, 5, k2['line'])
                    box(xc1, yc + 2.6, xc1 + CW, yc - 2.6, k2['fill'])
                    txt(xc1 + CW / 2, yc, k, 7, True, 2, 3)
                    chain.append(k)
                    said += ' > %s | %s' % (k, thru)
                    cur_id, xa, xc1 = k, xc1 + CW, xc1 + CP
                xl = xa + LG
                if o in VBOX:
                    tot = 0.0
                    bits = []
                    for b in chain:
                        v = VBOX.get(b)
                        if v:
                            try:
                                a = float(v['amps'])
                            except Exception:
                                a = 0.0
                            tot += a
                            bits.append(self.word('video_box', box=b, amps='%.0f' % a))
                    load = self.word('video_load', leg=VBOX[o]['leg'], amps='%.0f' % tot,
                                     whip_amps='%g' % float(self.WHIP_AMPS), boxes=', '.join(bits))
                    txt(xl, yc, load, 5.5, False, 1, 3)
                elif o in LOADS:
                    e = LOADS[o]
                    pos = ', '.join([p for p, _ in sorted(e['pos'].items(), key=lambda kv: -kv[1])[:3]])
                    load = self.word('circuit_load', units=e['n'], kw='%.1f' % (e['w'] / 1000.0),
                                     tails=tails_txt(e['tails'], self.cfg['wording']['tails']), positions=pos)
                    txt(xl, yc, load, 5.5, False, 1, 3)
                else:
                    load = D.get(o, {}).get('name', '')
                    txt(xl, yc, load, 5.5, False, 1, 3, self.GREY)
                self.ROWS.append('row %s | %s' % (said, load))
            if not outs:
                txt(XT2 + LG, (top + bot) / 2, self.word('no_outputs'), 5.5, False, 1, 3, self.GREY)
            y = bot - GAP
        # trunk feeders
        gens = [t for t in order if D[t]['cls'] == self.GEN_CLS]
        thru_x = [float(v) for v in L['thru_x']]
        for t in order:
            p = parent.get(t)
            if p is None or t not in tb:
                continue
            parts = cables.parts_txt(cab.get((p, t), NO_CABLE)['parts'])
            top, bot = tb[t]
            if p in gens:
                yc = (top + bot) / 2
                lab = self.word('gen_feeder', parts=parts)
                box(XG, yc + GH / 2, XG + GW, yc - GH / 2, self.TRUNK_FILL, 14)
                txt(XG + GW / 2, yc + 2.0, p, 9, True, 2, 3)
                txt(XG + GW / 2, yc - 2.2, D[p]['name'], 5.5, False, 2, 3)
                wire([(XG + GW, yc), (XT1, yc)], self.TRUNK_LINE, self.TRUNK_LW)
                txt((XG + GW + XT1) / 2, yc + 0.6, lab, 5.5, False, 2, 5)
                self.ROWS.append('feeder %s (%s) > %s | %s' % (p, D[p]['name'], t, lab.replace('\r', ' / ')))
            elif p in tb:
                ptop, pbot = tb[p]
                lab = self.word('cam_thru', parts=parts)
                x = XT1 + thru_x[order.index(t) % len(thru_x)]
                wire([(x, pbot + 0.6), (x, top - 0.6)], self.TRUNK_LINE, self.TRUNK_LW)
                txt(x + 1.5, (pbot + top) / 2, lab, 5.5, False, 1, 3)
                self.ROWS.append('feeder %s > %s | %s' % (p, t, lab))
        missing = [i for i in D if i not in used]
        yb = y + 1.0
        note = self.word('note')
        txt(XG, yb, note, 5.5, False, 1, 1, self.GREY)
        self.ROWS.append('note | %s' % note)
        if missing:
            line = self.word('not_connected', ids=', '.join(sorted(missing, key=natkey)))
            txt(XG, yb - 3.0, line, 5.5, True, 1, 1, self.RED)
            self.ROWS.append('note | %s' % line)
            yb -= 3.0
        e = L['extent']
        self.EXT = (float(e['left']), round(yb - float(e['bottom_pad']), 3), float(e['right']), float(e['top']))
        self.Y_END, self.MISSING = y, missing

    def counts(self):
        cls = {'rect': (3, self.C_BOX), 'poly': (5, self.C_LINE), 'text': (10, self.C_LBL)}
        c = {}
        for op in self.OPS:
            key = '%d|%s' % cls[op[0]]
            c[key] = c.get(key, 0) + 1
        return c

    def vp_plan(self):
        """(scale, world rectangle in mm, the crop's rectangle on the sheet) for the planned drawing."""
        x1, y1, x2, y2 = self.EXT
        S = self.S
        world = (x1 * S, y1 * S, x2 * S, y2 * S)
        sc = S
        room_h = self.T0 - self.B0 - float(self.cfg['sheet']['label_space'])
        room_w = self.R0 - self.L0
        if (y2 - y1) > room_h or (x2 - x1) > room_w:
            sc = round(S * max((y2 - y1) / room_h, (x2 - x1) / room_w), 3)
        w, h = (world[2] - world[0]) / sc, (world[3] - world[1]) / sc
        return sc, world, (self.L0, self.T0 - h, self.L0 + w, self.T0)

    # ------------------------------------------------------------ 1. setup
    def setup(self):
        ctx = self.ctx
        have = layers.classes()
        new = [c for c in self.MYCLS if c not in have]
        if self.apply:
            for c in self.MYCLS:
                vs.NameClass(c)
            vs.NameClass(self.orig_class)
        self.log(self.would + 'make classes', new)
        lay = vs.GetObject(self.LAY)
        if not ok(lay):
            if self.apply:
                lay = vs.CreateLayer(self.LAY, 1)
            self.log('layer ' + ('created' if self.apply else 'would be created'), self.LAY)
        if self.apply:
            try:
                vs.SetLScale(lay, self.S)
            except Exception as ex:
                self.log('SetLScale failed', tbs(ex))
            self.log('cleared', layers.clear_layer(ctx, self.LAY), 'objects on', self.LAY)
        else:
            self.log('would clear', len(objects.objs(self.LAY)) if ok(lay) else 0, 'objects on', self.LAY)

    # ------------------------------------------------------------ 2. draw
    def draw_all(self):
        ctx = self.ctx
        for line in self.ROWS:
            self.log(('' if self.apply else 'would draw ') + line)
        if self.apply:
            vs.Layer(self.LAY)
            u = self.S * mm()           # sheet mm on a layer at 1:S
            for op in self.OPS:
                if op[0] == 'rect':
                    _, x1, y1, x2, y2, fill, lw, pen = op
                    draw.rect(ctx, x1, y1, x2, y2, cls=self.C_BOX, pen=pen, lw=lw, fill=fill, unit=u)
                elif op[0] == 'poly':
                    _, pts, color, lw = op
                    draw.poly(ctx, pts, cls=self.C_LINE, pen=color, lw=lw, unit=u)
                else:
                    _, x, y, s, size, bold, just, va, pen = op
                    draw.text(ctx, x, y, s, size, bold, just, va, cls=self.C_LBL, pen=pen, unit=u)
        c = self.counts()
        self.log('one-line objects (type|class count):', ', '.join(['%s %d' % (k, c[k]) for k in sorted(c)]))
        self.log('drawn' if self.apply else 'would be drawn', 'rows to y', round(self.Y_END, 1),
                 'missing', self.MISSING, 'extent mm', self.EXT)

    # ------------------------------------------------------------ 3. the sheet and its viewport
    def page(self):
        """Make the sheet and its viewport if they are not there."""
        ctx, SHEET = self.ctx, self.SHEET
        lay = vs.GetObject(SHEET)
        if ok(lay) and self.vp_on_sheet():
            self.log('sheet', SHEET, 'and its viewport exist')
            return
        like = self.cfg['sheet'].get('view_like_sheet')
        src = objects.viewports_on(like) if like and ok(vs.GetObject(like)) else []
        have_tb = bool(self.TEMPLATE and ok(vs.GetObject(self.TEMPLATE)) and layers.title_blocks_on(self.TEMPLATE))
        made = not ok(lay)
        if not self.apply:
            if made:
                self.log('would create sheet', SHEET, repr(self.TITLE), 'A4 landscape')
                if have_tb:
                    self.log('would copy the title block from', self.TEMPLATE)
                else:
                    self.log('!! no title block to copy on', self.TEMPLATE)
            self.log('would create the viewport', repr(self.VPTTL), 'on', SHEET)
            if src:
                self.log('would copy its layer and class visibility and its view from the viewport on', like)
            else:
                self.log('!! no viewport on', like, 'to copy the view from. The new viewport keeps its own view.')
            if made:
                self.log('would move', SHEET, 'to sit after', self.AFTER,
                         '' if self.AFTER in layers.sheet_order() else '!! which is not a sheet in this file')
            return
        if made:
            lay = layers.ensure_sheet(ctx, SHEET, self.TITLE, draw.A4['L'])
            if have_tb:
                layers.title_block_copy(ctx, SHEET, self.TITLE, SHEET, self.TEMPLATE)
            else:
                self.log('!! no title block to copy on', self.TEMPLATE)
            self.log('sheet created', SHEET)
        vs.Layer(SHEET)
        vp = vs.CreateVP(lay)
        if src:
            viewports.copy_vis(ctx, src[0], vp)
        else:
            self.log('!! no viewport on', like, 'to copy the view from. The new viewport keeps its own view.')
        vs.SetObjectVariableBoolean(vp, 1005, True)
        vs.SetObjectVariableString(vp, 1032, self.VPTTL)
        if src:
            w = vs.GetObjectVariableInt(src[0], 1007)
            if vs.GetObjectVariableInt(vp, 1007) != w:
                vs.SetObjectVariableInt(vp, 1007, w)
        self.log('viewport created on', SHEET)
        if made:
            if not layers.move_after(ctx, SHEET, self.AFTER):
                self.log('!!', SHEET, 'is not straight after', self.AFTER)
            for o in layers.title_blocks_on(SHEET):
                vs.ResetObject(o)

    # ------------------------------------------------------------ 4. point the viewport at the layer
    def point_vp(self):
        ctx, SHEET = self.ctx, self.SHEET
        sc, world, want = self.vp_plan()
        vps = self.vp_on_sheet()
        if sc != self.S:
            self.log('one-line is larger than the page, viewport scale 1:%.1f' % sc)
        if not self.apply:
            others = [0]

            def cb(h):
                if vs.GetLName(vs.GetLayer(h)) != SHEET:
                    others[0] += 1
            vs.ForEachObject(cb, "(T=VIEWPORT)")
            self.log('would show only layer', self.LAY, 'in the', SHEET, 'viewport, with classes', self.MYCLS + ['None'])
            if vps:
                now = self.crop_now(vps[0])
                same = now is not None and max([abs(a - b) for a, b in zip(now, want)]) < 0.05
                self.log(SHEET, 'vp now: scale', vs.GetObjectVariableReal(vps[0], 1003), 'crop',
                         now if now is not None else 'none', '| crop as planned', same)
                if not same:
                    self.log('   the crop would change: after the apply run step "labels" and builder marks again')
            self.log('would place the viewport: scale', sc, 'want', round(want[0] - world[0] / sc, 1),
                     round(want[3] - world[3] / sc, 1))
            self.log(SHEET, 'vp rect', [round(v, 1) for v in want])
            self.log(self.LAY, 'layer would be hidden in', others[0], 'other viewports')
            return
        if not vps:
            self.log('!! no viewport on', SHEET)
            return
        vp = vps[0]
        for ln in layers.design_layers():
            vs.SetVPLayerVisibility(vp, vs.GetObject(ln), 0 if ln == self.LAY else -1)
        for c in self.MYCLS + ['None']:
            vs.SetVPClassVisibility(vp, c, 0)
        vs.Layer(SHEET)
        r = viewports.place_vp(ctx, vp, sc, world, left_top=(self.L0, self.T0))
        self.log(SHEET, 'vp rect', [round(v, 1) for v in r])
        layers.hide_elsewhere(ctx, self.LAY, SHEET)

    def crop_now(self, vp):
        """The viewport's crop as it is on the sheet now, in sheet mm, or None. Reads only."""
        try:
            crop = vs.GetVPCropObject(vp)
            if not ok(crop):
                return None
            (x1, y1), (x2, y2) = vs.GetBBox(crop)
            k = mm() * (vs.GetObjectVariableReal(vp, 1003) or 1.0)
            # a crop reads back in sheet mm times the viewport scale (rev2 dump, marks)
            return [round(v / k, 1) for v in (x1, y2, x2, y1)]
        except Exception:
            return None

    # ------------------------------------------------------------ what is there now (dry)
    def existing(self):
        lay = vs.GetObject(self.LAY)
        if ok(lay):
            c = {}
            for o in objects.objs(self.LAY):
                key = '%d|%s' % (vs.GetTypeN(o), vs.GetClass(o))
                c[key] = c.get(key, 0) + 1
            self.log('existing:', self.LAY, 'objects (type|class count):',
                     ', '.join(['%s %d' % (k, c[k]) for k in sorted(c)]) or 'none')
        else:
            self.log('existing: no layer', self.LAY)
        vps = self.vp_on_sheet()
        self.log('existing:', 'sheet' if ok(vs.GetObject(self.SHEET)) else 'no sheet', self.SHEET,
                 '| viewports', len(vps), '| drawing label', bool(vps and ok(labels.find_label(vps[0]))))
        if len(vps) > 1:
            self.log('!!', self.SHEET, 'has', len(vps), 'viewports. Only the first is set.')
        if self.OLD:
            self.log('existing:', self.OLD, '(old one-line, left alone) objects',
                     len(objects.objs(self.OLD)) if ok(vs.GetObject(self.OLD)) else 'no such layer')

    # ------------------------------------------------------------ the steps
    def restore(self):
        try:
            vs.NameClass(self.orig_class)
            vs.DSelectAll()
            vs.Layer(self.orig_layer)
        except Exception as ex:
            self.log('!! restore', repr(ex))

    def step_build(self):
        ctx = self.ctx
        steps = (('setup', self.setup), ('draw', self.draw_all), ('page', self.page), ('vp', self.point_vp))
        if self.apply:
            for nm, fn in steps:
                safe(ctx, nm, fn)
            self.restore()
            self.log('APPLY done, errors', len(ctx.failures))
            return
        self.existing()
        self.log('APPLY WOULD, in this order:')
        for nm, fn in steps:
            try:
                fn()
            except Exception as ex:
                ctx.fail('step %s (dry): %s' % (nm, tbs(ex)[-1800:]))
        self.log('DRY, nothing changed')

    def step_labels(self):
        ctx, SHEET = self.ctx, self.SHEET
        v = self.vp_on_sheet()
        if not v:
            self.log('!! no viewport on', SHEET, '(build the one-line first)')
        elif self.apply:
            safe(ctx, 'label', labels.label, ctx, v[0], SHEET, self.VPTTL, self.STYLE)
        elif ok(labels.find_label(v[0])):
            self.log('would set and place the Drawing Label on', SHEET, repr(self.VPTTL))
        else:
            self.log('would make the Drawing Label on', SHEET, repr(self.VPTTL), 'style', repr(self.STYLE),
                     '(then run labels again to place it)')
        if self.apply:
            self.restore()
        self.log('LABELS %s, errors' % ('done' if self.apply else 'dry'), len(ctx.failures))

    def run(self):
        ctx = self.ctx
        self.orig_layer = vs.GetLName(vs.ActLayer())
        self.orig_class = vs.ActiveClass()
        self.log('start', ctx.mode if self.step == 'build' else '%s %s' % (ctx.mode, self.step), time.strftime('%H:%M:%S'),
                 'doc', ctx.document, 'layer', self.orig_layer)
        if self.step == 'labels':
            self.step_labels()
        else:
            if not self.read_model():
                return None
            try:
                self.plan()
            except Exception as ex:
                ctx.fail('one-line: the plan could not be made: %s' % tbs(ex))
                return None
            self.step_build()
        if self.warnings:
            self.log('PROBLEMS', self.warnings, '(lines with !!)')
        self.log('end', time.strftime('%H:%M:%S'))
        if ctx.failures:
            return None
        if self.step == 'labels':
            return 'ONE-LINE labels %s, problems %d' % ('applied' if self.apply else 'dry', self.warnings)
        return 'ONE-LINE %s: %d distributors, %d cables, trunk %s, rows to y %.1f, not connected %d, problems %d' % (
            'applied' if self.apply else 'dry', len(self.D), len(self.CAB), ' > '.join(self.ORDER), self.Y_END,
            len(self.MISSING), self.warnings)


def run(ctx):
    show = ctx.show if isinstance(ctx.show, dict) else {}
    cfg = show.get('oneline')
    if not isinstance(cfg, dict):
        ctx.fail('show.json has no "oneline" settings. Nothing done.')
        return None
    missing = [p for p in REQUIRED if not dig(cfg, p)[0]]
    # three values are shared with video_power, and can be set here instead
    vp = show.get('video_power') if isinstance(show.get('video_power'), dict) else {}
    extra = {}
    for name, here, there in (('record', 'video_box_record', 'records.box'), ('whip_amps', 'whip_amps', 'power.whip_amps'),
                              ('label_style', 'sheet.label_style', 'sheet.label_style')):
        found, value = dig(cfg, here)
        if not found:
            found, value = dig(vp, there)
        if not found or value in ('', None):
            missing.append('%s (or video_power.%s)' % (here, there))
        extra[name] = value
    if missing:
        ctx.fail('show.json "oneline" is missing: %s. Nothing done.' % ', '.join(missing))
        return None
    extra['template'] = cfg['sheet'].get('title_block_from') or (show.get('title_block') or {}).get('template_sheet')
    args = ctx.args if isinstance(ctx.args, dict) else {}
    step = args.get('step', 'build')
    if step not in STEPS:
        ctx.fail('one-line: unknown step %r. Use one of %s. Nothing done.' % (step, ', '.join(STEPS)))
        return None
    if cfg.get('untouched_layer') and cfg['untouched_layer'] == cfg['layer']:
        ctx.fail('one-line: "layer" and "untouched_layer" are the same layer (%r). Nothing done.' % cfg['layer'])
        return None
    try:
        job = Job(ctx, cfg, step, extra)
    except Exception as ex:
        ctx.fail('one-line: the settings could not be read: %s' % tbs(ex))
        return None
    return job.run()
