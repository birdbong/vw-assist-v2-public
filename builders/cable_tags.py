# builders/cable_tags.py
# Cable colours and run tags: makes the cable runs on the power plan sheets
# (PWR-1, PWR-1A, PWR-1B, PWR-2) readable for crew. Port of cabread.py and its
# planner cabread_plan.py, as one builder. Every show value is in show.json
# "cable_tags".
#
# How the two old files fit: cabread.py read the model inside Vectorworks,
# then exec'd cabread_plan.py and called its make_plan() with the cables, the
# distributors, the callout keep-outs and the rectangle PWR-1 shows. The
# planner made no vs calls. It handed back what to draw ('prims'), each
# cable's kind and colour ('cab'), and the lines for the log ('info').
# cabread.py then styled the cables, drew the prims, and wrote cabread.json.
# Here make_plan() is the same planner, still without vs calls.
#
# What it does, in this order (step "build", the default; the old MODE 'apply'):
#   reads   every CableObject (ends, parts, path, symbol, length), every
#           DistributorObject (ID, name, class, position), the Callout objects
#           on the power layer, and the rectangle the bounds sheet's viewport
#           shows. Reads only.
#   1 backup    a copy of the saved file on disk (vwa.backups). If it cannot
#               be made, nothing is changed.
#   2 callout   a typed callout that sits on a box or a distro is moved
#               straight up, clear of the distro row
#   plans   the kind of each cable (feeder, soca 208 V, soca 120 V, Bates),
#           the trunks (home runs that share a path), a tag for each trunk,
#           each distro, each landing (run, cable to pull, rise), riser marks
#           away from the landing, the feeder tags, the cable key, SR / SL
#   3 voltage   fixture Voltage follows a one letter circuit name: small
#               letter = 208, capital = never 208 (see "circuit names" below)
#   4 cables    pen colour and line weight by kind, Bates dashed. Each cable is
#               read before and after its reset: parts, lengths, path and ends
#               may not change
#   5 boxes     lunch box pen to the Bates colour (their ID text takes the pen)
#   6 classes   its four tag classes, then it goes to the power layer
#   7 clear     deletes every object in the four tag classes
#   8 draw      trunk lines, leaders, masks, tags, the key, stage directions
#   9 viewports the four tag classes shown or hidden in EVERY viewport on every
#               sheet, and a lighter stage (layer and class overrides) on the
#               plot sheets
#   10 update   the viewports on the plot sheets and on the other sheets that
#               show the power layer
#   11 check    reads every cable again and writes the plan file
#   12 goto     shows the "goto" sheet (args "sheet" names another)
#
# Other steps, chosen with args (current.json "args": {"step": "..."}):
#   "test1"  the old MODE 'test1': backup, then restyle only the cables that
#            end at "test1.cable_ends" and the lunch box "test1.box", draw only
#            the tags of "test1.classes", set the viewports, update and show
#            "test1.sheet". To see how Vectorworks draws them before a full
#            apply. It clears all four tag classes first, as the old one did.
#   "goto"   the old MODE 'goto': show a sheet. {"step": "goto", "sheet": "PWR-1A"}
#   "probe"  what the old MODE 'dry' logged besides the plan: the API notes of
#            the override calls, the line types in the file, which viewports
#            show the power layer, the callouts, what is inside a cable now.
#            Reads only, in dry and in apply.
#
# dry changes nothing in the drawing: no layer switch, no class, no object, no
# record, no reset. It reads, plans, and logs the plan lines of the old
# cabread_log.txt ("cables 25 distributors 26", "PWR-1 shows world [...]",
# "plan trunks [...]", "plan tags [...]", "plan risers", "plan moved_tags",
# "plan example", "plan key", "kinds {...}") and one "would ..." line for
# everything apply does. Tag widths in dry are estimates (apply measures the
# text), so a tag can sit a few mm off the planned rectangle.
# Both modes write the plan to dumps/cable_tags_plan.json (the old
# cabread.json, which the old script wrote in apply only).
#
# Re-run: safe, and it rebuilds. What apply clears first:
#   - EVERY object in its four tag classes, on any layer, whoever drew it
#   Nothing else is deleted. Cables, boxes and fixtures are never moved.
#   Cable and lunch box pens are set again to the same values. The callout is
#   only moved while it still sits on a box. Class visibility and the
#   overrides are set again, not added twice.
#
# Later passes it wipes or makes stale. Run these again after an apply:
#   - anything typed or drawn by hand in the four tag classes: gone
#   - check markers (builders/marks.py): the marker round the typed power
#     callout follows the callout. If the log says the callout moved, run
#     marks again. The markers on the plot sheets are not touched.
#   - it sets the four tag classes in every viewport of the file: shown on the
#     plot sheets as listed in "plots", hidden everywhere else. A viewport
#     where someone showed a tag class by hand is put back.
#   - worksheets that filter on fixture Voltage (the PWR-4 patch tables under
#     the letter scheme) change when step 3 changes a Voltage. Recalculate.
#   - the Drawing Labels, the one-line and the video power sheet are not touched.
#
# Depends on earlier builders:
#   - video_power: it makes and re-routes the Bates whip cables (V5, V12, V11)
#     and writes their parts. The tags are planned from the cable paths and
#     parts as they are, so run video_power first. A cable that video_power
#     makes by copying keeps the copy's colour until this runs again.
#   - oneline, event_text: nothing. It reads nothing they write.
#   It writes nothing another builder reads. The plan file is only a record.
#
# Circuit names: the old script was written when the soca circuits were
# renamed a..f (208 V) and A..E (120 V). The rev2 file names them F1..F6 and
# G1..G5 again. The kind of a soca comes from its breakout's name (L6-20 or
# Edison), not from the letter, so the plan works for both. Step 3 and the
# "small letter = 208v" row of the key only act on one letter names, as before.
#
# It leaves the active class as it found it and ends on the "goto" sheet, as
# the old script did.
#
# Settings: show.json "cable_tags". Keys:
#   layer, layer_scale    the power layer and its scale (48 = 1:48)
#   classes               lx, video, common, site: the four tag classes
#   plots                 {sheet: [class keys shown there]}. Every other
#                         viewport in the file hides all four
#   plot_scale, site_scale   viewport scale of the plot sheets (96) and of the
#                         site plan (192). Tags are sized to read at these
#   bounds                sheet (tags stay inside what its viewport shows),
#                         inset (mm kept clear of the edge), fallback (the
#                         world rectangle used when that viewport has no crop)
#   lighter               sheets, layers, classes, colour, class_weight,
#                         layer_opacity: the grey stage on the plot sheets
#   also_update           other sheets that show the power layer
#   goto                  the sheet shown at the end of an apply
#   distributors          distro_class_has, generator_class_has,
#                         lunch_box_class_has (words in the class name), and
#                         footprint {distro, generator, other}: half width and
#                         half height in mm of the symbols, kept clear of tags
#   kinds                 feeder, bates, soca208, soca120, other: colour,
#                         weight (mils), symbol_has (feeder, bates),
#                         breakout_has (soca208, soca120), dashed (bates)
#   soca_symbol_has       words that make a cable a soca
#   groups                soca {label, class}, bates {label, class}: the word
#                         in a trunk tag and the tag class of the group
#   dash_names            line type names to look for, in order
#   box_pen_kind          the kind whose colour the lunch boxes take
#   callout_gap           mm a moved callout is put above the distro row
#   voltage               small_letter, capital: the Voltage text step 3 writes
#   jumper_under_ft       a feeder shorter than this is a distro jumper: no tag
#   stage_y_limit         mm. Things further from y 0 (the generator) are left
#                         out when the stage's width is measured
#   colours               stage_text (SR / SL / DOWNSTAGE)
#   backup_label          the words in the backup's file name
#   test1                 cable_ends, box, classes, sheet
#   probe                 cable_ends
#   wording               every text. Texts hold {names}, see WORDS below.
# Text sizes, tag height and the distances a tag is tried at are the
# drawing's own and stay in this file.
import os
import json
import math
import time
import vs
from vwa.base import ok, mm, c16, tbs, safe, dig, natkey, nums, FT_MM, BLACK
from vwa import draw, layers, objects, cables, viewports, backups

