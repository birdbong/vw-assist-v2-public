# builders/event_text.py
# Event text: puts this show's event name and dates everywhere the last show's
# are still written. Port of exc_text.py.
#
# What it touches, and nothing else:
#   1. Title Block Project Data on every title block (and the copy inside the
#      title block symbol): Project Name, Project Date, File Name
#   2. Title Block Sheet Data "Date" (the typed ISSUED date) on every title block
#   3. texts on the design layers named in the settings (old event text swapped)
#   4. worksheet names
#   5. worksheet cells that start with a given text
#   then it recalculates the worksheets named in "recalc", and re-scans the
#   whole file for the old event text.
#
# dry lists every change and changes nothing. The log lines are the same as
# exc_text_log.txt.
#
# Re-run: safe. It only changes what is not already right, so a second run
# finds nothing to do. It wipes nothing. Run it before the check markers: a
# renamed worksheet has to exist under its new name for its marker.
#
# File Name: like the old script, the title blocks get the name of the open
# file. On the scratch copy that is the scratch file's name.
#
# Settings: show.json "event" (name, date, issued, as printed) and "event_text":
#   title_block_symbol   symbol that holds a copy of the title block
#   texts        [{"layer", "if_has": [...], "replace": [[old, new], ...]}]
#   worksheets   [[old name, new name], ...]
#   cells        [{"ws", "col", "starts", "new", "label"}]
#   recalc       worksheet names to recalculate after an apply
#   rescan       regex for the old event text (ignores case)
import re
import vs
from vwa.base import ok, tbs
from vwa.objects import pio
from vwa import layers

PROJECT = 'Title Block Project Data'
SHEET = 'Title Block Sheet Data'


