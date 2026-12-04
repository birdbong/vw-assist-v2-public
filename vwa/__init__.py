# vwa: the shared library for vw-assist-v2.
#
#   vwa.base        handles, values, units, colours, the apply check, safe()
#   vwa.objects     reading objects: position, size, records, walking layers
#   vwa.layers      layers, sheets, classes, sheet order, title blocks
#   vwa.draw        page constants and the one set of text / rect / line / poly
#   vwa.viewports   viewport visibility, crop and placement, worksheet images on sheets
#   vwa.labels      Drawing Labels on viewports
#   vwa.worksheets  building worksheets
#   vwa.records     record formats and tagging objects
#   vwa.cables      cable paths and cable parts
#   vwa.backups     copy of the saved file before an apply
#
# Rule: every helper that changes the drawing takes ctx first and stops with
# NotInApply unless ctx.apply is true. Nothing changes a drawing in dry.
# Which helpers have run in Vectorworks and which only against the fake vs:
# docs/library.md.