STEPS = ('build', 'test1', 'goto', 'probe')
DISTR = 'DistributorObject'
CABLE = 'CableObject'
DEVICE = 'Lighting Device'
EQUIP = 'EntEquipUniversal'
CALLOUT = 'Callout'
WHITE = c16(255, 255, 255)
KINDS = ('feeder', 'soca208', 'soca120', 'bates', 'other')
GROUP = {'soca208': 'soca', 'soca120': 'soca', 'bates': 'bates'}
KORD = {'soca208': 0, 'soca120': 1, 'bates': 2, 'feeder': 3}
CLS_KEYS = ('lx', 'video', 'common', 'site')
TAGPT = 7.5             # tag text, points on paper
TAG_MM = 3.5            # tag box height, mm on paper
PAD_MM = 0.9            # text inset inside a tag, mm on paper
REQUIRED = (
    'layer', 'layer_scale', 'classes.lx', 'classes.video', 'classes.common', 'classes.site', 'plots',
    'plot_scale', 'site_scale', 'bounds.sheet', 'bounds.inset', 'bounds.fallback',
    'lighter.sheets', 'lighter.layers', 'lighter.classes', 'lighter.colour', 'lighter.class_weight',
    'lighter.layer_opacity', 'also_update', 'goto',
    'distributors.distro_class_has', 'distributors.generator_class_has', 'distributors.lunch_box_class_has',
    'distributors.footprint.distro', 'distributors.footprint.generator', 'distributors.footprint.other',
    'kinds.feeder.colour', 'kinds.feeder.weight', 'kinds.feeder.symbol_has',
    'kinds.bates.colour', 'kinds.bates.weight', 'kinds.bates.symbol_has',
    'kinds.soca208.colour', 'kinds.soca208.weight', 'kinds.soca208.breakout_has',
    'kinds.soca120.colour', 'kinds.soca120.weight', 'kinds.soca120.breakout_has',
    'kinds.other.colour', 'kinds.other.weight', 'soca_symbol_has',
    'groups.soca.label', 'groups.soca.class', 'groups.bates.label', 'groups.bates.class',
    'dash_names', 'box_pen_kind', 'callout_gap', 'voltage.small_letter', 'voltage.capital',
    'jumper_under_ft', 'stage_y_limit', 'colours.stage_text', 'backup_label',
    'test1.cable_ends', 'test1.box', 'test1.classes', 'test1.sheet', 'probe.cable_ends',
    'wording.trunk', 'wording.land', 'wording.rise', 'wording.riser', 'wording.no_parts',
    'wording.feeder_plot', 'wording.feeder_site', 'wording.generator', 'wording.distro_join',
    'wording.key_title', 'wording.key_feeder', 'wording.key_no_jumpers', 'wording.key_soca208',
    'wording.key_soca120', 'wording.key_case', 'wording.key_bates', 'wording.key_trunk', 'wording.key_tag',
    'wording.key_example', 'wording.range', 'wording.sr', 'wording.sl', 'wording.downstage',
)
# The {names} each wording text can hold:
#   trunk          {n} runs on the trunk, {group} the group's label (SOCA, BATES)
#   land           {run} the box the cable lands on, {parts} the pieces to pull
#   rise           {ft} added to a landing tag when the cable rises at the landing
#   riser          {run}, {ft}: the mark at a rise away from the landing
#   feeder_plot    {parts}, {gen} the generator's ID
#   feeder_site    {parts}, {run_ft} the cable's drawn length
#   generator      {id}, {name}
#   key_feeder     {jumpers} ("10', 10'" or key_no_jumpers)
#   key_soca208, key_soca120, key_bates   {src} the distros they leave, {runs}
#   key_tag        {example} a real tag from the plan, or key_example
#   range          {first}, {last}
#   no_parts       a cable with no lengths in its parts

_W = {' ': 0.28, "'": 0.24, '+': 0.58, ':': 0.33, '.': 0.28, ',': 0.28, '>': 0.58, '/': 0.28, '(': 0.33, ')': 0.33,
      '-': 0.33, '=': 0.58}


def tw(s, pt, scale):
    """Estimated width in world mm of bold Arial at pt (paper points) in a viewport of this scale."""
    em = 0.0
    for ch in s:
        if ch in _W:
            em += _W[ch]
        elif ch.isdigit():
            em += 0.556
        elif ch.isupper():
            em += 0.71
        else:
            em += 0.57
    return em * pt * 0.3528 * scale


def overlap(a, b, gap=40.0):
    return not (a[2] + gap <= b[0] or b[2] + gap <= a[0] or a[3] + gap <= b[1] or b[3] + gap <= a[1])


def has(text, words):
    return bool([w for w in words if w in text])


def kind_of(c, dist_by_id, P):
    """feeder, bates, soca208, soca120 or other. A soca's voltage comes from
    the name of the breakout it lands on."""
    sym = c.get('sym', '') or ''
    if has(sym, P['feeder_has']):
        return 'feeder'
    if has(sym, P['bates_has']):
        return 'bates'
    if has(sym, P['soca_has']):
        nm = (dist_by_id.get(c['end'], {}).get('name', '') or '')
        if has(nm, P['b208_has']):
            return 'soca208'
        if has(nm, P['b120_has']):
            return 'soca120'
        return 'other'
    return 'other'


def footprint(d, P, generator=True):
    """The rectangle a distributor's symbol covers, or None for a generator when generator=False."""
    x, y = d['loc'][0], d['loc'][1]
    if P['distro_has'] in d['cls']:
        hw, hh = P['foot']['distro']
    elif P['gen_has'] in d['cls']:
        if not generator:
            return None
        hw, hh = P['foot']['generator']
    else:
        hw, hh = P['foot']['other']
    return (x - hw, y - hh, x + hw, y + hh)


