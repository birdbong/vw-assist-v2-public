# jobs/diff_dumps.py
# READ ONLY. Compares two dumps made by builders/dump.py (or the old
# exc_dump.py / exc_audit.py) and says what changed, in plain words.
# It reads two JSON files. It does not touch the open document.
#
# As a job (current.json):
#   "job": "diff_dumps", "args": {"old": "<file>", "new": "<file>"}
#   File names are looked up in the show's dumps/ folder. Full paths work too.
#   With no args it compares the two newest dumps in that folder.
# Outside Vectorworks:
#   python3 jobs/diff_dumps.py old.json new.json
import os
import sys
import json

READ_ONLY = True
MAX_LINES = 15      # per list, then "and N more"


def _load(path):
    f = open(path, encoding='utf-8')
    try:
        return json.loads(f.read())
    finally:
        f.close()


def _short(v, n=70):
    s = str(v)
    return s if len(s) <= n else s[:n - 3] + '...'


def _more(lines, items, fmt):
    for it in items[:MAX_LINES]:
        lines.append('  ' + fmt(it))
    if len(items) > MAX_LINES:
        lines.append('  ... and %d more' % (len(items) - MAX_LINES))


def _names(lines, label, names):
    if names:
        lines.append('%s (%d): %s' % (label, len(names), ', '.join([_short(n, 50) for n in names[:MAX_LINES]])
                                      + (' ... and %d more' % (len(names) - MAX_LINES) if len(names) > MAX_LINES else '')))


def _added_removed(lines, what, old, new):
    old, new = list(old or []), list(new or [])
    _names(lines, what + ' added', [x for x in new if x not in old])
    _names(lines, what + ' removed', [x for x in old if x not in new])


def _count_changes(old, new):
    """[(key, old count, new count)] for every key whose count differs."""
    old, new = old or {}, new or {}
    out = []
    for k in sorted(set(old) | set(new), key=str):
        a, b = old.get(k, 0), new.get(k, 0)
        if a != b:
            out.append((k, a, b))
    return out


def _texts(objs, out=None):
    """Every text string in a list of described objects, groups and annotations included."""
    if out is None:
        out = []
    if not isinstance(objs, list):
        return out
    for o in objs:
        if not isinstance(o, dict):
            continue
        if o.get('t') == 10 and o.get('text'):
            out.append(o['text'])
        _texts(o.get('kids'), out)
        _texts(o.get('ann'), out)
    return out


# ------------------------------------------------------------ sections
def _sheets(old, new):
    lines = []
    a = dict([(s[0], s[1]) for s in old.get('sheets', [])])
    b = dict([(s[0], s[1]) for s in new.get('sheets', [])])
    ao = [s[0] for s in old.get('sheets', [])]
    bo = [s[0] for s in new.get('sheets', [])]
    _names(lines, 'Sheets added', ['%s (%s)' % (n, b[n]) for n in bo if n not in a])
    _names(lines, 'Sheets removed', ['%s (%s)' % (n, a[n]) for n in ao if n not in b])
    for n in bo:
        if n in a and a[n] != b[n]:
            lines.append('Sheet %s renamed: "%s" is now "%s"' % (n, a[n], b[n]))
    if [n for n in ao if n in b] != [n for n in bo if n in a]:
        lines.append('The order of the sheets changed.')
        lines.append('  was: ' + ', '.join(ao))
        lines.append('  now: ' + ', '.join(bo))
    return lines


def _layers_classes(old, new):
    lines = []
    _added_removed(lines, 'Design layers', old.get('design'), new.get('design'))
    _added_removed(lines, 'Classes', old.get('classes'), new.get('classes'))
    vis = [(k, a, b) for k, a, b in _count_changes(old.get('class_vis'), new.get('class_vis'))
           if k in (old.get('class_vis') or {}) and k in (new.get('class_vis') or {})]
    if vis:
        lines.append('Class visibility changed (%d):' % len(vis))
        _more(lines, vis, lambda t: '%s: %s is now %s' % t)
    if old.get('active_layer') != new.get('active_layer') and 'active_layer' in old and 'active_layer' in new:
        lines.append('Active layer was "%s", now "%s"' % (old.get('active_layer'), new.get('active_layer')))
    return lines