def run(ctx):
    cfg = ctx.show.get('event_text') if isinstance(ctx.show, dict) else None
    ev = ctx.show.get('event') if isinstance(ctx.show, dict) else None
    if not isinstance(cfg, dict) or not isinstance(ev, dict):
        ctx.fail('show.json needs "event" and "event_text" settings. Nothing done.')
        return None
    for key in ('name', 'date', 'issued'):
        if not ev.get(key):
            ctx.fail('show.json "event" has no %r. Nothing done.' % key)
            return None
    APPLY = ctx.apply
    file_name = ctx.document.replace('\\', '/').split('/')[-1]
    proj = (('Project Name', ev['name']), ('Project Date', ev['date']), ('File Name', file_name))
    issued = ev['issued']
    N = {'tb': 0, 'tbf': 0, 'txt': 0, 'ws': 0, 'cell': 0}
    errors = []

    def safe(name, fn):
        try:
            fn()
            ctx.log('ok', name)
        except Exception as ex:
            errors.append(name)
            ctx.log('FAILED', name, tbs(ex).replace('\n', ' | '))

    def fix_tb(o, where):
        ch = []
        for f, v in proj:
            was = vs.GetRField(o, PROJECT, f)
            if was != v:
                ch.append('%s %r > %r' % (f, was, v))
                if APPLY:
                    vs.SetRField(o, PROJECT, f, v)
        was = vs.GetRField(o, SHEET, 'Date')
        if was != issued:
            ch.append('Date (issued) %r > %r' % (was, issued))
            if APPLY:
                vs.SetRField(o, SHEET, 'Date', issued)
        if ch:
            N['tb'] += 1
            N['tbf'] += len(ch)
            if APPLY:
                vs.ResetObject(o)
            ctx.log('  title block', where, '|', '; '.join(ch))

    def title_blocks():
        for sn in layers.sheet_layers():
            o = vs.FInLayer(vs.GetObject(sn))
            while ok(o):
                if vs.GetTypeN(o) == 86 and pio(o) == layers.TITLE_BLOCK:
                    fix_tb(o, sn)
                o = vs.NextObj(o)
        sym = cfg.get('title_block_symbol')
        if not sym:
            return
        sd = vs.GetObject(sym)
        if ok(sd) and vs.GetTypeN(sd) == 16:
            o = vs.FInSymDef(sd)
            while ok(o):
                if vs.GetTypeN(o) == 86 and pio(o) == layers.TITLE_BLOCK:
                    fix_tb(o, 'symbol ' + sym)
                o = vs.NextObj(o)
        else:
            ctx.log('  symbol', sym, 'not found as a symbol definition, skipped')

    def layer_texts():
        for spec in cfg.get('texts', []):
            lay = vs.GetObject(spec['layer'])
            if not ok(lay):
                ctx.log('  !! layer', repr(spec['layer']), 'not found')
                continue
            has = spec.get('if_has', [])

            def walk(o, depth=0):
                while ok(o):
                    t = vs.GetTypeN(o)
                    if t == 10:
                        s = vs.GetText(o)
                        if not has or [w for w in has if w in s]:
                            s2 = s
                            for a, b in spec.get('replace', []):
                                s2 = s2.replace(a, b)
                            if s2 != s:
                                N['txt'] += 1
                                ctx.log('  text %r > %r' % (s, s2))
                                if APPLY:
                                    vs.SetText(o, s2)
                    elif t == 11 and depth < 6:
                        walk(vs.FInGroup(o), depth + 1)
                    o = vs.NextObj(o)
            walk(vs.FInLayer(lay))

    def worksheets():
        for a, b in cfg.get('worksheets', []):
            h = vs.GetObject(a)
            if not ok(h):
                ctx.log('  worksheet', repr(a), 'not found', '(already renamed)' if ok(vs.GetObject(b)) else '!!')
                continue
            if ok(vs.GetObject(b)):
                ctx.log('  !! both', repr(a), 'and', repr(b), 'exist, skipped')
                continue
            N['ws'] += 1
            ctx.log('  worksheet %r > %r' % (a, b))
            if APPLY:
                vs.SetName(h, b)
                ctx.log('     now', 'found' if ok(vs.GetObject(b)) else '!! NOT FOUND', 'under the new name; old name',
                        'gone' if not ok(vs.GetObject(a)) else '!! still there')

    def cells():
        for spec in cfg.get('cells', []):
            ws = vs.GetObject(spec['ws'])
            if not ok(ws):
                ctx.log('  !!', spec['ws'], 'not found')
                continue
            col = spec.get('col', 1)
            label = spec.get('label', spec['ws'])
            rows = vs.GetWSRowColumnCount(ws)[0]
            hit = 0
            for i in range(1, rows + 1):
                try:
                    f = vs.GetWSCellFormulaN(ws, i, col)
                except Exception:
                    f = ''
                if isinstance(f, str) and f.startswith(spec['starts']):
                    N['cell'] += 1
                    hit += 1
                    ctx.log('  %s row %d %r > %r' % (label, i, f, spec['new']))
                    if APPLY:
                        vs.SetWSCellFormulaN(ws, i, col, i, col, spec['new'])
            if APPLY and hit:
                vs.RecalculateWS(ws)

    def recalc():
        for nm in cfg.get('recalc', []):
            w = vs.GetObject(nm)
            if ok(w):
                vs.RecalculateWS(w)
                ctx.log('  recalculated', nm)

    def rescan():
        if not cfg.get('rescan'):
            return
        left = []
        pat = re.compile(cfg['rescan'], re.I)

        def walk(o, where, depth=0):
            while ok(o):
                t = vs.GetTypeN(o)
                if t == 10:
                    if pat.search(vs.GetText(o)):
                        left.append('text on %s: %s' % (where, vs.GetText(o)[:80]))
                elif t == 11 and depth < 6:
                    walk(vs.FInGroup(o), where, depth + 1)
                elif t == 122:
                    g = vs.GetVPGroup(o, 2)
                    if ok(g):
                        walk(vs.FInGroup(g), where + ' vp annotation', depth + 1)
                elif t == 86 and pio(o) == layers.TITLE_BLOCK:
                    for rn, f in ((PROJECT, 'Project Name'), (PROJECT, 'Project Date'), (PROJECT, 'File Name'),
                                  (SHEET, 'Sheet Title')):
                        v = vs.GetRField(o, rn, f)
                        if pat.search(v):
                            left.append('title block on %s: %s = %s' % (where, f, v))
                o = vs.NextObj(o)
        h = vs.FLayer()
        while ok(h):
            walk(vs.FInLayer(h), vs.GetLName(h))
            h = vs.NextLayer(h)
        lid, n = vs.BuildResourceList(18, 0, '')
        for i in range(1, n + 1):
            nm = vs.GetNameFromResourceList(lid, i)
            if pat.search(nm):
                left.append('worksheet name: ' + nm)
        ctx.log('RESCAN: %d places still hold the old event text (%s)' % (len(left), cfg['rescan']))
        for s in left[:(60 if APPLY else 6)]:
            ctx.log('   ', s)

    for nm, fn in (('title blocks', title_blocks), ('layer texts', layer_texts), ('worksheet names', worksheets),
                   ('cells', cells)):
        safe(nm, fn)
    if APPLY:
        safe('recalc', recalc)
    safe('rescan', rescan)
    summary = 'title blocks %d (%d fields), texts %d, worksheets %d, cells %d' % (
        N['tb'], N['tbf'], N['txt'], N['ws'], N['cell'])
    ctx.log('%s: %s. errors %s' % ('APPLIED' if APPLY else 'DRY, nothing changed', summary, errors))
    if errors:
        ctx.fail('event text: these parts failed: ' + ', '.join(errors))
        return None
    return 'EVENT TEXT %s: %s' % ('applied' if APPLY else 'would change', summary)
