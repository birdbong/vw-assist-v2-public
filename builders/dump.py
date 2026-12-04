# builders/dump.py
# READ ONLY dump of the open document to a JSON file. Show-neutral port of
# exc_dump.py plus what exc_audit.py switched on (census, class_vis, sheet_pages).
# Nothing is written to the document: no layer switch, no recalc, no viewport
# update, no selection change. Mode is ignored.
#
# Output: <show>/dumps/<date>-<time>_<document name>.json. Never overwrites.
#
# What it collects (same top-level keys as the old dump, so old and new compare):
#   design, sheets, classes, active_layer
#   devices, device_counts     every Lighting Device with its record fields
#   sfx_layers, stage_layers   objects on layers named like SFX / stage layers
#   truss_positions, led_screens, distributors
#   worksheets                 names, where the image is, cells
#   title_blocks               every Title Block Border with its record fields
#   full_sheets                full contents of sheets
#   hits                       everywhere the show's event text is found
#   manual_check_counts        manual check markers per layer
#   census, class_vis, sheet_pages
#
# Settings, from show.json under "dump" (all optional):
#   event_text           list of regular expressions to hunt for (old event name, old dates)
#   sfx_layer_words      words that mark an SFX layer or worksheet
#   stage_layer_words    words that mark a stage layer
#   manual_check_class   class of the manual check markers
# Options, from current.json "args" (all optional):
#   full_sheets   "ALL" (default) or a list of sheet numbers
#   ws_all        true (default): every filled cell of every worksheet
#   dev_rec       true (default): every record field of every Lighting Device
#   census        true (default)
import os
import re
import json
import time
import vs
from vwa.base import ok, tbs
from vwa.objects import bb, loc3, box3, pio, lname, rec_fields
from vwa import layers as vlayers

READ_ONLY = True
FORMAT = 'vwa-dump-1'

SFX_WORDS = ['flame', 'cryo', 'sfx', 'laser', 'lz', 'pyro', 'jet']
STAGE_WORDS = ['stage', 'booth', 'video', 'led']
MANUAL_CHECK_CLASS = 'Sheet-Manual Check'

LD_F = ('Inst Type', 'Unit Number', 'Position', 'Channel', 'Purpose', 'Circuit Name', 'Circuit Number', 'Wattage',
        'UniverseAddress', 'Universe', 'Dimmer', 'Weight', 'Symbol Name', 'Device Type', 'Voltage', 'User Field 1',
        'User Field 2', 'Fixture ID')


def out_path(folder, document, started):
    """A dump file name that does not exist yet."""
    stem = os.path.splitext(os.path.basename(document.replace('\\', '/')))[0] or 'untitled'
    stem = re.sub(r'[^A-Za-z0-9 ._+-]', '_', stem)
    base = '%s_%s' % (time.strftime('%Y%m%d-%H%M%S', time.localtime(started)), stem)
    path = os.path.join(folder, base + '.json')
    n = 2
    while os.path.exists(path):
        path = os.path.join(folder, '%s_%d.json' % (base, n))
        n += 1
    return path


