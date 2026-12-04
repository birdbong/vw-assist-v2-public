# builders/sfx.py
# SFX plan: the flame (and jet) units of a show, their safety zones, a plan
# sheet, an elevation sheet and a schedule. One builder for two old scripts:
# sfx_plan.py (Vendor 11/9/26, the generic plan) and exc_flames.py (Show
# 12/1/26, which last built the rev2 file). The method is here. Every show
# value is in show.json "sfx": the unit list and positions, the unit types and
# their zone sizes, pipe and lift details, every note text, the "to confirm"
# list, dates, names, sheet numbers and titles, crops.
#
# What it does, in this order (step "build", the default; the old MODE 'apply'):
#   devices  only when "devices.plan" lists units: every Lighting Device on the
#            source layer is matched to one row of the list, moved to the row's
#            position and given the row's ID, type, position name, owner,
#            circuit and wattage. Nothing is deleted or duplicated. If the
#            count of devices is not the count of rows it stops before anything
#            changes. A device that is already right is not touched.
#   reads    the units (Lighting Devices on the source layer), tower positions,
#            the flame breakout, the LED screens and the flown PA. Reads only.
#   plans    the safety zone of every unit from its type ("zones"), the plan
#            drawing, both sheets, every note line and the check marker boxes.
#   1 setup  its three classes, its design layer at its scale, then it clears
#            that layer
#   2 plan   on its design layer: a keep-clear circle, a dot and an ID per unit,
#            the outlines (the scissor lift), the keep-clear label
#   3 ws     the schedule worksheet, deleted and made again (a live database
#            row of every Lighting Device on the source layer)
#   4 s1     the plan sheet, deleted and made again: title block, a new plan
#            viewport, the schedule, the "to confirm" list, the notes
#   5 s2     the elevation sheet, deleted and made again: title block, a copy
#            of another sheet's front viewport, the height scale, a zone box
#            and a flame bar per unit, the outlines, the notes
#   6 hide   its design layer is hidden in every viewport on other sheets
#   7 order  both sheets moved to sit after "sheets.after", their title blocks
#            reset, the drawing index recalculated
#   8 marks  the check marker data (boxes round the items that are not
#            confirmed, and the note texts) is written for builders/marks.py
#
# Other step, chosen with args (current.json "args": {"step": "labels"}; the
# old MODE 'labels'):
#   "labels"  the Drawing Label on each of the two viewports, then the drawing
#             index is recalculated. Press it TWICE in apply after a build: a
#             new label has no size until the run that made it ends.
#
# dry changes nothing in the drawing: no layer switch, no class, no object, no
# record field. It reads, plans, and logs the lines of the old log (the device
# lines of exc_flames.py's dry, and what its apply logged) with "would" where
# apply acts, plus every note line it would write.
#
# The check marker data file. exc_flames.py wrote exc_marks_sfx.json next to
# itself in apply. Here:
#   - both modes write the planned content to dumps/sfx_plan.json
#   - dry compares the plan with the data file on disk and says if it differs.
#     It does not write the data file.
#   - apply writes it to the show's data folder (ctx.data_out, "marks.file": the pressed show's own data
#     folder, so the scratch show never rewrites the Show file).
#     builders/marks.py reads it from there. A run with a failed step does not
#     write it.
#
# Re-run: safe, and it rebuilds. What apply clears first:
#   - EVERY object on its design layer ("layer"), whoever drew it
#   - the schedule worksheet and its image
#   - BOTH sheets, whole. Each is deleted and made again, so everything on
#     them goes, whoever put it there: notes typed by hand, the check markers,
#     the Drawing Labels
#   The Lighting Devices are not cleared. They are moved and renamed in place.
#
# Later passes it wipes or makes stale. Run these again after an apply:
#   - step "labels", twice (the Drawing Labels went with the sheets)
#   - marks: every check marker on the two sheets is gone, and the data file
#     it reads was just rewritten
#   - anything another script typed on the two sheets (exc_sheetfix.py took the
#     repeated PA lines off SFX-2: that fix is built in here)
#   - video_power (at least its step "sum") and oneline, when the device step
#     changed a circuit or a wattage: both read the Lighting Devices
#   - its design layer is hidden again in every viewport on other sheets
#   - page numbers: the sheets are deleted and made again, then moved back. The
#     drawing index is recalculated here and again in step "labels", because a
#     title block only gets its page number after the run ends
#
# Depends on earlier builders: none. It copies the view of two rigging sheets
# ("sheets.plan.view_like_sheet", "sheets.elevation.copy_viewport_from") and a
# title block ("sheets.title_block_from"). No builder makes those.
# It should run BEFORE video_power and oneline: see above.
#
# It leaves the view on the layer it started on and the active class as it
# found it, as the old scripts did.
#
# Settings: show.json "sfx". Also read from the show: "marks.class" (hidden in
# both viewports), "title_block.template_sheet" (unless "sheets.title_block_from"
# is set), "video_power.sheet.label_style" (unless "sheets.label_style" is set)
# and "video_power.recalc.index.worksheet" (unless "index_worksheet" is set).
#   source_layer, layer, layer_scale   where the units are; its own layer
#   classes       zone, unit, labels (its own three), notes (sheet note texts)
#   breakout      the ID of the distributor that feeds the flames
#   colours       zone, unit, outline, scale: [r, g, b] 0 to 255
#   zones         default {radius, height, flame, source} in mm; by_type
#                 {"<Inst Type>": {radius, height, flame} or null}. null means
#                 the type has no zone: drawn as a box, left out of the
#                 elevation and of the "inside the radius" notes (a fog jet)
#   heights       named heights in mm; read_heights [{name, label, layer,
#                 positions [...], min, max, spread}] reads one from the truss
#                 objects with those position names, and keeps the number in
#                 "heights" when the model does not give one clean answer
#   devices       plan [{id, type, owner, x, y, z, position, circuit, tail,
#                 watts, label}] (z a number or a name from "heights"; label is
#                 the side of the dot the ID goes: N S E W), first_symbol,
#                 channel_check_layers. Leave "plan" out and the units are
#                 drawn where they are and nothing is moved or renamed
#   groups        [{name, id_starts | type_has | type_is | position_starts}]
#                 the unit groups the note texts name
#   outlines      [{name, plan [l, b, r, t], plan_label, top, elevation_label}]
#   plan          label_gap, dot_radius, default_side, label_sides {id: side},
#                 keep_clear {text, dx, below}
#   elevation     ticks_ft [from, to, step], labels {zone_top, flame, units}
#   worksheet     name, title, columns [{head, width, field | formula |
#                 circuit, dimension}], notes [...], sort_column, place {gap,
#                 max_w, max_scale, min_scale, notes_min_x, notes_gap}
#   sheets        after, title_block_from, label_style, hide_class_prefixes;
#                 plan {number, title, viewport_title, view_like_sheet, scale,
#                 crop, layers, notes_at}; elevation {number, title,
#                 viewport_title, copy_viewport_from, scale, crop, layers}
#   notes         plan [...blocks], elevation [...blocks], to_confirm {sheet,
#                 head, lines}. A block is {head, lines}. A line is a text, or
#                 {text, wrap, if}, or a computed line, see NOTE LINES below
#   marks         file, rects [{sheet "plan" | "elevation", world [l, b, r, t],
#                 tag}]
# Text sizes and the small offsets round a dot or a note column are the
# drawing's own and stay in this file.
#
# NOTE LINES. Every text can hold {names}:
#   {count} units in all, {breakout}, {plan_sheet}, {elevation_sheet},
#   {on_circuits} "TWR1 + TWR2 on G5-3, ...", {not_assigned} the units with no
#   circuit, by group, and for each group {g.ids} {g.join} {g.count} {g.first}
#   {g.last} {g.top} {g.low} {g.ds} {g.circuits}
# "if": a group name (it has units), "powered" (a unit has a circuit) or
# "breakout" (the breakout is in the model). "wrap": characters per line.
# Computed lines:
#   {"near": "towers", "positions": [...], "layer", "skip_groups": [...],
#    "text": "- {name}: {near}."}                 one line per tower with units inside their radius of it
#   {"near": "flown_pa", "class", "layers": [...], "text": "- Flown PA {side}: {near}."}
#   {"near": "screens", "text": "- LED {name}: {near}."}
#   {"behind": "<group>", "y": mm, "text": "- {first} is {m} m behind ..."}
#   {"nearest_to": "breakout", "text": "- {breakout} ...: nearest unit {id}, {m} m."}
import os
import json
import math
import time
import vs
from vwa.base import ok, mm, c16, tbs, safe, dig, FT_MM
from vwa import draw, layers, viewports, labels, objects, worksheets