def _worksheets(old, new):
    lines = []
    a = dict([(w['name'], w) for w in old.get('worksheets', [])])
    b = dict([(w['name'], w) for w in new.get('worksheets', [])])
    _added_removed(lines, 'Worksheets', [w['name'] for w in old.get('worksheets', [])],
                   [w['name'] for w in new.get('worksheets', [])])
    for name in sorted(set(a) & set(b)):
        wa, wb = a[name], b[name]
        sub = []
        if wa.get('image_on') != wb.get('image_on'):
            sub.append('its image was on %s, now on %s' % (wa.get('image_on') or 'no sheet', wb.get('image_on') or 'no sheet'))
        if wa.get('size') != wb.get('size') and wa.get('size') and wb.get('size'):
            sub.append('size was %s rows x %s columns, now %s x %s' % (wa['size'][0], wa['size'][1], wb['size'][0], wb['size'][1]))
        ca = dict([((c[0], c[1]), c[2:]) for c in wa.get('cells', [])])
        cb = dict([((c[0], c[1]), c[2:]) for c in wb.get('cells', [])])
        cells = []
        for key in sorted(set(ca) | set(cb)):
            va, vb = ca.get(key), cb.get(key)
            if va != vb:
                where = 'row %d database row' % key[0] if key[1] == 0 else 'row %d column %d' % key
                if va is None:
                    cells.append('%s: new, "%s"' % (where, _short(vb[-1] or vb[0])))
                elif vb is None:
                    cells.append('%s: emptied, was "%s"' % (where, _short(va[-1] or va[0])))
                else:
                    shown_a, shown_b = (va[-1], vb[-1]) if va[-1] != vb[-1] else (va[0], vb[0])
                    cells.append('%s: "%s" is now "%s"' % (where, _short(shown_a, 45), _short(shown_b, 45)))
        if sub or cells:
            lines.append('Worksheet "%s":' % name)
            for s in sub:
                lines.append('  ' + s)
            if cells:
                lines.append('  %d cells changed' % len(cells))
                _more(lines, cells, lambda s: '  ' + s)
    return lines


def _devices(old, new):
    lines = []
    if 'devices' in old and 'devices' in new and len(old['devices']) != len(new['devices']):
        lines.append('Lighting devices: %d before, %d now' % (len(old['devices']), len(new['devices'])))

    def by_layer(d):
        out = {}
        for k, v in (d or {}).items():
            lay = k.split(' | ')[0]
            out[lay] = out.get(lay, 0) + v
        return out
    ch = _count_changes(by_layer(old.get('device_counts')), by_layer(new.get('device_counts')))
    if ch:
        lines.append('Device count by layer:')
        _more(lines, ch, lambda t: '%s: %d before, %d now' % t)
    ch = _count_changes(old.get('device_counts'), new.get('device_counts'))
    if ch:
        lines.append('Device count by layer, class and type:')
        _more(lines, ch, lambda t: '%s: %d before, %d now' % t)
    return lines


def _title_blocks(old, new):
    lines = []
    a = dict([(t['sheet'], t.get('rec', {})) for t in old.get('title_blocks', [])])
    b = dict([(t['sheet'], t.get('rec', {})) for t in new.get('title_blocks', [])])
    _names(lines, 'Sheets that gained a title block', [s for s in b if s not in a])
    _names(lines, 'Sheets that lost their title block', [s for s in a if s not in b])
    common = [s for s in b if s in a]
    changes = {}
    order = []
    for s in common:
        for rec in sorted(set(a[s]) | set(b[s])):
            fa, fb = a[s].get(rec, {}), b[s].get(rec, {})
            if not isinstance(fa, dict) or not isinstance(fb, dict):
                continue
            for f in sorted(set(fa) | set(fb)):
                if fa.get(f) != fb.get(f):
                    key = (f, fa.get(f), fb.get(f))
                    if key not in changes:
                        changes[key] = []
                        order.append(key)
                    changes[key].append(s)
    if order:
        lines.append('Title block fields changed:')
        out = []
        for key in order:
            f, va, vb = key
            sheets = changes[key]
            where = 'on every sheet' if len(sheets) == len(common) and len(common) > 1 else 'on ' + ', '.join(sheets[:8]) + (
                ' and %d more' % (len(sheets) - 8) if len(sheets) > 8 else '')
            out.append('%s: "%s" is now "%s" (%s)' % (f, _short('' if va is None else va, 40),
                                                       _short('' if vb is None else vb, 40), where))
        _more(lines, out, lambda s: s)
    return lines


