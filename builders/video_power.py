# builders/video_power.py
# Video power: audits the LED wall power and puts it in the power set.
# Port of vpower.py. Every show value is in show.json "video_power".
#
# What it does, in this order (step "build", the default):
#   reads   LED screens, distributors (the distro and its lunch boxes), cables,
#           lighting devices and stage decks. Reads only.
#   plans   one 20 A circuit per LED column / header group / leg / the rack,
#           each on a lunch box of its Bates whip; a route and a stock stinger
#           for each; watts and amps per box, whip and leg; the power summary
#           by leg (phasor sums); routes and stock Bates parts for the whip
#           cables it owns.
#   1 setup        its classes, its two record formats, its design layer
#   2 whips        re-routes / makes the whip cables named in "whip_cables"
#   3 boxes        record "Video Power Box" on every lunch box of the plan
#   4 map          the LED power map on its design layer (elevation from FOH)
#   5 patch table  worksheet "Video Power Patch", one live row per lunch box
#   6 summary      worksheet "Power Summary" (typed numbers from this run)
#   7 sheet        the video power sheet (PWR-4B): title block, map viewport,
#                  patch table, notes; moved to sit after its neighbour
#   8 place sum    the summary table on its sheet (PWR-4)
#   9 hide         its design layer hidden in every viewport on other sheets
#  10 pull lists   the video stinger section and note lines in the pull lists
#  11 callout, cover note, recalc: typed mentions of the sheet, title block
#                  resets (page numbers), worksheet recalculation
#
# Other steps, chosen with args (current.json "args": {"step": "..."}):
#   "labels"  the Drawing Label on the sheet's viewport. Press it TWICE in
#             apply: a new label has no size until the run that made it ends.
#   "sum"     only the summary worksheet and its place on its sheet
#   "goto"    shows a sheet and updates its viewports. {"sheet": "PWR-4B"}
#
# dry changes nothing in the drawing: no layer switch, no class, no record,
# no object. It reads, plans, and logs the plan in the same lines as the old
# vpower_log.txt, then one "would ..." line for everything apply does.
# Both modes write the plan to dumps/video_power_plan.json (the old
# vpower.json). That is a file next to the logs, not a drawing change.
#
# Re-run: safe, and it rebuilds. What apply clears first:
#   - every object on its design layer ("layer")
#   - the whole video power sheet ("sheet.number"): the sheet is deleted and
#     made again, so everything on it goes, whoever drew it
#   - its two worksheets and their images ("patch_ws.name", "summary.worksheet")
#   - record "Video Power Box" on every distributor, then set again
#   It finds its whip cables by their start and end box and re-routes them,
#   it does not make a second copy. The pull list section is found by its
#   title and is not added twice.
#
# Later passes it wipes. Run these again after an apply:
#   - check markers (builders/marks.py) on the video power sheet and round the
#     summary table: the sheet's markers are deleted with the sheet, the
#     summary's box is left where the old table was
#   - the Drawing Label on the map viewport: step "labels", twice
#   - anything else drawn or typed by hand on the video power sheet
#   - hand edits to cells of the two worksheets (put wording in show.json)
#   - the one-line (oneline.py reads the "Video Power Box" records)
#   - other tables on the summary's sheet are not moved. If the summary grows
#     or shrinks, look at that sheet (exc_pwr4_fix.py laid out round it).
#
# It leaves the view on the sheet it built and the active class as it found it.
#
# Settings: show.json "video_power". Also read from the show:
# "title_block.template_sheet" (the sheet the title block is copied from) and
# "circuits.scheme" (how lighting circuits are named: "letter-number" uses the
# prefixes below, "case-by-voltage" uses lower case / capitals). The event name
# and date are not used: nothing this builder draws or types holds them.
# Worksheet names are written in full here, "worksheets.suffix" is not used. Keys:
#   layer, layer_scale      its design layer and that layer's scale (96 = 1:96)
#   classes                 map, circuits, labels, boxes (its own), notes (sheet notes)
#   records                 box, circuit (record format names), box_note, circuit_note
#   cabinet_mm              [width, height] of one LED cabinet
#   power                   volts, module_watts_default, outlets_per_box, whip_amps, leg_amps
#   distro                  id, box_ids, whips {n: [boxes]}, legs {n: leg}, forced {load: box},
#                           output_field, thru_field, input_field, colours {n: {line, tint}}
#   screens                 walls [{name, kind us|side, short, whips [{to, whip}], title_suffix,
#                           mirror_columns}], header {names, key, short, whip, per_circuit},
#                           legs [{name, whip}]
#   rack                    key, whip, watts, centre [x, y], size [w, d], entry_z, map_label
#   routes                  y_upstage, y_grid, tower_face_y, tower_face_offset, towers {name: [x, y]},
#                           flown_above_z, near_leg_x
#   stock                   stingers_ft, stinger_slack_ft, bates_ft, bates_piece_penalty_ft,
#                           bates_spare_ft, bates_max_pieces
#   whip_cables             layer, out_offset, sockets {box_input}, load_id, symbol, part_name,
#                           part_short, symbol_name_has, runs [{from, to, action reroute|make,
#                           route corridor_or_tower|corridor|under_decks, x or y, copy_of,
#                           start_socket}], connections [[box, field, "from>to"]]
#   sheet                   number, title, after, viewport_title, view_like_sheet, label_style,
#                           table {gap, max_w, max_scale, min_scale}, notes_gap, notes_x_fallback
#   map                     origin_y, crop [x1, z1, x2, z2], legend_title, notes [...],
#                           flown_leg_note {load, text}, floor_note, side_labels, pit {y_below, x_within, text}
#   patch_ws                name, title, notes [...], widths [...]
#   summary                 worksheet, sheet, place {left, top, max_w, max_scale, min_scale}, title,
#                           head, widths, rows {lx, sfx, video, rack, total, half}, notes [...],
#                           generator {kva, volts}, sfx_layers [...], circuits {line_to_line,
#                           line_to_neutral: {volts, prefixes, rotation}}, log_reference
#   notes                   [{head, lines [...], over_line}]  the note blocks on the sheet
#   pull_power, pull_totals, callout, cover_note, recalc   optional, see docs/builders.md
# Texts can hold {names}: cabinets, wall_kw, rack_w, rack_ckt, whips_a, whips_b, leg_a,
# leg_b, leg_c, n_ckts, stingers, over, boxes, gen_kva, gen_amps, date.
import os
import json
import math
import cmath
import time
import vs
from vwa.base import ok, mm, nums, c16, tbs, safe, dig, FT_MM, BLACK, GREY, LGREY, DGREY
from vwa import draw, layers, viewports, labels, worksheets, records, objects, cables
from vwa.draw import Pen
from vwa.objects import bbmm

WHITE = c16(255, 255, 255)
STEPS = ('build', 'labels', 'sum', 'goto')
LED = 'LED Screen'
DISTR = 'DistributorObject'
CABLE = 'CableObject'
DEVICE = 'Lighting Device'
DECK = 'Stage Deck'
PHASES = 'ABC'
ANG = {'A': 0.0, 'B': -120.0, 'C': 120.0}
NO_STINGER_COST = 300.0     # ft of cost for a run longer than the longest stinger
BALANCE_COST = 5.0          # ft of cost per circuit of difference between the two boxes of a whip
REQUIRED = (
    'layer', 'layer_scale', 'classes.map', 'classes.circuits', 'classes.labels', 'classes.boxes', 'classes.notes',
    'records.box', 'records.circuit', 'cabinet_mm', 'power.volts', 'power.module_watts_default',
    'power.outlets_per_box', 'distro.id', 'distro.box_ids', 'distro.whips', 'distro.legs', 'distro.output_field',
    'distro.thru_field', 'distro.input_field', 'distro.colours', 'screens.walls', 'screens.header.names',
    'screens.header.whip', 'screens.header.per_circuit', 'screens.legs', 'rack.key', 'rack.whip', 'rack.watts',
    'rack.centre', 'rack.size', 'rack.entry_z', 'routes.y_upstage', 'routes.y_grid', 'routes.tower_face_y',
    'routes.tower_face_offset', 'routes.towers', 'routes.flown_above_z', 'routes.near_leg_x',
    'stock.stingers_ft', 'stock.stinger_slack_ft', 'stock.bates_ft', 'stock.bates_piece_penalty_ft',
    'stock.bates_spare_ft', 'whip_cables.layer', 'whip_cables.out_offset', 'whip_cables.runs',
    'whip_cables.part_name', 'whip_cables.part_short', 'sheet.number', 'sheet.title', 'sheet.after',
    'sheet.viewport_title', 'sheet.label_style', 'sheet.table', 'map.origin_y', 'map.crop', 'patch_ws.name',
    'patch_ws.title', 'patch_ws.widths', 'summary.worksheet', 'summary.sheet', 'summary.place', 'summary.title',
    'summary.head', 'summary.widths', 'summary.rows', 'summary.generator.kva', 'summary.generator.volts',
    'summary.circuits.line_to_line', 'summary.circuits.line_to_neutral', 'notes',
)


def int_keys(d):
    return dict([(int(k), v) for k, v in d.items()])


def ph(deg):
    return cmath.rect(1.0, math.radians(deg))


def zero():
    return {'A': 0j, 'B': 0j, 'C': 0j}


def add_ln(acc, leg, w, volts):
    """A line to neutral load: W / V on that leg, at the leg's angle."""
    acc[leg] += (w / volts) * ph(ANG[leg])


def add_ll(acc, pair, w, volts):
    """A line to line load on pair XY: W / V at the angle of V(XY), into X and out of Y."""
    a, b = pair[0], pair[1]
    i = (w / volts) * (ph(ANG[a]) - ph(ANG[b])) / abs(ph(ANG[a]) - ph(ANG[b]))
    acc[a] += i
    acc[b] -= i


def mags(acc):
    return [abs(acc[L]) for L in PHASES]


def comb(*parts):
    out = zero()
    for k, acc in parts:
        for L in PHASES:
            out[L] += k * acc[L]
    return out


