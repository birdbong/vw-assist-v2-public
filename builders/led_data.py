# builders/led_data.py
# LED data: which processor port drives which LED cabinets, and the Cat6 home
# run each port needs. Port of led_data.py, with what its three fix scripts
# (led_fix1.py, led_fix2.py, led_fix3.py) corrected built in.
# Every show value is in show.json "led_data".
#
# What it does, in this order (step "build", the default):
#   reads   LED screens, the tower bases of the roof model, stage decks. Reads only.
#   plans   processor ports: at most "ports.columns_per_port" columns per port on
#           the walls, data in at the bottom of the column nearest the rack and
#           snaking up and down; one port per leg; one port for the whole header.
#           Per port: cabinets, pixels, load against the port's limit, a plan
#           route from the video rack, the climb, slack, and a stock home run.
#   1 setup   its four classes, record "LED Data Port", its design layer
#   2 map     the LED data map on its design layer (elevation from FOH): decks,
#             cabinets, one path per port with its tag, arrow and cabinet numbers.
#             The path of each port carries the record.
#   3 plan    on the same layer at real plan coordinates: the video rack and one
#             home run line per port. The longest one carries a "Signal Run"
#             record, so the signal run table and the signal pull list show it.
#   4 table   worksheet "LED Data Patch", one live row per port
#   5 sheet   the LED data sheet (VID-4): title block, map viewport, the table,
#             the notes; moved to sit after its neighbour
#   6 plan vp the viewport on the video plan sheet (VID-1) shows the layer and
#             its classes, and is cropped and placed again
#   7 hide    its design layer hidden in every viewport on other sheets
#   8 cover note, pull fix, recalc: the typed VID line on the cover, the
#             "Total modules" formula of the staging + video pull list, and a
#             recalculation of its table, the drawing index and the signal tables
#
# Other steps, chosen with args (current.json "args": {"step": "..."}):
#   "labels"  the Drawing Labels on the map viewport and on the video plan
#             viewport. Press it TWICE in apply after a build: a new label has
#             no size until the run that made it ends.
#   "goto"    shows a sheet and updates its viewports. {"sheet": "VID-4"}
#
# dry changes nothing in the drawing: no layer switch, no class, no record,
# no object. It reads, plans, and logs the plan in the same lines as the old
# led_data_log.txt, then what is there now, then one "would ..." line for
# everything apply does.
# Both modes write the plan to dumps/led_data_plan.json (the old led_data.json).
# That is a file next to the logs, not a drawing change. No other builder reads it.
#
# Re-run: safe, and it rebuilds. What apply clears first:
#   - every object on its design layer ("layer"), whoever drew it. That is the
#     map and the plan home runs, and with them the "LED Data Port" records
#     and its one "Signal Run" row
#   - the whole LED data sheet ("sheet.number"): the sheet is deleted and made
#     again, so everything on it goes, whoever drew it
#   - its worksheet and the worksheet's image ("worksheet.name")
#   Nothing is deleted on the video plan sheet. Its viewport is set again:
#   layer and class shown, scale, crop, position.
#
# Later passes it wipes or makes stale. Run these again after an apply:
#   - step "labels", twice: the Drawing Label on the map viewport goes with the
#     sheet, and the one on the video plan viewport sits where the old crop was
#   - check markers (builders/marks.py): the markers on the LED data sheet are
#     deleted with the sheet, and the marker round the video plan viewport is
#     measured from its crop
#   - anything drawn or typed by hand on the LED data sheet or on its design
#     layer, and hand edits to cells of its worksheet (put wording in show.json)
#   - page numbers: the sheet is new, so title blocks and the drawing index
#     show the right page only after a later run (event_text resets title blocks)
#   - the signal run table and the signal pull list are recalculated here, but
#     their images are not refitted. If a row was added, look at those sheets.
#
# Order: after event_text, before video_power, before marks.
#   - It depends on nothing another builder writes. It reads the LED screens,
#     the roof model and the decks.
#   - video_power comes after it: that builder copies the VIEW of its map
#     viewport from the viewport on this sheet ("view_like_sheet": "VID-4"
#     there, vpower.py line 1086), and this builder deletes and remakes the sheet.
#
# It leaves the view on the sheet it built and the active class as it found it.
#
# Settings: show.json "led_data". Also read from the show, because they are the
# same thing there:
#   video_power.screens      which screens are walls, the header, legs, and
#                            which wall counts its columns from the other end
#   video_power.cabinet_mm   [width, height] of one LED cabinet
#   video_power.rack         centre and size of the video rack
#   video_power.routes.towers  the tower the header's home run climbs
#   video_power.classes.notes  the class of the sheet notes
#   video_power.sheet.label_style   the Drawing Label style
#   video_power.map.side_labels     STAGE RIGHT (SR) / STAGE LEFT (SL)
# The event name and date are not used: nothing this builder draws holds them.
# Keys of "led_data":
#   layer, layer_scale, viewport_scale   its design layer, that layer's scale, the
#                           scale of the two viewports (48 and 96)
#   classes                 map, path, labels, home_run
#   record                  name, note (the Notes field of each port)
#   pixels_default          [h, v] pixels of a cabinet when the screen does not say
#   ports                   columns_per_port, max_px, processors {key: {name, input,
#                           colours [[r, g, b], [r, g, b]]}}, order [{screen, proc,
#                           side US|SR|SL, enter left|right, title [...]} or
#                           {header: true, proc, side HDR}], header {screen, columns,
#                           data_in, map_note, riser_beside, riser_gap, note_z},
#                           wording {one_column, bottom_cabinet, column_bottom}
#   home_runs               stock_ft, slack, rack_m, text, over_text, colour,
#                           x_sr, x_us, y_us, x_sl, y_branch, tower,
#                           tower_probe {layer, symbol_has, within}
#   map                     origin_y, crop [x1, z1, x2, z2]
#   plan                    rack_title, rack_note, labels {sr, us, sl: {y, text}}
#   signal_run              record, fields {field: text}   (optional)
#   worksheet               name, title, head [...], note, widths [...]
#   sheet                   number, title, after, title_block_from, viewport_title,
#                           view_like_sheet, show_classes {prefixes, names},
#                           table {gap, max_w, max_scale, min_scale}, notes_gap,
#                           notes_x_fallback
#   notes                   [{head, lines [...]}]  the note blocks on the sheet
#   plan_sheet              number, crop [x1, y1, x2, y2], viewport_title
#   cover_note, pull_fix, recalc   optional, see docs/builders.md
# Texts can hold {names}: n_ports, m_ports, x_ports, sheet, plan_sheet, pulls,
# links, links_vertical, links_side, links_long, longest, route_min, route_max,
# hdr_port, cols, max_cab, max_px, port_max, stock, cabinets, pixels.
import os
import json
import math
import time
import vs
from vwa.base import ok, mm, nums, c16, tbs, safe, dig, FT_MM, BLACK, GREY, LGREY, DGREY
from vwa import draw, layers, viewports, labels, worksheets, records, objects
from vwa.draw import Pen
from vwa.objects import bbmm