def _structure(old, new):
    lines = []
    ta, tb = old.get('truss_positions') or {}, new.get('truss_positions') or {}
    _added_removed(lines, 'Truss positions', sorted(ta), sorted(tb))
    ch = []
    for k in sorted(set(ta) & set(tb)):
        if ta[k].get('n') != tb[k].get('n'):
            ch.append('%s: %s pieces before, %s now' % (k, ta[k].get('n'), tb[k].get('n')))
        elif ta[k].get('top') != tb[k].get('top'):
            ch.append('%s: top was %s mm, now %s mm' % (k, ta[k].get('top'), tb[k].get('top')))
        elif [ta[k].get(a) for a in 'xyz'] != [tb[k].get(a) for a in 'xyz']:
            ch.append('%s: moved' % k)
    if ch:
        lines.append('Truss positions changed:')
        _more(lines, ch, lambda s: s)
    sa = dict([(s.get('name') or '(no name)', s) for s in old.get('led_screens', [])])
    sb = dict([(s.get('name') or '(no name)', s) for s in new.get('led_screens', [])])
    _added_removed(lines, 'LED screens', sorted(sa), sorted(sb))
    moved = [k for k in sorted(set(sa) & set(sb)) if sa[k].get('loc') != sb[k].get('loc')]
    _names(lines, 'LED screens moved', moved)
    da = dict([(d.get('id'), d) for d in old.get('distributors', [])])
    db = dict([(d.get('id'), d) for d in new.get('distributors', [])])
    _added_removed(lines, 'Power distributors', sorted(da, key=str), sorted(db, key=str))
    for k in sorted(set(da) & set(db), key=str):
        if da[k].get('name') != db[k].get('name'):
            lines.append('Distributor %s renamed: "%s" is now "%s"' % (k, da[k].get('name'), db[k].get('name')))
    _names(lines, 'Power distributors moved',
           [str(k) for k in sorted(set(da) & set(db), key=str) if da[k].get('loc') != db[k].get('loc')])
    return lines


def _marks_hits(old, new):
    lines = []
    ch = _count_changes(old.get('manual_check_counts'), new.get('manual_check_counts'))
    if ch:
        lines.append('Manual check markers:')
        _more(lines, ch, lambda t: '%s: %d before, %d now' % t)
    if 'hits' in old and 'hits' in new:
        def kinds(h):
            out = {}
            for x in h:
                out[x.get('kind', '?')] = out.get(x.get('kind', '?'), 0) + 1
            return out
        ch = _count_changes(kinds(old['hits']), kinds(new['hits']))
        if ch:
            lines.append('Old event text still in the file: %d places before, %d now' % (len(old['hits']), len(new['hits'])))
            _more(lines, ch, lambda t: '%s: %d before, %d now' % t)
    return lines


def _census(old, new):
    lines = []
    ca, cb = old.get('census'), new.get('census')
    if not isinstance(ca, dict) or not isinstance(cb, dict):
        return lines
    for lay in sorted(set(ca) & set(cb)):
        ch = _count_changes(ca[lay].get('counts'), cb[lay].get('counts'))
        if ch:
            lines.append('Objects on design layer "%s":' % lay)
            _more(lines, ch, lambda t: '%s: %d before, %d now' % (_kind(t[0]), t[1], t[2]))
        if ca[lay].get('scale') != cb[lay].get('scale'):
            lines.append('Layer "%s" scale was %s, now %s' % (lay, ca[lay].get('scale'), cb[lay].get('scale')))
    return lines


TYPE_NAMES = {2: 'line', 3: 'rectangle', 5: 'polygon', 10: 'text', 11: 'group', 15: 'symbol', 21: 'polyline',
              24: 'extrude', 56: 'worksheet image', 63: 'dimension', 86: 'plug-in object', 122: 'viewport'}


def _kind(key):
    """A census key 'type|class|name' in words."""
    p = str(key).split('|', 2)
    try:
        t = TYPE_NAMES.get(int(p[0]), 'type %s' % p[0])
    except ValueError:
        t = p[0]
    name = p[2] if len(p) > 2 and p[2] else ''
    return '%s%s, class %s' % (t, ' "%s"' % name if name else '', p[1] if len(p) > 1 else '?')