def ft_in(v):
    t = v / 25.4
    f = int(t // 12)
    i = int(round(t - f * 12))
    if i == 12:
        f, i = f + 1, 0
    return "%d'%d\"" % (f, i)


class Job(object):
    def __init__(self, ctx, cfg, step):
        self.ctx = ctx
        self.cfg = cfg
        self.step = step
        self.apply = ctx.apply
        self.would = '' if ctx.apply else 'would '
        self.warnings = 0
        d = cfg['distro']
        self.WHIPS = dict([(k, tuple(v)) for k, v in int_keys(d['whips']).items()])
        self.WN = sorted(self.WHIPS)
        self.LEG = int_keys(d['legs'])
        self.FORCE = d.get('forced') or {}
        col = int_keys(d['colours'])
        self.WCOL = dict([(k, c16(*col[k]['line'])) for k in col])
        self.WTINT = dict([(k, c16(*col[k]['tint'])) for k in col])
        self.VOLT = float(cfg['power']['volts'])
        self.OUTLETS = int(cfg['power']['outlets_per_box'])
        self.CW, self.CH = [float(v) for v in cfg['cabinet_mm']]
        self.R = cfg['routes']
        self.TOW = cfg['routes']['towers']
        self.LAY = cfg['layer']
        cl = cfg['classes']
        self.C_MAP, self.C_CKT, self.C_LBL, self.C_BOX = cl['map'], cl['circuits'], cl['labels'], cl['boxes']
        self.MYCLS = [self.C_MAP, self.C_CKT, self.C_LBL, self.C_BOX]
        self.NOTE_CLASS = cl['notes']
        self.REC_BOX, self.REC_CKT = cfg['records']['box'], cfg['records']['circuit']
        self.WS, self.WS_SUM = cfg['patch_ws']['name'], cfg['summary']['worksheet']
        self.SHEET, self.TITLE = cfg['sheet']['number'], cfg['sheet']['title']
        self.VPTTL = cfg['sheet']['viewport_title']
        self.OYP = float(cfg['map']['origin_y'])
        c = cfg['map']['crop']
        self.MAP_CROP = (c[0], self.OYP + c[1], c[2], self.OYP + c[3])
        self.L0, self.B0, self.R0, self.T0 = draw.area('L')
        self.RESULT = {'cables': {}}
        self.RECTS = {}
        self.SCR, self.DIST, self.CAB = {}, {}, []

    # ------------------------------------------------------------ small things
    def log(self, *parts):
        text = ' '.join([str(p) for p in parts])
        if '!!' in text:
            self.warnings += 1
        self.ctx.log(*parts)

    def Y(self, z):
        return self.OYP + z

    def fmt(self, text):
        try:
            return str(text).format(**self.words)
        except Exception as ex:
            self.log('!! text has a {name} this builder does not know:', repr(text), repr(ex))
            return str(text)

    def cable(self, a, b):
        for c in self.CAB:
            if c['a'] == a and c['b'] == b:
                return c
        return None

    def tower_for(self, x):
        neg = [n for n in self.TOW if self.TOW[n][0] < 0]
        pos = [n for n in self.TOW if self.TOW[n][0] >= 0]
        return (neg or pos)[0] if x < 0 else (pos or neg)[0]

    def tface(self, x):
        t = self.TOW[self.tower_for(x)]
        off = self.R['tower_face_offset']
        return (t[0] - off, self.R['tower_face_y']) if t[0] < 0 else (t[0] + off, self.R['tower_face_y'])

    def flown(self, box):
        return self.DIST[box]['z'] > self.R['flown_above_z']

    # ------------------------------------------------------------ read the model
    def read_model(self):
        """False (after ctx.fail) when the model does not hold what the plan needs."""
        cfg, u = self.cfg, mm()
        default_w = float(cfg['power']['module_watts_default'])
        off_view = [0]

        def rd(h):
            nm = vs.GetName(h)
            try:
                # Position and size come from the 3D centre and size, which do not depend
                # on the view. GetBBox does: in a Front view its y is the height.
                (cx, cy), cz = vs.Get3DCntr(h)
                e = nums(vs.Get3DInfo(h))                   # size along y, x, z
                hc = int(float(vs.GetRField(h, LED, 'HCount')))
                vc = int(float(vs.GetRField(h, LED, 'VCount')))
                mw = float(vs.GetRField(h, LED, 'ModuleWattage') or default_w)
                xc = cx / u
                yback = cy / u + e[0] / u / 2.0
                try:
                    (x1, y1), (x2, y2) = vs.GetBBox(h)
                    if abs(max(y1, y2) / u - yback) > 5.0 or abs((x1 + x2) / 2.0 / u - xc) > 5.0:
                        off_view[0] += 1
                except Exception:
                    pass
                self.SCR[nm] = {'h': h, 'xl': xc - hc * self.CW / 2.0, 'xr': xc + hc * self.CW / 2.0, 'yback': yback,
                                'yfront': cy / u - e[0] / u / 2.0, 'zb': cz / u - vc * self.CH / 2.0, 'hc': hc,
                                'vc': vc, 'mw': mw, 'notes': vs.GetRField(h, 'EntEquipUniversal', 'Notes')}
            except Exception as ex:
                self.log('!! screen', repr(nm), 'could not be read:', repr(ex))
        vs.ForEachObject(rd, "(PON='%s')" % LED)
        sc = cfg['screens']
        need = [w['name'] for w in sc['walls']] + list(sc['header']['names']) + [g['name'] for g in sc['legs']]
        missing = [n for n in need if n not in self.SCR]
        if missing:
            self.log('MISSING SCREENS', missing)
            self.ctx.fail('video power: LED screens not found in the drawing: %s. Nothing done.' % missing)
            return False
        for n in sorted(self.SCR, key=lambda k: self.SCR[k]['xl']):
            s = self.SCR[n]
            self.log('screen %-11s x %8.1f..%8.1f yback %7.1f zb %7.1f %dx%d %d W | %s' % (
                n, s['xl'], s['xr'], s['yback'], s['zb'], s['hc'], s['vc'], s['mw'], s['notes']))
        if off_view[0]:
            self.log('note: GetBBox does not match the 3D size on %d screens, so the view is not Top/Plan. '
                     'The 3D size is used, the plan is the same in any view.' % off_view[0])

        def rdd(h):
            i = vs.GetRField(h, DISTR, 'ID')
            v = nums(vs.GetSymLoc3D(h))
            self.DIST[i] = {'h': h, 'x': v[0] / u, 'y': v[1] / u, 'z': v[2] / u, 'uuid': vs.GetObjectUuid(h),
                            'name': vs.GetRField(h, DISTR, 'Name')}
        vs.ForEachObject(rdd, "(PON='%s')" % DISTR)
        d = cfg['distro']
        for k in [d['id']] + list(d['box_ids']):
            b = self.DIST.get(k)
            self.log('dist', k, 'missing' if not b else '%.1f, %.1f, %.1f' % (b['x'], b['y'], b['z']))
        need = [d['id']] + [b for w in self.WN for b in self.WHIPS[w]]
        for run in cfg['whip_cables']['runs']:
            need += [run['from'], run['to']]
        missing = sorted(set([k for k in need if k not in self.DIST]))
        if missing:
            self.ctx.fail('video power: distributors not found in the drawing: %s. Nothing done.' % missing)
            return False
        bad = [w for w in self.WN if w not in self.LEG or w not in self.WCOL]
        if bad:
            self.ctx.fail('video power: whips %s have no leg or no colour in the settings. Nothing done.' % bad)
            return False

        def rdc(h):
            self.CAB.append({'h': h, 'a': vs.GetRField(h, CABLE, 'StartObjectName'),
                             'b': vs.GetRField(h, CABLE, 'EndObjectName'), 'uuid': vs.GetObjectUuid(h),
                             'sym': vs.GetRField(h, 'EntEquipUniversal', 'Symbol Name')})
        vs.ForEachObject(rdc, "(PON='%s')" % CABLE)

        # whips as drawn: distro output k > cable > first box > thru output > cable > second box
        vid = self.DIST[d['id']]
        for k in self.WN:
            uu = vs.GetRField(vid['h'], DISTR, d['output_field'].format(n=k))
            c = [x for x in self.CAB if x['uuid'] == uu]
            first = c[0]['b'] if c else None
            thru = None
            if first and first in self.DIST:
                u2 = vs.GetRField(self.DIST[first]['h'], DISTR, d['thru_field'])
                c2 = [x for x in self.CAB if x['uuid'] == u2]
                thru = c2[0]['b'] if c2 else None
            good = tuple([x for x in (first, thru) if x]) == self.WHIPS[k]
            self.log('whip %d (%s) drawn: %s > %s > %s  plan %s  %s' % (
                k, self.LEG[k], d['id'], first, thru, self.WHIPS[k], 'OK' if good else 'NOT DRAWN / DIFFERENT'))
        return True

    # ------------------------------------------------------------ loads (one circuit each)
    def cab(self, name, i, j):
        s = self.SCR[name]
        return (s['xl'] + (i + 0.5) * self.CW, s['zb'] + (j + 0.5) * self.CH)

    def col_label(self, wall, i):
        if wall.get('mirror_columns'):          # column 1 is the outer (page-right) end, as in the screen notes
            return self.SCR[wall['name']]['hc'] - i
        return i + 1

    def build_loads(self):
        cfg, SCR, CH = self.cfg, self.SCR, self.CH
        self.LOADS = []
        self.walls = dict([(w['name'], w) for w in cfg['screens']['walls']])

        def add(key, whip, kind, short, cells, watts, sort, entry_bottom=None, entry_top=None, entry=None):
            self.LOADS.append({'key': key, 'whip': int(whip), 'kind': kind, 'short': short, 'cells': cells,
                               'watts': watts, 'cab': len(cells), 'sort': sort, 'eb': entry_bottom, 'et': entry_top,
                               'entry': entry})
        order = 0
        for w in cfg['screens']['walls']:
            order += 1
            name = w['name']
            s = SCR[name]
            if w.get('kind') not in ('us', 'side'):
                raise ValueError('screens.walls: %r needs "kind": "us" or "side"' % name)
            for i in range(s['hc']):
                c = self.col_label(w, i)
                whip = None
                for rule in w['whips']:
                    if 'to' not in rule or c <= rule['to']:
                        whip = rule['whip']
                        break
                if whip is None:
                    raise ValueError('screens.walls: %r has no whip for column %d' % (name, c))
                cx, cz = self.cab(name, i, 0)
                add('%s C%d' % (name, c), whip, w['kind'], '%s C%d' % (w.get('short', name), c),
                    [(name, i, j) for j in range(s['vc'])], s['mw'] * s['vc'], (order, c), entry=(cx, s['yback'], cz))
        # header: cabinets in x order, circuits of per_circuit cabinets, fed from the stage right end
        hd = cfg['screens']['header']
        order += 1
        hcells = []
        for name in sorted(hd['names'], key=lambda n: SCR[n]['xl']):
            hcells += [(name, i, 0) for i in range(SCR[name]['hc'])]
        mwh = SCR[hd['names'][0]]['mw']
        n = int(hd['per_circuit'])
        for k, part in enumerate([hcells[a:a + n] for a in range(0, len(hcells), n)]):
            n0, i0, j0 = part[0]
            cx, cz = self.cab(n0, i0, j0)
            letter = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'[k]
            add('%s %s' % (hd.get('key', 'HEADER'), letter), hd['whip'], 'hdr', '%s %s' % (hd.get('short', 'HDR'), letter),
                part, mwh * len(part), (order, k + 1), entry=(cx, SCR[n0]['yback'], cz))
        for g in cfg['screens']['legs']:
            order += 1
            name = g['name']
            s = SCR[name]
            cx = (s['xl'] + s['xr']) / 2.0
            add(name, g['whip'], 'leg', name, [(name, 0, j) for j in range(s['vc'])], s['mw'] * s['vc'], (order, 1),
                entry_bottom=(cx, s['yback'], s['zb'] + CH / 2.0),
                entry_top=(cx, s['yback'], s['zb'] + (s['vc'] - 0.5) * CH))
        rk = cfg['rack']
        order += 1
        add(rk['key'], rk['whip'], 'rack', rk['key'], [], float(rk['watts']), (order, 1),
            entry=(rk['centre'][0], rk['centre'][1] - rk['size'][1] / 2.0, float(rk['entry_z'])))
        unknown = sorted(set([L['whip'] for L in self.LOADS if L['whip'] not in self.WHIPS]))
        if unknown:
            raise ValueError('loads are put on whips %s, which are not in distro.whips' % unknown)
        self.log('loads', len(self.LOADS), 'cabinets', sum([L['cab'] for L in self.LOADS]),
                 'watts', sum([L['watts'] for L in self.LOADS]))

    # ------------------------------------------------------------ routes (world mm, z up)
    def floor_to(self, L, x0, y0, e):
        ex, ey, ez = e
        k = L['kind']
        Y_US, Y_GRID = self.R['y_upstage'], self.R['y_grid']
        if k == 'us':
            return [(x0, y0, 0), (x0, Y_US, 0), (ex, Y_US, 0), (ex, Y_US, ez), (ex, ey, ez)]
        if k == 'side':
            return [(x0, y0, 0), (ex, y0, 0), (ex, y0, ez), (ex, ey, ez)]
        if k == 'leg':
            return [(x0, y0, 0), (ex, y0, 0), (ex, ey + 50, 0), (ex, ey + 50, ez)]
        if k == 'hdr':
            tx, ty = self.tface(ex)
            return [(x0, y0, 0), (tx, y0, 0), (tx, ty, 0), (tx, ty, ez), (tx, Y_GRID, ez), (ex, Y_GRID, ez)]
        if k == 'rack':
            return [(x0, y0, 0), (x0, Y_US, 0), (ex, Y_US, 0), (ex, ey - 50, 0), (ex, ey - 50, ez)]
        raise ValueError(k)

    def entry_for(self, box, L):
        if L['kind'] == 'leg':
            return L['et'] if self.flown(box) else L['eb']
        return L['entry']

    def route(self, box, L):
        b = self.DIST[box]
        bx, by, bz = b['x'], b['y'], b['z']
        e = self.entry_for(box, L)
        ex, ey, ez = e
        Y_GRID = self.R['y_grid']
        if self.flown(box):                             # flown box: tie off on the nearest front tower
            tx, ty = self.tface(bx)
            if L['kind'] == 'hdr':
                return [(bx, by, bz), (tx, ty, bz), (tx, ty, ez), (tx, Y_GRID, ez), (ex, Y_GRID, ez)]
            if L['kind'] == 'leg' and abs(ex - bx) < self.R['near_leg_x']:
                return [(bx, by, bz), (ex, ey + 50, bz), (ex, ey + 50, ez)]
            if L['kind'] == 'leg':                      # far leg from a flown box: over the header, down to its top cabinet
                zh = self.SCR[self.cfg['screens']['header']['names'][0]]['zb']
                return [(bx, by, bz), (tx, ty, bz), (tx, ty, zh), (tx, Y_GRID, zh), (ex, Y_GRID, zh), (ex, ey + 50, zh),
                        (ex, ey + 50, ez)]
            return [(bx, by, bz), (tx, ty, bz), (tx, ty, 0)] + self.floor_to(L, tx, ty, e)[1:]
        return self.floor_to(L, bx, by, e)

    def stinger(self, m):
        need = m / FT_MM + self.cfg['stock']['stinger_slack_ft']
        fits = [s for s in self.cfg['stock']['stingers_ft'] if s >= need]
        return fits[0] if fits else None

    # ------------------------------------------------------------ assign each load to a box of its whip
    def assign(self, whip):
        loads = [L for L in self.LOADS if L['whip'] == whip]
        boxes = self.WHIPS[whip]
        if len(boxes) == 1:
            if len(loads) > self.OUTLETS:
                raise ValueError('whip %d: %d loads on one box of %d outlets' % (whip, len(loads), self.OUTLETS))
            self.PLAN[boxes[0]] = sorted(loads, key=lambda L: L['sort'])
            return
        a, b = boxes
        best = None
        for mask in range(1 << len(loads)):
            A = [L for k, L in enumerate(loads) if not (mask >> k) & 1]
            B = [L for k, L in enumerate(loads) if (mask >> k) & 1]
            if len(A) > self.OUTLETS or len(B) > self.OUTLETS:
                continue
            if [L for L in A if self.FORCE.get(L['key']) == b] or [L for L in B if self.FORCE.get(L['key']) == a]:
                continue
            cost, geo = 0.0, 0.0
            for box, grp in ((a, A), (b, B)):
                for L in grp:
                    m = cables.plen3(self.route(box, L))
                    st = self.stinger(m)
                    cost += st if st else NO_STINGER_COST
                    geo += m
            na = len([L for L in A if L['kind'] != 'rack'])
            nb = len([L for L in B if L['kind'] != 'rack'])
            cost += BALANCE_COST * abs(na - nb) + geo / 1e5
            if best is None or cost < best[0] - 1e-9:
                best = (cost, A, B)
        if best is None:
            raise ValueError('whip %d: %d loads do not fit on boxes %s (%d outlets each, forced %r)' % (
                whip, len(loads), list(boxes), self.OUTLETS, self.FORCE))
        for box, grp in ((a, best[1]), (b, best[2])):
            self.PLAN[box] = sorted(grp, key=lambda L: L['sort'])

    def plan(self):
        VOLT, WHIPS, LEG = self.VOLT, self.WHIPS, self.LEG
        self.build_loads()
        self.PLAN = {}                  # box -> loads in circuit order
        for w in self.WN:
            self.assign(w)
        self.CKTS = []                  # one dict per circuit, in patch order
        order = 0
        for w in self.WN:
            for box in WHIPS[w]:
                for n, L in enumerate(self.PLAN[box], start=1):
                    order += 1
                    pts = self.route(box, L)
                    m = cables.plen3(pts)
                    st = self.stinger(m)
                    cid = '%s-%d' % (box, n)
                    self.CKTS.append({'order': order, 'id': cid, 'box': box, 'n': n, 'whip': w, 'leg': LEG[w], 'load': L,
                                      'pts': pts, 'm': m, 'st': st, 'amps': L['watts'] / VOLT,
                                      'cell': '%s  %s' % (L['short'], ("%d'" % st) if st else 'CHECK')})
                    L['ckt'] = cid
                    L['box'] = box
        for c in self.CKTS:
            self.log('%-6s B%d %s %-11s cab %2d %5d W %5.1f A  route %5.1f m (%4.1f ft)  stinger %s ft' % (
                c['id'], c['whip'], c['leg'], c['load']['short'], c['load']['cab'], c['load']['watts'], c['amps'],
                c['m'] / 1000.0, c['m'] / FT_MM, c['st']))
        self.BOXROW = {}
        border = 0
        for w in self.WN:
            for pos, box in enumerate(WHIPS[w]):
                border += 1
                cs = [c for c in self.CKTS if c['box'] == box]
                cells = [c['cell'] for c in cs] + ['spare'] * (self.OUTLETS - len(cs))
                watts = sum([c['load']['watts'] for c in cs])
                self.BOXROW[box] = {'Order': border, 'Box': box,
                                    'Fed From': ('Bates %d' % w) if pos == 0 else ('%s thru' % WHIPS[w][0]),
                                    'Leg': LEG[w], 'cells': cells, 'Cab': sum([c['load']['cab'] for c in cs]),
                                    'Watts': int(round(watts)), 'Amps': '%.1f' % (watts / VOLT)}
                self.log('box %-3s %-9s leg %s  %s  cab %d  %d W  %.1f A' % (
                    box, self.BOXROW[box]['Fed From'], LEG[w], ' | '.join(cells), self.BOXROW[box]['Cab'], watts,
                    watts / VOLT))
        self.WHIPW = dict([(w, sum([self.BOXROW[b]['Watts'] for b in WHIPS[w]])) for w in self.WN])
        self.LEGA = dict([(L, sum([self.WHIPW[w] for w in self.WN if LEG[w] == L]) / VOLT) for L in PHASES])
        pw = self.cfg['power']
        for w in self.WN:
            amps = self.WHIPW[w] / VOLT
            self.log('whip %d leg %s %s  %d W  %.1f A of %d A%s' % (
                w, LEG[w], ' > '.join(WHIPS[w]), self.WHIPW[w], amps, pw.get('whip_amps', 100),
                '  !! OVER' if amps > pw.get('whip_amps', 100) else ''))
        self.log('%s legs A %.1f  B %.1f  C %.1f A of %d A' % (
            self.cfg['distro']['id'], self.LEGA['A'], self.LEGA['B'], self.LEGA['C'], pw.get('leg_amps', 200)))
        self.STC = {}
        for c in self.CKTS:
            self.STC[c['st']] = self.STC.get(c['st'], 0) + 1
        self.ST_TXT = ', '.join(['%d x %d ft' % (self.STC[k], k) for k in sorted([k for k in self.STC if k])])
        longest = max(self.cfg['stock']['stingers_ft'])
        self.log('stingers', self.ST_TXT, ('!! over %d ft' % longest) if None in self.STC else '')

    # ------------------------------------------------------------ loads by leg (typed, for the summary)
    def plan_summary(self):
        """Line currents from phasor sums at unity power factor: a line to neutral
        load on leg X adds W / V at X's angle; a line to line load on pair XY adds
        W / V at the angle of V(XY) to X, and takes it from Y."""
        sm = self.cfg['summary']
        show = self.ctx.show if isinstance(self.ctx.show, dict) else {}
        named = show.get('circuits') if isinstance(show.get('circuits'), dict) else {}
        scheme = sm['circuits'].get('scheme') or named.get('scheme') or 'letter-number'
        ll, ln = sm['circuits']['line_to_line'], sm['circuits']['line_to_neutral']
        rot_ll, rot_ln = int_keys(ll['rotation']), int_keys(ln['rotation'])
        by_v = named.get('by_voltage') or {}
        ll_case = by_v.get(str(int(ll['volts'])), 'lower')
        sfx_layers = sm.get('sfx_layers') or []
        GRP = {'LX': {'W': 0.0, 'n': 0, 'I': zero()}, 'SFX': {'W': 0.0, 'n': 0, 'I': zero()}}
        UNPATCHED = []

        def kind(s):
            if scheme == 'case-by-voltage':
                if s[:1].islower():
                    return 'll' if ll_case == 'lower' else 'ln'
                if s[:1].isupper():
                    return 'ln' if ll_case == 'lower' else 'll'
                return None
            if [p for p in ll.get('prefixes', []) if s.startswith(p)]:
                return 'll'
            if [p for p in ln.get('prefixes', []) if s.startswith(p)]:
                return 'ln'
            return None

        def lx(h):
            s = vs.GetRField(h, DEVICE, 'Circuit Name').strip()
            n = vs.GetRField(h, DEVICE, 'Circuit Number').strip()
            wtxt = vs.GetRField(h, DEVICE, 'Wattage')
            try:
                w = float(''.join([ch for ch in wtxt if ch in '0123456789.']) or 0)
            except Exception:
                w = 0.0
            g = GRP['SFX' if vs.GetLName(vs.GetLayer(h)) in sfx_layers else 'LX']
            g['W'] += w
            g['n'] += 1
            try:
                t = int(float(n))
            except Exception:
                t = 0
            k = kind(s)
            if k == 'll' and t in rot_ll:
                add_ll(g['I'], rot_ll[t], w, float(ll['volts']))
            elif k == 'ln' and t in rot_ln:
                add_ln(g['I'], rot_ln[t], w, float(ln['volts']))
            else:
                UNPATCHED.append((vs.GetRField(h, DEVICE, 'Unit Number') or vs.GetRField(h, DEVICE, 'Channel'), s, n, w))
        vs.ForEachObject(lx, "(PON='%s')" % DEVICE)
        rk = self.cfg['rack']
        RACK_W, rack_whip = float(rk['watts']), int(rk['whip'])
        self.VW_W = sum([L['watts'] for L in self.LOADS if L['kind'] != 'rack'])
        VID_I, RACK_I = zero(), zero()
        for w in self.WN:
            add_ln(VID_I, self.LEG[w], self.WHIPW[w] - (RACK_W if w == rack_whip else 0.0), self.VOLT)
        add_ln(RACK_I, self.LEG[rack_whip], RACK_W, self.VOLT)
        rack_ckt = [L.get('ckt', '?') for L in self.LOADS if L['kind'] == 'rack'][0]
        gen = sm['generator']
        self.GEN_A = float(gen['kva']) * 1000.0 / (math.sqrt(3) * float(gen['volts']))
        over = [c['id'] for c in self.CKTS if not c['st']]
        half = (len(self.WN) + 1) // 2
        self.words = {
            'cabinets': sum([L['cab'] for L in self.LOADS]), 'wall_kw': '%.1f' % (self.VW_W / 1000.0),
            'rack_w': '%d' % RACK_W, 'rack_ckt': rack_ckt,
            'whips_a': ', '.join(['B%d %.0f A' % (w, self.WHIPW[w] / self.VOLT) for w in self.WN[:half]]),
            'whips_b': ', '.join(['B%d %.0f A' % (w, self.WHIPW[w] / self.VOLT) for w in self.WN[half:]]),
            'leg_a': '%.0f' % self.LEGA['A'], 'leg_b': '%.0f' % self.LEGA['B'], 'leg_c': '%.0f' % self.LEGA['C'],
            'n_ckts': len(self.CKTS), 'stingers': self.ST_TXT, 'over': ', '.join(over), 'boxes': len(self.BOXROW),
            'gen_kva': '%g' % float(gen['kva']), 'gen_amps': '%.0f' % self.GEN_A, 'date': time.strftime('%m.%d.%y'),
        }
        rows = sm['rows']
        self.SUM = [(self.fmt(rows['lx']), GRP['LX']['W']) + tuple(mags(GRP['LX']['I'])),
                    (self.fmt(rows['sfx']), GRP['SFX']['W']) + tuple(mags(GRP['SFX']['I'])),
                    (self.fmt(rows['video']), self.VW_W) + tuple(mags(VID_I)),
                    (self.fmt(rows['rack']), RACK_W) + tuple(mags(RACK_I))]
        lxi, sfxi = GRP['LX']['I'], GRP['SFX']['I']
        self.TOT = [sum([r[1] for r in self.SUM])] + mags(comb((1, lxi), (1, sfxi), (1, VID_I), (1, RACK_I)))
        self.HALF = [self.TOT[0] - self.VW_W / 2.0] + mags(comb((1, lxi), (1, sfxi), (0.5, VID_I), (1, RACK_I)))
        LXSFX = mags(comb((1, lxi), (1, sfxi)))
        for r in self.SUM:
            self.log('summary %-40s %7.0f W  A %6.1f  B %6.1f  C %6.1f' % r)
        ref = sm.get('log_reference')
        self.log('LX + SFX legs A %.1f B %.1f C %.1f' % tuple(LXSFX) + ((' (%s)' % ref) if ref else ''))
        self.log('summary TOTAL %.0f W  A %.1f B %.1f C %.1f | video at 50%%: %.0f W  A %.1f B %.1f C %.1f | gen %.0f A per leg' % (
            self.TOT[0], self.TOT[1], self.TOT[2], self.TOT[3], self.HALF[0], self.HALF[1], self.HALF[2], self.HALF[3],
            self.GEN_A))
        self.log('LX count', GRP['LX']['n'], 'SFX count', GRP['SFX']['n'], 'circuit names', scheme, 'unpatched', UNPATCHED)

    # ------------------------------------------------------------ Bates whips: routes + parts
    def whip_routes(self):
        """World 3D points for the whip cables this builder owns."""
        wc = self.cfg['whip_cables']
        ox, oy = wc['out_offset']
        R = {}
        for run in wc['runs']:
            a, b = self.DIST[run['from']], self.DIST[run['to']]
            p0 = (a['x'], a['y'], 0.0)
            p1 = (a['x'] + ox, a['y'] + oy, 0.0)        # off the distro outputs, as the other whips
            how = run.get('route')
            if how == 'corridor_or_tower' and self.flown(run['to']):
                tx, ty = self.tface(b['x'])
                X = run['x']
                pts = [p0, p1, (X, p1[1], 0), (X, ty, 0), (tx, ty, 0), (tx, ty, b['z']), (b['x'], b['y'], b['z'])]
            elif how == 'corridor_or_tower':            # back on the floor: plain floor runs
                pts = [p0, p1, (b['x'], p1[1], 0), (b['x'], b['y'], 0)]
            elif how == 'corridor':
                X = run['x']
                pts = [p0, p1, (X, p1[1], 0), (X, b['y'], 0), (b['x'], b['y'], 0)]
            elif how == 'under_decks':
                Yd = run['y']
                pts = [(a['x'], a['y'], 0), (a['x'], Yd, 0), (b['x'], Yd, 0), (b['x'], b['y'], 0)]
            else:
                raise ValueError('whip_cables.runs: %s > %s has an unknown "route": %r' % (run['from'], run['to'], how))
            o = [pts[0]]                                # drop zero-length steps
            for p in pts[1:]:
                if math.dist(p, o[-1]) > 1.0:
                    o.append(p)
            R[(run['from'], run['to'])] = o
        return R

    def bates_args(self):
        st, wc = self.cfg['stock'], self.cfg['whip_cables']
        return (st['bates_ft'], st['bates_piece_penalty_ft'], st['bates_spare_ft'], wc['part_name'], wc['part_short'],
                int(st.get('bates_max_pieces', 3)))

    def plan_whips(self):
        st = self.cfg['stock']
        self.WR = self.whip_routes()
        for k, pts in self.WR.items():
            m = cables.plen3(pts)
            need = m / FT_MM + st['bates_spare_ft']
            b = cables.pick_parts(need, st['bates_ft'], st['bates_piece_penalty_ft'], int(st.get('bates_max_pieces', 3)))
            if b is None:
                self.log('!! whip run %s > %s  route %.1f m (%.1f ft) is longer than any set of stock Bates' % (
                    k[0], k[1], m / 1000.0, m / FT_MM))
                continue
            self.log('whip run %s > %s  route %.1f m (%.1f ft)  +%.2f spare -> %s (%d ft)' % (
                k[0], k[1], m / 1000.0, m / FT_MM, st['bates_spare_ft'], b[1], b[2]))
        has = self.cfg['whip_cables'].get('symbol_name_has')
        if has:
            try:
                lst, n = vs.BuildResourceList(16, 0, '')
                names = [vs.GetNameFromResourceList(lst, i) for i in range(1, n + 1)]
                self.log('symbols with %r in the name' % has, [s for s in names if has in s][:30])
            except Exception as ex:
                self.log('symbol list failed', tbs(ex))

    # ------------------------------------------------------------ 1. setup
    def box_fields(self):
        return ([('Order', 1, '0'), ('Box', 4, ''), ('Fed From', 4, ''), ('Leg', 4, '')]
                + [('Ckt %d' % k, 4, '') for k in range(1, self.OUTLETS + 1)]
                + [('Cab', 1, '0'), ('Watts', 1, '0'), ('Amps', 4, ''), ('Notes', 4, '')])

    def ckt_fields(self):
        return [('Order', 1, '0'), ('Circuit', 4, ''), ('Box', 4, ''), ('Ckt', 1, '0'), ('Bates', 4, ''), ('Leg', 4, ''),
                ('Feeds', 4, ''), ('Cab', 1, '0'), ('Watts', 1, '0'), ('Amps', 4, ''), ('Route m', 4, ''),
                ('Stinger ft', 1, '0'), ('Notes', 4, '')]

    def setup(self):
        ctx = self.ctx
        have = layers.classes()
        new = [c for c in self.MYCLS if c not in have]
        if self.apply:
            for c in self.MYCLS:
                vs.NameClass(c)
            vs.NameClass(self.orig_class)
        self.log(self.would + 'make classes', new)
        for name, fields in ((self.REC_BOX, self.box_fields()), (self.REC_CKT, self.ckt_fields())):
            if records.has_record(name):
                continue
            if self.apply:
                records.ensure_record(ctx, name, [(f, t, d) for f, t, d in fields])
            self.log('record ' + ('created' if self.apply else 'would be created'), name)
        lay = vs.GetObject(self.LAY)
        if not ok(lay):
            if self.apply:
                lay = vs.CreateLayer(self.LAY, 1)
            self.log('layer ' + ('created' if self.apply else 'would be created'), self.LAY)
        if self.apply:
            try:
                vs.SetLScale(lay, self.cfg['layer_scale'])
            except Exception as ex:
                self.log('SetLScale failed', tbs(ex))
            self.log('cleared', layers.clear_layer(ctx, self.LAY), 'objects on', self.LAY)
        else:
            self.log('would clear', len(objects.objs(self.LAY)) if ok(lay) else 0, 'objects on', self.LAY)

    # ------------------------------------------------------------ 2. whips
    def whips(self):
        ctx, cfg, u = self.ctx, self.cfg, mm()
        wc = cfg['whip_cables']
        args = self.bates_args()
        if self.apply:
            vs.Layer(wc['layer'])
        made = {}
        makes = [r for r in wc['runs'] if r.get('action') == 'make']
        for run in wc['runs']:
            key = (run['from'], run['to'])
            name = '%s>%s' % key
            pts = self.WR[key]
            c = self.cable(*key)
            make = run.get('action') == 'make'
            src = None
            if not c and not make:
                self.log('!! no cable', key)
                continue
            if not c:
                src = self.cable(*run['copy_of'])
                if not src:
                    self.log('!! no source cable', tuple(run['copy_of']), 'to copy for', key)
                    continue
            if not self.apply:
                h = c['h'] if c else src['h']
                pr = cables.plan_parts(h, pts, *args)
                pr = dict([(k, pr[k]) for k in ('route_ft', 'spare', 'swag', 'need', 'parts', 'total')])
                if c:
                    now = cables.same_path(cables.path_pts(h), cables.to_local(h, pts))
                    self.log('would %s %s > %s  path now as planned %s  parts now %r  %s' % (
                        're-route (cable exists)' if make else 'reroute', key[0], key[1], now,
                        vs.GetRField(h, CABLE, 'UsedPartsOrdered'), pr))
                else:
                    self.log('would make whip cable %s > %s as a copy of %s > %s  %s' % (
                        key[0], key[1], run['copy_of'][0], run['copy_of'][1], pr))
                if make:
                    made[key] = None
                continue
            if c and not make:
                h = c['h']
                before = {'loc': cables.loc(h), 'pts': cables.path_pts(h),
                          'parts': vs.GetRField(h, CABLE, 'UsedPartsOrdered')}
                okp, t, same, got = cables.set_path(ctx, h, pts)
                vs.SetRField(h, CABLE, 'RebuildCableParts', 'False')
                vs.ResetObject(h)
                pr = cables.set_parts(ctx, h, pts, *args)
                vs.ResetObject(h)
                same2 = all([math.dist(p, q) < 2.0 for p, q in zip(cables.path_pts(h), got)])
                self.RESULT['cables'][name] = {'before': before, 'set': [str(okp), t, same], 'after_reset_same': same2,
                                               'loc': cables.loc(h), 'parts': pr}
                self.log('rerouted %s > %s  read-back %s  after reset %s  %s' % (key[0], key[1], same, same2, pr))
                continue
            if c:
                h = c['h']
                self.log('whip cable exists, re-route only', key)
            else:
                h = vs.HDuplicate(src['h'], 0, 0)
                if not ok(h):
                    h = vs.CreateDuplicateObject(src['h'], vs.GetLayer(src['h']))
                if not ok(h) or vs.GetObjectUuid(h) == src['uuid']:
                    self.log('!! duplicate failed for', key)
                    continue
                a, b = self.DIST[key[0]], self.DIST[key[1]]
                L = cables.loc(h)
                dx, dy = a['x'] - L[0], a['y'] - L[1]
                if abs(dx) + abs(dy) > 1.0:
                    vs.Move3DObj(h, dx * u, dy * u, 0)
                for fn, v in (('StartObjectName', key[0]), ('EndObjectName', key[1]), ('StartObjectUUID', a['uuid']),
                              ('EndObjectUUID', b['uuid']), ('StartObjectPort', '-1'), ('EndObjectPort', '-1'),
                              ('__StartConnectorUUID', run.get('start_socket', '')),
                              ('__EndConnectorUUID', (wc.get('sockets') or {}).get('box_input', '')),
                              ('LoadID', wc.get('load_id', ''))):
                    vs.SetRField(h, CABLE, fn, v)
                self.CAB.append({'h': h, 'a': key[0], 'b': key[1], 'uuid': vs.GetObjectUuid(h), 'sym': wc.get('symbol', '')})
                self.log('whip cable made', key, 'uuid', vs.GetObjectUuid(h), 'from', src['uuid'])
            okp, t, same, got = cables.set_path(ctx, h, pts)
            vs.SetRField(h, CABLE, 'RebuildCableParts', 'False')
            vs.ResetObject(h)
            pr = cables.set_parts(ctx, h, pts, *args)
            vs.ResetObject(h)
            made[key] = h
            self.RESULT['cables'][name] = {'set': [str(okp), t, same], 'loc': cables.loc(h), 'parts': pr,
                                           'uuid': vs.GetObjectUuid(h),
                                           'start': vs.GetRField(h, CABLE, 'StartObjectName'),
                                           'end': vs.GetRField(h, CABLE, 'EndObjectName')}
            self.log('whip cable %s > %s  read-back %s  %s' % (key[0], key[1], same, pr))
        # connections on the distributors
        conns = wc.get('connections') or []
        if not conns:
            return
        if len(made) != len(makes):
            self.log('!! distributor connections not set: %d of %d whip cables are there' % (len(made), len(makes)))
            return
        if not self.apply:
            self.log('would set distributor connections', [(b, f, k) for b, f, k in conns])
            return
        byname = dict([('%s>%s' % k, h) for k, h in made.items()])
        boxes = []
        for box, fn, name in conns:
            vs.SetRField(self.DIST[box]['h'], DISTR, fn, vs.GetObjectUuid(byname[name]))
            if box not in boxes:
                boxes.append(box)
        for box in boxes:
            vs.ResetObject(self.DIST[box]['h'])
        for key, h in made.items():
            same = cables.same_path(cables.path_pts(h), cables.to_local(h, self.WR[key]))
            self.log('after distributor reset', key, 'path still as drawn', same)
        self.log('connections now', [(box, fn, vs.GetRField(self.DIST[box]['h'], DISTR, fn)) for box, fn, name in conns])

    # ------------------------------------------------------------ 3. box records
    def box_records(self):
        ctx = self.ctx
        old = []

        def find(h):
            if records.on_object(h, self.REC_BOX):
                old.append(h)
        vs.ForEachObject(find, "(PON='%s')" % DISTR)
        if not self.apply:
            self.log('would set box records', len(self.BOXROW), 'old removed', len(old))
            return
        for h in old:
            records.untag(ctx, h, self.REC_BOX)
        for box, r in self.BOXROW.items():
            f = {'Order': str(r['Order']), 'Box': box, 'Fed From': r['Fed From'], 'Leg': r['Leg'], 'Cab': str(r['Cab']),
                 'Watts': str(r['Watts']), 'Amps': r['Amps'], 'Notes': self.cfg['records'].get('box_note', '')}
            for k, v in enumerate(r['cells'], start=1):
                f['Ckt %d' % k] = v
            records.tag(ctx, self.DIST[box]['h'], self.REC_BOX, f)
        self.log('box records set', len(self.BOXROW), 'old removed', len(old))

    # ------------------------------------------------------------ 4. the map (world mm on the map layer)
    def draw_map(self):
        ctx, cfg, u = self.ctx, self.cfg, mm()
        mp = cfg['map']
        Y, CW, CH, SCR, DIST = self.Y, self.CW, self.CH, self.SCR, self.DIST
        C_MAP, C_CKT, C_LBL, C_BOX = self.C_MAP, self.C_CKT, self.C_LBL, self.C_BOX
        MAP_CROP = self.MAP_CROP
        p = Pen(ctx)
        if self.apply:
            vs.Layer(self.LAY)
            vs.NameClass(C_MAP)
        # ground decks (light grey), as on the LED data map
        decks = []

        def dk(h):
            (x1, y1), (x2, y2) = vs.GetBBox(h)              # x is the same in Top/Plan and Front views
            (cx, cy), cz = vs.Get3DCntr(h)
            e = nums(vs.Get3DInfo(h))                       # size along y, x, z
            zt = cz / u + e[2] / u / 2.0
            zb = cz / u - e[2] / u / 2.0
            if zb < 100:
                decks.append((min(x1, x2) / u, max(x1, x2) / u, zt))
        vs.ForEachObject(dk, "(PON='%s')" % DECK)
        for xa, xb, zt in decks:
            p.rect(xa, Y(0), xb, Y(zt), C_MAP, LGREY, 1, LGREY)
        p.poly([(MAP_CROP[0] + 50, Y(0)), (MAP_CROP[2] - 50, Y(0))], C_MAP, DGREY, 10)
        # cabinets: tint by the whip of their circuit
        owner = {}
        for c in self.CKTS:
            for cell in c['load']['cells']:
                owner[cell] = c
        legs = [g['name'] for g in cfg['screens']['legs']]
        for nm, s in SCR.items():
            for i in range(s['hc']):
                for j in range(s['vc']):
                    cx, cz = self.cab(nm, i, j)
                    c = owner.get((nm, i, j))
                    p.rect(cx - CW / 2, Y(cz - CH / 2), cx + CW / 2, Y(cz + CH / 2), C_MAP, GREY, 3,
                           self.WTINT[c['whip']] if c else WHITE)
            top = s['zb'] + s['vc'] * CH
            p.rect(s['xl'], Y(s['zb']), s['xr'], Y(top), C_MAP, BLACK, 14)
            wall = self.walls.get(nm)
            if s['hc'] > 1 and s['vc'] > 1:
                for i in range(s['hc']):
                    cx, cz = self.cab(nm, i, s['vc'] - 1)
                    p.text(cx, Y(cz + 330), 'C%d' % (self.col_label(wall, i) if wall else i + 1), 5, C_LBL, False, 2, 3, DGREY)
            xc = (s['xl'] + s['xr']) / 2.0
            if wall:
                p.text(xc, Y(top + 250), '%s  %d x %d%s' % (nm, s['hc'], s['vc'], wall.get('title_suffix', '')),
                       7, C_LBL, True, 2, 3)
            elif nm in legs:                                # tower legs: name under the ground line
                p.text(xc, Y(-300), nm, 5.5, C_LBL, True, 2, 3)
            else:
                p.text(xc, Y(top + 200), nm, 6, C_LBL, True, 2, 3)
        # circuits: link line through the cabinets in power order, tag on the first cabinet
        rk = cfg['rack']
        for c in self.CKTS:
            L = c['load']
            col = self.WCOL[c['whip']]
            cells = list(L['cells'])
            if L['kind'] == 'leg' and self.flown(c['box']):
                cells = cells[::-1]                         # fed from above: power in at the top cabinet
            if L['kind'] == 'rack':
                rx = rk['centre'][0]
                rz = float(rk['entry_z'])
                p.rect(rx - rk['size'][0] / 2.0, Y(0), rx + rk['size'][0] / 2.0, Y(rz), C_CKT, DGREY, 14, WHITE)
                p.text(rx, Y(420), rk.get('map_label', rk['key']), 5, C_LBL, True, 2, 3)
                tx, tz = rx, rz + 230
            else:
                pts = [(self.cab(n, i, j)[0], Y(self.cab(n, i, j)[1])) for n, i, j in cells]
                if len(pts) > 1:
                    p.poly(pts, C_CKT, col, 18)
                tx, tz = self.cab(*cells[0])
            tg = p.rect(tx - 240, Y(tz - 140), tx + 240, Y(tz + 140), C_CKT, col, 20, WHITE)
            p.text(tx, Y(tz), c['id'], 5, C_CKT, True, 2, 3)
            if self.apply:
                records.tag(ctx, tg, self.REC_CKT, {
                    'Order': str(c['order']), 'Circuit': c['id'], 'Box': c['box'], 'Ckt': str(c['n']),
                    'Bates': 'Bates %d' % c['whip'], 'Leg': c['leg'], 'Feeds': L['short'], 'Cab': str(L['cab']),
                    'Watts': str(int(round(L['watts']))), 'Amps': '%.1f' % c['amps'],
                    'Route m': '%.1f' % (c['m'] / 1000.0), 'Stinger ft': str(c['st'] or 0),
                    'Notes': cfg['records'].get('circuit_note', '')})
                vs.SetName(tg, 'Video power %s' % c['id'])
        # lunch boxes: floor boxes in a strip under the ground line at their plan x, flown boxes at their height
        pit = mp.get('pit')
        for w in self.WN:
            for box in self.WHIPS[w]:
                b = DIST[box]
                z = b['z'] if self.flown(box) else -750.0
                p.rect(b['x'] - 290, Y(z - 170), b['x'] + 290, Y(z + 170), C_BOX, self.WCOL[w], 25, WHITE)
                p.text(b['x'], Y(z), box, 6.5, C_BOX, True, 2, 3)
                if self.flown(box):
                    p.text(b['x'] - 360, Y(z), '%s flown on Tower %s at %s' % (box, self.tower_for(b['x']), ft_in(b['z'])),
                           5, C_LBL, False, 3, 3)
                elif pit and b['y'] < pit['y_below'] and abs(b['x']) < pit['x_within']:
                    p.text(b['x'] + 340, Y(z), pit.get('text', ''), 5, C_LBL, False, 1, 3)
        sides = mp.get('side_labels') or ['STAGE RIGHT (SR)', 'STAGE LEFT (SL)']
        p.text(MAP_CROP[0] + 60, Y(-1060), sides[0], 6.5, C_LBL, True, 1, 3)
        p.text(MAP_CROP[2] - 60, Y(-1060), sides[1], 6.5, C_LBL, True, 3, 3)
        if mp.get('floor_note'):
            p.text(0, Y(-1060), mp['floor_note'], 5, C_LBL, False, 2, 3, DGREY)
        # legend, top left
        x0, z0 = MAP_CROP[0] + 80, mp['crop'][3] - 140.0
        p.text(x0, Y(z0), mp.get('legend_title', ''), 6.5, C_LBL, True, 1, 3)
        for k, w in enumerate(self.WN):
            z = z0 - 240 - k * 205
            p.rect(x0, Y(z - 75), x0 + 380, Y(z + 75), C_LBL, self.WCOL[w], 14, self.WTINT[w])
            p.text(x0 + 480, Y(z), 'Bates %d  leg %s   %s > %s   %.1f kW  %.1f A' % (
                w, self.LEG[w], cfg['distro']['id'], ' > '.join(self.WHIPS[w]), self.WHIPW[w] / 1000.0,
                self.WHIPW[w] / self.VOLT), 6, C_LBL, False, 1, 3)
        # reading notes, top right
        xr = MAP_CROP[2] - 80
        z = mp['crop'][3] - 170.0
        for s in mp.get('notes') or []:
            p.text(xr, Y(z), self.fmt(s), 5.5, C_LBL, False, 3, 3)
            z -= 230.0
        fl = mp.get('flown_leg_note')
        if fl:
            hit = [c for c in self.CKTS if c['load']['key'] == fl['load']]
            if hit and self.flown(hit[0]['box']):
                p.text(xr, Y(z), fl['text'].format(box=hit[0]['box']), 5.5, C_LBL, False, 3, 3)
        self.log('map %s: decks' % ('drawn' if self.apply else 'would be drawn'), len(decks), 'circuits', len(self.CKTS))
        self.log('   map objects (type|class count):', p.summary())

    # ------------------------------------------------------------ 5. the patch worksheet
    def build_ws(self):
        ctx, pw = self.ctx, self.cfg['patch_ws']
        n = self.OUTLETS
        ncol = 8 + n
        ckts = ['Ckt %d' % k for k in range(1, n + 1)]
        head = ['#', 'Box', 'Fed from', 'Leg'] + ckts + ['Cab', 'Watts', 'Amps', 'Done']
        fields = ['Order', 'Box', 'Fed From', 'Leg'] + ckts + ['Cab', 'Watts', 'Amps']
        notes = [self.fmt(s) for s in pw.get('notes') or []]
        if len(pw['widths']) != ncol:
            raise ValueError('patch_ws.widths needs %d numbers (8 + outlets_per_box), has %d' % (ncol, len(pw['widths'])))
        if not self.apply:
            self.log('would build worksheet', self.WS, '(old one %s)' % ('deleted first' if ok(vs.GetObject(self.WS)) else 'not there'),
                     'rows', len(self.BOXROW), 'total', sum([r['Cab'] for r in self.BOXROW.values()]),
                     sum([r['Watts'] for r in self.BOXROW.values()]))
            for box, r in sorted(self.BOXROW.items(), key=lambda kv: kv[1]['Order']):
                self.log('   ', ' | '.join([str(r['Order']), box, r['Fed From'], r['Leg']] + r['cells']
                                           + [str(r['Cab']), str(r['Watts']), r['Amps']]))
            return None
        F = worksheets.font()
        nrows = 4 + len(notes)
        ws = worksheets.new_ws(ctx, self.WS, nrows, pw['widths'], size=7)

        def cell(r, c, t):
            worksheets.put(ctx, ws, r, c, t)
        cell(1, 2, self.fmt(pw['title']))
        for c, t in enumerate(head, start=1):
            cell(2, c, t)
        try:
            worksheets.db_row(ctx, ws, 3, "(R IN ['%s'])" % self.REC_BOX,
                              [worksheets.rf(self.REC_BOX, f) for f in fields] + ['[  ]'], sort=(1, 0, 0))
        except Exception as ex:
            self.log('sort failed', tbs(ex))
        cell(4, 2, 'Total')
        cell(4, n + 5, '=%s3' % worksheets.col(n + 5))
        cell(4, n + 6, '=%s3' % worksheets.col(n + 6))
        for k, s in enumerate(notes):
            cell(5 + k, 2, s)
        try:
            vs.SetWSCellTextFormat(ws, 1, 1, 1, ncol, F, 9, 1)
            vs.SetWSCellTextFormat(ws, 2, 1, 2, ncol, F, 6, 1)
            vs.SetWSCellBorder(ws, 2, 1, 2, ncol, False, False, True, False, False)
            vs.SetWSCellTextFormat(ws, 4, 1, 4, ncol, F, 7, 1)
            if notes:
                vs.SetWSCellTextFormat(ws, 5, 1, nrows, ncol, F, 6, 0)
        except Exception as ex:
            self.log('format', tbs(ex))
        vs.RecalculateWS(ws)
        k = vs.GetWSSubrowCount(ws, 3)
        rows = [[vs.GetWSSubrowCellString(ws, 3, j, s).strip() for j in range(1, ncol)] for s in range(1, k + 1)]
        self.log('worksheet', self.WS, 'rows', k, 'total', vs.GetWSCellStringN(ws, 4, n + 5), vs.GetWSCellStringN(ws, 4, n + 6))
        for r in rows:
            self.log('   ', ' | '.join(r))
        return ws

    # ------------------------------------------------------------ 6. the summary worksheet
    def sum_cells(self):
        """Every cell of the summary as (row, col, text), and the row numbers the formats need."""
        sm = self.cfg['summary']
        cells = [(1, 1, self.fmt(sm['title']))]
        for c, t in enumerate(sm['head'], start=1):
            cells.append((2, c, t))
        r = 3
        for lab, w, a, b, cc in self.SUM:
            cells += [(r, 1, lab), (r, 2, '%.1f' % (w / 1000.0)), (r, 3, '%.0f' % a), (r, 4, '%.0f' % b), (r, 5, '%.0f' % cc)]
            r += 1
        first_total = r
        for lab, vals in ((sm['rows']['total'], self.TOT), (sm['rows']['half'], self.HALF)):
            cells.append((r, 1, self.fmt(lab)))
            for c, v in enumerate(vals, start=2):
                cells.append((r, c, ('%.1f' % (v / 1000.0)) if c == 2 else '%.0f' % v))
            r += 1
        first_note = r
        for s in sm.get('notes') or []:
            cells.append((r, 1, self.fmt(s)))
            r += 1
        return cells, first_total, first_note, r - 1

    def build_sum(self):
        ctx, sm = self.ctx, self.cfg['summary']
        cells, first_total, first_note, nrows = self.sum_cells()
        ncol = len(sm['widths'])
        if not self.apply:
            self.log('would build worksheet', self.WS_SUM,
                     '(old one %s)' % ('deleted first' if ok(vs.GetObject(self.WS_SUM)) else 'not there'), 'rows', nrows)
            for r in range(1, nrows + 1):
                self.log('   ', ' | '.join([t for rr, c, t in cells if rr == r]))
            return None
        F = worksheets.font()
        ws = worksheets.new_ws(ctx, self.WS_SUM, nrows, sm['widths'], size=7)
        for r, c, t in cells:
            worksheets.put(ctx, ws, r, c, t)
        try:
            vs.SetWSCellTextFormat(ws, 1, 1, 1, ncol, F, 8, 1)
            vs.SetWSCellTextFormat(ws, 2, 1, 2, ncol, F, 6, 1)
            vs.SetWSCellBorder(ws, 2, 1, 2, ncol, False, False, True, False, False)
            vs.SetWSCellTextFormat(ws, first_total, 1, first_note - 1, ncol, F, 7, 1)
            if nrows >= first_note:
                vs.SetWSCellTextFormat(ws, first_note, 1, nrows, ncol, F, 6, 0)
        except Exception as ex:
            self.log('sum format', tbs(ex))
        vs.RecalculateWS(ws)
        self.log('summary worksheet built')
        return ws

    # ------------------------------------------------------------ 7. the sheet
    def note_blocks(self):
        over = [c for c in self.CKTS if not c['st']]
        out = []
        for blk in self.cfg['notes']:
            lines = [self.fmt(s) for s in blk.get('lines', [])]
            if over and blk.get('over_line'):
                lines.append(self.fmt(blk['over_line']))
            out.append((blk.get('head', ''), lines))
        return out

    def build_sheet(self):
        ctx, cfg, sh = self.ctx, self.cfg, self.cfg['sheet']
        SHEET, L0, B0, T0 = self.SHEET, self.L0, self.B0, self.T0
        show = ctx.show if isinstance(ctx.show, dict) else {}
        template = sh.get('title_block_from') or (show.get('title_block') or {}).get('template_sheet')
        scale = float(cfg['layer_scale'])
        tb = sh['table']
        x1, y1, x2, y2 = self.MAP_CROP
        w, h = (x2 - x1) / scale, (y2 - y1) / scale
        want = (L0, T0 - h, L0 + w, T0)              # where place_vp puts the crop
        top = want[1] - tb['gap']
        blocks = self.note_blocks()
        if not self.apply:
            old = vs.GetObject(SHEET)
            self.log('would delete sheet', SHEET, 'with its %d objects' % len(objects.objs(SHEET)) if ok(old) else '(not there)',
                     'and make it again:', repr(self.TITLE))
            if not template or not (ok(vs.GetObject(template)) and layers.title_blocks_on(template)):
                self.log('!! no title block to copy on', template)
            else:
                self.log('would copy the title block from', template)
            self.log('would make the viewport', repr(self.VPTTL), 'showing layer', self.LAY, 'scale 1:%g' % scale)
            self.log('%s vp rect' % SHEET, [round(v, 1) for v in want])
            self.log('would put worksheet', self.WS, 'at left %.1f top %.1f, at most %.1f x %.1f' % (L0, top, tb['max_w'], top - B0))
            for head, lines in blocks:
                self.log('would note |', head)
                for s in lines:
                    self.log('would note |', s)
            self.log('would move', SHEET, 'to sit after', sh['after'],
                     '' if sh['after'] in layers.sheet_order() else '!! which is not a sheet in this file')
            return
        layers.delete_sheet(ctx, SHEET)
        lay = layers.ensure_sheet(ctx, SHEET, self.TITLE, draw.A4['L'])
        if template:
            layers.title_block_copy(ctx, SHEET, self.TITLE, SHEET, template)
        else:
            self.log('!! no title block template in the settings')
        vp = vs.CreateVP(lay)
        for ln in layers.design_layers():
            vs.SetVPLayerVisibility(vp, vs.GetObject(ln), 0 if ln == self.LAY else -1)
        for c in self.MYCLS:
            vs.SetVPClassVisibility(vp, c, 0)
        vs.SetVPClassVisibility(vp, 'None', 0)
        vs.SetObjectVariableBoolean(vp, 1005, True)
        vs.SetObjectVariableString(vp, 1032, self.VPTTL)
        like = sh.get('view_like_sheet')
        if like:
            try:
                v4 = objects.viewports_on(like)[0]
                w4, w0 = vs.GetObjectVariableInt(v4, 1007), vs.GetObjectVariableInt(vp, 1007)
                if w0 != w4:
                    vs.SetObjectVariableInt(vp, 1007, w4)
                self.log('%s vp view' % SHEET, vs.GetObjectVariableInt(vp, 1007), like, w4)
            except Exception as ex:
                self.log('view probe', tbs(ex))
        r = viewports.place_vp(ctx, vp, scale, self.MAP_CROP, left_top=(L0, T0))
        self.RECTS[SHEET] = r
        self.log('%s vp rect' % SHEET, [round(v, 1) for v in r])
        top = r[1] - tb['gap']
        img = viewports.ws_to_sheet(ctx, self.WS, SHEET, L0, top, tb['max_w'], top - B0,
                                    max_scale=tb.get('max_scale', 1.0), min_scale=tb.get('min_scale', 0.6))
        xr = L0 + sh.get('notes_x_fallback', 200.0)
        if ok(img):
            try:
                vs.SetWSImgShowDBHeader(img, False, True)
            except Exception as ex:
                self.log('db header', tbs(ex))
            l, b, rr, t = bbmm(img)
            xr = rr + sh.get('notes_gap', 5.0)
            self.RECTS['ws'] = (l, b, rr, t)
        y = top
        vs.Layer(SHEET)
        for k, (head, lines) in enumerate(blocks):
            y = draw.notes(ctx, xr, y - (2.5 if k else 0.0), head, lines, cls=self.NOTE_CLASS)
        layers.move_after(ctx, SHEET, sh['after'])

    # ------------------------------------------------------------ 8. the summary on its sheet
    def place_sum(self):
        sm = self.cfg['summary']
        pl = sm['place']
        if not self.apply:
            self.log('would put worksheet', self.WS_SUM, 'on', sm['sheet'], 'at left %.1f top %.1f, at most %.1f x %.1f' % (
                pl['left'], pl['top'], pl['max_w'], pl['top'] - self.B0),
                '' if ok(vs.GetObject(sm['sheet'])) else '!! which is not in this file')
            return
        if not ok(vs.GetObject(sm['sheet'])):
            self.log('!! no sheet', sm['sheet'], 'for the summary')
            return
        img = viewports.ws_to_sheet(self.ctx, self.WS_SUM, sm['sheet'], pl['left'], pl['top'], pl['max_w'],
                                    pl['top'] - self.B0, max_scale=pl.get('max_scale', 1.0),
                                    min_scale=pl.get('min_scale', 0.55))
        if ok(img):
            self.RECTS['sum'] = bbmm(img)
            self.log('summary on %s' % sm['sheet'], [round(v, 1) for v in bbmm(img)])

    # ------------------------------------------------------------ 9. hide the layer elsewhere
    def hide_elsewhere(self):
        if self.apply:
            layers.hide_elsewhere(self.ctx, self.LAY, self.SHEET)
            return
        n = [0]

        def cb(h):
            if vs.GetLName(vs.GetLayer(h)) != self.SHEET:
                n[0] += 1
        vs.ForEachObject(cb, "(T=VIEWPORT)")
        self.log(self.LAY, 'layer would be hidden in', n[0], 'other viewports')

    # ------------------------------------------------------------ 10. pull lists
    def pull_power(self):
        ctx, pp = self.ctx, self.cfg.get('pull_power')
        if not pp:
            return
        ws = vs.GetObject(pp['worksheet'])
        if not ok(ws):
            self.log('no worksheet', pp['worksheet'])
            return
        nr, nc = vs.GetWSRowColumnCount(ws)
        have = note = anchor = None
        # "anchor" is one text or a list of texts: the first one in the list that a row starts with wins
        # (the section goes above the vendor block when the list has one, else above the closing notes)
        anchors = pp['anchor'] if isinstance(pp['anchor'], (list, tuple)) else [pp['anchor']]
        at = {}
        for r in range(1, nr + 1):
            s = vs.GetWSCellStringN(ws, r, 1)
            if s.startswith(pp['find']):
                have = r
            if pp.get('note_find') and s.startswith(pp['note_find']):
                note = r
            for a in anchors:
                if s.startswith(a):
                    at[a] = r
        for a in anchors:
            if a in at:
                anchor = at[a]
                break
        pulled = int(pp.get('pulled_col', 10))
        counts = {}
        for c in self.CKTS:
            counts[c['st'] or 0] = counts.get(c['st'] or 0, 0) + 1
        planned = [(str(k), str(counts[k])) for k in sorted(counts)]
        if have is None and anchor is None:
            self.log('!! %s: anchor row %r not found, %s' % (pp['worksheet'], pp['anchor'],
                                                             'left alone' if self.apply else 'would be left alone'))
            return
        if not self.apply:
            if have is None:
                self.log('%s: would add the video stinger section at row %d (5 new rows)' % (pp['worksheet'], anchor))
                if note is not None and note >= anchor:
                    note += 5
            else:
                self.log('%s: video stinger section is at row %d, left as it is' % (pp['worksheet'], have))
            if note is not None and pp.get('note'):
                was = vs.GetWSCellStringN(ws, note - (5 if have is None and note - 5 >= anchor else 0), 1)
                self.log('%s: note row %d %s' % (pp['worksheet'], note,
                                                 'already right' if was == pp['note'] else 'would become %r' % pp['note']))
            self.log('%s stingers would be' % pp['worksheet'], planned, 'total', len(self.CKTS))
            if pp.get('fit'):
                self.log('would refit', pp['worksheet'], 'inside %.1f x %.1f' % tuple(pp['fit']))
            return
        F = worksheets.font()
        if have is None:
            vs.InsertWSRows(ws, anchor, 5)
            r = anchor
            worksheets.put(ctx, ws, r, 1, pp['title'])
            for c, t in ((1, 'Length ft'), (2, 'Qty'), (pulled, 'Pulled')):
                worksheets.put(ctx, ws, r + 1, c, t)
            cells = [worksheets.rf(self.REC_CKT, 'Stinger ft'), '=COUNT'] + [None] * (pulled - 3) + ['[  ]']
            worksheets.db_row(ctx, ws, r + 2, "(R IN ['%s'])" % self.REC_CKT, cells, sort=(1, 0, 0), summ=(1, 0, 0))
            worksheets.put(ctx, ws, r + 3, 1, 'Total stingers')
            worksheets.put(ctx, ws, r + 3, 2, '=B%d' % (r + 2))
            try:
                vs.SetWSCellTextFormat(ws, r, 1, r + 4, nc, F, 7, 0)
                vs.SetWSCellTextFormat(ws, r, 1, r, nc, F, 7, 1)
                vs.SetWSCellTextFormat(ws, r + 1, 1, r + 1, nc, F, 6, 1)
                vs.SetWSCellBorder(ws, r + 1, 1, r + 1, nc, False, False, True, False, False)
                vs.SetWSCellTextFormat(ws, r + 3, 1, r + 3, nc, F, 7, 1)
            except Exception as ex:
                self.log('pull format', tbs(ex))
            have = r
            if note is not None and note >= anchor:
                note += 5
            self.log('%s: video stinger section added at row' % pp['worksheet'], r)
        if note is not None and pp.get('note'):
            if vs.GetWSCellStringN(ws, note, 1) != pp['note']:
                worksheets.put(ctx, ws, note, 1, pp['note'])
                self.log('%s: note row %d updated' % (pp['worksheet'], note))
        vs.RecalculateWS(ws)
        k = vs.GetWSSubrowCount(ws, have + 2)
        self.log('%s stingers' % pp['worksheet'],
                 [(vs.GetWSSubrowCellString(ws, have + 2, 1, s), vs.GetWSSubrowCellString(ws, have + 2, 2, s))
                  for s in range(1, k + 1)], 'total', vs.GetWSCellStringN(ws, have + 3, 2))
        if pp.get('fit'):
            viewports.refit_ws(ctx, pp['worksheet'], pp['fit'][0], pp['fit'][1])

    def pull_totals(self):
        pt = self.cfg.get('pull_totals')
        if not pt:
            return
        ws = vs.GetObject(pt['worksheet'])
        if not ok(ws):
            return
        nr, nc = vs.GetWSRowColumnCount(ws)
        hit = 0
        for r in range(1, nr + 1):
            s = vs.GetWSCellStringN(ws, r, 1)
            if not s.startswith(pt['find']):
                continue
            if s == pt['text']:
                self.log('%s note row %d already right' % (pt['worksheet'], r))
                continue
            hit += 1
            if self.apply:
                worksheets.put(self.ctx, ws, r, 1, pt['text'])
            self.log('%s note row %d %s' % (pt['worksheet'], r, 'updated' if self.apply else 'would be updated'))
        if self.apply and hit:
            vs.RecalculateWS(ws)

    # ------------------------------------------------------------ 11. typed mentions, recalc
    def callout(self):
        co = self.cfg.get('callout')
        if not co:
            return
        n = [0]

        def cb(h):
            t = vs.GetRField(h, 'Callout', 'Text')
            if co['find'] in t and co['done_if'] not in t:
                if self.apply:
                    vs.SetRField(h, 'Callout', 'Text', t.replace(co['find'], co['replace']))
                    vs.ResetObject(h)
                n[0] += 1
        vs.ForEachObject(cb, "(L='%s') & (PON='Callout')" % co['layer'])
        self.log('callout ' + ('updated' if self.apply else 'would be updated'), n[0])

    def cover_note(self):
        cn = self.cfg.get('cover_note')
        if not cn:
            return
        lay = vs.GetObject(cn['sheet'])
        if not ok(lay):
            self.log('no sheet', cn['sheet'], 'for the cover note')
            return
        label = '%s %s line' % (cn['sheet'], cn['find'].strip('- '))
        for o in objects.objs(cn['sheet'], objects.T_TEXT):
            if not vs.GetText(o).startswith(cn['find']):
                continue
            self.log(label + ':', vs.GetText(o))
            if vs.GetText(o) != cn['text']:
                if self.apply:
                    vs.SetText(o, cn['text'])
                    vs.ResetObject(o)
                    self.log(label + ' now:', vs.GetText(o))
                else:
                    self.log(label + ' would become:', cn['text'])

    def recalc(self):
        ctx, rc = self.ctx, self.cfg.get('recalc') or {}
        tbn = [0]

        def rtb(h):                                 # page numbers follow the sheet order only after a reset
            if self.apply:
                vs.ResetObject(h)
            tbn[0] += 1
        vs.ForEachObject(rtb, "(PON='%s')" % layers.TITLE_BLOCK)
        self.log('title blocks ' + ('reset' if self.apply else 'would be reset'), tbn[0])
        names = [self.WS, self.WS_SUM] + list(rc.get('worksheets') or [])
        there = [nm for nm in names if ok(vs.GetObject(nm))]
        if self.apply:
            for nm in there:
                vs.RecalculateWS(vs.GetObject(nm))
        else:
            self.log('would recalculate', there + [nm for nm in (self.WS, self.WS_SUM) if nm not in there])
        ix = rc.get('index')
        if ix:
            ws = vs.GetObject(ix['worksheet'])
            if ok(ws):
                row, col = int(ix.get('row', 3)), int(ix.get('number_col', 2))
                n = vs.GetWSSubrowCount(ws, row)
                self.log('drawing index rows', n, '%s row' % self.SHEET,
                         [s for s in range(1, n + 1) if vs.GetWSSubrowCellString(ws, row, col, s).strip() == self.SHEET])
                img = vs.GetWSImage(ws)
                if ok(img):
                    l, b, r, t = bbmm(img)
                    self.log('drawing index image (l, b, r, t) mm', [round(v, 1) for v in (l, b, r, t)])
                    if b < self.B0:
                        if self.apply:
                            viewports.refit_ws(ctx, ix['worksheet'], ix.get('max_w', 300.0), t - self.B0)
                        else:
                            self.log('would refit', ix['worksheet'], 'to end above the title strip')
        for nm in rc.get('report') or []:
            w = vs.GetObject(nm)
            img = vs.GetWSImage(w) if ok(w) else None
            if ok(img):
                self.log(nm, 'image (l, b, r, t) mm', [round(v, 1) for v in bbmm(img)])

    # ------------------------------------------------------------ what is there now (dry)
    def existing(self):
        for key in ('pull_power', 'pull_totals'):
            nm = (self.cfg.get(key) or {}).get('worksheet')
            ws = vs.GetObject(nm) if nm else None
            if not ok(ws):
                continue
            nr, nc = vs.GetWSRowColumnCount(ws)
            self.log(nm, 'rows', nr, 'cols', nc)
            for r in range(max(1, nr - 6), nr + 1):
                self.log('   r%d' % r, [vs.GetWSCellFormulaN(ws, r, c) for c in range(0, 3)])
            img = vs.GetWSImage(ws)
            if ok(img):
                self.log('   image on', vs.GetLName(vs.GetLayer(img)), [round(v, 1) for v in bbmm(img)])
        sheet = self.cfg['summary']['sheet']
        for o in objects.objs(sheet):
            self.log('%s object type' % sheet, vs.GetTypeN(o), [round(v, 1) for v in bbmm(o)])
        self.log('existing:', 'layer' if ok(vs.GetObject(self.LAY)) else 'no layer',
                 'sheet' if ok(vs.GetObject(self.SHEET)) else 'no sheet',
                 'ws' if ok(vs.GetObject(self.WS)) else 'no ws', 'recs', records.has_record(self.REC_BOX),
                 records.has_record(self.REC_CKT))

    # ------------------------------------------------------------ the other steps
    def step_labels(self):
        ctx, SHEET = self.ctx, self.SHEET
        v = objects.viewports_on(SHEET)
        if not v:
            self.log('!! no viewport on', SHEET, '(build the sheet first)')
        elif self.apply:
            safe(ctx, 'label ' + SHEET, labels.label, ctx, v[0], SHEET, self.VPTTL, self.cfg['sheet']['label_style'])
        elif ok(labels.find_label(v[0])):
            self.log('would set and place the Drawing Label on', SHEET, repr(self.VPTTL))
        else:
            self.log('would make the Drawing Label on', SHEET, repr(self.VPTTL),
                     'style', repr(self.cfg['sheet']['label_style']), '(then run labels again to place it)')
        if self.apply:
            vs.DSelectAll()
            vs.Layer(SHEET)
        self.log('LABELS %s, errors' % ('done' if self.apply else 'dry'), len(ctx.failures))

    def step_sum(self):
        ctx = self.ctx
        if self.apply:
            safe(ctx, 'sum', self.build_sum)
            safe(ctx, 'place sum', self.place_sum)
            vs.Layer(self.cfg['summary']['sheet'])
        else:
            self.build_sum()
            self.place_sum()
        self.log('SUM %s, errors' % ('done' if self.apply else 'dry'), len(ctx.failures))

    def step_goto(self):
        args = self.ctx.args if isinstance(self.ctx.args, dict) else {}
        goto = args.get('sheet') or self.SHEET
        lay = vs.GetObject(goto)
        if not ok(lay):
            self.ctx.fail('goto: there is no layer or sheet %r' % goto)
            return
        vps = objects.viewports_on(goto) if vs.GetObjectVariableInt(lay, 154) == 2 else []
        if self.apply:
            vs.Layer(goto)
            for v in vps:
                vs.UpdateVP(v)
            self.log('goto', goto)
        else:
            self.log('would go to', goto, 'and update', len(vps), 'viewports')

    def step_build(self):
        ctx = self.ctx
        steps = (('setup', self.setup), ('whips', self.whips), ('boxes', self.box_records), ('map', self.draw_map),
                 ('ws', self.build_ws), ('sum', self.build_sum), ('sheet', self.build_sheet),
                 ('place sum', self.place_sum), ('hide', self.hide_elsewhere), ('pull power', self.pull_power),
                 ('pull totals', self.pull_totals), ('callout', self.callout), ('cover note', self.cover_note),
                 ('recalc', self.recalc))
        if self.apply:
            for nm, fn in steps:
                safe(ctx, nm, fn)
            try:
                vs.NameClass(self.orig_class)
                vs.DSelectAll()
                vs.Layer(self.SHEET)
            except Exception as ex:
                self.log('!! restore', repr(ex))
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

    # ------------------------------------------------------------ the plan file
    def write_plan(self):
        out = []
        for c in self.CKTS:
            d = dict([(k, v) for k, v in c.items() if k not in ('load', 'pts')])
            d.update({'feeds': c['load']['short'], 'cab': c['load']['cab'], 'watts': c['load']['watts']})
            out.append(d)
        data = {'ckts': out, 'boxes': self.BOXROW, 'whips': self.WHIPW, 'legs': self.LEGA, 'summary': self.SUM,
                'tot': self.TOT, 'half': self.HALF, 'stingers': self.ST_TXT,
                'whip_runs': dict([('%s>%s' % k, [[round(v, 1) for v in p] for p in pts]) for k, pts in self.WR.items()]),
                'result': self.RESULT, 'rects': self.RECTS}
        try:
            if not os.path.isdir(self.ctx.dumps_dir):
                os.makedirs(self.ctx.dumps_dir)
            f = open(os.path.join(self.ctx.dumps_dir, 'video_power_plan.json'), 'w', encoding='utf-8')
            try:
                json.dump(data, f, indent=1, default=str)
            finally:
                f.close()
            self.log('plan written to dumps/video_power_plan.json')
        except Exception as ex:
            self.log('!! plan file not written:', repr(ex))

    def run(self):
        ctx = self.ctx
        self.orig_layer = vs.GetLName(vs.ActLayer())
        self.orig_class = vs.ActiveClass()
        self.log('start', ctx.mode if self.step == 'build' else '%s %s' % (ctx.mode, self.step), time.strftime('%H:%M:%S'),
                 'doc', ctx.document, 'layer', self.orig_layer, 'class', self.orig_class)
        if not self.read_model():
            return None
        try:
            self.plan()
            self.plan_summary()
            self.plan_whips()
        except Exception as ex:
            ctx.fail('video power: the plan could not be made: %s' % tbs(ex))
            return None
        {'build': self.step_build, 'labels': self.step_labels, 'sum': self.step_sum, 'goto': self.step_goto}[self.step]()
        self.write_plan()
        if self.warnings:
            self.log('PROBLEMS', self.warnings, '(lines with !!)')
        self.log('end', time.strftime('%H:%M:%S'))
        if ctx.failures:
            return None
        return 'VIDEO POWER %s%s: %d circuits on %d boxes, stingers %s, legs A %.0f B %.0f C %.0f A, problems %d' % (
            '' if self.step == 'build' else self.step + ' ', 'applied' if self.apply else 'dry',
            len(self.CKTS), len(self.BOXROW), self.ST_TXT, self.LEGA['A'], self.LEGA['B'], self.LEGA['C'], self.warnings)


def run(ctx):
    show = ctx.show if isinstance(ctx.show, dict) else {}
    cfg = show.get('video_power')
    if not isinstance(cfg, dict):
        ctx.fail('show.json has no "video_power" settings. Nothing done.')
        return None
    missing = [p for p in REQUIRED if not dig(cfg, p)[0]]
    if missing:
        ctx.fail('show.json "video_power" is missing: %s. Nothing done.' % ', '.join(missing))
        return None
    args = ctx.args if isinstance(ctx.args, dict) else {}
    step = args.get('step', 'build')
    if step not in STEPS:
        ctx.fail('video power: unknown step %r. Use one of %s. Nothing done.' % (step, ', '.join(STEPS)))
        return None
    try:
        job = Job(ctx, cfg, step)
    except Exception as ex:
        ctx.fail('video power: the settings could not be read: %s' % tbs(ex))
        return None
    return job.run()