def make_plan(cabs, dists, keepouts, bounds, P):
    """The planner of cabread_plan.py. No vs calls.
    In : cabs [{start, end, parts, pts[(x, y, z)], sym, run_ft}], dists [{id, name, cls, loc(x, y, z)}]
         (world mm, -x = stage right), keepouts [(l, b, r, t)], bounds (l, b, r, t), P the plan settings.
    Out: {'cab': per cable kind and colour, 'prims': things to draw, in order, 'info': lines for the log}."""
    VPS, SITE = P['plot_scale'], P['site_scale']
    TAGH = TAG_MM * VPS
    PAD = PAD_MM * VPS
    C_LX, C_VID, C_COM, C_SITE = [P['cls'][k] for k in CLS_KEYS]
    COL, LW, word = P['col'], P['lw'], P['word']
    GCLS = {'soca': P['cls'][P['group_cls']['soca']], 'bates': P['cls'][P['group_cls']['bates']]}
    GREY = P['grey']
    D = dict([(d['id'], d) for d in dists])
    prims, info = [], {'trunks': [], 'tags': [], 'risers': [], 'moved_tags': []}
    placed = []          # rects already used by tags (l, b, r, t)
    trk = []             # trunk lines: tags stay off them
    keep = []            # symbol footprints we do not cover
    for d in dists:
        keep.append(footprint(d, P))
    keep.extend([tuple(k) for k in keepouts])

    def parts_txt(parts):
        p = cables.parts_ft(parts)
        return '+'.join(["%d'" % v for v in p]) if p else word('no_parts')

    def free(r, own=None):
        if r[0] < bounds[0] or r[1] < bounds[1] or r[2] > bounds[2] or r[3] > bounds[3]:
            return False
        for q in placed:
            if overlap(r, q):
                return False
        for i, q in enumerate(keep):
            if own is not None and i == own:
                continue
            if overlap(r, q, 0.0):
                return False
        for q in trk:
            if overlap(r, q, 0.0):
                return False
        return True

    # ------------------------------------------------------------------ cables
    cab = []
    for c in cabs:
        k = kind_of(c, D, P)
        zmax = max([p[2] for p in c['pts']])
        riser = None
        for a, b in zip(c['pts'], c['pts'][1:]):
            if math.hypot(b[0] - a[0], b[1] - a[1]) < 60 and abs(b[2] - a[2]) > 1500:
                riser = (a[0], a[1], abs(b[2] - a[2]))
                break
        home = P['distro_has'] in D.get(c['start'], {}).get('cls', '')
        cab.append({'c': c, 'kind': k, 'col': COL[k], 'lw': LW[k], 'riser': riser, 'zmax': zmax, 'home': home})

    # ------------------------------------------------------------------ trunks (home runs that share a path)
    def trunk_pieces(group):
        lines = {'H': [], 'V': []}
        for cb in cab:
            if GROUP.get(cb['kind']) != group or not cb['home']:
                continue
            pts = cb['c']['pts']
            for a, b in zip(pts, pts[1:]):
                dx, dy = b[0] - a[0], b[1] - a[1]
                if abs(dy) <= 100 and abs(dx) > 100:
                    lines['H'].append(((a[1] + b[1]) / 2.0, min(a[0], b[0]), max(a[0], b[0]), cb))
                elif abs(dx) <= 100 and abs(dy) > 100:
                    lines['V'].append(((a[0] + b[0]) / 2.0, min(a[1], b[1]), max(a[1], b[1]), cb))
        out = []
        for o in ('V', 'H'):
            segs = sorted(lines[o], key=lambda s: s[0])
            clusters = []
            for s in segs:
                if clusters and abs(s[0] - clusters[-1]['m']) <= 90:
                    cl = clusters[-1]
                    cl['s'].append(s)
                    cl['m'] = sum([v[0] for v in cl['s']]) / len(cl['s'])
                else:
                    clusters.append({'m': s[0], 's': [s]})
            for cl in clusters:
                cuts = sorted(set([round(s[1]) for s in cl['s']] + [round(s[2]) for s in cl['s']]))
                last = None
                for p, q in zip(cuts, cuts[1:]):
                    if q - p < 60:
                        continue
                    members = {}
                    for s in cl['s']:
                        if s[1] <= p + 1 and s[2] >= q - 1:
                            members[s[3]['c']['end']] = s[3]
                    if len(members) < 2:
                        last = None
                        continue
                    key = frozenset(members)
                    if last is not None and last['set'] == key and abs(last['q'] - p) < 1:
                        last['q'] = q
                    else:
                        last = {'o': o, 'm': cl['m'], 'p': p, 'q': q, 'set': key, 'mem': members}
                        out.append(last)
        return out

    def seg_pts(t, off=0.0):
        if t['o'] == 'V':
            return [(t['m'] + off, t['p']), (t['m'] + off, t['q'])]
        return [(t['p'], t['m'] + off), (t['q'], t['m'] + off)]

    def tag_w(parts, pt=TAGPT, scale=VPS):
        return sum([tw(s, pt, scale) for s, _ in parts]) + 2 * PAD * (scale / VPS)

    trunk_tags = []
    for group in ('soca', 'bates'):
        pcs = trunk_pieces(group)
        for t in pcs:
            kinds = sorted(set([m['kind'] for m in t['mem'].values()]))
            names = sorted(t['set'], key=natkey)
            sp = seg_pts(t)
            trk.append((min(sp[0][0], sp[1][0]) - 70, min(sp[0][1], sp[1][1]) - 70,
                        max(sp[0][0], sp[1][0]) + 70, max(sp[0][1], sp[1][1]) + 70))
            info['trunks'].append('%s %s at %d from %d to %d: %s' % (group, t['o'], t['m'], t['p'], t['q'], ' '.join(names)))
            if len(kinds) == 2:
                for k, off in zip(kinds, (-27.0, 27.0)):
                    prims.append({'k': 'poly', 'pts': seg_pts(t, off), 'col': COL[k], 'lw': 22, 'cls': GCLS[group], 'dash': False})
            else:
                prims.append({'k': 'poly', 'pts': seg_pts(t), 'col': COL[kinds[0]], 'lw': 32, 'cls': GCLS[group], 'dash': False})
        covered, done = set(), set()
        for t in sorted(pcs, key=lambda t: (t['o'] != 'V', -len(t['set']), -(t['q'] - t['p']))):
            if t['set'] in done or len(t['set'] - covered) < 2 or (t['q'] - t['p']) < 1000:
                continue
            done.add(t['set'])
            covered |= t['set']
            trunk_tags.append((group, t))

    for group, t in trunk_tags:
        names = sorted(t['set'], key=lambda n: (KORD.get(t['mem'][n]['kind'], 9), natkey(n)))
        parts = [(word('trunk', n=len(names), group=P['group_label'][group]), BLACK)]
        for i, n in enumerate(names):
            parts.append((n + (' ' if i < len(names) - 1 else ''), t['mem'][n]['col']))
        w = tag_w(parts)
        mid = (t['p'] + t['q']) / 2.0
        span = (t['q'] - t['p']) / 2.0
        spot = None
        for d in (0, 350, -350, 700, -700, 1050, -1050, 1400, -1400):
            if abs(d) > max(span - 150, 0) and d != 0:
                continue
            if t['o'] == 'V':
                out_left = (t['m'] < 0) if group == 'soca' else (t['m'] >= 0)
                l = t['m'] - 380 - w if out_left else t['m'] + 380
                r = (l, mid + d - TAGH / 2, l + w, mid + d + TAGH / 2)
                lead = [(t['m'], mid + d), (l + w if out_left else l, mid + d)]
            else:
                l = mid + d - w / 2
                r = (l, t['m'] + 300, l + w, t['m'] + 300 + TAGH)
                lead = [(mid + d, t['m']), (mid + d, t['m'] + 300)]
            if free(r):
                spot = (r, lead)
                break
        if spot is None:
            spot = (r, lead)
        r, lead = spot
        placed.append(r)
        prims.append({'k': 'poly', 'pts': lead, 'col': BLACK, 'lw': 6, 'cls': GCLS[group], 'dash': False})
        anc = 'C' if t['o'] == 'H' else ('R' if r[2] < t['m'] else 'L')
        prims.append({'k': 'tag', 'rect': r, 'parts': parts, 'pt': TAGPT, 'border': BLACK, 'blw': 10, 'cls': GCLS[group],
                      'scale': VPS, 'anc': anc})
        info['tags'].append('trunk %s' % ''.join([s for s, _ in parts]))

    # ------------------------------------------------------------------ distro tags (above the symbol)
    for i, d in enumerate(dists):
        if P['distro_has'] not in d['cls']:
            continue
        parts = [(d['id'], BLACK)]
        w = tag_w(parts, 8.0)
        x, y = d['loc'][0], d['loc'][1]
        for row in range(0, 5):
            r = (x - w / 2, y + 620 + row * (TAGH + 50), x + w / 2, y + 620 + row * (TAGH + 50) + TAGH)
            if free(r, own=i):
                break
        placed.append(r)
        prims.append({'k': 'tag', 'rect': r, 'parts': parts, 'pt': 8.0, 'border': BLACK, 'blw': 14, 'cls': C_COM,
                      'scale': VPS, 'anc': 'C'})
        info['tags'].append('distro %s' % d['id'])

    # ------------------------------------------------------------------ landing tags
    idx = dict([(d['id'], i) for i, d in enumerate(dists)])
    by_run = sorted(cab, key=lambda cb: (KORD.get(cb['kind'], 9), natkey(cb['c']['end'])))
    for cb in by_run:
        c = cb['c']
        if cb['kind'] == 'feeder' or c['end'] not in D:
            continue
        d = D[c['end']]
        lx, ly = d['loc'][0], d['loc'][1]
        txt = word('land', run=c['end'], parts=parts_txt(c['parts']))
        rz = cb['riser']
        far_riser = None
        rises = False
        if rz is not None:
            if math.hypot(rz[0] - lx, rz[1] - ly) <= 1500:
                txt += word('rise', ft=round(rz[2] / FT_MM))
                rises = True
            else:
                far_riser = rz
        parts = [(txt, cb['col'])]
        w = tag_w(parts)
        cls = GCLS.get(GROUP.get(cb['kind']), C_COM)
        cands = [(lx + 130, ly + 140), (lx - 130 - w, ly + 140), (lx + 130, ly - 140 - TAGH), (lx - 130 - w, ly - 140 - TAGH),
                 (lx + 130, ly + 190 + TAGH), (lx - 130 - w, ly + 190 + TAGH), (lx + 130, ly - 190 - 2 * TAGH),
                 (lx - 130 - w, ly - 190 - 2 * TAGH), (lx + 500, ly + 240 + 2 * TAGH), (lx - 500 - w, ly + 240 + 2 * TAGH)]
        spot = None
        for n, (l, b) in enumerate(cands):
            r = (l, b, l + w, b + TAGH)
            if free(r, own=idx[c['end']]):
                spot = (n, r)
                break
        if spot is None:
            spot = (0, (cands[0][0], cands[0][1], cands[0][0] + w, cands[0][1] + TAGH))
        n, r = spot
        placed.append(r)
        if n != 0:
            # the object's own small ID label stays at its default spot: blank it, and tie the tag to the box
            prims.append({'k': 'mask', 'rect': (lx + 150, ly + 170, lx + 660, ly + 430), 'cls': cls})
            cx = r[2] if r[2] < lx else r[0] if r[0] > lx else (r[0] + r[2]) / 2
            cy = r[1] if r[1] > ly else r[3]
            prims.append({'k': 'poly', 'pts': [(lx, ly), (cx, cy)], 'col': cb['col'], 'lw': 6, 'cls': cls, 'dash': False})
            info['moved_tags'].append('%s (spot %d)' % (c['end'], n))
        prims.append({'k': 'tag', 'rect': r, 'parts': parts, 'pt': TAGPT, 'border': cb['col'], 'blw': 12, 'cls': cls,
                      'scale': VPS, 'anc': 'L' if n % 2 == 0 else 'R'})
        info['tags'].append('land %s' % txt)
        if cb['kind'] == 'soca208' and rises and 'example' not in info:
            info['example'] = txt
        if far_riser is not None:
            cb['far'] = far_riser

    # ------------------------------------------------------------------ riser marks away from the landing
    for cb in by_run:
        rz = cb.get('far')
        if rz is None:
            continue
        txt = word('riser', run=cb['c']['end'], ft=round(rz[2] / FT_MM))
        parts = [(txt, cb['col'])]
        pt = 6.5
        h = 3.0 * VPS
        w = tag_w(parts, pt)
        cls = GCLS.get(GROUP.get(cb['kind']), C_COM)
        x, y = rz[0], rz[1]
        cands = []
        for row in (0, -1, 1, -2, 2, -3):
            cands.append((x - 250 - w if x < 0 else x + 250, y - h / 2 + row * (h + 40)))
        for row in (-1, -2, -3, 1):
            cands.append((x - w / 2, y - h / 2 + row * (h + 60)))
        r = None
        for l, b in cands:
            q = (l, b, l + w, b + h)
            if free(q):
                r = q
                break
        if r is None:
            l, b = cands[0]
            r = (l, b, l + w, b + h)
        placed.append(r)
        ex = r[2] if r[2] < x else r[0] if r[0] > x else (r[0] + r[2]) / 2
        ey = (r[1] + r[3]) / 2 if (r[2] < x or r[0] > x) else (r[3] if r[3] < y else r[1])
        prims.append({'k': 'poly', 'pts': [(x, y), (ex, ey)], 'col': cb['col'], 'lw': 6, 'cls': cls, 'dash': False})
        prims.append({'k': 'tag', 'rect': r, 'parts': parts, 'pt': pt, 'border': cb['col'], 'blw': 8, 'cls': cls,
                      'scale': VPS, 'anc': 'R' if r[2] < x else 'L' if r[0] > x else 'C'})
        info['risers'].append(txt)

    # ------------------------------------------------------------------ feeder tag near the distro end (plot) and at mid run (site)
    for cb in cab:
        c = cb['c']
        if cb['kind'] != 'feeder' or sum(cables.parts_ft(c['parts'])) < P['jumper_ft']:
            continue
        a, b = c['pts'][0], c['pts'][-1]
        far, near = (a, b) if P['gen_has'] in D.get(c['start'], {}).get('cls', '') else (b, a)
        L = math.hypot(far[0] - near[0], far[1] - near[1])
        if L < 1:
            continue
        ux, uy = (far[0] - near[0]) / L, (far[1] - near[1]) / L
        gen = c['start'] if far is a else c['end']
        parts = [(word('feeder_plot', parts=parts_txt(c['parts']), gen=gen), BLACK)]
        w = tag_w(parts)
        px, py = near[0] + ux * 1900, near[1] + uy * 1900
        r = (px - 220 - w, py - TAGH / 2, px - 220, py + TAGH / 2)
        placed.append(r)
        prims.append({'k': 'tag', 'rect': r, 'parts': parts, 'pt': TAGPT, 'border': BLACK, 'blw': 14, 'cls': C_COM,
                      'scale': VPS, 'anc': 'R'})
        k = SITE / VPS
        parts = [(word('feeder_site', parts=parts_txt(c['parts']), run_ft=round(c.get('run_ft', 0))), BLACK)]
        w = tag_w(parts, TAGPT, SITE)
        mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
        prims.append({'k': 'tag', 'rect': (mx + 300, my - TAGH * k / 2, mx + 300 + w, my + TAGH * k / 2), 'parts': parts,
                      'pt': TAGPT, 'border': BLACK, 'blw': 14, 'cls': C_SITE, 'scale': SITE, 'anc': 'L'})
        g = D.get(gen)
        if g:
            parts = [(word('generator', id=g['id'], name=g['name']), BLACK)]
            w = tag_w(parts, TAGPT, SITE)
            prims.append({'k': 'tag', 'rect': (g['loc'][0] + 1250, g['loc'][1] - TAGH * k / 2, g['loc'][0] + 1250 + w,
                                               g['loc'][1] + TAGH * k / 2),
                          'parts': parts, 'pt': TAGPT, 'border': BLACK, 'blw': 14, 'cls': C_SITE, 'scale': SITE, 'anc': 'L'})
    dis = sorted([d for d in dists if P['distro_has'] in d['cls']], key=lambda d: d['loc'][0])
    if dis:
        k = SITE / VPS
        parts = [(word('distro_join').join([d['id'] for d in dis]), BLACK)]
        w = tag_w(parts, TAGPT, SITE)
        cx = sum([d['loc'][0] for d in dis]) / len(dis)
        y = max([d['loc'][1] for d in dis]) + 1500
        prims.append({'k': 'tag', 'rect': (cx - w / 2, y, cx + w / 2, y + TAGH * k), 'parts': parts, 'pt': TAGPT,
                      'border': BLACK, 'blw': 14, 'cls': C_SITE, 'scale': SITE, 'anc': 'C'})

    # ------------------------------------------------------------------ key + stage directions
    lim = P['stage_y']
    xs = [p[0] for c in cabs for p in c['pts'] if abs(p[1]) < lim] + [d['loc'][0] for d in dists if abs(d['loc'][1]) < lim]
    ys = [d['loc'][1] for d in dists if abs(d['loc'][1]) < lim]
    if not xs or not ys:        # everything is past the limit: measure all of it
        xs = [p[0] for c in cabs for p in c['pts']] + [d['loc'][0] for d in dists]
        ys = [d['loc'][1] for d in dists]
    xl, xr, yb, yt = min(xs), max(xs), min(ys), max(ys)
    has_kind = set([cb['kind'] for cb in cab])
    feed = [cb['c'] for cb in cab if cb['kind'] == 'feeder']
    jump = sorted(set([parts_txt(c['parts']) for c in feed if sum(cables.parts_ft(c['parts'])) < P['jumper_ft']]))
    rows = []
    if 'feeder' in has_kind:
        rows.append(('feeder', word('key_feeder', jumpers=', '.join(jump) if jump else word('key_no_jumpers'))))

    def runs(kind):
        names = sorted(set([cb['c']['end'] for cb in cab if cb['kind'] == kind]), key=natkey)
        src = sorted(set([cb['c']['start'] for cb in cab if cb['kind'] == kind and cb['home']]))
        rng = names[0] if len(names) == 1 else word('range', first=names[0], last=names[-1])
        return rng, ' + '.join(src), names
    n208, n120 = [], []
    if 'soca208' in has_kind:
        rng, src, n208 = runs('soca208')
        rows.append(('soca208', word('key_soca208', src=src, runs=rng)))
    if 'soca120' in has_kind:
        rng, src, n120 = runs('soca120')
        rows.append(('soca120', word('key_soca120', src=src, runs=rng)))
    if n208 and n120 and all([len(n) == 1 and n.islower() for n in n208]) and all([len(n) == 1 and n.isupper() for n in n120]):
        rows.append(('case', word('key_case')))
    if 'bates' in has_kind:
        rng, src, _ = runs('bates')
        rows.append(('bates', word('key_bates', src=src, runs=rng)))
    rows.append(('trunk', word('key_trunk')))
    rows.append(('tag', word('key_tag', example=info.get('example', word('key_example')))))
    pt = 6.5
    pitch = 3.3 * VPS
    kw = max([tw(s, pt, VPS) for _, s in rows]) + 14 * VPS
    kx, ky = bounds[2] - kw - 50.0, bounds[3] - 50.0
    kh = (len(rows) + 1.3) * pitch
    prims.append({'k': 'box', 'rect': (kx, ky - kh, kx + kw, ky), 'border': BLACK, 'blw': 8, 'cls': C_COM})
    prims.append({'k': 'text', 'x': kx + 2 * VPS, 'y': ky - 0.75 * pitch, 's': word('key_title'), 'pt': 7.0, 'col': BLACK,
                  'just': 1, 'cls': C_COM, 'scale': VPS, 'bold': True})
    for i, (k, s) in enumerate(rows):
        y = ky - (i + 1.75) * pitch
        x1, x2 = kx + 2 * VPS, kx + 10 * VPS
        if k == 'trunk':
            prims.append({'k': 'poly', 'pts': [(x1, y - 27), (x2, y - 27)], 'col': COL['soca208'], 'lw': 22, 'cls': C_COM, 'dash': False})
            prims.append({'k': 'poly', 'pts': [(x1, y + 27), (x2, y + 27)], 'col': COL['soca120'], 'lw': 22, 'cls': C_COM, 'dash': False})
        elif k == 'tag':
            prims.append({'k': 'box', 'rect': (x1, y - 110, x2, y + 110), 'border': COL['soca208'], 'blw': 12, 'cls': C_COM})
        elif k == 'case':
            prims.append({'k': 'text', 'x': kx + 12 * VPS, 'y': y, 's': s, 'pt': pt, 'col': BLACK, 'just': 1, 'cls': C_COM,
                          'scale': VPS, 'bold': True})
            continue
        else:
            prims.append({'k': 'poly', 'pts': [(x1, y), (x2, y)], 'col': COL[k], 'lw': LW[k], 'cls': C_COM,
                          'dash': k in P['dashed']})
        prims.append({'k': 'text', 'x': kx + 12 * VPS, 'y': y, 's': s, 'pt': pt, 'col': BLACK, 'just': 1, 'cls': C_COM,
                      'scale': VPS, 'bold': False})
    for s, x, j in ((word('sr'), xl - 300, 1), (word('sl'), xr + 300, 3)):
        prims.append({'k': 'text', 'x': x, 'y': yt + 1700, 's': s, 'pt': 16.0, 'col': GREY, 'just': j, 'cls': C_COM,
                      'scale': VPS, 'bold': True})
    prims.append({'k': 'text', 'x': 0.0, 'y': yb - 800, 's': word('downstage'), 'pt': 7.0, 'col': GREY, 'just': 2,
                  'cls': C_COM, 'scale': VPS, 'bold': True})
    info['key'] = [kx, ky - kh, kx + kw, ky]
    return {'cab': cab, 'prims': prims, 'info': info}