def _sheet_contents(old, new):
    lines = []
    fa, fb = old.get('full_sheets'), new.get('full_sheets')
    if not isinstance(fa, dict) or not isinstance(fb, dict):
        return lines
    for s in [k for k in fb if k in fa]:
        a, b = fa[s], fb[s]
        if not isinstance(a, list) or not isinstance(b, list):
            continue
        sub = []
        if len(a) != len(b):
            sub.append('%d objects before, %d now' % (len(a), len(b)))
        ta, tb = _texts(a), _texts(b)
        gone = [t for t in ta if t not in tb]
        came = [t for t in tb if t not in ta]
        for t in gone[:6]:
            sub.append('text gone: "%s"' % _short(t.replace('\r', ' / ').replace('\n', ' / ')))
        if len(gone) > 6:
            sub.append('... and %d more texts gone' % (len(gone) - 6))
        for t in came[:6]:
            sub.append('text new: "%s"' % _short(t.replace('\r', ' / ').replace('\n', ' / ')))
        if len(came) > 6:
            sub.append('... and %d more new texts' % (len(came) - 6))
        va = [(o.get('title'), o.get('scale')) for o in a if isinstance(o, dict) and o.get('t') == 122]
        vb = [(o.get('title'), o.get('scale')) for o in b if isinstance(o, dict) and o.get('t') == 122]
        if va != vb:
            sub.append('viewports (title, scale) were %s, now %s' % (va, vb))
        if sub:
            lines.append('Sheet %s:' % s)
            lines.extend(['  ' + x for x in sub])
    return lines


SECTIONS = (('SHEETS', _sheets), ('LAYERS AND CLASSES', _layers_classes), ('WORKSHEETS', _worksheets),
            ('LIGHTING DEVICES', _devices), ('TITLE BLOCKS', _title_blocks),
            ('TRUSS, SCREENS, POWER', _structure), ('CHECK MARKERS AND OLD EVENT TEXT', _marks_hits),
            ('OBJECTS ON DESIGN LAYERS', _census), ('WHAT IS ON EACH SHEET', _sheet_contents))


def diff(old, new):
    """Compare two dumps. Returns (lines, number of sections that changed)."""
    lines = ['Before: %s  (dumped %s)' % (old.get('doc', '?'), old.get('when', '?')),
             'After:  %s  (dumped %s)' % (new.get('doc', '?'), new.get('when', '?'))]
    for d, label in ((old, 'Before'), (new, 'After')):
        if d.get('errors'):
            lines.append('WARNING: the %s dump had %d errors, so parts of it are missing.' % (label.lower(), len(d['errors'])))
        if not d.get('done'):
            lines.append('WARNING: the %s dump did not finish.' % label.lower())
    changed = 0
    for title, fn in SECTIONS:
        try:
            sec = fn(old, new)
        except Exception as e:
            sec = ['COULD NOT COMPARE THIS PART: ' + repr(e)]
        if sec:
            changed += 1
            lines.append('')
            lines.append(title)
            lines.extend(sec)
    if not changed:
        lines.append('')
        lines.append('No differences found.')
    return lines, changed


# ------------------------------------------------------------ as a job
def _find(folder, name):
    if os.path.isfile(name):
        return name
    for cand in (os.path.join(folder, name), os.path.join(folder, name + '.json')):
        if os.path.isfile(cand):
            return cand
    raise IOError('dump file not found: %r (looked in %s)' % (name, folder))


def run(ctx):
    args = ctx.args if isinstance(ctx.args, dict) else {}
    folder = ctx.dumps_dir
    if args.get('old') and args.get('new'):
        old_path, new_path = _find(folder, args['old']), _find(folder, args['new'])
    else:
        names = sorted([n for n in os.listdir(folder) if n.endswith('.json')]) if os.path.isdir(folder) else []
        if len(names) < 2:
            ctx.fail('need two dumps to compare, found %d in %s' % (len(names), folder))
            return None
        old_path, new_path = os.path.join(folder, names[-2]), os.path.join(folder, names[-1])
    ctx.log('old dump', old_path)
    ctx.log('new dump', new_path)
    lines, changed = diff(_load(old_path), _load(new_path))
    for line in lines:
        ctx.log(line)
    return 'DIFF OK, %d parts changed' % changed if changed else 'DIFF OK, no differences'


if __name__ == '__main__':
    if len(sys.argv) != 3:
        print('usage: python3 jobs/diff_dumps.py old.json new.json')
        sys.exit(2)
    for _line in diff(_load(sys.argv[1]), _load(sys.argv[2]))[0]:
        print(_line)