WHITE = c16(255, 255, 255)
STEPS = ('build', 'labels', 'goto')
LED = 'LED Screen'
DECK = 'Stage Deck'
SIDES = ('US', 'SR', 'SL', 'HDR')
# the fields of the port record, in the order of the table's columns
FIELDS = (('Order', 1, '0'), ('Port', 4, ''), ('Processor', 4, ''), ('Screen', 4, ''), ('Columns', 4, ''),
          ('Cabinets', 1, '0'), ('Pixels', 1, '0'), ('Load', 4, ''), ('Data In', 4, ''), ('Home Run', 4, ''),
          ('Need', 4, ''), ('Notes', 4, ''))
REQUIRED = (
    'layer', 'layer_scale', 'viewport_scale', 'classes.map', 'classes.path', 'classes.labels', 'classes.home_run',
    'record.name', 'pixels_default', 'ports.columns_per_port', 'ports.max_px', 'ports.processors', 'ports.order',
    'ports.header.screen', 'ports.header.columns', 'ports.header.data_in', 'ports.wording.one_column',
    'ports.wording.bottom_cabinet', 'ports.wording.column_bottom', 'home_runs.stock_ft', 'home_runs.slack',
    'home_runs.rack_m', 'home_runs.text', 'home_runs.over_text', 'home_runs.colour', 'home_runs.x_sr',
    'home_runs.x_us', 'home_runs.y_us', 'home_runs.x_sl', 'home_runs.y_branch', 'home_runs.tower',
    'map.origin_y', 'map.crop', 'plan.rack_title', 'plan.rack_note', 'plan.labels.sr', 'plan.labels.us',
    'plan.labels.sl', 'worksheet.name', 'worksheet.title', 'worksheet.head', 'worksheet.widths',
    'sheet.number', 'sheet.title', 'sheet.after', 'sheet.viewport_title', 'sheet.table', 'notes',
    'plan_sheet.number', 'plan_sheet.crop', 'plan_sheet.viewport_title',
)
# what it reads from the video power settings (the same things, kept in one place)
SHARED = ('screens.walls', 'screens.header.names', 'screens.legs', 'cabinet_mm', 'rack.centre', 'rack.size',
          'routes.towers', 'classes.notes', 'sheet.label_style')


def plen(pts):
    """Length of a 2D polyline."""
    return sum([math.hypot(pts[k + 1][0] - pts[k][0], pts[k + 1][1] - pts[k][1]) for k in range(len(pts) - 1)])


def groups(hc, near_left, size):
    """Column indexes in groups of `size`, counted from the end the data comes in at.
    Each group lists its columns in data order. The groups come back left to right."""
    idx = list(range(hc)) if near_left else list(range(hc - 1, -1, -1))
    gs = [idx[k:k + size] for k in range(0, hc, size)]
    gs.sort(key=lambda g: min(g))
    return gs


def snake_seq(name, cols, vc):
    """Cabinets (screen, column, row) of these columns: up the first, down the next."""
    seq = []
    for k, i in enumerate(cols):
        rows = list(range(vc)) if k % 2 == 0 else list(range(vc - 1, -1, -1))
        seq += [(name, i, j) for j in rows]
    return seq