def run(ctx):
    started = time.time()
    cfg = ctx.show.get('dump', {}) if isinstance(ctx.show, dict) else {}
    args = ctx.args if isinstance(ctx.args, dict) else {}
    FULL_SHEETS = args.get('full_sheets', 'ALL')
    WS_ALL = bool(args.get('ws_all', True))
    DEV_REC = bool(args.get('dev_rec', True))
    CENSUS = bool(args.get('census', True))

    words = [w for w in cfg.get('event_text', []) if w]
    PAT = re.compile('|'.join(['(?:%s)' % w for w in words]), re.I) if words else None
    SFXLAY = re.compile('|'.join([re.escape(w) for w in cfg.get('sfx_layer_words', SFX_WORDS)]) or r'(?!)', re.I)
    stage_words = [w.lower() for w in cfg.get('stage_layer_words', STAGE_WORDS)]
    check_class = cfg.get('manual_check_class', MANUAL_CHECK_CLASS)

    if not os.path.isdir(ctx.dumps_dir):
        os.makedirs(ctx.dumps_dir)
    path = out_path(ctx.dumps_dir, ctx.document, started)
    J = {'format': FORMAT, 'show': ctx.show_name, 'errors': [], 'doc': ctx.document,
         'when': time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(started)),
         'options': {'full_sheets': FULL_SHEETS, 'ws_all': WS_ALL, 'dev_rec': DEV_REC, 'census': CENSUS,
                     'event_text': words}}
    DESIGN, SHEETS = [], []
    WSIMG = {}

    def flush():
        f = open(path, 'w', encoding='utf-8')
        try:
            f.write(json.dumps(J, default=str))
        finally:
            f.close()

    def safe(name, fn):
        t0 = time.time()
        try:
            fn()
        except Exception as ex:
            J['errors'].append('%s: %s' % (name, tbs(ex).replace('\n', ' | ')))
        J.setdefault('secs', {})[name] = round(time.time() - t0, 1)
        flush()

    def hit(s):
        return PAT is not None and bool(s) and PAT.search(str(s)) is not None

    # ------------------------------------------------------------ layers / classes
    def layers():
        DESIGN.extend(vlayers.design_layers())
        SHEETS.extend(vlayers.sheets_with_titles())
        J['design'] = DESIGN
        J['sheets'] = SHEETS
        J['classes'] = vlayers.classes()
        J['active_layer'] = vs.GetLName(vs.ActLayer())
    safe('layers', layers)

    # ------------------------------------------------------------ lighting devices
    def devices():
        out = []

        def cb(h):
            d = {'layer': lname(h), 'cls': vs.GetClass(h), 'loc': loc3(h), 'box3': box3(h), 'name': vs.GetName(h)}
            for f in LD_F:
                try:
                    v = vs.GetRField(h, 'Lighting Device', f)
                except Exception:
                    v = '?'
                if v not in ('', None):
                    d[f] = str(v)[:120]
            if DEV_REC:
                d['rec'] = rec_fields(h, 150)
            out.append(d)
        vs.ForEachObject(cb, "(PON='Lighting Device')")
        J['devices'] = out
        cnt = {}
        for d in out:
            k = '%s | %s | %s' % (d['layer'], d['cls'], d.get('Inst Type', ''))
            cnt[k] = cnt.get(k, 0) + 1
        J['device_counts'] = cnt
    safe('devices', devices)

    # ------------------------------------------------------------ generic describe
    def describe(o, depth=0, deep=True):
        t = vs.GetTypeN(o)
        e = {'t': t, 'cls': vs.GetClass(o), 'bb': bb(o)}
        try:
            nm = vs.GetName(o)
            if nm:
                e['name'] = nm
        except Exception:
            pass
        if t == 10:
            e['text'] = vs.GetText(o)[:600]
            try:
                e['size'] = vs.GetTextSize(o, 0)
            except Exception:
                pass
        elif t == 11:
            kids = []
            if depth < 4:
                k = vs.FInGroup(o)
                while ok(k) and len(kids) < 300:
                    kids.append(describe(k, depth + 1, deep))
                    k = vs.NextObj(k)
            e['kids'] = kids
        elif t == 15:
            try:
                e['sym'] = vs.GetSymName(o)
            except Exception:
                pass
            e['loc'] = loc3(o)
            e['box3'] = box3(o)
        elif t == 56:
            e['ws'] = WSIMG.get(str(o), '?')
            try:
                e['ws_scale'] = round(vs.GetWSImageScaleF(o), 3)
            except Exception:
                pass
        elif t == 86:
            e['pio'] = pio(o)
            e['loc'] = loc3(o)
            e['box3'] = box3(o)
            if deep:
                e['rec'] = rec_fields(o)
        elif t == 122:
            for key, sel, fn in (('title', 1032, vs.GetObjectVariableString), ('dwgno', 1033, vs.GetObjectVariableString),
                                 ('scale', 1003, vs.GetObjectVariableReal), ('needs_update', 1004, vs.GetObjectVariableBoolean),
                                 ('proj', 1000, vs.GetObjectVariableInt), ('render', 1001, vs.GetObjectVariableInt),
                                 ('view', 1007, vs.GetObjectVariableInt), ('posx', 1024, vs.GetObjectVariableReal),
                                 ('posy', 1025, vs.GetObjectVariableReal)):
                try:
                    e[key] = fn(o, sel)
                except Exception:
                    pass
            lv = []
            for ln in DESIGN:
                try:
                    r = vs.GetVPLayerVisibility(o, vs.GetObject(ln))
                    v = r[1] if isinstance(r, (list, tuple)) else r
                    if v != -1:
                        lv.append(ln)
                except Exception:
                    pass
            e['layers'] = lv
            ann = []
            try:
                g = vs.GetVPGroup(o, 2)
                if ok(g):
                    k = vs.FInGroup(g)
                    while ok(k) and len(ann) < 600:
                        ann.append(describe(k, depth + 1, deep))
                        k = vs.NextObj(k)
            except Exception as ex:
                e['ann_err'] = repr(ex)
            e['ann'] = ann
            try:
                c = vs.GetVPCropObject(o)
                if ok(c):
                    e['crop_t'] = vs.GetTypeN(c)
                    e['crop_bb'] = bb(c)
            except Exception:
                pass
        else:
            if depth == 0:
                e['box3'] = box3(o)
        return e

    # ------------------------------------------------------------ worksheets
    def worksheets():
        out = []
        lst, n = vs.BuildResourceList(18, 0, '')
        for i in range(1, n + 1):
            nm = vs.GetNameFromResourceList(lst, i)
            ws = vs.GetObject(nm)
            W = {'name': nm, 'name_hit': hit(nm), 'cells': []}
            out.append(W)
            if not ok(ws):
                W['err'] = 'no handle'
                continue
            try:
                img = vs.GetWSImage(ws)
                if ok(img):
                    WSIMG[str(img)] = nm
                    W['image_on'] = lname(img)
            except Exception:
                pass
            try:
                r, c = vs.GetWSRowColumnCount(ws)
            except Exception as ex:
                W['err'] = repr(ex)
                continue
            W['size'] = [r, c]
            full = WS_ALL or hit(nm) or SFXLAY.search(nm) is not None
            for i2 in range(1, min(r, 400) + 1):
                isdb = False
                try:
                    isdb = vs.IsWSDatabaseRow(ws, i2)
                except Exception:
                    pass
                if isdb:
                    try:
                        W['cells'].append([i2, 0, vs.GetWSCellFormulaN(ws, i2, 0)[:300],
                                           'DB subrows %s' % vs.GetWSSubrowCount(ws, i2)])
                    except Exception:
                        pass
                for j in range(1, min(c, 40) + 1):
                    try:
                        f = vs.GetWSCellFormulaN(ws, i2, j)
                    except Exception:
                        f = ''
                    try:
                        s = vs.GetWSCellStringN(ws, i2, j)
                    except Exception:
                        s = ''
                    if (full and (f or s)) or hit(f) or hit(s):
                        W['cells'].append([i2, j, f[:300], s[:200]])
        J['worksheets'] = out
    safe('worksheets', worksheets)

    # ------------------------------------------------------------ SFX layers, stage layers
    def sfx_layers():
        out = {}
        for ln in DESIGN:
            if not SFXLAY.search(ln):
                continue
            L = []
            o = vs.FInLayer(vs.GetObject(ln))
            while ok(o) and len(L) < 500:
                try:
                    L.append(describe(o))
                except Exception as ex:
                    L.append({'err': repr(ex)})
                o = vs.NextObj(o)
            out[ln] = L
        J['sfx_layers'] = out
    safe('sfx_layers', sfx_layers)

    def stage_layer():
        out = {}
        for ln in DESIGN:
            if not [w for w in stage_words if w in ln.lower()]:
                continue
            L = []
            o = vs.FInLayer(vs.GetObject(ln))
            while ok(o) and len(L) < 400:
                try:
                    e = describe(o, 3, False)          # depth 3: do not expand groups, no record dump
                    e['box3'] = box3(o)
                    L.append(e)
                except Exception as ex:
                    L.append({'err': repr(ex)})
                o = vs.NextObj(o)
            out[ln] = L
        J['stage_layers'] = out
    safe('stage_layer', stage_layer)

    # ------------------------------------------------------------ towers, screens, distributors
    def structure():
        tow = {}

        def ct(h):
            pos = vs.GetRField(h, 'TrussItem', 'PositionName')
            p = loc3(h)
            b = box3(h)
            e = tow.setdefault(pos, {'n': 0, 'layers': [], 'x': [1e9, -1e9], 'y': [1e9, -1e9], 'z': [1e9, -1e9], 'top': -1e9})
            e['n'] += 1
            ln = lname(h)
            if ln not in e['layers']:
                e['layers'].append(ln)
            if p:
                for k, v in zip('xyz', p):
                    e[k][0] = min(e[k][0], v)
                    e[k][1] = max(e[k][1], v)
            if b and len(b) == 6:
                e['top'] = max(e['top'], round(b[2] + b[5] / 2.0, 1))
        vs.ForEachObject(ct, "(PON='TrussItem')")
        J['truss_positions'] = tow
        scr = []

        def cs(h):
            scr.append({'name': vs.GetName(h), 'layer': lname(h), 'cls': vs.GetClass(h), 'loc': loc3(h), 'box3': box3(h),
                        'rec': rec_fields(h, 40)})
        vs.ForEachObject(cs, "(PON='LED Screen')")
        J['led_screens'] = scr
        dist = []

        def cd(h):
            dist.append({'id': vs.GetRField(h, 'DistributorObject', 'ID'), 'layer': lname(h), 'loc': loc3(h),
                         'name': vs.GetRField(h, 'DistributorObject', 'Name')})
        vs.ForEachObject(cd, "(PON='DistributorObject')")
        J['distributors'] = dist
    safe('structure', structure)

    # ------------------------------------------------------------ title blocks on every sheet
    def title_blocks():
        out = []
        for sn, title in SHEETS:
            o = vs.FInLayer(vs.GetObject(sn))
            while ok(o):
                if vs.GetTypeN(o) == 86 and pio(o) == vlayers.TITLE_BLOCK:
                    e = {'sheet': sn, 'cls': vs.GetClass(o), 'bb': bb(o)}
                    try:
                        e['style'] = vs.GetPluginStyle(o)
                        if ok(e['style']):
                            e['style'] = vs.GetName(e['style'])
                    except Exception:
                        pass
                    e['rec'] = rec_fields(o, 120)
                    out.append(e)
                o = vs.NextObj(o)
        J['title_blocks'] = out
    safe('title_blocks', title_blocks)

    # ------------------------------------------------------------ full contents of sheets
    def full_sheets():
        out = {}
        for sn in ([x[0] for x in SHEETS] if FULL_SHEETS == 'ALL' else FULL_SHEETS):
            lay = vs.GetObject(sn)
            if not ok(lay):
                out[sn] = 'MISSING'
                continue
            L = []
            o = vs.FInLayer(lay)
            while ok(o):
                try:
                    L.append(describe(o))
                except Exception as ex:
                    L.append({'err': repr(ex)})
                o = vs.NextObj(o)
            out[sn] = L
        J['full_sheets'] = out
    safe('full_sheets', full_sheets)

    # ------------------------------------------------------------ event text hunt
    def hunt():
        hits = []

        def walk(o, where, depth=0):
            while ok(o):
                t = vs.GetTypeN(o)
                if t == 10:
                    s = vs.GetText(o)
                    if hit(s):
                        hits.append({'kind': 'text', 'where': where, 'cls': vs.GetClass(o), 'bb': bb(o), 'text': s[:500]})
                elif t == 11 and depth < 6:
                    walk(vs.FInGroup(o), where + ' > group', depth + 1)
                elif t == 122:
                    try:
                        ttl = vs.GetObjectVariableString(o, 1032)
                        if hit(ttl):
                            hits.append({'kind': 'vp title', 'where': where, 'text': ttl})
                    except Exception:
                        pass
                    try:
                        g = vs.GetVPGroup(o, 2)
                        if ok(g):
                            walk(vs.FInGroup(g), where + ' > vp annotation', depth + 1)
                    except Exception:
                        pass
                elif t == 86:
                    rf = rec_fields(o, 120)
                    for rn, d in rf.items():
                        if isinstance(d, dict):
                            for fn, v in d.items():
                                if hit(v):
                                    hits.append({'kind': 'record field', 'where': where, 'pio': pio(o), 'cls': vs.GetClass(o),
                                                 'rec': rn, 'field': fn, 'value': v, 'bb': bb(o)})
                elif t == 15:
                    try:
                        if hit(vs.GetSymName(o)):
                            hits.append({'kind': 'symbol instance', 'where': where, 'text': vs.GetSymName(o)})
                    except Exception:
                        pass
                try:
                    nm = vs.GetName(o)
                    if hit(nm):
                        hits.append({'kind': 'object name', 'where': where, 't': t, 'text': nm})
                except Exception:
                    pass
                o = vs.NextObj(o)
        h = vs.FLayer()
        while ok(h):
            ln = vs.GetLName(h)
            if hit(ln):
                hits.append({'kind': 'layer name', 'text': ln})
            try:
                ttl = vs.GetObjectVariableString(h, 159)
                if hit(ttl):
                    hits.append({'kind': 'sheet title', 'where': ln, 'text': ttl})
            except Exception:
                pass
            walk(vs.FInLayer(h), ln)
            h = vs.NextLayer(h)
        for c in J.get('classes', []):
            if hit(c):
                hits.append({'kind': 'class name', 'text': c})
        for kind, label in ((16, 'symbol def'), (47, 'record format'), (81, 'text style'), (18, 'worksheet')):
            try:
                l, n = vs.BuildResourceList(kind, 0, '')
                for i in range(1, n + 1):
                    nm = vs.GetNameFromResourceList(l, i)
                    if hit(nm):
                        hits.append({'kind': label + ' name', 'text': nm})
            except Exception as ex:
                hits.append({'kind': 'ERR ' + label, 'text': repr(ex)})
        # text inside symbol definitions (title block layouts live there)
        nsym = [0]

        def symwalk(o, depth=0):
            while ok(o):
                t = vs.GetTypeN(o)
                if t == 92 and depth < 8:
                    symwalk(vs.FInFolder(o), depth + 1)
                elif t == 16:
                    nsym[0] += 1
                    try:
                        walk(vs.FInSymDef(o), 'symbol def ' + vs.GetName(o), 1)
                    except Exception:
                        pass
                o = vs.NextObj(o)
        try:
            symwalk(vs.FSymDef())
        except Exception as ex:
            hits.append({'kind': 'ERR symwalk', 'text': repr(ex)})
        J['symdefs_walked'] = nsym[0]
        J['hits'] = hits
    safe('hunt', hunt)

    # ------------------------------------------------------------ manual check markers
    def marks():
        cnt = {}

        def cb(h):
            if vs.GetClass(h) == check_class:
                k = lname(h)
                cnt[k] = cnt.get(k, 0) + 1
        vs.ForEachObjectInLayer(cb, 0, 1, 1)
        J['manual_check_counts'] = cnt
    safe('marks', marks)

    # ------------------------------------------------------------ census (from exc_audit.py)
    def census():
        out = {}
        for ln in DESIGN:
            lay = vs.GetObject(ln)
            cnt = {}

            def walk(o, depth=0):
                while ok(o):
                    t = vs.GetTypeN(o)
                    k = '%d|%s|%s' % (t, vs.GetClass(o), pio(o) if t == 86 else (vs.GetSymName(o) if t == 15 else ''))
                    cnt[k] = cnt.get(k, 0) + 1
                    if t == 11 and depth < 5:
                        walk(vs.FInGroup(o), depth + 1)
                    o = vs.NextObj(o)
            walk(vs.FInLayer(lay))
            e = {'counts': cnt}
            try:
                e['scale'] = vs.GetLScale(lay)
            except Exception:
                pass
            try:
                e['vis'] = vs.GetObjectVariableInt(lay, 153)
            except Exception:
                pass
            out[ln] = e
        J['census'] = out
        cv = {}
        for c in J.get('classes', []):
            try:
                cv[c] = vs.GetCVis(c)
            except Exception:
                pass
        J['class_vis'] = cv

    def sheet_pages():
        out = {}
        for sn, ttl in SHEETS:
            lay = vs.GetObject(sn)
            e = {}
            try:
                e['dpi'] = vs.GetObjectVariableReal(lay, 158)
            except Exception:
                pass
            out[sn] = e
        J['sheet_pages'] = out
    if CENSUS:
        safe('census', census)
        safe('sheet_pages', sheet_pages)

    J['done'] = True
    J['total_secs'] = round(time.time() - started, 1)
    flush()

    # short summary in the log
    ctx.log('dump file', path)
    ctx.log('sheets %d, design layers %d, classes %d, devices %d, worksheets %d, title blocks %d, event text hits %d'
            % (len(SHEETS), len(DESIGN), len(J.get('classes', [])), len(J.get('devices', [])),
               len(J.get('worksheets', [])), len(J.get('title_blocks', [])), len(J.get('hits', []))))
    if not words:
        ctx.log('note: no event_text in show.json, so the event text hunt found nothing by design')
    for k, v in sorted(J.get('device_counts', {}).items()):
        ctx.log('  %3d  %s' % (v, k))
    for e in J['errors']:
        ctx.log('SECTION ERROR', e)
    if J['errors']:
        ctx.fail('%d dump sections had errors, the dump file is partial' % len(J['errors']))
        return None
    return 'DUMP OK ' + os.path.basename(path)