STEPS = ('build', 'labels')
DEVICE = 'Lighting Device'
TRUSS = 'TrussItem'
DISTR = 'DistributorObject'
LED = 'LED Screen'
TYPES = {'line': 2, 'rect': 3, 'oval': 4, 'text': 10}
LABEL_PT = 6.0          # an ID on the plan reads as 6 pt on paper, whatever the two scales are
JET_BOX = (280.0, 190.0)   # half width and half depth of the box drawn for a unit with no zone (mm)
JET_LABEL_GAP = 330.0
SAME_SPOT = 300.0       # units closer than this in the elevation share one zone box and one label (mm)
REQUIRED = (
    'source_layer', 'layer', 'layer_scale', 'classes.zone', 'classes.unit', 'classes.labels', 'classes.notes',
    'colours.zone', 'colours.unit', 'colours.outline', 'colours.scale',
    'zones.default.radius', 'zones.default.height', 'zones.default.flame',
    'worksheet.name', 'worksheet.title', 'worksheet.columns',
    'sheets.after', 'sheets.plan.number', 'sheets.plan.title', 'sheets.plan.viewport_title', 'sheets.plan.scale',
    'sheets.plan.crop', 'sheets.plan.layers', 'sheets.elevation.number', 'sheets.elevation.title',
    'sheets.elevation.viewport_title', 'sheets.elevation.copy_viewport_from', 'sheets.elevation.scale',
    'sheets.elevation.crop', 'sheets.elevation.layers', 'notes.plan', 'notes.elevation', 'marks.file',
)
DEVICE_FIELDS = (('Unit Number', 'id'), ('Inst Type', 'type'), ('Position', 'position'), ('Purpose', 'owner'),
                 ('Circuit Name', 'circuit'), ('Circuit Number', 'tail'), ('Wattage', 'watts'))