class Job(object):
    def __init__(self, ctx, cfg, vp_cfg, step):
        self.ctx = ctx
        self.cfg = cfg
        self.vp = vp_cfg
        self.step = step
        self.apply = ctx.apply
        self.would = '' if ctx.apply else 'would '
        self.warnings = 0
        self.LAY = cfg['layer']
        cl = cfg['classes']
        self.C_MAP, self.C_PATH, self.C_LBL, self.C_RUN = cl['map'], cl['path'], cl['labels'], cl['home_run']
        self.MYCLS = [self.C_MAP, self.C_PATH, self.C_LBL, self.C_RUN]
        self.NOTE_CLASS = vp_cfg['classes']['notes']
        self.REC = cfg['record']['name']
        self.WS = cfg['worksheet']['name']
        self.SHEET, self.TITLE = cfg['sheet']['number'], cfg['sheet']['title']
        self.VPTTL = cfg['sheet']['viewport_title']
        self.PLAN_SHEET = cfg['plan_sheet']['number']
        self.VPSCALE = float(cfg['viewport_scale'])
        self.CW, self.CH = [float(v) for v in vp_cfg['cabinet_mm']]
        self.OY = float(cfg['map']['origin_y'])
        c = cfg['map']['crop']
        self.MAP_CROP = (c[0], self.OY + c[1], c[2], self.OY + c[3])
        self.PLAN_CROP = tuple([float(v) for v in cfg['plan_sheet']['crop']])
        self.L0, self.B0, self.R0, self.T0 = draw.area('L')
        hr = cfg['home_runs']
        self.HR = hr
        self.STOCK = sorted([int(f) for f in hr['stock_ft']])
        rk = vp_cfg['rack']
        self.RACK = (float(rk['centre'][0]), float(rk['centre'][1]))
        self.RK_W, self.RK_D = float(rk['size'][0]), float(rk['size'][1])
        self.EXIT = (self.RACK[0] - self.RK_W / 2.0, self.RACK[1])
        tw = vp_cfg['routes']['towers']
        if hr['tower'] not in tw:
            raise ValueError('home_runs.tower %r is not in video_power.routes.towers %s' % (hr['tower'], sorted(tw)))
        self.TOWER = [float(tw[hr['tower']][0]), float(tw[hr['tower']][1])]
        self.RUN_COL = c16(*hr['colour'])
        self.PROC = {}
        for key, p in cfg['ports']['processors'].items():
            self.PROC[key] = {'name': p['name'], 'input': p.get('input', ''),
                              'colours': [c16(*col) for col in p['colours']]}
        for e in cfg['ports']['order']:
            if e.get('proc') not in self.PROC:
                raise ValueError('ports.order: %r is on processor %r, which is not in ports.processors' % (
                    e.get('screen', 'header'), e.get('proc')))
            if e.get('side') not in SIDES:
                raise ValueError('ports.order: %r needs "side": one of %s' % (e.get('screen', 'header'), ', '.join(SIDES)))
        sc = vp_cfg['screens']
        self.walls = dict([(w['name'], w) for w in sc['walls']])
        self.legs = [g['name'] for g in sc['legs']]
        self.headers = list(sc['header']['names'])
        self.SCR, self.PORTS = {}, []
        self.LINKS = {'vertical': 0, 'side': 0, 'long': 0}
        self.RECTS = {}
        self.words = {}

    # ------------------------------------------------------------ small things
    def log(self, *parts):
        text = ' '.join([str(p) for p in parts])
        if '!!' in text:
            self.warnings += 1
        self.ctx.log(*parts)

    def Y(self, z):
        return self.OY + z

    def fmt(self, text, **more):
        words = dict(self.words)
        words.update(more)
        try:
            return str(text).format(**words)
        except Exception as ex:
            self.log('!! text has a {name} this builder does not know:', repr(text), repr(ex))
            return str(text)

    def cab(self, name, i, j):
        s = self.SCR[name]
        return (s['xl'] + (i + 0.5) * self.CW, s['zb'] + (j + 0.5) * self.CH)

    def col_label(self, name, i):
        w = self.walls.get(name)
        if w and w.get('mirror_columns'):       # column 1 is the outer (page-right) end, as in the power notes
            return 'C%d' % (self.SCR[name]['hc'] - i)
        return 'C%d' % (i + 1)

    # ------------------------------------------------------------ read the model
    def read_model(self):
        """False (after ctx.fail) when the model does not hold what the plan needs."""
        cfg, u = self.cfg, mm()
        pxd = cfg['pixels_default']
        off_view = [0]

        def rd(h):
            nm = vs.GetName(h)
            try:
                # Position and size come from the 3D centre and size, which do not depend
                # on the view. GetBBox (the old script) does: in a Front view its y is the height.
                (cx, cy), cz = vs.Get3DCntr(h)
                e = nums(vs.Get3DInfo(h))                   # size along y, x, z
                hc = int(float(vs.GetRField(h, LED, 'HCount')))
                vc = int(float(vs.GetRField(h, LED, 'VCount')))
                pxh = int(float(vs.GetRField(h, LED, 'PixPerModH') or pxd[0]))
                pxv = int(float(vs.GetRField(h, LED, 'PixPerModV') or pxd[1]))
                xc = cx / u
                yback = cy / u + e[0] / u / 2.0
                try:
                    (x1, y1), (x2, y2) = vs.GetBBox(h)
                    if abs(max(y1, y2) / u - yback) > 5.0 or abs((x1 + x2) / 2.0 / u - xc) > 5.0:
                        off_view[0] += 1
                except Exception:
                    pass
                self.SCR[nm] = {'xl': xc - hc * self.CW / 2.0, 'xr': xc + hc * self.CW / 2.0, 'yback': yback,
                                'yfront': cy / u - e[0] / u / 2.0, 'zb': cz / u - vc * self.CH / 2.0, 'hc': hc,
                                'vc': vc, 'px': pxh * pxv}
            except Exception as ex:
                self.log('!! screen', repr(nm), 'could not be read:', repr(ex))
        vs.ForEachObject(rd, "(PON='%s')" % LED)
        need = []
        for e in cfg['ports']['order']:
            need += self.headers if e.get('header') else [e.get('screen')]
        beside = cfg['ports']['header'].get('riser_beside')
        if beside and [e for e in cfg['ports']['order'] if e.get('header')]:
            need.append(beside)
        for n in sorted(self.SCR, key=lambda k: self.SCR[k]['xl']):
            s = self.SCR[n]
            self.log('screen %-11s x %8.1f..%8.1f  yback %7.1f  zb %7.1f  %dx%d  %d px/cab' % (
                n, s['xl'], s['xr'], s['yback'], s['zb'], s['hc'], s['vc'], s['px']))
        missing = [n for n in need if n not in self.SCR]
        if missing:
            self.log('MISSING SCREENS', missing)
            self.ctx.fail('led data: LED screens not found in the drawing: %s. Nothing done.' % missing)
            return False
        if off_view[0]:
            self.log('note: GetBBox does not match the 3D size on %d screens, so the view is not Top/Plan. '
                     'The 3D size is used, the plan is the same in any view.' % off_view[0])
        not_planned = [n for n in sorted(self.SCR) if n not in need]
        if not_planned:
            self.log('!! LED screens in the drawing that are on no port (not in ports.order):', not_planned)
        px = sorted(set([self.SCR[n]['px'] for n in need]))
        if len(px) > 1:
            self.log('!! the screens do not all have the same pixels per cabinet:', px, '(each port uses its own screen)')
        self.read_tower()
        return True

    def read_tower(self):
        """The tower the header's home run climbs, from the roof model: the tower
        base symbol nearest the point in the settings. The settings' point when
        the model has none near it."""
        pr = self.HR.get('tower_probe')
        if pr:
            u = mm()
            best = []
            near = self.TOWER

            def tw(h):
                if pr['symbol_has'] in vs.GetSymName(h):
                    v = nums(vs.GetSymLoc3D(h))
                    best.append((abs(v[0] / u - near[0]) + abs(v[1] / u - near[1]), v[0] / u, v[1] / u))
            try:
                vs.ForEachObject(tw, "(L='%s') & (T=SYMBOL)" % pr['layer'])
                best.sort()
                self.log('tower bases', [(round(b[1]), round(b[2])) for b in best])
                if best and best[0][0] < float(pr.get('within', 1500)):
                    self.TOWER = [best[0][1], best[0][2]]
                else:
                    self.log('!! no tower base within %g mm of %s on layer %s, the settings\' point is used' % (
                        float(pr.get('within', 1500)), [round(v) for v in near], pr['layer']))
            except Exception as ex:
                self.log('!! tower probe failed', tbs(ex))
        self.log('Tower %s at' % self.HR['tower'], [round(v) for v in self.TOWER])

    # ------------------------------------------------------------ ports
    def route(self, p):
        """Plan route of a port's home run from the rack to under its first cabinet."""
        hr = self.HR
        nm, i, j = p['seq'][0]
        s = self.SCR[nm]
        cx, cz = self.cab(nm, i, j)
        ty = s['yback']
        E = self.EXIT
        X_SR, X_US, Y_US, X_SL, Y_BR = hr['x_sr'], hr['x_us'], hr['y_us'], hr['x_sl'], hr['y_branch']
        if p['side'] == 'US':
            pts = [E, (X_US, E[1]), (X_US, Y_US), (cx, Y_US), (cx, ty)]
        elif p['side'] == 'SR':
            pts = [E, (X_SR, E[1]), (X_SR, Y_BR), (cx, Y_BR), (cx, ty)]
        elif p['side'] == 'SL':
            pts = [E, (X_US, E[1]), (X_US, Y_US), (X_SL, Y_US), (X_SL, Y_BR), (cx, Y_BR), (cx, ty)]
        else:                                       # header: SR corridor, up the tower, along the front grid
            hy = (s['yback'] + s['yfront']) / 2.0
            pts = [E, (X_SR, E[1]), (X_SR, Y_BR), (self.TOWER[0], Y_BR), (self.TOWER[0], hy), (cx, hy)]
        L = plen(pts) + cz + float(hr['rack_m']) * 1000.0       # climb to the first cabinet's centre height
        need = L * float(hr['slack'])
        fits = [f for f in self.STOCK if f * FT_MM >= need]
        p.update({'pts': pts, 'route_m': L / 1000.0, 'need_m': need / 1000.0, 'pull_ft': fits[0] if fits else None,
                  'climb_mm': cz})

    def plan(self):
        cfg, SCR = self.cfg, self.SCR
        pc = cfg['ports']
        size = int(pc['columns_per_port'])
        hd, wd = pc['header'], pc['wording']
        count = {}
        for e in pc['order']:
            proc = self.PROC[e['proc']]
            if e.get('header'):
                seq = []
                for name in sorted(self.headers, key=lambda n: SCR[n]['xl']):
                    seq += [(name, i, 0) for i in range(SCR[name]['hc'])]
                parts = [(hd['screen'], seq)]
            else:
                name = e['screen']
                s = SCR[name]
                if name in self.walls:
                    if e.get('enter') not in ('left', 'right'):
                        raise ValueError('ports.order: wall %r needs "enter": "left" or "right"' % name)
                    parts = [(name, snake_seq(name, g, s['vc'])) for g in groups(s['hc'], e['enter'] == 'left', size)]
                else:
                    parts = [(name, snake_seq(name, list(range(s['hc'])), s['vc']))]
            for screen, seq in parts:
                count[e['proc']] = count.get(e['proc'], 0) + 1
                n = count[e['proc']]
                self.PORTS.append({'id': '%s%d' % (e['proc'], n), 'proc': proc['name'], 'pnum': n,
                                   'input': proc['input'], 'screen': screen, 'seq': seq, 'side': e['side'],
                                   'key': e['proc'], 'entry': e})
        if not self.PORTS:
            raise ValueError('ports.order gives no ports')
        max_px = float(pc['max_px'])
        for p in self.PORTS:
            self.route(p)
            seq = p['seq']
            p['cab'] = len(seq)
            p['pix'] = sum([SCR[n]['px'] for n, i, j in seq])
            p['load'] = 100.0 * p['pix'] / max_px
            nm0, i0, j0 = seq[0]
            if p['side'] == 'HDR':
                p['cols'] = hd['columns']
                p['data_in'] = hd['data_in']
            elif SCR[nm0]['hc'] == 1:
                p['cols'] = wd['one_column']
                p['data_in'] = wd['bottom_cabinet']
            else:
                labs = sorted(set([int(self.col_label(n, i)[1:]) for n, i, j in seq]))
                p['cols'] = 'C%d-C%d' % (labs[0], labs[-1])
                p['data_in'] = str(wd['column_bottom']).format(col=self.col_label(nm0, i0))
            for a, b in zip(seq[:-1], seq[1:]):
                if a[0] != b[0]:
                    self.LINKS['long'] += 1
                elif a[1] == b[1]:
                    self.LINKS['vertical'] += 1
                else:
                    self.LINKS['side'] += 1
            if p['pull_ft']:
                p['home'] = str(self.HR['text']).format(ft=p['pull_ft'])
            else:
                p['home'] = str(self.HR['over_text']).format(max=self.STOCK[-1])
                self.log('!! %s needs %.1f m, longer than the longest stock home run (%d ft)' % (
                    p['id'], p['need_m'], self.STOCK[-1]))
            p['need_txt'] = '%.1f m (%.0f ft)' % (p['need_m'], p['need_m'] / 0.3048)
            if p['load'] > 100.0:
                self.log('!! OVER CAPACITY', p['id'], '%.0f%% of %d px' % (p['load'], max_px))
        PORTS = self.PORTS
        self.TOTCAB = sum([p['cab'] for p in PORTS])
        self.TOTPX = sum([p['pix'] for p in PORTS])
        pulls = {}
        for p in PORTS:
            pulls[p['pull_ft']] = pulls.get(p['pull_ft'], 0) + 1
        self.PULL_TXT = ', '.join(['%dx %d ft' % (pulls[f], f) for f in sorted([k for k in pulls if k])])
        self.log('ports', len(PORTS), 'cabinets', self.TOTCAB, 'pixels', self.TOTPX, 'links', self.LINKS,
                 'home runs', self.PULL_TXT)
        for p in PORTS:
            self.log('%-3s %-7s %2d %-10s %-8s cab %2d px %6d %3.0f%%  in %-22s route %5.1f m need %5.1f m pull %s ft' % (
                p['id'], p['proc'], p['pnum'], p['screen'], p['cols'], p['cab'], p['pix'], p['load'], p['data_in'],
                p['route_m'], p['need_m'], p['pull_ft']))
        keys = []
        for p in PORTS:
            if p['key'] not in keys:
                keys.append(p['key'])
        for key in keys:
            pp = [p for p in PORTS if p['key'] == key]
            self.log(self.PROC[key]['name'], 'ports', len(pp), 'pixels', sum([p['pix'] for p in pp]))
        self.longest = max(PORTS, key=lambda q: q['need_m'])

        def span(key):
            ids = [p['id'] for p in PORTS if p['key'] == key]
            return ids[0] if len(ids) == 1 else '%s-%s' % (ids[0], ids[-1])
        wall_vc = [SCR[n]['vc'] for n in self.walls if n in SCR] or [1]
        wall_px = [SCR[n]['px'] for n in self.walls if n in SCR] or [0]
        hdr = [p['id'] for p in PORTS if p['side'] == 'HDR']
        self.words = {
            'n_ports': len(PORTS), 'sheet': self.SHEET, 'plan_sheet': self.PLAN_SHEET, 'pulls': self.PULL_TXT,
            'links': sum(self.LINKS.values()), 'links_vertical': self.LINKS['vertical'],
            'links_side': self.LINKS['side'], 'links_long': self.LINKS['long'], 'longest': self.longest['id'],
            'route_min': '%.0f' % min([q['need_m'] for q in PORTS]),
            'route_max': '%.0f' % max([q['need_m'] for q in PORTS]),
            'hdr_port': hdr[0] if hdr else '', 'cols': size, 'max_cab': size * max(wall_vc),
            'max_px': '{:,}'.format(size * max(wall_vc) * max(wall_px)), 'port_max': '{:,}'.format(int(max_px)),
            'stock': '/'.join([str(f) for f in self.STOCK]), 'cabinets': self.TOTCAB, 'pixels': self.TOTPX,
        }
        for key in keys:
            self.words['%s_ports' % key.lower()] = span(key)

    def port_fields(self, k, p):
        note = self.fmt(self.cfg['record'].get('note', ''), input=p['input'], route_m='%.1f' % p['route_m'])
        return {'Order': str(k + 1), 'Port': p['id'], 'Processor': '%s %d' % (p['proc'], p['pnum']),
                'Screen': p['screen'], 'Columns': p['cols'], 'Cabinets': str(p['cab']), 'Pixels': str(p['pix']),
                'Load': '%.0f%%' % p['load'], 'Data In': p['data_in'], 'Home Run': p['home'], 'Need': p['need_txt'],
                'Notes': note}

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
        if not records.has_record(self.REC):
            if self.apply:
                records.ensure_record(ctx, self.REC, [(f, t, d) for f, t, d in FIELDS])
            self.log('record ' + ('created' if self.apply else 'would be created'), self.REC)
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
            vs.Layer(self.LAY)
        else:
            self.log('would clear', len(objects.objs(self.LAY)) if ok(lay) else 0, 'objects on', self.LAY)

    # ------------------------------------------------------------ 2. the map (world mm on the map layer)
    def draw_map(self):
        ctx, cfg, u = self.ctx, self.cfg, mm()
        Y, CW, CH, SCR = self.Y, self.CW, self.CH, self.SCR
        C_MAP, C_PATH, C_LBL = self.C_MAP, self.C_PATH, self.C_LBL
        MAP_CROP = self.MAP_CROP
        hd = cfg['ports']['header']
        p = Pen(ctx)
        self.pen = p
        if self.apply:
            vs.Layer(self.LAY)
        # ground decks, light grey (risers on top of the deck are left out)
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
        # screens, cabinets, names
        titles = dict([(e['screen'], e) for e in cfg['ports']['order'] if e.get('screen')])
        for nm, s in SCR.items():
            for i in range(s['hc']):
                for j in range(s['vc']):
                    cx, cz = self.cab(nm, i, j)
                    p.rect(cx - CW / 2, Y(cz - CH / 2), cx + CW / 2, Y(cz + CH / 2), C_MAP, GREY, 3)
            top = s['zb'] + s['vc'] * CH
            p.rect(s['xl'], Y(s['zb']), s['xr'], Y(top), C_MAP, BLACK, 14)
            if s['hc'] > 1 and s['vc'] > 1:
                for i in range(s['hc']):
                    cx, cz = self.cab(nm, i, s['vc'] - 1)
                    p.text(cx + 120, Y(cz + 300), self.col_label(nm, i), 9, C_LBL, False, 2, 3)
            xc = (s['xl'] + s['xr']) / 2.0
            lines = (titles.get(nm) or {}).get('title')
            if nm in self.walls and lines:
                ids = [q['id'] for q in self.PORTS if q['screen'] == nm]
                kw = {'name': nm, 'hc': s['hc'], 'vc': s['vc'], 'proc': self.PROC[titles[nm]['proc']]['name'],
                      'first': ids[0] if ids else '', 'last': ids[-1] if ids else ''}
                if len(lines) == 1:
                    p.text(xc, Y(top + 232), self.fmt(lines[0], **kw), 12, C_LBL, True, 2, 3)
                else:
                    p.text(xc, Y(top + 470), self.fmt(lines[0], **kw), 14, C_LBL, True, 2, 3)
                    p.text(xc, Y(top + 200), self.fmt(lines[1], **kw), 12, C_LBL, False, 2, 3)
            elif nm in self.headers:
                p.text(xc, Y(top + 180), nm, 11, C_LBL, True, 2, 3)
            else:
                a, b = (nm.rsplit(' ', 1) + [''])[:2]
                p.text(xc, Y(top + 300), ('%s\r%s' % (a, b)) if b else a, 11, C_LBL, True, 2, 3)
        # port paths
        for k, port in enumerate(self.PORTS):
            cols = self.PROC[port['key']]['colours']
            color = cols[(port['pnum'] - 1) % len(cols)]
            pts = [(self.cab(n, i, j)[0], Y(self.cab(n, i, j)[1])) for n, i, j in port['seq']]
            s0 = SCR[port['seq'][0][0]]
            if port['side'] == 'HDR':
                tb = self.tag(pts[0][0] - 700, pts[0][1], port['id'], color)
                lead = [(tb[2], pts[0][1])]
                beside = hd.get('riser_beside')
                rx = SCR[beside]['xl'] - float(hd.get('riser_gap', 250)) if beside else tb[0] - 250.0
                p.poly([(rx, Y(0)), (rx, pts[0][1]), (tb[0], pts[0][1])], C_PATH, color, 10)
                if hd.get('map_note'):
                    p.text(rx - 60, Y(float(hd.get('note_z', 6300))), self.fmt(hd['map_note'], id=port['id']), 11,
                           C_LBL, False, 3, 3)
            else:
                ty = Y(s0['zb'] - 300) if s0['zb'] > 100 else Y(-300)
                tb = self.tag(pts[0][0], ty, port['id'], color)
                lead = [(pts[0][0], tb[3])]
            h = p.poly(lead + pts, C_PATH, color, 20)
            if self.apply:
                records.tag(ctx, h, self.REC, self.port_fields(k, port))
                vs.SetName(h, 'LED data %s' % port['id'])
            last, prev = pts[-1], (pts[-2] if len(pts) > 1 else lead[0])
            dx, dy = last[0] - prev[0], last[1] - prev[1]
            d = math.hypot(dx, dy) or 1.0
            self.arrow((last[0] + dx / d * 110, last[1] + dy / d * 110), last, color)
            for n, (n_, i, j) in enumerate(port['seq']):
                cx, cz = self.cab(n_, i, j)
                p.text(cx - 130, Y(cz - 300), str(n + 1), 11, C_LBL, False, 2, 3)
        sides = (self.vp.get('map') or {}).get('side_labels') or ['STAGE RIGHT (SR)', 'STAGE LEFT (SL)']
        p.text(MAP_CROP[0] + 100, Y(-560), sides[0], 12, C_LBL, True, 1, 3)
        p.text(MAP_CROP[2] - 100, Y(-560), sides[1], 12, C_LBL, True, 3, 3)
        self.log('map %s: decks' % ('drawn' if self.apply else 'would be drawn'), len(decks), 'ports', len(self.PORTS))

    def tag(self, xc, yc, s, color):
        """A port's tag: a white box in the port's colour with its id. Returns the box."""
        w, h = 660.0, 330.0
        self.pen.rect(xc - w / 2, yc - h / 2, xc + w / 2, yc + h / 2, self.C_PATH, color, 18, WHITE)
        self.pen.text(xc, yc, s, 16, self.C_PATH, True, 2, 3)
        return (xc - w / 2, yc - h / 2, xc + w / 2, yc + h / 2)

    def arrow(self, tip, frm, color, L=180.0, W=140.0):
        dx, dy = tip[0] - frm[0], tip[1] - frm[1]
        d = math.hypot(dx, dy) or 1.0
        ux, uy = dx / d, dy / d
        bx, by = tip[0] - ux * L, tip[1] - uy * L
        return self.pen.poly([tip, (bx - uy * W / 2, by + ux * W / 2), (bx + uy * W / 2, by - ux * W / 2)],
                             self.C_PATH, color, 1, True, color)

    # ------------------------------------------------------------ 3. the plan home runs (real plan mm, same layer)
    def draw_plan(self):
        ctx, cfg = self.ctx, self.cfg
        pl, hr, C_RUN = cfg['plan'], self.HR, self.C_RUN
        RACK, RK_W, RK_D, PORTS = self.RACK, self.RK_W, self.RK_D, self.PORTS
        p = self.pen
        if self.apply:
            vs.Layer(self.LAY)
        p.rect(RACK[0] - RK_W / 2, RACK[1] - RK_D / 2, RACK[0] + RK_W / 2, RACK[1] + RK_D / 2, C_RUN, BLACK, 14, WHITE)
        p.text(RACK[0] + RK_W / 2 + 120, RACK[1] + 140, self.fmt(pl['rack_title']), 13, C_RUN, True, 1, 3)
        p.text(RACK[0] + RK_W / 2 + 120, RACK[1] - 150, self.fmt(pl['rack_note']), 11, C_RUN, False, 1, 3)
        sr_cfg = cfg.get('signal_run')
        for port in PORTS:
            # one colour for every home run, so shared trunks read as one bundle (led_fix2.py)
            h = p.poly(port['pts'], C_RUN, self.RUN_COL, 14)
            if self.apply:
                vs.SetName(h, 'LED home run %s' % port['id'])
            if port is self.longest and sr_cfg:
                # one Signal Run row for the signal table and the pull list: its length column shows this (longest) run
                f = dict([(fn, self.fmt(v)) for fn, v in sr_cfg['fields'].items()])
                if not records.has_record(sr_cfg['record']):
                    self.log('!! no record format %r in this file, the home runs get no signal run row' % sr_cfg['record'])
                elif self.apply:
                    records.tag(ctx, h, sr_cfg['record'], f)
                    self.log('signal run row set on home run', port['id'], '|', ' | '.join(f.values()))
                else:
                    self.log('would set a %s row on home run %s |' % (sr_cfg['record'], port['id']), ' | '.join(f.values()))
            a, b = port['pts'][-2], port['pts'][-1]
            mx, my = (a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0
            if abs(a[0] - b[0]) < 1:
                p.text(mx + 70, my, port['id'], 10, C_RUN, True, 1, 3)
            else:
                p.text(mx, my + 150, port['id'], 10, C_RUN, True, 2, 3)
        sr = [q['id'] for q in PORTS if q['side'] in ('SR', 'HDR')]
        sl = [q['id'] for q in PORTS if q['side'] == 'SL']
        us = [q['id'] for q in PORTS if q['side'] == 'US']
        lb = pl['labels']
        if sr:
            p.text(hr['x_sr'] - 120, lb['sr']['y'], self.fmt(lb['sr']['text'], ids=', '.join(sr), n=len(sr)), 12,
                   C_RUN, True, 3, 3)
        if us:
            p.text(hr['x_us'] + 140, lb['us']['y'],
                   self.fmt(lb['us']['text'], first=us[0], last=us[-1], n=len(us), n_sl=len(sl)), 11, C_RUN, True, 1, 3)
        if sl:
            p.text(hr['x_sl'] + 140, lb['sl']['y'], self.fmt(lb['sl']['text'], ids=', '.join(sl), n=len(sl)), 12,
                   C_RUN, True, 1, 3)
        self.log('plan home runs %s:' % ('drawn' if self.apply else 'would be drawn'), len(PORTS),
                 'longest', self.longest['id'], '%.1f m' % self.longest['need_m'])
        self.log('   layer objects (type|class count):', p.summary())

    # ------------------------------------------------------------ 4. the worksheet
    def build_ws(self):
        ctx, wc = self.ctx, self.cfg['worksheet']
        head = list(wc['head'])
        ncol = len(FIELDS)
        if len(head) != ncol or len(wc['widths']) != ncol:
            raise ValueError('worksheet.head and worksheet.widths need %d entries each, have %d and %d' % (
                ncol, len(head), len(wc['widths'])))
        rows = [self.port_fields(k, p) for k, p in enumerate(self.PORTS)]
        note = self.fmt(wc.get('note', ''))
        if not self.apply:
            self.log('would build worksheet', self.WS,
                     '(old one %s)' % ('deleted first' if ok(vs.GetObject(self.WS)) else 'not there'),
                     'rows', len(rows), 'total', self.TOTCAB, self.TOTPX)
            for f in rows:
                self.log('   ', ' | '.join([f[fn] for fn, t, d in FIELDS[:-1]]))
            return None
        # No text format is set, as in the old script: the table keeps the document's
        # default cell text. (worksheets.new_ws would set 7 pt and change its size.)
        worksheets.del_ws(ctx, self.WS)
        ws = vs.CreateWS(self.WS, 5, ncol)

        def cell(r, c, t):
            worksheets.put(ctx, ws, r, c, t)
        cell(1, 2, self.fmt(wc['title']))
        for c, t in enumerate(head, start=1):
            cell(2, c, t)
        try:
            worksheets.db_row(ctx, ws, 3, "(R IN ['%s'])" % self.REC,
                              [worksheets.rf(self.REC, fn) for fn, t, d in FIELDS[:-1]] + ['[  ]'], sort=(1, 0, 0))
        except Exception as ex:
            self.log('sort failed', tbs(ex))
        cell(4, 2, 'Total')
        cell(4, 6, '=%s3' % worksheets.col(6))
        cell(4, 7, '=%s3' % worksheets.col(7))
        if note:
            cell(5, 2, note)
        for c, w in enumerate(wc['widths'], start=1):
            try:
                vs.SetWSColumnWidth(ws, c, c, w)
            except Exception as ex:
                self.log('col width', c, tbs(ex))
        vs.RecalculateWS(ws)
        k = vs.GetWSSubrowCount(ws, 3)
        self.log('worksheet built', self.WS, 'rows', k, 'total', vs.GetWSCellStringN(ws, 4, 6), vs.GetWSCellStringN(ws, 4, 7))
        for s in range(1, k + 1):
            self.log('   ', ' | '.join([vs.GetWSSubrowCellString(ws, 3, j, s).strip() for j in range(1, ncol)]))
        return ws

    # ------------------------------------------------------------ 5. the sheet
    def note_blocks(self):
        return [(blk.get('head', ''), [self.fmt(s) for s in blk.get('lines', [])]) for blk in self.cfg['notes']]

    def template(self):
        show = self.ctx.show if isinstance(self.ctx.show, dict) else {}
        return self.cfg['sheet'].get('title_block_from') or (show.get('title_block') or {}).get('template_sheet')

    def classes_like(self, ref):
        """Classes the reference viewport shows that a new viewport has to show too:
        label parts and title block parts use their own classes (led_fix2.py)."""
        sc = self.cfg['sheet'].get('show_classes') or {}
        out = []
        for c in layers.classes():
            if c in self.MYCLS or c == 'None':
                continue
            if c in (sc.get('names') or []) or [pre for pre in (sc.get('prefixes') or []) if c.startswith(pre)]:
                v = vs.GetVPClassVisibility(ref, c)
                v = v[-1] if isinstance(v, (list, tuple)) else v
                if v == 0:
                    out.append(c)
        return out

    def build_sheet(self):
        ctx, cfg, sh = self.ctx, self.cfg, self.cfg['sheet']
        SHEET, L0, B0, T0 = self.SHEET, self.L0, self.B0, self.T0
        template = self.template()
        scale = self.VPSCALE
        tb = sh['table']
        x1, y1, x2, y2 = self.MAP_CROP
        w, h = (x2 - x1) / scale, (y2 - y1) / scale
        want = (L0, T0 - h, L0 + w, T0)              # where place_vp puts the crop
        blocks = self.note_blocks()
        like = sh.get('view_like_sheet')
        ref = objects.viewports_on(like) if like and ok(vs.GetObject(like)) else []
        if not self.apply:
            self.RECTS[SHEET] = want
            top = want[1] - tb['gap']
            old = vs.GetObject(SHEET)
            self.log('would delete sheet', SHEET, 'with its %d objects' % len(objects.objs(SHEET)) if ok(old) else '(not there)',
                     'and make it again:', repr(self.TITLE))
            if not template or not (ok(vs.GetObject(template)) and layers.title_blocks_on(template)):
                self.log('!! no title block to copy on', template)
            else:
                self.log('would copy the title block from', template)
            self.log('would make the viewport', repr(self.VPTTL), 'showing layer', self.LAY, 'scale 1:%g' % scale)
            if like and not ref:
                self.log('!! no viewport on', like, 'to copy the view and the label classes from')
            elif ref:
                self.log('would copy the view of the', like, 'viewport (%s) and show these classes like it:' % (
                    vs.GetObjectVariableInt(ref[0], 1007)), self.classes_like(ref[0]))
            self.log('%s vp rect' % SHEET, [round(v, 1) for v in want])
            self.log('would put worksheet', self.WS, 'at left %.1f top %.1f, at most %.1f x %.1f' % (
                L0, top, tb['max_w'], top - B0))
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
        vs.SetVPClassVisibility(vp, 'None', 0)       # the drawing label lives in class None; new viewports hide it
        vs.SetObjectVariableBoolean(vp, 1005, True)
        vs.SetObjectVariableString(vp, 1032, self.VPTTL)
        if like and not ref:
            self.log('!! no viewport on', like, 'to copy the view and the label classes from')
        elif ref:
            try:
                w4, w1 = vs.GetObjectVariableInt(vp, 1007), vs.GetObjectVariableInt(ref[0], 1007)
                self.log('%s vp view' % SHEET, w4, '%s view' % like, w1)
                if w4 != w1:
                    vs.SetObjectVariableInt(vp, 1007, w1)
                    self.log('%s view set to' % SHEET, vs.GetObjectVariableInt(vp, 1007))
                shown = self.classes_like(ref[0])
                for c in shown:
                    vs.SetVPClassVisibility(vp, c, 0)
                self.log('classes shown in %s like %s:' % (SHEET, like), shown)
            except Exception as ex:
                self.log('view probe', tbs(ex))
        r = viewports.place_vp(ctx, vp, scale, self.MAP_CROP, left_top=(L0, T0))
        self.RECTS[SHEET] = r
        self.log('%s vp rect' % SHEET, [round(v, 1) for v in r])
        top = r[1] - tb['gap']
        img = viewports.ws_to_sheet(ctx, self.WS, SHEET, L0, top, tb['max_w'], top - B0,
                                    max_scale=tb.get('max_scale', 1.0), min_scale=tb.get('min_scale', 0.6))
        xr = L0 + sh.get('notes_x_fallback', 188.0)
        if ok(img):
            try:
                vs.SetWSImgShowDBHeader(img, False, True)
            except Exception as ex:
                self.log('db header', tbs(ex))
            l, b, rr, t = bbmm(img)
            xr = rr + sh.get('notes_gap', 6.0)
            self.RECTS['ws'] = (l, b, rr, t)
        y = top
        vs.Layer(SHEET)
        for k, (head, lines) in enumerate(blocks):
            y = draw.notes(ctx, xr, y - (3.0 if k else 0.0), head, lines, size=7.0, cls=self.NOTE_CLASS,
                           head_size=8.0, head_gap=4.6)
        layers.move_after(ctx, SHEET, sh['after'])

    # ------------------------------------------------------------ 6. the viewport on the plan sheet
    def plan_vp(self):
        ctx, ps = self.ctx, self.PLAN_SHEET
        scale = self.VPSCALE
        x1, y1, x2, y2 = self.PLAN_CROP
        want = (self.L0, self.T0 - (y2 - y1) / scale, self.L0 + (x2 - x1) / scale, self.T0)
        vps = objects.viewports_on(ps) if ok(vs.GetObject(ps)) else []
        if not vps:
            self.log('!! no viewport on', ps, 'to show the home runs in')
            return
        v1 = vps[0]
        if not self.apply:
            self.RECTS[ps] = want
            crop = vs.GetVPCropObject(v1)
            sc = vs.GetObjectVariableReal(v1, 1003)
            if ok(crop) and sc:
                now = [v / sc for v in bbmm(crop)]
                same = sc == scale and all([abs(a - b) < 0.05 for a, b in zip(now, want)])
                self.log('%s vp now: scale %s crop %s | as planned %s' % (ps, sc, [round(v, 1) for v in now], same))
            else:
                self.log('%s vp now: scale %s, no crop' % (ps, sc))
            lay = vs.GetObject(self.LAY)
            shown = ok(lay) and viewports.layer_visibility(v1, lay) == 0
            self.log('would show layer', self.LAY, 'and its classes in the', ps, 'viewport',
                     '(the layer is shown there now)' if shown else '(the layer is not shown there now)')
            self.log('would place the %s viewport: scale 1:%g' % (ps, scale))
            self.log('%s vp rect' % ps, [round(v, 1) for v in want])
            return
        vs.SetVPLayerVisibility(v1, vs.GetObject(self.LAY), 0)
        for c in self.MYCLS:
            vs.SetVPClassVisibility(v1, c, 0)
        r = viewports.place_vp(ctx, v1, scale, self.PLAN_CROP, left_top=(self.L0, self.T0))
        self.RECTS[ps] = r
        self.log('%s vp rect' % ps, [round(v, 1) for v in r])

    # ------------------------------------------------------------ 7. hide the layer elsewhere
    def hide_elsewhere(self):
        keep = [self.PLAN_SHEET, self.SHEET]
        if self.apply:
            layers.hide_elsewhere(self.ctx, self.LAY, keep)
            return
        n = [0]

        def cb(h):
            if vs.GetLName(vs.GetLayer(h)) not in keep:
                n[0] += 1
        vs.ForEachObject(cb, "(T=VIEWPORT)")
        self.log(self.LAY, 'layer would be hidden in', n[0], 'other viewports')

    # ------------------------------------------------------------ 8. typed mentions, the pull fix, recalc
    def cover_note(self):
        cn = self.cfg.get('cover_note')
        if not cn:
            return
        if not ok(vs.GetObject(cn['sheet'])):
            self.log('no sheet', cn['sheet'], 'for the cover note')
            return
        label = '%s %s line' % (cn['sheet'], cn['find'].strip('- '))
        tgt = None
        for o in objects.objs(cn['sheet'], objects.T_TEXT):
            if vs.GetText(o).startswith(cn['find']):
                tgt = o
        if not ok(tgt):
            self.log(label, 'not found')
            return
        if vs.GetText(tgt) == cn['text']:
            self.log(label, 'already right')
            return
        if self.apply:
            vs.SetText(tgt, cn['text'])
            vs.ResetObject(tgt)
            self.log(label, 'updated:', vs.GetText(tgt))
        else:
            self.log(label, 'would become:', cn['text'], '| now:', vs.GetText(tgt))

    def pull_fix(self):
        """The 'Total modules' of the staging + video pull list summed a text field
        and showed the screen count. The formula makes it a number."""
        pf = self.cfg.get('pull_fix')
        if not pf:
            return
        ws = vs.GetObject(pf['worksheet'])
        if not ok(ws):
            self.log('no worksheet', pf['worksheet'], 'for the pull fix')
            return
        row, col = int(pf['row']), int(pf['col'])
        before = vs.GetWSCellFormulaN(ws, row, col)
        if before == pf['formula']:
            self.log('pull fix: %s row %d col %d already right' % (pf['worksheet'], row, col))
            return
        if pf['must_have'] not in before or not vs.IsWSDatabaseRow(ws, row):
            self.log('!! %s row %d col %d is not what was expected, %s:' % (
                pf['worksheet'], row, col, 'left alone' if self.apply else 'would be left alone'), before)
            return
        if not self.apply:
            self.log('pull fix: %s row %d col %d would become' % (pf['worksheet'], row, col), pf['formula'], '| now:', before)
            return
        worksheets.put(self.ctx, ws, row, col, pf['formula'])
        vs.RecalculateWS(ws)
        self.log('pull fix', before, '->', vs.GetWSCellFormulaN(ws, row, col))

    def recalc(self):
        names = [self.WS] + list(self.cfg.get('recalc') or [])
        there = [nm for nm in names if ok(vs.GetObject(nm))]
        if self.apply:
            for nm in there:
                vs.RecalculateWS(vs.GetObject(nm))
            self.log('recalculated', there)
        else:
            self.log('would recalculate', there + [nm for nm in (self.WS,) if nm not in there])

    # ------------------------------------------------------------ what is there now (dry)
    def ws_probe(self, name, rows=()):
        ws = vs.GetObject(name)
        if not ok(ws):
            self.log('probe: no worksheet', name)
            return
        nr, nc = vs.GetWSRowColumnCount(ws)
        for i in range(1, nr + 1):
            isdb = False
            try:
                isdb = vs.IsWSDatabaseRow(ws, i)
            except Exception:
                pass
            if isdb or i in rows:
                self.log('probe', name, 'row', i, 'db' if isdb else '', [vs.GetWSCellFormulaN(ws, i, j) for j in range(0, nc + 1)])

    def existing(self):
        pf = self.cfg.get('pull_fix')
        for nm in self.cfg.get('recalc') or []:
            if not pf or nm != pf['worksheet']:
                self.ws_probe(nm)
        if pf:
            self.ws_probe(pf['worksheet'], rows=[int(r) for r in pf.get('probe_rows', [])])
        lay = vs.GetObject(self.LAY)
        if ok(lay):
            c = {}
            for o in objects.objs(self.LAY):
                key = '%d|%s' % (vs.GetTypeN(o), vs.GetClass(o))
                c[key] = c.get(key, 0) + 1
            self.log('existing: %s objects (type|class count):' % self.LAY,
                     ', '.join(['%s %d' % (k, c[k]) for k in sorted(c)]) or 'none')
        self.log('existing:', 'layer' if ok(lay) else 'no layer', 'rec' if records.has_record(self.REC) else 'no rec',
                 'ws' if ok(vs.GetObject(self.WS)) else 'no ws', 'sheet' if ok(vs.GetObject(self.SHEET)) else 'no sheet')

    # ------------------------------------------------------------ the other steps
    def step_labels(self):
        ctx = self.ctx
        style = self.vp['sheet']['label_style']
        for sh, ttl in ((self.SHEET, self.VPTTL), (self.PLAN_SHEET, self.cfg['plan_sheet']['viewport_title'])):
            v = objects.viewports_on(sh) if ok(vs.GetObject(sh)) else []
            if not v:
                self.log('!! no viewport on', sh, '(build the sheet first)')
            elif self.apply:
                safe(ctx, 'label ' + sh, labels.label, ctx, v[0], sh, ttl, style)
            elif ok(labels.find_label(v[0])):
                self.log('would set and place the Drawing Label on', sh, repr(ttl))
            else:
                self.log('would make the Drawing Label on', sh, repr(ttl), 'style', repr(style),
                         '(then run labels again to place it)')
        if self.apply:
            vs.DSelectAll()
            if ok(vs.GetObject(self.SHEET)):
                vs.Layer(self.SHEET)
        self.log('LABELS %s, errors' % ('done' if self.apply else 'dry'), len(ctx.failures))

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
        steps = (('setup', self.setup), ('map', self.draw_map), ('plan', self.draw_plan), ('ws', self.build_ws),
                 ('sheet', self.build_sheet), ('plan vp', self.plan_vp), ('hide', self.hide_elsewhere),
                 ('cover note', self.cover_note), ('pull fix', self.pull_fix), ('recalc', self.recalc))
        if self.apply:
            for nm, fn in steps:
                safe(ctx, nm, fn)
            try:
                vs.NameClass(self.orig_class)
                vs.DSelectAll()
                if ok(vs.GetObject(self.SHEET)):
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
        ports = [dict([(k, v) for k, v in p.items() if k not in ('seq', 'entry', 'key')]) for p in self.PORTS]
        data = {'rects': self.RECTS, 'ports': ports, 'links': self.LINKS, 'pulls': self.PULL_TXT}
        try:
            if not os.path.isdir(self.ctx.dumps_dir):
                os.makedirs(self.ctx.dumps_dir)
            f = open(os.path.join(self.ctx.dumps_dir, 'led_data_plan.json'), 'w', encoding='utf-8')
            try:
                json.dump(data, f, indent=1, default=str)
            finally:
                f.close()
            self.log('plan written to dumps/led_data_plan.json')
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
        except Exception as ex:
            ctx.fail('led data: the plan could not be made: %s' % tbs(ex))
            return None
        {'build': self.step_build, 'labels': self.step_labels, 'goto': self.step_goto}[self.step]()
        self.write_plan()
        if self.warnings:
            self.log('PROBLEMS', self.warnings, '(lines with !!)')
        self.log('end', time.strftime('%H:%M:%S'))
        if ctx.failures:
            return None
        return 'LED DATA %s%s: %d ports, %d cabinets, %d pixels, home runs %s, problems %d' % (
            '' if self.step == 'build' else self.step + ' ', 'applied' if self.apply else 'dry',
            len(self.PORTS), self.TOTCAB, self.TOTPX, self.PULL_TXT, self.warnings)


def run(ctx):
    show = ctx.show if isinstance(ctx.show, dict) else {}
    cfg = show.get('led_data')
    if not isinstance(cfg, dict):
        ctx.fail('show.json has no "led_data" settings. Nothing done.')
        return None
    missing = [p for p in REQUIRED if not dig(cfg, p)[0]]
    if missing:
        ctx.fail('show.json "led_data" is missing: %s. Nothing done.' % ', '.join(missing))
        return None
    vp_cfg = show.get('video_power')
    if not isinstance(vp_cfg, dict):
        vp_cfg = {}
    missing = [p for p in SHARED if not dig(vp_cfg, p)[0]]
    if missing:
        ctx.fail('led data reads these from show.json "video_power", and they are missing: %s. Nothing done.'
                 % ', '.join(missing))
        return None
    args = ctx.args if isinstance(ctx.args, dict) else {}
    step = args.get('step', 'build')
    if step not in STEPS:
        ctx.fail('led data: unknown step %r. Use one of %s. Nothing done.' % (step, ', '.join(STEPS)))
        return None
    try:
        job = Job(ctx, cfg, vp_cfg, step)
    except Exception as ex:
        ctx.fail('led data: the settings could not be read: %s' % tbs(ex))
        return None
    return job.run()
