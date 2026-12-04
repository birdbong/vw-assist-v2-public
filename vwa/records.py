# vwa/records.py: record formats and tagging objects.
# Sources: ballast_build.py:92, rig.py:76 (ensure_record, tag),
# net_build.py:213 (tag with keywords).
import vs
from vwa.base import ok, changing

# field types for NewField
F_INT, F_BOOL, F_NUM, F_TEXT = 1, 2, 3, 4


def has_record(name):
    return ok(vs.GetObject(name))


def ensure_record(ctx, name, fields):
    """Make a record format if the document does not have one of that name.
    fields: [(field name, type)] or [(field name, type, default)].
    An existing format is left as it is. Returns True if it was made."""
    changing(ctx, 'records.ensure_record')
    if has_record(name):
        return False
    for f in fields:
        default = f[2] if len(f) > 2 else ''
        vs.NewField(name, f[0], default, f[1], 0)
    return True


def tag(ctx, h, name, values):
    """Attach record `name` to an object and fill fields from a dict.
    Values are written as text, the way SetRField takes them."""
    changing(ctx, 'records.tag')
    vs.SetRecord(h, name)
    for field, v in values.items():
        vs.SetRField(h, name, field, str(v))
    return h


def on_object(h, name):
    """True if record `name` is attached to this object. Reads only."""
    for i in range(1, vs.NumRecords(h) + 1):
        if vs.GetName(vs.GetRecord(h, i)) == name:
            return True
    return False


def untag(ctx, h, name):
    """Take record `name` off an object. False if it was not on it.
    Source: vpower.py:784 (strip)."""
    changing(ctx, 'records.untag')
    if not on_object(h, name):
        return False
    vs.DelRecord(h, name)
    return True