def ftin(v):
    """mm as feet and inches: 10320 gives 33'10\"."""
    tot = int(round(v / 25.4))
    return "%d'%d\"" % (tot // 12, tot % 12) if tot >= 0 else "-%d'%d\"" % ((-tot) // 12, (-tot) % 12)


def wrap(s, n=66):
    """A '- ...' note line cut at n characters. Lines after the first start with two spaces."""
    out, cur = [], ''
    for w in s.split(' '):
        if cur and len(cur) + 1 + len(w) > n:
            out.append(cur)
            cur = '  ' + w
        else:
            cur = (cur + ' ' + w) if cur else w
    if cur:
        out.append(cur)
    return out


def id_range(us):
    """The IDs of some units in a few words: one, 'A + B', or 'first-last'."""
    ids = [u['id'] for u in us]
    if not ids:
        return ''
    if len(ids) == 1:
        return ids[0]
    if len(ids) == 2:
        return '%s + %s' % (ids[0], ids[1])
    return '%s-%s' % (ids[0], ids[-1])


class Names(object):
    """What {group.name} in a note text can be, for one group of units."""

    def __init__(self, units):
        self.units = units
        self.ids = id_range(units)
        self.join = ' + '.join([u['id'] for u in units])
        self.count = len(units)
        self.first = units[0]['id'] if units else ''
        self.last = units[-1]['id'] if units else ''
        self.top = ftin(max([u['z'] for u in units])) if units else ''
        self.low = ftin(min([u['z'] for u in units])) if units else ''
        self.ds = ftin(-min([u['y'] for u in units])) if units else ''
        self.circuits = ', '.join([u['ckt'] for u in units if u['ckt']])

    def __str__(self):
        return self.ids


def op(kind, **kw):
    kw['k'] = kind
    return kw


class Job(object):
    def __init__(self, ctx, cfg, step, extra):
        self.ctx = ctx
        self.cfg = cfg
        self.step = step
        self.apply = ctx.apply
        self.would = '' if ctx.apply else 'would '
        self.warnings = 0
        self.SRC = cfg['source_layer']
        self.LAY = cfg['layer']
        self.S = float(cfg['layer_scale'])
        cl = cfg['classes']
        self.C_ZONE, self.C_UNIT, self.C_LBL, self.C_NOTE = cl['zone'], cl['unit'], cl['labels'], cl['notes']
        self.MYCLS = [self.C_ZONE, self.C_UNIT, self.C_LBL]
        col = cfg['colours']
        self.RED, self.ORANGE = c16(*col['zone']), c16(*col['unit'])
        self.BLACK, self.GREY = c16(*col['outline']), c16(*col['scale'])
        self.BRK = cfg.get('breakout') or ''
        zs = cfg['zones']
        self.ZONE = self._zone(zs['default'])
        self.ZONES = dict([(k, self._zone(v) if v else None) for k, v in (zs.get('by_type') or {}).items()])
        self.H = dict([(k, float(v)) for k, v in (cfg.get('heights') or {}).items()])
        dv = cfg.get('devices') or {}
        self.PLAN = list(dv.get('plan') or [])
        self.FIRST_SYMBOL = dv.get('first_symbol') or ''
        self.CHANNEL_LAYERS = tuple(dv.get('channel_check_layers') or [])
        self.ORDER = dict([(p['id'], i) for i, p in enumerate(self.PLAN)])
        self.GROUPS = list(cfg.get('groups') or [])
        self.OUTLINES = list(cfg.get('outlines') or [])
        pl = cfg.get('plan') or {}
        self.LABEL_GAP = float(pl.get('label_gap', 420.0))
        self.DOT = float(pl.get('dot_radius', 260.0))
        self.SIDE = dict([(p['id'], p.get('label')) for p in self.PLAN if p.get('label')])
        self.SIDE.update(pl.get('label_sides') or {})
        self.DEFAULT_SIDE = pl.get('default_side', 'N')
        self.KEEP_CLEAR = pl.get('keep_clear')
        self.ELEV = cfg.get('elevation') or {}
        ws = cfg['worksheet']
        self.WS = ws['name']
        self.WS_PLACE = ws.get('place') or {}
        sh = cfg['sheets']
        self.AFTER = sh['after']
        self.SH1, self.SH2 = sh['plan'], sh['elevation']
        self.S1, self.T1, self.VP1 = self.SH1['number'], self.SH1['title'], self.SH1['viewport_title']
        self.S2, self.T2, self.VP2 = self.SH2['number'], self.SH2['title'], self.SH2['viewport_title']
        self.SCALE1, self.CROP1 = float(self.SH1['scale']), tuple([float(v) for v in self.SH1['crop']])
        self.SCALE2, self.CROP2 = float(self.SH2['scale']), tuple([float(v) for v in self.SH2['crop']])
        self.HIDE_PREFIXES = tuple(sh.get('hide_class_prefixes') or [])
        self.HIDE_CLASSES = [c for c in [extra.get('marks_class')] if c]
        self.TEMPLATE, self.STYLE, self.INDEX = extra['template'], extra['label_style'], extra['index']
        self.CONF = (cfg['notes'].get('to_confirm') or None)
        self.MARK_FILE = cfg['marks']['file']
        self.L0, self.B0, self.R0, self.T0 = draw.area('L')
        self.UNITS, self.TOW, self.PA, self.SCREENS, self.BRK_AT = [], {}, {}, [], None
        self.P = {}
        self.planned_units = None
        self.dev_changes = 0

    @staticmethod
    def _zone(z):
        return {'radius': float(z['radius']), 'height': float(z['height']), 'flame': float(z['flame'])}

    # ------------------------------------------------------------ small things
    def log(self, *parts):
        text = ' '.join([str(p) for p in parts])
        if '!!' in text:
            self.warnings += 1
        self.ctx.log(*parts)

    def height(self, v):
        """A z from the settings: a number, or the name of one of "heights"."""
        if isinstance(v, str):
            if v not in self.H:
                raise ValueError('height %r is not in sfx.heights' % v)
            return self.H[v]
        return float(v)

    def zone_of(self, typ):
        return self.ZONES[typ] if typ in self.ZONES else self.ZONE

    def vps(self, sheet):
        return objects.viewports_on(sheet) if sheet and ok(vs.GetObject(sheet)) else []

    def note_items(self):
        out = []
        for blocks in (self.cfg['notes']['plan'], self.cfg['notes']['elevation']):
            for b in blocks:
                out += [it for it in b.get('lines', []) if isinstance(it, dict)]
        return out

    # ------------------------------------------------------------ heights from the model
    def read_heights(self):
        for spec in self.cfg.get('read_heights') or []:
            name, want = spec['name'], list(spec.get('positions') or [])
            tops = []

            def cb(h):
                if vs.GetRField(h, TRUSS, 'PositionName') in want:
                    b = objects.box3(h)
                    if b and len(b) >= 6:
                        tops.append(round(b[2] + b[5] / 2.0, 1))
            crit = "(PON='%s')" % TRUSS
            if spec.get('layer'):
                crit += " & (L='%s')" % spec['layer']
            vs.ForEachObject(cb, crit)
            self.log('%s (mm)' % spec.get('label', 'height ' + name), tops)
            lo, hi = float(spec.get('min', -1e12)), float(spec.get('max', 1e12))
            if tops and len(tops) == len(want) and max(tops) - min(tops) < float(spec.get('spread', 5.0)) \
                    and lo < tops[0] < hi:
                self.H[name] = tops[0]
            else:
                self.log('!! %s not read cleanly, using' % spec.get('label', 'height ' + name), self.H.get(name))

    # ------------------------------------------------------------ the devices
    def all_devices(self):
        hs = []
        vs.ForEachObject(hs.append, "(PON='%s') & (L='%s')" % (DEVICE, self.SRC))
        return hs

    def channels(self):
        out = []

        def cb(h):
            if objects.lname(h) in self.CHANNEL_LAYERS:
                out.append(vs.GetRField(h, DEVICE, 'Channel'))
        if self.CHANNEL_LAYERS:
            vs.ForEachObject(cb, "(PON='%s')" % DEVICE)
        return out

    def devices(self):
        """Move and rename the devices to the plan. False (after ctx.fail) when it must stop."""
        ctx = self.ctx
        g = lambda h, f: vs.GetRField(h, DEVICE, f) or ''
        hs = self.all_devices()
        self.log('devices on', self.SRC, len(hs), sorted([g(h, 'Unit Number') for h in hs]))
        self.read_heights()
        if not self.PLAN:
            self.log('no "devices.plan" in the settings: the units are drawn where they are, nothing is moved or renamed')
            return True
        ids = [p['id'] for p in self.PLAN]
        if len(set(ids)) != len(ids):
            ctx.fail('sfx: "devices.plan" lists an ID twice. Nothing changed.')
            return False
        if len(hs) != len(self.PLAN):
            ctx.fail('sfx STOP: expected %d devices on %s, found %d. Nothing changed.' % (len(self.PLAN), self.SRC, len(hs)))
            return False
        # stable order: the devices on the first symbol take the first rows (exc_flames.py: the
        # uFlamer symbols took the tower tops), then by the row of the ID they carry now
        first = self.FIRST_SYMBOL
        hs.sort(key=lambda h: (bool(first) and g(h, 'Symbol Name') != first, self.ORDER.get(g(h, 'Unit Number'), 99),
                               g(h, 'Unit Number')))
        if sorted([g(h, 'Unit Number') for h in hs]) == sorted(ids):
            hs.sort(key=lambda h: self.ORDER[g(h, 'Unit Number')])
            self.log('units already carry the planned IDs: re-checking positions and fields only')
        ch0 = self.channels()
        planned, moves, fields, bad = [], 0, 0, 0
        for h, p in zip(hs, self.PLAN):
            x, y, z = float(p['x']), float(p['y']), self.height(p['z'])
            cn, tail = p.get('circuit') or '', p.get('tail') or ''
            c = objects.loc3(h) or [0.0, 0.0, 0.0]
            dx, dy, dz = x - c[0], y - c[1], z - c[2]
            self.log('  %-5s <- %-5s %-22s  from (%d, %d, %d) to (%d, %d, %d)  %s | %s | %s | %s' % (
                p['id'], g(h, 'Unit Number'), g(h, 'Inst Type'), c[0], c[1], c[2], x, y, z, p.get('type', ''),
                p.get('owner', ''), p.get('position', ''), (cn + '-' + tail) if cn else 'power not assigned'))
            move = abs(dx) > 0.5 or abs(dy) > 0.5 or abs(dz) > 0.5
            diff = [(f, g(h, f), str(p.get(key) or '')) for f, key in DEVICE_FIELDS if g(h, f) != str(p.get(key) or '')]
            moves += 1 if move else 0
            fields += len(diff)
            if move or diff:
                self.log('     %s%s%s' % (self.would, 'move by (%d, %d, %d) ' % (dx, dy, dz) if move else '',
                                          'set ' + '; '.join(['%s %r > %r' % d for d in diff]) if diff else ''))
            planned.append({'id': p['id'], 'type': p.get('type', ''), 'x': x, 'y': y, 'z': z, 'pos': p.get('position', ''),
                            'own': p.get('owner', ''), 'cn': cn, 'tail': tail, 'sym': g(h, 'Symbol Name')})
            if not self.apply or not (move or diff):
                continue
            if move:
                vs.Move3DObj(h, dx * mm(), dy * mm(), dz * mm())
            for f, _was, new in diff:
                vs.SetRField(h, DEVICE, f, new)
            vs.ResetObject(h)
            n = objects.loc3(h) or [0.0, 0.0, 0.0]
            wrong = abs(n[0] - x) > 1 or abs(n[1] - y) > 1 or abs(n[2] - z) > 1 or g(h, 'Unit Number') != p['id'] \
                or g(h, 'Inst Type') != p.get('type', '')
            bad += 1 if wrong else 0
            self.log('     now (%d, %d, %d) %s %s pos %r owner %r ckt %s-%s W %r symbol %r weight %r %s' % (
                n[0], n[1], n[2], g(h, 'Unit Number'), g(h, 'Inst Type'), g(h, 'Position'), g(h, 'Purpose'),
                g(h, 'Circuit Name'), g(h, 'Circuit Number'), g(h, 'Wattage'), g(h, 'Symbol Name'), g(h, 'Weight'),
                '!! MISMATCH' if wrong else ''))
        self.dev_changes = moves + fields
        if self.apply:
            self.log('devices: %d moved, %d field%s changed' % (moves, fields, '' if fields == 1 else 's'))
        else:
            self.log('devices: %d would move, %d field%s would change' % (moves, fields, '' if fields == 1 else 's'))
        if self.apply:
            ch1 = self.channels()
            self.log('lighting Channel numbers: %d fixtures, %s' % (len(ch0), 'unchanged' if ch0 == ch1 else '!! CHANGED'))
        else:
            self.log('lighting Channel numbers: %d fixtures, not touched (apply reads them before and after)' % len(ch0))
            self.planned_units = planned
        if bad:
            ctx.fail('sfx: %d device(s) did not take their position or ID (lines with MISMATCH)' % bad)
        return True

    # ------------------------------------------------------------ read the model
    def read_model(self):
        g = lambda h, f: vs.GetRField(h, DEVICE, f) or ''
        del self.UNITS[:]
        if self.planned_units is not None:
            # dry: the units as the device step would leave them
            units = [dict(u) for u in self.planned_units]
        else:
            units = []
            for h in self.all_devices():
                p = objects.loc3(h) or [0.0, 0.0, 0.0]
                units.append({'id': g(h, 'Unit Number'), 'type': g(h, 'Inst Type'), 'x': p[0], 'y': p[1], 'z': p[2],
                              'pos': g(h, 'Position'), 'own': g(h, 'Purpose'), 'cn': g(h, 'Circuit Name'),
                              'tail': g(h, 'Circuit Number'), 'sym': g(h, 'Symbol Name')})
        for u in units:
            u['ckt'] = ('%s-%s' % (u['cn'], u['tail'])) if u['cn'] else ''
            u['zone'] = self.zone_of(u['type'])
            u['side'] = self.SIDE.get(u['id']) or self.DEFAULT_SIDE
        if self.PLAN:
            units.sort(key=lambda u: self.ORDER.get(u['id'], 99))
        else:
            units.sort(key=lambda u: (u['x'], u['id']))          # sfx_plan.py: across the stage
        self.UNITS += units
        items = self.note_items()
        # towers: the position names the notes ask about
        for it in [i for i in items if i.get('near') == 'towers']:
            want = list(it.get('positions') or [])

            def ct(h, want=want):
                pos = vs.GetRField(h, TRUSS, 'PositionName')
                if pos in want:
                    p = objects.loc3(h)
                    if p:
                        self.TOW[pos] = (p[0], p[1])
            crit = "(PON='%s')" % TRUSS
            if it.get('layer'):
                crit += " & (L='%s')" % it['layer']
            vs.ForEachObject(ct, crit)
        if self.BRK:
            def cd(h):
                if vs.GetRField(h, DISTR, 'ID') == self.BRK:
                    self.BRK_AT = objects.loc3(h)
            vs.ForEachObject(cd, "(PON='%s')" % DISTR)

        def cs(h):
            b = objects.box3(h)
            if b and len(b) >= 6:
                self.SCREENS.append({'name': vs.GetName(h), 'x': b[0], 'y': b[1], 'w': b[4], 'top': b[2] + b[5] / 2.0})
        vs.ForEachObject(cs, "(PON='%s')" % LED)
        pa_all = []
        for n, it in enumerate([i for i in items if i.get('near') == 'flown_pa']):
            on = list(it.get('layers') or [])
            found = []

            def cp(h, on=on, found=found):
                if on and objects.lname(h) not in on:
                    return
                b = objects.box3(h)
                if b and len(b) >= 6:
                    found.append((b[0], b[1], b[2] - b[5] / 2.0, b[2] + b[5] / 2.0))
            vs.ForEachObject(cp, "(C='%s')" % it.get('class', ''))
            self.PA[id(it)] = found
            pa_all += found
            if not found:
                self.log('note: no flown PA found (class %r on %s). The notes get no flown PA line.'
                         % (it.get('class', ''), on or 'any layer'))
        self.log('units', len(self.UNITS), 'towers', dict([(k, [int(round(v)) for v in t]) for k, t in self.TOW.items()]),
                 'breakout', self.BRK_AT, 'screens', len(self.SCREENS), 'flown PA',
                 [[int(round(v)) for v in p] for p in pa_all])
        z = self.ZONE
        self.log('zone for every type not listed: radius %d, height %d, flame %d mm%s' % (
            z['radius'], z['height'], z['flame'],
            ' (%s)' % self.cfg['zones']['default']['source'] if self.cfg['zones']['default'].get('source') else ''))
        for typ in sorted(self.ZONES):
            zz = self.ZONES[typ]
            self.log('zone for %s:' % typ, 'none (drawn as a box)' if zz is None else
                     'radius %d, height %d, flame %d mm' % (zz['radius'], zz['height'], zz['flame']))
        if not self.UNITS:
            self.ctx.fail('sfx: no Lighting Device on layer %r. Nothing done.' % self.SRC)
            return False
        return True

    # ------------------------------------------------------------ groups and note texts
    def in_group(self, u, spec):
        if 'id_starts' in spec and not u['id'].startswith(spec['id_starts']):
            return False
        if 'type_is' in spec and u['type'] != spec['type_is']:
            return False
        if 'type_has' in spec and spec['type_has'] not in u['type']:
            return False
        if 'position_starts' in spec and not u['pos'].startswith(spec['position_starts']):
            return False
        return True

    def grp(self, name):
        for spec in self.GROUPS:
            if spec['name'] == name:
                return [u for u in self.UNITS if self.in_group(u, spec)]
        return []

    def make_names(self):
        on = [u for u in self.UNITS if u['ckt']]
        ck = {}
        for u in on:
            ck.setdefault(u['ckt'], []).append(u)
        off = [u for u in self.UNITS if not u['ckt']]
        if self.GROUPS:
            parts = [[u for u in self.grp(s['name']) if not u['ckt']] for s in self.GROUPS]
            not_assigned = ', '.join([id_range(us) for us in parts if us])
        else:
            not_assigned = ', '.join([u['id'] for u in off])
        names = {'count': len(self.UNITS), 'breakout': self.BRK, 'plan_sheet': self.S1, 'elevation_sheet': self.S2,
                 'on_circuits': ', '.join(['%s on %s' % (id_range(us), c) for c, us in sorted(ck.items())]),
                 'not_assigned': not_assigned}
        for s in self.GROUPS:
            names[s['name']] = Names(self.grp(s['name']))
        self.NAMES = names

    def fill(self, text, **more):
        names = dict(self.NAMES)
        names.update(more)
        try:
            return str(text).format(**names)
        except Exception as ex:
            self.log('!! a note text has a {name} this builder does not know:', repr(text), repr(ex))
            return str(text)

    def cond(self, name):
        if not name:
            return True
        if name == 'powered':
            return bool([u for u in self.UNITS if u['ckt']])
        if name == 'breakout':
            return self.BRK_AT is not None
        if name in [s['name'] for s in self.GROUPS]:
            return bool(self.grp(name))
        self.log('!! a note line has "if": %r, which is not a group, "powered" or "breakout". Line left out.' % name)
        return False

    def zoned(self):
        return [u for u in self.UNITS if u['zone']]

    def lines(self, items):
        """The texts of one note block, from its settings."""
        L = []
        for it in items:
            if not isinstance(it, dict):
                L.append(self.fill(it))
                continue
            if not self.cond(it.get('if')):
                continue
            n = int(it.get('wrap') or 0)
            cut = (lambda s: wrap(s, n)) if n else (lambda s: [s])
            if it.get('near') == 'towers':
                skip = []
                for gname in it.get('skip_groups') or []:
                    skip += [u['id'] for u in self.grp(gname)]
                for k in it.get('positions') or []:
                    if k not in self.TOW:
                        continue
                    tx, ty = self.TOW[k]
                    near = ['%s %.1f m' % (u['id'], math.hypot(u['x'] - tx, u['y'] - ty) / 1000.0) for u in self.zoned()
                            if u['id'] not in skip and math.hypot(u['x'] - tx, u['y'] - ty) < u['zone']['radius']]
                    if near:
                        L += cut(self.fill(it['text'], name=k, near=', '.join(near)))
            elif it.get('near') == 'flown_pa':
                for px, py, pz0, pz1 in sorted(self.PA.get(id(it), [])):
                    near = ['%s %.1f m' % (u['id'], math.hypot(u['x'] - px, u['y'] - py) / 1000.0) for u in self.zoned()
                            if u['z'] < pz1 and math.hypot(u['x'] - px, u['y'] - py) < u['zone']['radius']]
                    if near:
                        pl = cut(self.fill(it['text'], side='SR' if px < 0 else 'SL', near=', '.join(near)))
                        if pl[0] not in L:            # one line per side, not one per flown box
                            L += pl
            elif it.get('near') == 'screens':
                for s in sorted(self.SCREENS, key=lambda s: s['x']):
                    near = []
                    for u in self.zoned():
                        ddx = max(abs(u['x'] - s['x']) - s['w'] / 2.0, 0.0)
                        d = math.hypot(ddx, u['y'] - s['y'])
                        if d < u['zone']['radius'] and s['top'] > u['z']:
                            near.append('%s %.1f m' % (u['id'], d / 1000.0))
                    if near:
                        L += cut(self.fill(it['text'], name=s['name'], near=', '.join(near)))
            elif 'near' in it:
                self.log('!! a note line has "near": %r, which this builder does not know. Line left out.' % it['near'])
            elif 'behind' in it:
                us = self.grp(it['behind'])
                if us:
                    L += cut(self.fill(it['text'], first=us[0]['id'],
                                       m='%.1f' % ((min([u['y'] for u in us]) - float(it['y'])) / 1000.0)))
            elif 'nearest_to' in it:
                if it['nearest_to'] != 'breakout':
                    self.log('!! a note line has "nearest_to": %r. Only "breakout" is known. Line left out.' % it['nearest_to'])
                elif self.BRK_AT is not None and self.UNITS:
                    gx, gy = self.BRK_AT[0], self.BRK_AT[1]
                    d, i = min([(math.hypot(u['x'] - gx, u['y'] - gy), u['id']) for u in self.UNITS])
                    L += cut(self.fill(it['text'], id=i, m='%.1f' % (d / 1000.0)))
            else:
                L += cut(self.fill(it.get('text', '')))
        return L

    def blocks(self, spec):
        return [(self.fill(b.get('head', '')) if b.get('head') else '', self.lines(b.get('lines', []))) for b in spec]

    # ------------------------------------------------------------ the plan (no vs calls that change anything)
    def make_plan(self):
        P = self.P
        self.make_names()
        RED, ORANGE, BLACK, GREY = self.RED, self.ORANGE, self.BLACK, self.GREY
        ts = LABEL_PT * self.SCALE1 / self.S
        if ts == int(ts):
            ts = int(ts)
        # ---- the design layer, world mm
        ops, said = [], []
        gap = self.LABEL_GAP
        for u in self.UNITS:
            x, y, z = u['x'], u['y'], u['zone']
            if z:
                R = z['radius']
                ops.append(op('oval', x1=x - R, y1=y - R, x2=x + R, y2=y + R, cls=self.C_ZONE, pen=RED, lw=10))
                ops.append(op('oval', x1=x - self.DOT, y1=y - self.DOT, x2=x + self.DOT, y2=y + self.DOT, cls=self.C_UNIT,
                              pen=ORANGE, lw=7, fill=ORANGE))
                s = u['side']
                if s == 'N':
                    at = (x, y + gap, 2, 5)
                elif s == 'S':
                    at = (x, y - gap, 2, 1)
                elif s == 'E':
                    at = (x + gap, y, 1, 3)
                else:
                    at = (x - gap, y, 3, 3)
                ops.append(op('text', x=at[0], y=at[1], s=u['id'], size=ts, cls=self.C_LBL, pen=RED, bold=True, just=at[2],
                              va=at[3]))
                said.append('%s %s at (%d, %d, %d) zone radius %d label %s' % (u['id'], u['type'], x, y, u['z'], R, s))
            else:
                ops.append(op('rect', x1=x - JET_BOX[0], y1=y - JET_BOX[1], x2=x + JET_BOX[0], y2=y + JET_BOX[1],
                              cls=self.C_UNIT, pen=BLACK, lw=7, fill=GREY))
                ops.append(op('text', x=x, y=y - JET_LABEL_GAP, s=u['id'], size=ts, cls=self.C_LBL, pen=BLACK, bold=True,
                              just=2, va=1))
                said.append('%s %s at (%d, %d, %d) no zone, drawn as a box' % (u['id'], u['type'], x, y, u['z']))
        for o in self.OUTLINES:
            l, b, r, t = [float(v) for v in o['plan']]
            ops.append(op('rect', x1=l, y1=b, x2=r, y2=t, cls=self.C_UNIT, pen=BLACK, lw=10))
            if o.get('plan_label'):
                ops.append(op('text', x=(l + r) / 2.0, y=b - 300.0, s=o['plan_label'], size=ts, cls=self.C_LBL, pen=BLACK,
                              bold=True, just=2, va=1))
            said.append('outline %s [%d, %d, %d, %d]' % (o.get('name', ''), l, b, r, t))
        kc = self.KEEP_CLEAR
        zoned = self.zoned()
        if kc and zoned:
            u = max(zoned, key=lambda u: u['x'])
            ops.append(op('text', x=u['x'] + float(kc.get('dx', 0.0)), y=u['y'] - u['zone']['radius'] - float(kc.get('below', 250.0)),
                          s=self.fill(kc['text']), size=ts, cls=self.C_LBL, pen=RED, bold=False, just=2, va=1))
        P['layer_ops'], P['layer_said'] = ops, said

        # ---- sheet 1: the plan
        L0, T0 = self.L0, self.T0
        r1 = viewports.crop_rect(self.SCALE1, self.CROP1, left_top=(L0, T0))
        P['r1'] = r1
        P['top1'] = r1[1] - float(self.WS_PLACE.get('gap', 15.0))
        P['s1'] = self.blocks(self.cfg['notes']['plan'])
        conf = self.CONF
        P['conf'] = ([self.fill(conf['head'])] if conf.get('head') else []) + self.lines(conf.get('lines', [])) if conf else []
        P['conf_on'] = (conf.get('sheet', 'plan') if conf else '')

        # ---- sheet 2: the elevation, sheet mm
        r2 = viewports.crop_rect(self.SCALE2, self.CROP2, left_top=(L0, T0))
        P['r2'] = r2
        sx = lambda wx: r2[0] + (wx - self.CROP2[0]) / self.SCALE2
        sy = lambda wz: r2[1] + (wz - self.CROP2[1]) / self.SCALE2
        e = []
        a, b, step = [int(v) for v in self.ELEV.get('ticks_ft', [0, 90, 10])]
        for f in range(a, b, step):                 # height scale on the left edge
            yy = sy(f * FT_MM)
            e.append(op('line', x1=r2[0], y1=yy, x2=r2[0] + 2.5, y2=yy, cls=self.C_LBL, pen=GREY, lw=5))
            e.append(op('text', x=r2[0] + 3.0, y=yy, s="%d'" % f, size=5.0, cls=self.C_LBL, pen=GREY, bold=False, just=1, va=3))
        # units that share a spot in this view (the two on the lift) get one zone and one label
        cols = []
        for u in sorted(zoned, key=lambda u: (u['x'], u['z'])):
            for c in cols:
                if abs(c[0]['x'] - u['x']) < SAME_SPOT and abs(c[0]['z'] - u['z']) < SAME_SPOT:
                    c.append(u)
                    break
            else:
                cols.append([u])
        for c in cols:
            cx, z0, z = c[0]['x'], c[0]['z'], c[0]['zone']
            e.append(op('rect', x1=sx(cx - z['radius']), y1=sy(z0), x2=sx(cx + z['radius']), y2=sy(z0 + z['height']),
                        cls=self.C_ZONE, pen=RED, lw=5))
            e.append(op('rect', x1=sx(cx - 180), y1=sy(z0 + 300), x2=sx(cx + 180), y2=sy(z0 + z['flame']), cls=self.C_UNIT,
                        pen=ORANGE, lw=3, fill=ORANGE, opacity=45))
            e.append(op('text', x=sx(cx), y=sy(z0 + z['flame']) + 0.6, s=' + '.join([u['id'] for u in c]), size=4.5,
                        cls=self.C_LBL, pen=RED, bold=True, just=2, va=5))
        P['columns'] = [' + '.join([u['id'] for u in c]) for c in cols]
        # outlines (the lift stands behind the stage, so the model view hides it)
        for o in self.OUTLINES:
            if o.get('top') is None:
                continue
            l, _b, r, _t = [float(v) for v in o['plan']]
            top = self.height(o['top'])
            e.append(op('rect', x1=sx(l), y1=sy(0.0), x2=sx(r), y2=sy(top), cls=self.C_UNIT, pen=BLACK, lw=5))
            if o.get('elevation_label'):
                e.append(op('text', x=sx(r) + 1.0, y=sy(top) - 1.0, s=o['elevation_label'], size=4.5, cls=self.C_LBL,
                            pen=BLACK, bold=False, just=1, va=1))
        P['xr2'] = r2[2] + 8.0
        if zoned:
            words = self.ELEV.get('labels') or {}
            zmax = max([u['z'] for u in zoned])
            ztop = max([u['z'] + u['zone']['height'] for u in zoned])
            zfl = max([u['z'] + u['zone']['flame'] for u in zoned])
            xr0 = sx(max([u['x'] + u['zone']['radius'] for u in zoned])) + 1.5
            right = [(ztop, words.get('zone_top', 'zone top {ft}'), RED), (zfl, words.get('flame', 'flame to {ft}'), ORANGE),
                     (zmax, words.get('units', 'units at {ft}'), BLACK)]
            longest = 0
            for zz, text, pen in right:
                s = self.fill(text, ft=ftin(zz))
                longest = max(longest, len(s))
                e.append(op('text', x=xr0, y=sy(zz), s=s, size=5.5, cls=self.C_LBL, pen=pen, bold=False, just=1, va=3,
                            right=True))
            # the notes column starts clear of these labels. A text made in this run may have no
            # box yet, so the width is also estimated from the longest text
            P['est2'] = xr0 + 0.5 * 5.5 * 0.3528 * longest
            P['xr2'] = max(P['xr2'], P['est2'] + 4.0)
        P['elev_ops'] = e
        s2_own = self.blocks(self.cfg['notes']['elevation'])
        s2 = list(s2_own)
        if conf and P['conf_on'] == 'elevation':
            s2.append((P['conf'][0] if conf.get('head') else '', P['conf'][1:] if conf.get('head') else P['conf']))
        P['s2'] = s2

        # ---- the check marker data: the old exc_marks_sfx.json
        rects = []
        for m in self.cfg['marks'].get('rects') or []:
            on_plan = m.get('sheet', 'plan') == 'plan'
            r, crop, sc = (r1, self.CROP1, self.SCALE1) if on_plan else (r2, self.CROP2, self.SCALE2)
            l, b, rr, t = [float(v) for v in m['world']]
            rects.append([self.S1 if on_plan else self.S2, r[0] + (l - crop[0]) / sc, r[1] + (b - crop[1]) / sc,
                          r[0] + (rr - crop[0]) / sc, r[1] + (t - crop[1]) / sc, m.get('tag', '')])
        flat = lambda bl: [s for head, ls in bl for s in ([head] if head else []) + list(ls)]
        P['mark'] = {'rects': rects, 'conf': P['conf'], 's1': flat(P['s1']), 's2': flat(s2_own)}

    def counts(self, ops, notes=0):
        c = {}
        for o in ops:
            key = '%d|%s' % (TYPES[o['k']], o['cls'])
            c[key] = c.get(key, 0) + 1
        if notes:
            c['10|%s' % self.C_NOTE] = notes
        return ', '.join(['%s %d' % (k, c[k]) for k in sorted(c)])

    def draw_ops(self, ops):
        """Draw a list of planned objects on the active layer. Apply only. Returns the handles."""
        ctx, out = self.ctx, []
        for o in ops:
            k = o['k']
            if k == 'oval':
                h = draw.oval(ctx, o['x1'], o['y1'], o['x2'], o['y2'], cls=o['cls'], pen=o['pen'], lw=o['lw'], fill=o.get('fill'))
            elif k == 'rect':
                h = draw.rect(ctx, o['x1'], o['y1'], o['x2'], o['y2'], cls=o['cls'], pen=o['pen'], lw=o['lw'],
                              fill=o.get('fill'), opacity=o.get('opacity'))
            elif k == 'line':
                h = draw.line(ctx, o['x1'], o['y1'], o['x2'], o['y2'], cls=o['cls'], pen=o['pen'], lw=o['lw'])
            else:
                h = draw.text(ctx, o['x'], o['y'], o['s'], o['size'], o['bold'], o['just'], o['va'], cls=o['cls'], pen=o['pen'])
            out.append(h)
        return out

    def write_notes(self, sheet, x, y, blocks):
        """Note blocks down one column from (x, y). Logs every line. Returns the y under the last."""
        ctx = self.ctx
        for n, (head, lines) in enumerate(blocks):
            if n:
                y -= 2.5
            for s in ([head] if head else []) + list(lines):
                self.log('%s%s note | %s' % ('' if self.apply else 'would write ', sheet, s))
            if self.apply:
                y = draw.notes(ctx, x, y, head, lines, cls=self.C_NOTE)
            else:
                y -= (4.2 if head else 0.0) + 3.25 * len(lines)
        return y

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

    # ------------------------------------------------------------ 2. the plan on the design layer
    def draw_layer(self):
        P = self.P
        for line in P['layer_said']:
            self.log(('' if self.apply else 'would draw ') + line)
        if self.apply:
            vs.Layer(self.LAY)
            self.draw_ops(P['layer_ops'])
        self.log(self.LAY, 'objects (type|class count):', self.counts(P['layer_ops']))
        self.log('plan drawn' if self.apply else 'plan would be drawn', len(self.UNITS), 'units +', len(self.OUTLINES), 'outline(s)')

    # ------------------------------------------------------------ 3. the schedule worksheet
    def build_ws(self):
        ctx, w = self.ctx, self.cfg['worksheet']
        cols = w['columns']
        widths = [c.get('width', 40) for c in cols]
        Q = "'%s'" % DEVICE
        formulas = []
        for c in cols:
            if c.get('formula'):
                formulas.append(c['formula'])
            elif c.get('circuit'):
                formulas.append("=CONCAT((%s.'Circuit Name'), '-', (%s.'Circuit Number'))" % (Q, Q))
            else:
                formulas.append("=(%s.'%s')" % (Q, c.get('field', '')))
        notes = list(w.get('notes') or [])
        nrows = 4 + len(notes)
        crit = "((PON='%s') & (L='%s'))" % (DEVICE, self.SRC)
        if not self.apply:
            self.log('would %s worksheet' % ('delete and rebuild' if ok(vs.GetObject(self.WS)) else 'make'), repr(self.WS),
                     '%d columns' % len(cols), [c.get('head', '') for c in cols])
            self.log('   database row 3: =DATABASE(%s), would list %d devices' % (crit, len(self.all_devices())))
        else:
            ws = worksheets.new_ws(ctx, self.WS, nrows, widths)
            font, n = worksheets.font(), len(widths)
            worksheets.put(ctx, ws, 1, 1, w['title'])
            vs.SetWSCellTextFormat(ws, 1, 1, 1, n, font, 9, 1)
            for c, col in enumerate(cols, 1):
                worksheets.put(ctx, ws, 2, c, col.get('head', ''))
            vs.SetWSCellTextFormat(ws, 2, 1, 2, n, font, 6, 1)
            vs.SetWSCellBorder(ws, 2, 1, 2, n, False, False, True, False, False)
            # runs of dimension columns take the document's dimension format (X, Y, Height)
            dims = [i for i, col in enumerate(cols, 1) if col.get('dimension')]
            runs = []
            for i in dims:
                if runs and runs[-1][1] == i - 1:
                    runs[-1][1] = i
                else:
                    runs.append([i, i])
            worksheets.db_row(ctx, ws, 3, crit, formulas, sort=(int(w.get('sort_column', 1)), 0, 0))
            for a, b in runs:
                vs.SetWSCellNumberFormat(ws, 3, a, 3, b, 5, 0, '', '')
            for k, s in enumerate(notes):
                worksheets.put(ctx, ws, 5 + k, 1, s)
            if notes:
                vs.SetWSCellTextFormat(ws, 5, 1, 4 + len(notes), 1, font, 6, 0)
            vs.RecalculateWS(ws)
            rows = vs.GetWSSubrowCount(ws, 3)
            self.log('worksheet rows', rows)
            show = [i for i, col in enumerate(cols, 1) if i != 3][:7]
            for s in range(1, rows + 1):
                self.log('   ws', [vs.GetWSSubrowCellString(ws, 3, c, s) for c in show])
            if rows != len(self.UNITS):
                self.log('!! the worksheet lists', rows, 'rows and the model holds', len(self.UNITS), 'units')
        for u in self.UNITS:
            self.log('   model', u['id'], u['type'], ftin(u['x']), ftin(u['y']), ftin(u['z']), u['own'], u['ckt'])

    # ------------------------------------------------------------ sheets
    def new_sheet(self, num, title):
        """Delete the sheet and make it again with its title block. Apply only."""
        ctx = self.ctx
        layers.delete_sheet(ctx, num)
        lay = layers.ensure_sheet(ctx, num, title, draw.A4['L'])
        if self.have_title_block():
            layers.title_block_copy(ctx, num, title, num, self.TEMPLATE)
        else:
            self.log('!! no title block to copy on', self.TEMPLATE)
        return lay

    def have_title_block(self):
        return bool(self.TEMPLATE and ok(vs.GetObject(self.TEMPLATE)) and layers.title_blocks_on(self.TEMPLATE))

    def would_sheet(self, num, title):
        lay = vs.GetObject(num)
        if ok(lay):
            hs = objects.objs(num)
            marks = [h for h in hs if vs.GetClass(h) in self.HIDE_CLASSES]
            self.log('would delete sheet', num, 'with its', len(hs), 'objects (%d of them check markers) and make it again' % len(marks),
                     repr(title), 'A4 landscape')
        else:
            self.log('would make sheet', num, repr(title), 'A4 landscape')
        if self.have_title_block():
            self.log('would copy the title block from', self.TEMPLATE)
        else:
            self.log('!! no title block to copy on', self.TEMPLATE)

    def set_vis(self, vp, shown, classes_on):
        for ln in layers.design_layers():
            vs.SetVPLayerVisibility(vp, vs.GetObject(ln), 0 if ln in shown else -1)
        for c in layers.classes():
            if (self.HIDE_PREFIXES and c.startswith(self.HIDE_PREFIXES)) or c in self.HIDE_CLASSES:
                vs.SetVPClassVisibility(vp, c, -1)
        for c in classes_on:
            vs.SetVPClassVisibility(vp, c, 0)

    def would_vis(self, sheet, shown, classes_on):
        have = layers.design_layers()
        self.log('would show layers', [ln for ln in have if ln in shown], 'in the', sheet, 'viewport and hide the other',
                 len([ln for ln in have if ln not in shown]))
        gone = [ln for ln in shown if ln not in have and ln != self.LAY]
        if gone:
            self.log('!! layers named for the', sheet, 'viewport that are not in this file:', gone)
        hide = [c for c in layers.classes() if (self.HIDE_PREFIXES and c.startswith(self.HIDE_PREFIXES)) or c in self.HIDE_CLASSES]
        self.log('would hide', len(hide), 'classes in it', list(self.HIDE_PREFIXES) + self.HIDE_CLASSES, 'and show', classes_on)

    # ------------------------------------------------------------ 4. sheet 1: the plan
    def build_s1(self):
        ctx, P, S1 = self.ctx, self.P, self.S1
        r, top = P['r1'], P['top1']
        like = self.SH1.get('view_like_sheet')
        src = self.vps(like)
        shown = list(self.SH1['layers']) + [self.SRC, self.LAY]
        wp = self.WS_PLACE
        max_w, max_s, min_s = float(wp.get('max_w', 190.0)), float(wp.get('max_scale', 1.0)), float(wp.get('min_scale', 0.6))
        fallback_x = self.L0 + float(wp.get('notes_min_x', 150.0))
        ngap = float(wp.get('notes_gap', 6.0))
        at_schedule = self.SH1.get('notes_at') == 'schedule'
        if not self.apply:
            self.would_sheet(S1, self.T1)
            self.log('would create the viewport', repr(self.VP1), 'on', S1)
            if src:
                self.log('would copy its layer and class visibility and its view from the viewport on', like)
            else:
                self.log('!! no viewport on', like, 'to copy the view from. The new viewport keeps its own view.')
            self.would_vis(S1, shown, self.MYCLS + ['None'])
            self.log('would place the viewport: scale', self.SCALE1, 'crop', list(self.CROP1))
            self.log(S1, 'vp rect', [round(v, 1) for v in r])
            self.log('would put worksheet', repr(self.WS), 'on', S1, 'at', [round(self.L0, 1), round(top, 1)],
                     'max width', max_w, 'scale', min_s, 'to', max_s, 'and hide its database header')
            xc = None
        else:
            lay = self.new_sheet(S1, self.T1)
            vp = vs.CreateVP(lay)
            if src:
                viewports.copy_vis(ctx, src[0], vp)
            else:
                self.log('!! no viewport on', like, 'to copy the view from. The new viewport keeps its own view.')
            self.set_vis(vp, shown, self.MYCLS + ['None'])
            vs.SetObjectVariableBoolean(vp, 1005, True)
            vs.SetObjectVariableString(vp, 1032, self.VP1)
            if src:
                w = vs.GetObjectVariableInt(src[0], 1007)
                if vs.GetObjectVariableInt(vp, 1007) != w:
                    vs.SetObjectVariableInt(vp, 1007, w)
            got = viewports.place_vp(ctx, vp, self.SCALE1, self.CROP1, left_top=(self.L0, self.T0))
            self.log(S1, 'vp rect', [round(v, 1) for v in got])
            img = viewports.ws_to_sheet(ctx, self.WS, S1, self.L0, top, max_w, top - (self.B0 + 1.0), max_scale=max_s,
                                        min_scale=min_s)
            xc = fallback_x + ngap
            if ok(img):
                try:
                    vs.SetWSImgShowDBHeader(img, False, True)
                except Exception as ex:
                    self.log('db header', tbs(ex))
                xc = max(objects.bbmm(img)[2], fallback_x) + ngap
            vs.Layer(S1)
        # the open items go to the right of the schedule (they ran off the bottom of SFX-2 on 12/1/26)
        if P['conf'] and P['conf_on'] == 'plan' and not at_schedule:
            head = P['conf'][0] if self.CONF.get('head') else ''
            self.write_notes(S1, xc, top, [(head, P['conf'][1:] if head else P['conf'])])
            if self.apply:
                self.log(S1, 'open items column at x', round(xc, 1))
            else:
                self.log(S1, 'open items column: right of the schedule (apply measures the table), top', round(top, 1))
        elif P['conf'] and P['conf_on'] == 'plan':
            self.log('!! "to_confirm" on the plan sheet needs the notes beside the viewport. With "notes_at": "schedule" '
                     'it is not written. Put it on the elevation sheet.')
        if at_schedule:
            y = self.write_notes(S1, xc if xc is not None else fallback_x + ngap, top, P['s1'])
        else:
            y = self.write_notes(S1, r[2] + 8.0, self.T0 - 2.0, P['s1'])
        self.log(S1, 'notes end at y', round(y, 1), '(page area bottom is', round(self.B0, 1), ')',
                 '!! below the page area' if y < self.B0 else '')

    # ------------------------------------------------------------ 5. sheet 2: the elevation
    def build_s2(self):
        ctx, P, S2 = self.ctx, self.P, self.S2
        r = P['r2']
        frm = self.SH2['copy_viewport_from']
        src = self.vps(frm)
        shown = list(self.SH2['layers']) + [self.SRC]
        if not src:
            ctx.fail('sfx: no viewport on %s to copy for the elevation. %s %s.' % (
                frm, S2, 'not built' if self.apply else 'would not be built'))
            return
        e = P['elev_ops']
        notes = sum([(1 if head else 0) + len(ls) for head, ls in P['s2']])
        if not self.apply:
            self.would_sheet(S2, self.T2)
            self.log('would copy the viewport on', frm, 'to', S2, 'as', repr(self.VP2))
            self.would_vis(S2, shown, ['None'])
            self.log('would place the viewport: scale', self.SCALE2, 'crop', list(self.CROP2))
            self.log(S2, 'vp rect', [round(v, 1) for v in r])
            xr = P['xr2']
        else:
            lay = self.new_sheet(S2, self.T2)
            vp = vs.CreateDuplicateObject(src[0], lay)
            self.set_vis(vp, shown, ['None'])
            vs.SetObjectVariableString(vp, 1032, self.VP2)
            got = viewports.place_vp(ctx, vp, self.SCALE2, self.CROP2, left_top=(self.L0, self.T0))
            self.log(S2, 'vp rect', [round(v, 1) for v in got])
            vs.Layer(S2)
            hs = self.draw_ops(e)
            right = [h for h, o in zip(hs, e) if o.get('right')]
            xr = r[2] + 8.0
            if right:
                xr = max(xr, max([objects.bbmm(h)[2] for h in right] + [P['est2']]) + 4.0)
        for line in P['columns']:
            self.log(('' if self.apply else 'would draw ') + 'zone box and flame bar', line)
        self.log(S2, 'overlay objects (type|class count):', self.counts(e, notes))
        self.log(S2, 'notes column at x', round(xr, 1), '' if self.apply else '(estimate: apply measures the labels beside the viewport)')
        y = self.write_notes(S2, xr, self.T0 - 2.0, P['s2'])
        self.log(S2, 'notes end at y', round(y, 1), '(page area bottom is', round(self.B0, 1), ')',
                 '!! below the page area' if y < self.B0 else '')

    # ------------------------------------------------------------ 6. hide the layer on other sheets
    def hide(self):
        if self.apply:
            layers.hide_elsewhere(self.ctx, self.LAY, self.S1)
            return
        n = [0]

        def cb(h):
            if objects.lname(h) not in (self.S1, self.S2):
                n[0] += 1
        vs.ForEachObject(cb, "(T=VIEWPORT)")
        # the new elevation viewport is one of the others
        self.log(self.LAY, 'layer would be hidden in', n[0] + 1, 'other viewports')

    # ------------------------------------------------------------ 7. sheet order and the index
    def order(self):
        ctx = self.ctx
        if not self.apply:
            sheets = layers.sheet_order()
            self.log('would move', self.S1, 'to sit after', self.AFTER,
                     '' if self.AFTER in sheets else '!! which is not a sheet in this file')
            self.log('would move', self.S2, 'to sit after', self.S1)
            self.log('would reset the title blocks on', self.S1, 'and', self.S2)
            if self.INDEX:
                self.log('would recalculate', repr(self.INDEX)) if ok(vs.GetObject(self.INDEX)) else \
                    self.log('note: no worksheet', repr(self.INDEX), 'to recalculate')
            return
        if not layers.move_after(ctx, self.S1, self.AFTER):
            self.log('!!', self.S1, 'is not straight after', self.AFTER)
        if not layers.move_after(ctx, self.S2, self.S1):
            self.log('!!', self.S2, 'is not straight after', self.S1)
        for s in (self.S1, self.S2):
            for o in layers.title_blocks_on(s):
                vs.ResetObject(o)
        w = vs.GetObject(self.INDEX) if self.INDEX else None
        if ok(w):
            vs.RecalculateWS(w)
            self.log('index rows', vs.GetWSSubrowCount(w, 3))

    # ------------------------------------------------------------ 8. the check marker data
    def read_data_file(self):
        path = self.ctx.data_file(self.MARK_FILE)
        if not os.path.isfile(path):
            return None
        f = open(path, encoding='utf-8')
        try:
            return json.loads(f.read())
        finally:
            f.close()

    def compare(self, old, new):
        """In plain words, how the data file on disk differs from the plan. [] when it does not."""
        out = []
        a, b = old.get('rects') or [], new['rects']
        same = len(a) == len(b)
        if same:
            for x, y in zip(a, b):
                if x[0] != y[0] or x[5] != y[5] or max([abs(float(p) - float(q)) for p, q in zip(x[1:5], y[1:5])]) > 0.001:
                    same = False
        if not same:
            out.append('rects: the file has %d boxes, the plan %d, or a box moved' % (len(a), len(b)))
        for key in ('conf', 's1', 's2'):
            a, b = old.get(key) or [], new[key]
            if a == b:
                continue
            if set(a) == set(b):
                out.append('%s: the same lines. The file repeats %d of them, the plan %d' % (
                    key, len(a) - len(set(a)), len(b) - len(set(b))))
                continue
            out.append('%s: lines differ' % key)
            for s in [s for s in a if s not in b][:12]:
                out.append('   only in the file: ' + s)
            for s in [s for s in b if s not in a][:12]:
                out.append('   only in the plan: ' + s)
        return out

    def save_marks(self):
        ctx, mark = self.ctx, self.P['mark']
        self.marks_differ = None
        try:
            if not os.path.isdir(ctx.dumps_dir):
                os.makedirs(ctx.dumps_dir)
            f = open(os.path.join(ctx.dumps_dir, 'sfx_plan.json'), 'w', encoding='utf-8')
            try:
                f.write(json.dumps(mark))
            finally:
                f.close()
            self.log('plan written to dumps/sfx_plan.json: %d boxes, %d + %d + %d note lines' % (
                len(mark['rects']), len(mark['conf']), len(mark['s1']), len(mark['s2'])))
        except Exception as ex:
            self.log('!! plan file not written:', repr(ex))
        for r in mark['rects']:
            self.log('   marker box', r[0], [round(v, 1) for v in r[1:5]], '|', r[5])
        try:
            old = self.read_data_file()
        except Exception as ex:
            old = None
            self.log('!! data file', self.MARK_FILE, 'could not be read:', repr(ex))
        diff = self.compare(old, mark) if isinstance(old, dict) else ['there is no such file yet']
        self.marks_differ = bool(diff)
        if not self.apply:
            if diff:
                self.log('note: data file', self.MARK_FILE, 'differs from the plan. Apply would rewrite it:')
                for line in diff:
                    self.log('   ' + line)
            else:
                self.log('data file', self.MARK_FILE, 'is the same as the plan')
            return
        if ctx.failures:
            self.log('!! data file', self.MARK_FILE, 'NOT written: a step failed, so the sheets may not match the plan')
            return
        f = open(ctx.data_out(self.MARK_FILE), 'w', encoding='utf-8')
        try:
            f.write(json.dumps(mark))
        finally:
            f.close()
        self.log('marker list saved', len(mark['rects']), 'boxes, to data/' + self.MARK_FILE,
                 '(changed)' if diff else '(same content as before)')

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
        self.log('existing:', 'worksheet' if ok(vs.GetObject(self.WS)) else 'no worksheet', repr(self.WS))
        for s in (self.S1, self.S2):
            v = self.vps(s)
            self.log('existing:', 'sheet' if ok(vs.GetObject(s)) else 'no sheet', s, '| viewports', len(v),
                     '| drawing label', bool(v and ok(labels.find_label(v[0]))))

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
        try:
            if not self.devices():
                self.log(('APPLY' if self.apply else 'DRY') + ' stopped at the device step')
                return False
            self.log('ok devices')
        except Exception as ex:
            ctx.fail('sfx: the device step failed: %s' % tbs(ex)[-1800:])
            if self.apply:
                self.restore()
            return False
        if not self.read_model():
            return False
        try:
            self.make_plan()
        except Exception as ex:
            ctx.fail('sfx: the plan could not be made: %s' % tbs(ex)[-1800:])
            return False
        steps = (('setup', self.setup), ('plan', self.draw_layer), ('ws', self.build_ws), ('s1', self.build_s1),
                 ('s2', self.build_s2), ('hide', self.hide), ('order', self.order), ('save marks', self.save_marks))
        if self.apply:
            for nm, fn in steps:
                safe(ctx, nm, fn)
            self.restore()
            self.log('APPLY done, errors', len(ctx.failures))
            self.log('next: step "labels" twice, then builder marks')
            return True
        self.existing()
        self.log('APPLY WOULD, in this order:')
        for nm, fn in steps:
            try:
                fn()
            except Exception as ex:
                ctx.fail('step %s (dry): %s' % (nm, tbs(ex)[-1800:]))
        self.log('DRY, nothing changed')
        return True

    def reindex(self):
        w = vs.GetObject(self.INDEX)
        if ok(w):
            vs.RecalculateWS(w)
            n = vs.GetWSSubrowCount(w, 3)
            self.log('index', n, 'rows:', ', '.join(['%s %s' % (vs.GetWSSubrowCellString(w, 3, 1, s),
                                                               vs.GetWSSubrowCellString(w, 3, 2, s)) for s in range(1, n + 1)]))

    def step_labels(self):
        ctx = self.ctx
        for sheet, title in ((self.S1, self.VP1), (self.S2, self.VP2)):
            v = self.vps(sheet)
            if not v:
                self.log('!! no viewport on', sheet, '(build the SFX sheets first)')
            elif self.apply:
                safe(ctx, 'label ' + sheet, labels.label, ctx, v[0], sheet, title, self.STYLE)
            elif ok(labels.find_label(v[0])):
                self.log('would set and place the Drawing Label on', sheet, repr(title))
            else:
                self.log('would make the Drawing Label on', sheet, repr(title), 'style', repr(self.STYLE),
                         '(then run labels again to place it)')
        # the title blocks only get their new page numbers after the build run ends, so the index is recalculated here
        if self.INDEX and ok(vs.GetObject(self.INDEX)):
            if self.apply:
                safe(ctx, 'reindex', self.reindex)
            else:
                self.log('would recalculate', repr(self.INDEX))
        if self.apply:
            self.restore()
        self.log('LABELS %s, errors' % ('done' if self.apply else 'dry'), len(ctx.failures))

    def run(self):
        ctx = self.ctx
        self.orig_layer = vs.GetLName(vs.ActLayer())
        self.orig_class = vs.ActiveClass()
        self.log('start', ctx.mode if self.step == 'build' else '%s %s' % (ctx.mode, self.step), time.strftime('%H:%M:%S'),
                 'doc', ctx.document, 'layer', self.orig_layer)
        built = True
        if self.step == 'labels':
            self.step_labels()
        else:
            built = self.step_build()
        if self.warnings:
            self.log('PROBLEMS', self.warnings, '(lines with !!)')
        self.log('end', time.strftime('%H:%M:%S'))
        if ctx.failures or not built:
            return None
        if self.step == 'labels':
            return 'SFX labels %s, problems %d' % ('applied' if self.apply else 'dry', self.warnings)
        differs = getattr(self, 'marks_differ', None)
        return 'SFX %s: %d units, %d device changes, %d marker boxes, marks data file %s, problems %d' % (
            'applied' if self.apply else 'dry', len(self.UNITS), self.dev_changes, len(self.P['mark']['rects']),
            ('rewritten' if differs else 'unchanged') if self.apply else ('differs' if differs else 'same'), self.warnings)


def run(ctx):
    show = ctx.show if isinstance(ctx.show, dict) else {}
    cfg = show.get('sfx')
    if not isinstance(cfg, dict):
        ctx.fail('show.json has no "sfx" settings. Nothing done.')
        return None
    missing = [p for p in REQUIRED if not dig(cfg, p)[0]]
    vp = show.get('video_power') if isinstance(show.get('video_power'), dict) else {}
    extra = {}
    # two values are shared with video_power, and can be set here instead
    for name, here, there, needed in (('label_style', 'sheets.label_style', 'sheet.label_style', True),
                                      ('index', 'index_worksheet', 'recalc.index.worksheet', False)):
        found, value = dig(cfg, here)
        if not found:
            found, value = dig(vp, there)
        if needed and (not found or value in ('', None)):
            missing.append('%s (or video_power.%s)' % (here, there))
        extra[name] = value if found else ''
    if missing:
        ctx.fail('show.json "sfx" is missing: %s. Nothing done.' % ', '.join(missing))
        return None
    extra['template'] = cfg['sheets'].get('title_block_from') or (show.get('title_block') or {}).get('template_sheet')
    extra['marks_class'] = (show.get('marks') or {}).get('class') if isinstance(show.get('marks'), dict) else None
    args = ctx.args if isinstance(ctx.args, dict) else {}
    step = args.get('step', 'build')
    if step not in STEPS:
        ctx.fail('sfx: unknown step %r. Use one of %s. Nothing done.' % (step, ', '.join(STEPS)))
        return None
    if cfg['layer'] == cfg['source_layer']:
        ctx.fail('sfx: "layer" and "source_layer" are the same layer (%r). The build clears "layer". Nothing done.' % cfg['layer'])
        return None
    if cfg['sheets']['plan']['number'] == cfg['sheets']['elevation']['number']:
        ctx.fail('sfx: the plan and elevation sheets have the same number. Nothing done.')
        return None
    try:
        job = Job(ctx, cfg, step, extra)
    except Exception as ex:
        ctx.fail('sfx: the settings could not be read: %s' % tbs(ex))
        return None
    return job.run()
