# vwa/labels.py: Drawing Labels on sheet layer viewports.
# Sources: sfx_plan.py:450, vpower.py:1339, led_data.py:751 (same body in each);
# a4_labels.py:40 and a4_labels2.py:22 (label_at).
import vs
from vwa.base import ok, mm, changing

LABEL_PIO = 'Drawing Label2'


def find_label(vp):
    """The Drawing Label in a viewport's annotations, or None. Reads only."""
    g = vs.GetVPGroup(vp, 2)
    o = vs.FInGroup(g) if ok(g) else None
    while ok(o):
        if vs.GetTypeN(o) == 86:
            p = vs.GetParametricRecord(o)
            if ok(p) and vs.GetName(p) == LABEL_PIO:
                return o
        o = vs.NextObj(o)
    return None


def label(ctx, vp, sheet, title, style, gap_mm=2.5):
    """Set a viewport's title and put a Drawing Label at the top left of its crop.

    TWO PASS RULE: a Drawing Label made in this run has no size until the run
    ends, so it cannot be placed yet. This returns (label, False) the first
    time. Run the job again and it returns (label, True) with the label placed.

    `style` is the Drawing Label style name. It comes from show.json."""
    changing(ctx, 'labels.label')
    vs.SetObjectVariableString(vp, 1032, title)
    dl = find_label(vp)
    if not ok(dl):
        vs.Layer(sheet)
        dl = vs.CreateCustomObjectN(LABEL_PIO, 0, 0, 0, False)
        vs.SetPluginStyle(dl, style)
        vs.AddVPAnnotationObject(vp, dl)
    vs.SetRField(dl, LABEL_PIO, 'Title', title)
    vs.SetRField(dl, LABEL_PIO, 'Drawing', '')
    vs.ResetObject(dl)
    # a new viewport hides class None, and the label can land in a hidden class
    vs.SetVPClassVisibility(vp, vs.GetClass(dl), 0)
    sc = vs.GetObjectVariableReal(vp, 1003)
    crop = vs.GetVPCropObject(vp)
    if not ok(crop):
        ctx.log('label', sheet, 'viewport has no crop, label not placed')
        vs.UpdateVP(vp)
        return dl, False
    (x1, y1), (x2, y2) = vs.GetBBox(crop)
    (la, lb), (lc, ld) = vs.GetBBox(dl)
    if abs(lc - la) < 1e-6:
        ctx.log('label', sheet, 'is new, run the labels pass again to place it')
        vs.UpdateVP(vp)
        return dl, False
    u = mm()
    vs.HMove(dl, x1 - la, y2 - gap_mm * sc * u - lb)
    vs.ResetObject(dl)
    vs.UpdateVP(vp)
    (la, lb), (lc, ld) = vs.GetBBox(dl)
    ctx.log('label', sheet, title, 'crop (sheet mm)', [round(v / u / sc, 1) for v in (x1, y2, x2, y1)],
            'label (sheet mm)', [round(v / u / sc, 1) for v in (la, ld, lc, lb)])
    return dl, True


def label_at(ctx, vp, sheet, title, style, at_mm, drawing='', scale_text=None):
    """Set a viewport's title and put its Drawing Label with its insertion point
    at at_mm = (x, y) in sheet mm: under or beside the crop, where label()
    always goes above it. The label is moved by its insertion point, not by
    its box, so a label made in this run can be placed in the same run.
    drawing is the drawing number written on the label. scale_text, when
    given, replaces the scale the label shows (ScaleDisplay 'Custom'), as on a
    schematic that is not to scale.
    The annotation frame is sheet mm times the viewport scale (see the gotchas).
    Returns the label."""
    changing(ctx, 'labels.label_at')
    vs.SetObjectVariableString(vp, 1032, title)
    dl = find_label(vp)
    made = not ok(dl)
    if made:
        vs.Layer(sheet)
        dl = vs.CreateCustomObjectN(LABEL_PIO, 0, 0, 0, False)
        vs.SetPluginStyle(dl, style)
        vs.AddVPAnnotationObject(vp, dl)
    vs.SetRField(dl, LABEL_PIO, 'Title', title)
    vs.SetRField(dl, LABEL_PIO, 'Drawing', drawing)
    if scale_text:
        vs.SetRField(dl, LABEL_PIO, 'ScaleDisplay', 'Custom')
        vs.SetRField(dl, LABEL_PIO, 'Custom Scale', scale_text)
    vs.ResetObject(dl)
    # a new viewport hides class None, and the label can land in a hidden class
    vs.SetVPClassVisibility(vp, vs.GetClass(dl), 0)
    sc = vs.GetObjectVariableReal(vp, 1003)
    u = mm()
    loc = vs.GetSymLoc(dl)
    vs.HMove(dl, at_mm[0] * sc * u - loc[0], at_mm[1] * sc * u - loc[1])
    vs.ResetObject(dl)
    vs.UpdateVP(vp)
    ctx.log('label', sheet, title, 'made' if made else 'moved', 'insertion point (sheet mm)',
            [round(at_mm[0], 1), round(at_mm[1], 1)])
    return dl
