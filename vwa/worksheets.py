# vwa/worksheets.py: building worksheets.
# Sources: pull_build.py:26-122 (put, new_ws, Sheet, rf, col), a4_build.py:92
# (new_ws, put, db_row), net_build.py:468 (make_ws), vpower.py:740 (del_ws),
# pull_wrap.py:19 (wrap_columns).
import vs
from vwa.base import ok, changing, tbs


def font(name='Arial'):
    return vs.GetFontID(name)


def rf(rec, field):
    """Worksheet formula for a record field: =('Record'.'Field')."""
    return "=('%s'.'%s')" % (rec, field)


def col(c):
    """Column letter for a column number, 1 = A."""
    return 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'[c - 1]


def del_ws(ctx, name):
    """Delete a worksheet and its image on the drawing. False if there is none."""
    changing(ctx, 'worksheets.del_ws')
    old = vs.GetObject(name)
    if not ok(old):
        return False
    try:
        img = vs.GetWSImage(old)
        if ok(img):
            vs.DelObject(img)
    except Exception:
        pass
    vs.DelObject(old)
    return True


def new_ws(ctx, name, nrows, widths, size=7, font_name='Arial'):
    """A fresh worksheet. An old one of the same name is deleted first, with its image."""
    changing(ctx, 'worksheets.new_ws')
    del_ws(ctx, name)
    ws = vs.CreateWS(name, nrows, len(widths))
    for i, w in enumerate(widths, 1):
        vs.SetWSColumnWidth(ws, i, i, w)
    vs.SetWSCellTextFormat(ws, 1, 1, nrows, len(widths), font(font_name), size, 0)
    return ws


def put(ctx, ws, r, c, f):
    """Put a value or formula in one cell."""
    changing(ctx, 'worksheets.put')
    vs.SetWSCellFormulaN(ws, r, c, r, c, str(f))


def db_row(ctx, ws, r, criteria, formulas, sort=(0, 0, 0), summ=(0, 0, 0)):
    """Make row r a database row. criteria is the text inside =DATABASE(...).
    formulas is one per column from column 1; None or '' leaves a column empty."""
    changing(ctx, 'worksheets.db_row')
    vs.SetWSCellFormulaN(ws, r, 0, r, 0, '=DATABASE(%s)' % criteria)
    for c, f in enumerate(formulas, 1):
        if f is not None and f != '':
            put(ctx, ws, r, c, f)
    vs.SetWSColumnOperators(ws, r, sort[0], sort[1], sort[2], summ[0], summ[1], summ[2])


def wrap_columns(ctx, ws, cols):
    """Wrap Text on whole columns, then recalculate and fit the row heights to
    the wrapped text. A call that fails is logged and the rest still runs, as
    in the old script. Returns the columns that were wrapped.
    Source: pull_wrap.py:19 (wrap), clip_fix.py:27 (wrapcol)."""
    changing(ctx, 'worksheets.wrap_columns')
    nr, nc = vs.GetWSRowColumnCount(ws)
    done = []
    for c in cols:
        try:
            vs.SetWSCellWrapTextFlag(ws, 1, c, nr, c, True)
            done.append(c)
        except Exception as e:
            ctx.log('wrap failed column', c, tbs(e)[-300:])
    vs.RecalculateWS(ws)
    try:
        vs.AutoFitWSRowHeights(ws, 1, nr)
    except Exception as e:
        ctx.log('autofit failed', tbs(e)[-300:])
    return done


class Sheet(object):
    """A row cursor over one new worksheet: title, head, rows, database rows, finish."""

    def __init__(self, ctx, name, nrows, widths, font_name='Arial'):
        changing(ctx, 'worksheets.Sheet')
        self.ctx = ctx
        self.name = name
        self.font = font(font_name)
        self.ws = new_ws(ctx, name, nrows, widths, font_name=font_name)
        self.n = len(widths)
        self.r = 1
        self.dbrows = []

    def _fmt(self, size, bold):
        vs.SetWSCellTextFormat(self.ws, self.r, 1, self.r, self.n, self.font, size, 1 if bold else 0)

    def title(self, s):
        put(self.ctx, self.ws, self.r, 1, s)
        self._fmt(9, True)
        self.r += 1

    def section(self, s):
        put(self.ctx, self.ws, self.r, 1, s)
        self._fmt(7, True)
        self.r += 1

    def head(self, labels):
        for c, s in enumerate(labels, 1):
            put(self.ctx, self.ws, self.r, c, s)
        self._fmt(6, True)
        vs.SetWSCellBorder(self.ws, self.r, 1, self.r, self.n, False, False, True, False, False)
        self.r += 1

    def db(self, criteria, cells, sort=(0, 0, 0), summ=(0, 0, 0)):
        r = self.r
        try:
            db_row(self.ctx, self.ws, r, criteria, cells, sort, summ)
        except Exception as e:
            self.ctx.log('col ops failed row', r, tbs(e)[-300:])
        self.dbrows.append(r)
        self.r += 1
        return r

    def row(self, cells, bold=False, size=7):
        for c, f in enumerate(cells, 1):
            if f is not None and f != '':
                put(self.ctx, self.ws, self.r, c, f)
        if bold or size != 7:
            self._fmt(size, bold)
        self.r += 1

    def note(self, s):
        put(self.ctx, self.ws, self.r, 1, s)
        self._fmt(6, False)
        self.r += 1

    def blank(self):
        self.r += 1

    def finish(self):
        """Trim unused rows, recalculate, log the database row counts."""
        nr, nc = vs.GetWSRowColumnCount(self.ws)
        if nr > self.r:
            vs.DeleteWSRows(self.ws, self.r, nr - self.r + 1)
        vs.SetWSAutoRecalcState(self.ws, True)
        vs.RecalculateWS(self.ws)
        for r in self.dbrows:
            try:
                self.ctx.log('   db row', r, 'subrows', vs.GetWSSubrowCount(self.ws, r))
            except Exception:
                self.ctx.log('   db row', r, 'subrow count failed')
        return self.ws
