# vwa/base.py: handles, values, units, colours, the apply check, safe().
# Sources in the old project: a4lib.py (log, safe, tbs), vpower.py:66-90
# (c16, flat, nums), exc_flames.py:96 (okh), exc_dump.py:42 (ok),
# oneline.py:33 (natkey). dig is new in v2 (first written in builders/video_power.py).
import re
import vs

_UNITS = {}


class NotInApply(Exception):
    """A helper that changes the drawing was called outside apply mode."""


def changing(ctx, what):
    """Call first in every helper that changes the drawing."""
    if not getattr(ctx, 'apply', False):
        raise NotInApply('%s changes the drawing and the mode is %r, not apply. Nothing changed.'
                         % (what, getattr(ctx, 'mode', None)))


def ok(h):
    """True for a real handle. Vectorworks gives None or 0 for 'nothing'."""
    return h not in (None, 0)


okh = ok


def flat(t):
    """Any nesting of lists and tuples as one flat list."""
    o = []
    for v in (t if isinstance(t, (list, tuple)) else [t]):
        if isinstance(v, (list, tuple)):
            o.extend(flat(v))
        else:
            o.append(v)
    return o


def nums(v):
    """The numbers in a value, whatever shape it came back in."""
    return [x for x in flat(v) if isinstance(x, (int, float)) and not isinstance(x, bool)]


def dig(d, path):
    """(found, value) for a dotted path in nested dicts: dig(cfg, 'sheet.number')."""
    for key in path.split('.'):
        if not isinstance(d, dict) or key not in d:
            return False, None
        d = d[key]
    return True, d


def natkey(s):
    """Sort key that puts V2 before V10: digits compare as numbers.
    Sources: oneline.py:33 (nat), cabread_plan.py:49, exc_pwr4_fix.py:73."""
    return [int(t) if t.isdigit() else t for t in re.split(r'(\d+)', str(s))]


def c16(r, g, b):
    """An 8 bit colour (0 to 255) as the 16 bit colour Vectorworks takes."""
    return (int(r * 257), int(g * 257), int(b * 257))


BLACK = c16(0, 0, 0)
GREY = c16(150, 150, 150)
LGREY = c16(228, 228, 228)
DGREY = c16(90, 90, 90)


def mm():
    """Document units per mm. Asked once per press."""
    if 'mm' not in _UNITS:
        _UNITS['mm'] = vs.ValidNumStr('1mm')[1]
    return _UNITS['mm']


def inch():
    """Document units per inch."""
    if 'in' not in _UNITS:
        _UNITS['in'] = vs.ValidNumStr('1"')[1]
    return _UNITS['in']


FT_MM = 304.8


def forget_units():
    """For tests: ask the document for its units again."""
    _UNITS.clear()


def tbs(exc, short=True):
    """A traceback as text, built by hand (import traceback is not relied on)."""
    lines = [repr(exc)]
    tb = exc.__traceback__
    while tb is not None:
        name = tb.tb_frame.f_code.co_filename
        if short:
            name = name.replace('\\', '/').split('/')[-1]
        lines.append('  %s:%d %s' % (name, tb.tb_lineno, tb.tb_frame.f_code.co_name))
        tb = tb.tb_next
    return '\n'.join(lines)


def safe(ctx, name, fn, *args, **kw):
    """Run one step. An error is logged and marks the run failed, and the next
    step still runs. Returns the step's result, or None if it failed.
    NotInApply is not swallowed: that is a bug in the job, not a bad step."""
    try:
        r = fn(*args, **kw)
        ctx.log('ok', name)
        return r
    except NotInApply:
        raise
    except Exception as e:
        ctx.fail('step %s: %s' % (name, tbs(e)[-1800:]))
        return None