def col8(c):
    """A 16 bit colour as 0 to 255, for the log."""
    try:
        return [int(v) >> 8 for v in nums(c)[:3]]
    except Exception:
        return str(c)


def rnd(r):
    return [round(v) for v in r]


class Job(object):
    def __init__(self, ctx, cfg, step):
        self.ctx = ctx
        self.cfg = cfg
        self.step = step
        self.apply = ctx.apply
        self.would = '' if ctx.apply else 'would '
        self.warnings = 0
        self.args = ctx.args if isinstance(ctx.args, dict) else {}
        self.LAY = cfg['layer']
        self.LSC = float(cfg['layer_scale'])
        self.CLS = dict([(k, cfg['classes'][k]) for k in CLS_KEYS])
        self.TAG_CLASSES = [self.CLS[k] for k in CLS_KEYS]
        self.PLOTS = dict([(sn, [self.CLS[k] for k in keys]) for sn, keys in cfg['plots'].items()])
        self.PLOT_ORDER = list(cfg['plots'])
        self.ALSO = list(cfg['also_update'])
        kd = cfg['kinds']
        self.COL = dict([(k, c16(*kd[k]['colour'])) for k in KINDS])
        self.LW = dict([(k, int(kd[k]['weight'])) for k in KINDS])
        self.DASHED = [k for k in KINDS if kd[k].get('dashed')]
        ds = cfg['distributors']
        self.LUNCH = ds['lunch_box_class_has']
        self.LIGHT = c16(*cfg['lighter']['colour'])
        self.GOTO = self.args.get('sheet') or cfg['goto']
        self.FONT = 'Arial'
        self.P = {
            'plot_scale': float(cfg['plot_scale']), 'site_scale': float(cfg['site_scale']), 'cls': self.CLS,
            'col': self.COL, 'lw': self.LW, 'word': self.word, 'dashed': self.DASHED,
            'group_cls': {'soca': cfg['groups']['soca']['class'], 'bates': cfg['groups']['bates']['class']},
            'group_label': {'soca': cfg['groups']['soca']['label'], 'bates': cfg['groups']['bates']['label']},
            'feeder_has': list(kd['feeder']['symbol_has']), 'bates_has': list(kd['bates']['symbol_has']),
            'soca_has': list(cfg['soca_symbol_has']), 'b208_has': list(kd['soca208']['breakout_has']),
            'b120_has': list(kd['soca120']['breakout_has']),
            'distro_has': ds['distro_class_has'], 'gen_has': ds['generator_class_has'],
            'foot': dict([(k, tuple([float(v) for v in ds['footprint'][k]])) for k in ('distro', 'generator', 'other')]),
            'jumper_ft': float(cfg['jumper_under_ft']), 'stage_y': float(cfg['stage_y_limit']),
            'grey': c16(*cfg['colours']['stage_text']),
        }
        for k in ('soca', 'bates'):
            if self.P['group_cls'][k] not in CLS_KEYS:
                raise ValueError('groups.%s.class must be one of %s' % (k, ', '.join(CLS_KEYS)))
        self.CAB, self.DIS, self.KEEP = [], [], []
        self.PLAN, self.DASH = None, {'ref': None}
        self.OUT = {'mode': ctx.mode, 'step': step, 'document': os.path.basename(str(ctx.document or ''))}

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

    def callouts(self):
        return [o for o in objects.objs(self.LAY) if objects.pio(o) == CALLOUT]

    def sheet_vps(self, sn):
        return objects.viewports_on(sn) if ok(vs.GetObject(sn)) else []

    # ------------------------------------------------------------ read the model
    def read_model(self):
        """False (after ctx.fail) when the model holds nothing to tag."""
        CAB, DIS = self.CAB, self.DIS
        no_path = []

        def rc(h):
            f = lambda k: vs.GetRField(h, CABLE, k)
            c = {'h': h, 'start': f('StartObjectName'), 'end': f('EndObjectName'), 'parts': f('UsedPartsOrdered'),
                 'pts': cables.world_pts(h), 'sym': vs.GetRField(h, EQUIP, 'Symbol Name'),
                 'run_ft': cables.ftv(f('Length')), 'cls': vs.GetClass(h)}
            if len(c['pts']) < 2:
                no_path.append('%s > %s' % (c['start'], c['end']))
            CAB.append(c)
        vs.ForEachObject(rc, "(PON='%s')" % CABLE)

        def rd(h):
            f = lambda k: vs.GetRField(h, DISTR, k)
            DIS.append({'h': h, 'id': f('ID'), 'name': f('Name'), 'cls': vs.GetClass(h), 'loc': cables.loc(h)})
        vs.ForEachObject(rd, "(PON='%s')" % DISTR)
        self.log('cables', len(CAB), 'distributors', len(DIS))
        if not CAB or not DIS:
            self.ctx.fail('cable tags: no %s in the drawing. Nothing done.'
                          % ' and no '.join([n for n, v in ((CABLE, CAB), (DISTR, DIS)) if not v]))
            return False
        if no_path:
            self.ctx.fail('cable tags: these cables have no path to read: %s. Nothing done.' % ', '.join(no_path))
            return False
        ids = [d['id'] for d in DIS]
        twice = sorted(set([i for i in ids if ids.count(i) > 1]), key=natkey)
        if twice:
            self.log('!! more than one distributor has the ID', twice, '(tags go to the last one read)')
        return True

    # ------------------------------------------------------------ 2. the callout
    def move_callouts(self, move):
        """A typed callout that sits on a box: slide it straight up until it clears the distro row.
        move=False only works out where it would go. Returns the keep-out rectangles."""
        foot = [f for f in [footprint(d, self.P, generator=False) for d in self.DIS] if f is not None]
        keep = []
        if not foot:
            return [tuple(objects.bb(o)) for o in self.callouts()]
        top = max([f[3] for f in foot])
        gap = float(self.cfg['callout_gap'])
        for o in self.callouts():
            r = objects.bb(o)
            hit = [f for f in foot if overlap(r, f, 0.0)]
            if hit and move:
                dy = top + gap - r[1]
                vs.HMove(o, 0.0, dy * mm())
                self.log('callout moved up', round(dy), 'mm, was', rnd(r), 'now', rnd(objects.bb(o)))
                self.OUT['callout_moved'] = round(dy)
                r = objects.bb(o)
            elif hit:
                self.log('callout sits on', len(hit), 'boxes, would move up', round(top + gap - r[1]), rnd(r))
                r = (r[0], top + gap, r[2], r[3] + top + gap - r[1])
            keep.append(tuple(r))
        return keep

    # ------------------------------------------------------------ the plan
    def bounds(self):
        b = self.cfg['bounds']
        sn = b['sheet']
        vis = None
        vps = self.sheet_vps(sn)
        if vps:
            try:
                vis = viewports.visible_world(vps[0])
            except Exception as ex:
                self.log('!! the crop of the viewport on', sn, 'could not be read:', repr(ex))
        if vis is None:
            vis = tuple([float(v) for v in b['fallback']])
            self.log('!! no cropped viewport on', sn, ': the fallback rectangle is used for the tag bounds')
        self.log(sn, 'shows world', rnd(vis))
        i = float(b['inset'])
        return (vis[0] + i, vis[1] + i, vis[2] - i, vis[3] - i)

    def plan(self, keep):
        self.PLAN = make_plan(self.CAB, self.DIS, keep, self.bounds(), self.P)
        for k, v in self.PLAN['info'].items():
            self.log('plan', k, v)
        for cb in self.PLAN['cab']:
            cb['c']['kind'] = cb['kind']       # kept on the cable: a Vectorworks handle is not a safe dict key
        self.log('kinds', dict([(k, len([1 for cb in self.PLAN['cab'] if cb['kind'] == k])) for k in KINDS]))
        other = ['%s > %s' % (cb['c']['start'], cb['c']['end']) for cb in self.PLAN['cab'] if cb['kind'] == 'other']
        if other:
            self.log('!! cables of no known kind (drawn grey, no trunk):', ', '.join(other))

    def counts(self, only=None):
        n = {}
        for p in self.PLAN['prims']:
            if only is None or only(p):
                n[p['k']] = n.get(p['k'], 0) + 1
        return n

    def prim_lines(self, only=None):
        short = dict([(v, k) for k, v in self.CLS.items()])
        out = []
        for p in self.PLAN['prims']:
            if only is not None and not only(p):
                continue
            k, c = p['k'], short.get(p['cls'], p['cls'])
            if k == 'tag':
                out.append('tag %s %s %r' % (c, rnd(p['rect']), ''.join([s for s, _ in p['parts']])))
            elif k == 'text':
                out.append('text %s [%d, %d] %r' % (c, round(p['x']), round(p['y']), p['s']))
            elif k == 'poly':
                out.append('line %s %s pen %s weight %d%s' % (c, [rnd(q) for q in p['pts']], col8(p['col']), p['lw'],
                                                               ' dashed' if p.get('dash') else ''))
            else:
                out.append('%s %s %s' % (k, c, rnd(p['rect'])))
        return out

    # ------------------------------------------------------------ 3. fixture voltage
    def sync_voltage(self):
        """Vectorworks filters cannot tell circuit a from circuit A, so the patch tables split on the
        fixture Voltage. Keep it true to the letter: small letter circuit = 208, capital letter never 208."""
        ctx = self.ctx
        lo, up = str(self.cfg['voltage']['small_letter']), str(self.cfg['voltage']['capital'])
        n = [0, 0, 0]

        def cb(h):
            cn = vs.GetRField(h, DEVICE, 'Circuit Name').strip()
            v = vs.GetRField(h, DEVICE, 'Voltage').strip()
            if len(cn) != 1 or not cn.isalpha():
                return
            n[2] += 1
            want = None
            if cn.islower() and v != lo:
                want = lo
                n[0] += 1
            elif cn.isupper() and v == lo:
                want = up
                n[1] += 1
            if want and self.apply:
                was = objects.loc3(h)
                vs.SetRField(h, DEVICE, 'Voltage', want)
                vs.ResetObject(h)
                if objects.loc3(h) != was:
                    ctx.fail('a fixture on circuit %s moved when its Voltage was set: %s > %s' % (cn, was, objects.loc3(h)))
        vs.ForEachObject(cb, "(PON='%s')" % DEVICE)
        self.log('fixture voltage sync:', self.would + 'set to', lo, n[0], self.would + 'set to', up, n[1])
        if not n[2]:
            self.log('   no fixture is on a one letter circuit: nothing for the voltage sync to do')

    # ------------------------------------------------------------ 4. cables
    def find_dash(self):
        """A dashed line type that is already in the file. Its (negative) ref or None. Reads only."""
        if self.DASH['ref'] is None:
            ref, name = draw.line_type(self.cfg['dash_names'])
            if ref is not None:
                self.DASH = {'ref': ref, 'name': name}
            self.log('dash line type', self.DASH)
            if ref is None and self.DASHED:
                self.log('!! no dashed line type in the file:', ', '.join(self.DASHED), 'cables stay solid')
        return self.DASH['ref']

    def inner_lines(self, h, depth=0, acc=None):
        """The lines Vectorworks drew inside a cable: type, pen, weight, line type. Reads only."""
        acc = [] if acc is None else acc
        try:
            o = vs.FInGroup(h)
        except Exception:
            o = None
        while ok(o):
            t = vs.GetTypeN(o)
            if t in (2, 5, 21):
                acc.append({'t': t, 'pen': col8(vs.GetPenFore(o)), 'lw': vs.GetLW(o), 'ls': vs.GetLSN(o)})
            elif t in (11, 86, 15) and depth < 3:
                self.inner_lines(o, depth + 1, acc)
            o = vs.NextObj(o)
        return acc

    def cable_style(self, c):
        kind = c['kind']
        style = self.DASH['ref'] if kind in self.DASHED else None
        return kind, self.COL[kind], self.LW[kind], style

    def style_cables(self, only=None):
        ctx = self.ctx
        self.find_dash()
        todo = [c for c in self.CAB if only is None or c['end'] in only]
        if only is not None and not todo:
            self.log('!! no cable ends at', list(only))
        bad = done = 0
        for c in todo:
            kind, pen, lw, style = self.cable_style(c)
            name = '%s > %s' % (c['start'], c['end'])
            if not self.apply:
                now = [col8(vs.GetPenFore(c['h'])), vs.GetRField(c['h'], CABLE, 'LineWeight'), vs.GetRField(c['h'], CABLE, 'LineStyle')]
                want = [col8(pen), str(lw), str(style) if style is not None else now[2]]
                self.log('would style', name, kind, 'pen', want[0], 'weight', lw, ('line type %s' % style) if style is not None else '',
                         '| as planned already' if now == want else '| now pen %s weight %s line type %s' % tuple(now))
                done += 1
                continue
            try:
                diff = cables.restyle(ctx, c['h'], pen, lw, style)
                done += 1
                if diff:
                    bad += 1
                    self.log('!! CABLE CHANGED on reset', name, json.dumps(diff, default=str)[:600],
                             '(parts and lengths were written back)')
                if only is not None:
                    self.log('styled', name, kind, 'CHANGED' if diff else 'unchanged', 'pio pen', col8(vs.GetPenFore(c['h'])),
                             'inner', self.inner_lines(c['h'])[:4])
            except Exception as ex:
                ctx.fail('cable %s: %s' % (name, tbs(ex)[-400:]))
        if self.apply:
            self.log('cables styled', done, 'changed by the reset', bad)
            if only is None:
                show = [c for c in self.CAB if c['kind'] in self.DASHED][:1] + self.CAB[:1]
                for c in show:
                    self.log('inner after', c['start'], '>', c['end'], 'pio pen', col8(vs.GetPenFore(c['h'])),
                             self.inner_lines(c['h'])[:4])
        else:
            self.log('cables would be styled', done)

    # ------------------------------------------------------------ 5. lunch boxes
    def snap_dist(self, d):
        h = d['h']
        out = {}
        r = vs.GetObject(DISTR)
        if ok(r):
            for i in range(1, vs.NumFields(r) + 1):
                fn = vs.GetFldName(r, i)
                if fn.startswith('ControlPoint'):
                    continue
                out[fn] = vs.GetRField(h, DISTR, fn)
        out['loc'] = objects.loc3(h)
        return out

    def style_boxes(self, only=None):
        pen = self.COL[self.cfg['box_pen_kind']]
        todo = [d for d in self.DIS if self.LUNCH in d['cls'] and (only is None or d['id'] in only)]
        if not self.apply:
            same = len([d for d in todo if col8(vs.GetPenFore(d['h'])) == col8(pen)])
            self.log('lunch boxes: would set the pen of', len(todo), 'to', col8(pen), '(%d have it already)' % same)
            return len(todo)
        for d in todo:
            before = self.snap_dist(d)
            vs.SetPenFore(d['h'], pen)
            vs.ResetObject(d['h'])
            after = self.snap_dist(d)
            if before != after:
                self.log('!! BOX CHANGED on reset', d['id'],
                         dict([(k, (before[k], after[k])) for k in before if before[k] != after.get(k)]))
        self.log('lunch boxes', len(todo))
        return len(todo)

    # ------------------------------------------------------------ 6, 7. classes, clear
    def classes_and_clear(self):
        have = layers.classes()
        new = [c for c in self.TAG_CLASSES if c not in have]
        if not self.apply:
            self.log('would make classes', new)
            self.log('would clear', len(objects.in_classes(self.TAG_CLASSES)), 'objects in the tag classes')
            return
        for c in self.TAG_CLASSES:
            vs.NameClass(c)
        vs.NameClass(self.orig_class)
        self.log('classes made', new)
        vs.Layer(self.LAY)
        self.log('cleared', layers.clear_classes(self.ctx, self.TAG_CLASSES))

    # ------------------------------------------------------------ 8. draw (world mm on the power layer)
    def d_text(self, x, y, s, lpt, col, just=1, bold=True, cls=None):
        return draw.text(self.ctx, x, y, s, lpt, bold, just, 3, cls=cls, pen=col, font=self.FONT)

    def d_poly(self, pts, cls, pen, lw, dash=False):
        h = draw.poly(self.ctx, pts, cls=cls, pen=pen, lw=lw)
        if dash and self.DASH['ref'] is not None:
            try:
                vs.SetLSN(h, self.DASH['ref'])
            except Exception:
                pass
        return h

    def d_tag(self, p):
        """A tag: a white box with its text parts side by side, each in its own colour. The parts are
        drawn once to measure them (a text's width is only known once it exists), then deleted."""
        VPS = self.P['plot_scale']
        lpt = p['pt'] * p['scale'] / self.LSC
        l, b, r, t = p['rect']
        pad = PAD_MM * VPS * (p['scale'] / VPS)
        gap = 0.28 * p['pt'] * 0.3528 * p['scale']
        ws = []
        for s, col in p['parts']:
            h = self.d_text(0.0, 0.0, s.strip(), lpt, col, 1, True, p['cls'])
            bx = objects.bb(h)
            ws.append(bx[2] - bx[0])
            vs.DelObject(h)
        total = sum(ws) + gap * len([1 for s, _ in p['parts'][:-1] if s.endswith(' ')])
        w = total + 2 * pad
        anc = p.get('anc', 'C')
        if anc == 'L':
            r = l + w
        elif anc == 'R':
            l = r - w
        else:
            c = (l + r) / 2
            l, r = c - w / 2, c + w / 2
        draw.rect(self.ctx, l, b, r, t, cls=p['cls'], pen=p['border'], lw=p['blw'], fill=WHITE)
        x = l + pad
        for (s, col), wd in zip(p['parts'], ws):
            self.d_text(x, (b + t) / 2, s.strip(), lpt, col, 1, True, p['cls'])
            x += wd + (gap if s.endswith(' ') else 0.0)
        return (l, b, r, t)

    def draw_all(self, only=None):
        ctx = self.ctx
        if not self.apply:
            for line in self.prim_lines(only):
                self.log('would draw', line)
            self.log('would be drawn', self.counts(only))
            return
        n = {}
        for p in self.PLAN['prims']:
            if only is not None and not only(p):
                continue
            k = p['k']
            if k == 'poly':
                self.d_poly(p['pts'], p['cls'], p['col'], p['lw'], p.get('dash', False))
            elif k == 'mask':
                l, b, r, t = p['rect']
                draw.rect(ctx, l, b, r, t, cls=p['cls'], pen=WHITE, lw=1, fill=WHITE)
            elif k == 'box':
                l, b, r, t = p['rect']
                draw.rect(ctx, l, b, r, t, cls=p['cls'], pen=p['border'], lw=p['blw'], fill=WHITE)
            elif k == 'tag':
                self.d_tag(p)
            elif k == 'text':
                self.d_text(p['x'], p['y'], p['s'], p['pt'] * p['scale'] / self.LSC, p['col'], p['just'],
                            p.get('bold', False), p['cls'])
            n[k] = n.get(k, 0) + 1
        self.log('drawn', n)

    # ------------------------------------------------------------ 9. viewports
    def vp_setup(self):
        ctx, lt = self.ctx, self.cfg['lighter']
        n = 0
        for sn in layers.sheet_layers():
            on = self.PLOTS.get(sn, ())
            for v in objects.viewports_on(sn):
                if self.apply:
                    for c in self.TAG_CLASSES:
                        vs.SetVPClassVisibility(v, c, 0 if c in on else -1)
                n += 1
        self.log('tag class visibility', 'set on' if self.apply else 'would be set on', n, 'viewports')
        for sn in self.PLOT_ORDER:
            if not ok(vs.GetObject(sn)):
                self.log('!! plot sheet', sn, 'is not in the file')
            elif not self.apply:
                self.log('   on', sn, 'would show', [k for k in CLS_KEYS if self.CLS[k] in self.PLOTS[sn]])
        for sn in lt['sheets']:
            for v in self.sheet_vps(sn):
                for ln in lt['layers']:
                    lh = vs.GetObject(ln)
                    if not ok(lh):
                        continue
                    if not self.apply:
                        self.log('would lighten layer', ln, 'on', sn, 'pen', col8(self.LIGHT), 'opacity', lt['layer_opacity'])
                        continue
                    try:
                        pen = viewports.override_layer(ctx, v, lh, self.LIGHT, lt['layer_opacity'])
                        self.log('layer override', sn, ln, 'count', vs.GetVPLrOvrdCount(v), 'pen', pen)
                    except Exception as ex:
                        self.log('!! layer override failed', sn, ln, tbs(ex)[-300:])
                for c in lt['classes']:
                    if not self.apply:
                        self.log('would lighten class', c, 'on', sn, 'pen', col8(self.LIGHT), 'weight', lt['class_weight'])
                        continue
                    try:
                        pen, lw = viewports.override_class(ctx, v, c, self.LIGHT, lt['class_weight'])
                        self.log('class override', sn, c, 'pen', pen, 'lw', lw)
                    except Exception as ex:
                        self.log('!! class override failed', sn, c, tbs(ex)[-300:])

    # ------------------------------------------------------------ 10. update
    def update_vps(self, sheets):
        sheets = list(sheets)
        gone = [sn for sn in sheets if not ok(vs.GetObject(sn))]
        if gone:
            self.log('!! sheets to update that are not in the file:', gone)
        if self.apply:
            self.log('viewports updated', viewports.update_on(self.ctx, sheets), sheets)
        else:
            self.log('viewports would be updated', sum([len(self.sheet_vps(sn)) for sn in sheets]), sheets)

    # ------------------------------------------------------------ 11. check, and the plan file
    def verify(self):
        """Every cable as it is now: [start, end, parts, length, parts total, kind, pen]."""
        V = []
        for c in self.CAB:
            f = lambda k: vs.GetRField(c['h'], CABLE, k)
            V.append([c['start'], c['end'], f('UsedPartsOrdered'), f('Length')[:6], f('LengthPartsTotal')[:6],
                      c['kind'], col8(vs.GetPenFore(c['h']))])
        return V

    def write_plan(self):
        def clean(p):
            d = dict(p)
            if 'parts' in d:
                d['parts'] = [[s, col8(col)] for s, col in d['parts']]
            for k in ('col', 'border'):
                if k in d:
                    d[k] = col8(d[k])
            return d
        out = self.OUT
        out['cables'] = self.verify()
        out['pens'] = 'after styling' if self.apply and self.step == 'build' else 'as they are now'
        out['info'] = self.PLAN['info']
        out['counts'] = self.counts()
        out['dash'] = self.DASH
        out['errors'] = list(self.ctx.failures)
        out['prims'] = [clean(p) for p in self.PLAN['prims']]
        try:
            if not os.path.isdir(self.ctx.dumps_dir):
                os.makedirs(self.ctx.dumps_dir)
            f = open(os.path.join(self.ctx.dumps_dir, 'cable_tags_plan.json'), 'w', encoding='utf-8')
            try:
                json.dump(out, f, indent=1, default=str)
            finally:
                f.close()
            self.log('plan written to dumps/cable_tags_plan.json')
        except Exception as ex:
            self.log('!! plan file not written:', repr(ex))

    # ------------------------------------------------------------ 12. goto, and leaving
    def goto(self, sheet):
        if not ok(vs.GetObject(sheet)):
            self.log('!! goto: there is no layer or sheet', repr(sheet))
            return
        if self.apply:
            vs.Layer(sheet)
            self.log('goto', sheet)
        else:
            self.log('would go to', sheet)

    def leave(self):
        try:
            vs.DSelectAll()
            vs.NameClass(self.orig_class)
        except Exception as ex:
            self.log('!! restore', repr(ex))

    # ------------------------------------------------------------ the steps
    def backup(self):
        """True when the backup is made (apply) or would be (dry)."""
        try:
            self.OUT['backup'] = os.path.basename(backups.backup(self.ctx, self.cfg['backup_label']))
            return True
        except Exception as ex:
            self.ctx.fail('cable tags: the backup could not be made, so nothing was changed: %r' % ex)
            return False

    def run_steps(self, steps):
        ctx = self.ctx
        for nm, fn, args in steps:
            if self.apply:
                safe(ctx, nm, fn, *args)
            else:
                try:
                    fn(*args)
                except Exception as ex:
                    ctx.fail('step %s (dry): %s' % (nm, tbs(ex)[-1800:]))

    def step_build(self):
        if not self.backup():
            return False
        self.KEEP = safe(self.ctx, 'callouts', self.move_callouts, self.apply) if self.apply else self.move_callouts(False)
        if not self.make_plan_logged(self.KEEP or []):
            return False
        if not self.apply:
            self.log('APPLY WOULD, in this order:')
        self.run_steps((
            ('voltage sync', self.sync_voltage, ()), ('cables', self.style_cables, ()), ('boxes', self.style_boxes, ()),
            ('classes', self.classes_and_clear, ()), ('draw', self.draw_all, ()), ('vp_setup', self.vp_setup, ()),
            ('update', self.update_vps, (self.PLOT_ORDER + self.ALSO,)), ('goto', self.goto, (self.GOTO,))))
        return True

    def step_test1(self):
        t = self.cfg['test1']
        if not self.backup():
            return False
        if not self.make_plan_logged(self.move_callouts(False)):
            return False
        want = [self.CLS[k] for k in t['classes']]
        only = lambda p: p['cls'] in want
        if not self.apply:
            self.log('APPLY WOULD, in this order:')
        self.run_steps((
            ('cables', self.style_cables, (list(t['cable_ends']),)), ('box', self.style_boxes, ([t['box']],)),
            ('box text', self.box_text, (t['box'],)), ('classes', self.classes_and_clear, ()),
            ('draw', self.draw_all, (only,)), ('vp_setup', self.vp_setup, ()),
            ('update', self.update_vps, ([t['sheet']],)), ('goto', self.goto, (self.args.get('sheet') or t['sheet'],))))
        return True

    def box_text(self, box_id):
        """The texts inside a lunch box: they take the object's pen. Reads only."""
        for d in self.DIS:
            if d['id'] == box_id:
                acc = [{'txt': vs.GetText(o), 'pen': col8(vs.GetPenFore(o)), 'bb': rnd(objects.bb(o))}
                       for o in objects.kids(d['h']) if vs.GetTypeN(o) == 10]
                self.log(box_id, 'text', acc)

    def make_plan_logged(self, keep):
        try:
            self.plan(keep)
            return True
        except Exception as ex:
            self.ctx.fail('cable tags: the plan could not be made: %s' % tbs(ex))
            return False

    def step_probe(self):
        """What the old MODE 'dry' logged besides the plan. Reads only."""
        for nm in ('CreateVPLrOvrd', 'SetVPLrOvrdOpty', 'SetVPLrOvrdPenFore', 'GetVPLrOvrdCount', 'CreateVPClOvrd',
                   'SetVPClOvrdPenFore', 'SetVPClOvrdLnWeight', 'SetVPClOvrdPenOpty', 'SetLSN', 'GetLSN', 'HMoveForward',
                   'SetFillBack', 'SetFillFore', 'SetPenFore', 'SetOpacity'):
            try:
                self.log('doc', nm, '|', (getattr(vs, nm).__doc__ or '').strip().replace('\n', ' ')[:220])
            except Exception:
                self.log('doc', nm, 'MISSING')
        for t in (96, 97, 95):
            try:
                lid, n = vs.BuildResourceList(t, 0, '')
                self.log('resource type', t, n, [vs.GetNameFromResourceList(lid, i) for i in range(1, n + 1)][:40])
            except Exception as ex:
                self.log('resource type', t, 'failed', repr(ex))
        for i in (27, 2):
            try:
                self.log('Index2Name', i, repr(vs.Index2Name(i)))
            except Exception:
                self.log('Index2Name failed', i)
        shows = []
        lay = vs.GetObject(self.LAY)
        for sn in layers.sheet_layers():
            for v in objects.viewports_on(sn):
                try:
                    vis = viewports.layer_visibility(v, lay)
                    if vis != -1:
                        shows.append((sn, vis, vs.GetObjectVariableReal(v, 1003)))
                except Exception:
                    pass
        self.log('viewports that show', self.LAY, shows)
        for o in self.callouts():
            self.log('callout', rnd(objects.bb(o)), vs.GetClass(o), repr(vs.GetRField(o, CALLOUT, 'Text'))[:90])
        self.find_dash()
        ends = list(self.cfg['probe']['cable_ends'])
        for c in self.CAB[:1] + [c for c in self.CAB if c['end'] in ends]:
            self.log('inner now', c['start'], '>', c['end'], 'pio pen', col8(vs.GetPenFore(c['h'])),
                     'weight', vs.GetRField(c['h'], CABLE, 'LineWeight'), 'line type', vs.GetRField(c['h'], CABLE, 'LineStyle'),
                     self.inner_lines(c['h'])[:4])
        self.log('PROBE done, nothing changed')
        return True

    def run(self):
        ctx = self.ctx
        self.orig_layer = vs.GetLName(vs.ActLayer())
        self.orig_class = vs.ActiveClass()
        self.log('start', ctx.mode if self.step == 'build' else '%s %s' % (ctx.mode, self.step), time.strftime('%H:%M:%S'),
                 'doc', ctx.document, 'layer', self.orig_layer, 'class', self.orig_class)
        if self.step == 'goto':
            self.goto(self.GOTO)
            if self.apply:
                self.leave()
            self.log('GOTO %s' % ('done' if self.apply else 'dry'))
        else:
            if not self.read_model():
                return None
            if not ok(vs.GetObject(self.LAY)):
                ctx.fail('cable tags: there is no layer %r. Nothing done.' % self.LAY)
                return None
            done = {'build': self.step_build, 'test1': self.step_test1, 'probe': self.step_probe}[self.step]()
            if self.step != 'probe':
                if done:
                    self.write_plan()
                if self.apply:
                    if done:                   # stopped before the first change: nothing to put back
                        self.leave()
                    self.log('APPLY done, errors', len(ctx.failures))
                elif done:
                    self.log('DRY, nothing changed')
        if self.warnings:
            ctx.log('PROBLEMS', self.warnings, '(lines with !!)')
        self.log('end', time.strftime('%H:%M:%S'), 'errors', len(ctx.failures))
        if ctx.failures:
            return None
        head = 'CABLE TAGS %s%s' % ('' if self.step == 'build' else self.step + ' ', 'applied' if self.apply else 'dry')
        if self.step in ('goto', 'probe'):
            return '%s, problems %d' % (head, self.warnings)
        info = self.PLAN['info']
        return '%s: %d cables, %d distributors, %d trunk pieces, %d tags, %d riser marks, %d tags moved off their box, problems %d' % (
            head, len(self.CAB), len(self.DIS), len(info['trunks']), len(info['tags']), len(info['risers']),
            len(info['moved_tags']), self.warnings)


def run(ctx):
    show = ctx.show if isinstance(ctx.show, dict) else {}
    cfg = show.get('cable_tags')
    if not isinstance(cfg, dict):
        ctx.fail('show.json has no "cable_tags" settings. Nothing done.')
        return None
    missing = [p for p in REQUIRED if not dig(cfg, p)[0]]
    if missing:
        ctx.fail('show.json "cable_tags" is missing: %s. Nothing done.' % ', '.join(missing))
        return None
    args = ctx.args if isinstance(ctx.args, dict) else {}
    step = args.get('step', 'build')
    if step not in STEPS:
        ctx.fail('cable tags: unknown step %r. Use one of %s. Nothing done.' % (step, ', '.join(STEPS)))
        return None
    try:
        job = Job(ctx, cfg, step)
    except Exception as ex:
        ctx.fail('cable tags: the settings could not be read: %s' % tbs(ex))
        return None
    return job.run()
