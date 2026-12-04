# jobs/dry_all.py
# Dry-runs every ported builder in one press and writes one summary.
# Like exc_all.py in the old project: each builder runs in its own namespace,
# and one that fails does not stop the others.
#
# It only ever runs builders in dry. Pressed in apply it stops and runs nothing.
# A clean dry here does NOT unlock an apply of any builder: each builder still
# needs its own dry press before its own apply.
#
# args: {"only": ["marks", ...]} to run some of them. Default: all of ORDER.
import os
import time
from vwa.base import tbs, forget_units

# every ported builder, in the order a full build would run them
# led_data comes before video_power: video power copies the view of the VID-4 viewport,
# and LED data deletes VID-4 and makes it again
# sfx comes before video_power and oneline: it writes the circuit and wattage of the flame
# devices, and both of those read the Lighting Devices (the SFX row of the power summary,
# the circuit loads). marks stays last: sfx rewrites the data file marks reads, and every
# builder that rebuilds a sheet wipes the markers on it
# pull_lists comes after event_text (the title block it copies already carries the event) and
# before led_data and video_power: it deletes the six pull list worksheets and makes them again,
# led_data recalculates two of them and checks one formula, and video_power adds its stinger
# section to the power list. marks places boxes by row number in those worksheets
# ballast comes after event_text (which renames the two ballast worksheets carried over from the
# last show; ballast makes them under this show's names and would leave the old pair behind) and
# before pull_lists: the rigging pull list counts the Ballast records and the part records ballast
# writes, and the first pull list sheet is placed after BAL-3, which ballast makes when it is missing.
# marks boxes rows 7 to 13 of the ballast schedule by row number
# network comes after event_text (which renames the two patch worksheets carried over from the last show and
# fixes the event name typed in the schematic title; network makes both under this show's names) and after sfx
# (a new NET-1 is placed after SFX-2, which sfx makes). It comes before ballast (a new BAL-1 is placed after
# NET-4), before pull_lists (the signal pull list reads the Signal Run records) and before led_data (which
# writes its own Signal Run row, so the record format has to be there, and recalculates Signal Runs - A4).
# cable_tags comes after it: the new NET-1 and NET-2 viewports show the cable tag classes until it hides them.
# marks boxes the three NET viewports and the two patch tables by worksheet name
ORDER = ['event_text', 'sfx', 'network', 'ballast', 'pull_lists', 'led_data', 'video_power', 'oneline', 'cable_tags', 'marks']


class Sub(object):
    """The context one builder gets: the press's context, forced to dry."""

    def __init__(self, ctx, name):
        self._ctx = ctx
        self._name = name
        self.mode, self.dry, self.apply = 'dry', True, False
        self.failures = []
        self.warnings = 0
        self.lines = 0
        for key in ('root', 'show_name', 'show', 'args', 'document', 'show_dir', 'logs_dir', 'dumps_dir',
                    'data_dir', 'own_data_dir', 'settings_show', 'log_path'):
            setattr(self, key, getattr(ctx, key, None))
        self.job = name
        self.args = {}

    def log(self, *parts):
        text = ' '.join([str(p) for p in parts])
        self.lines += 1
        if '!!' in text or text.startswith('FAILED'):
            self.warnings += 1
        self._ctx.log('  [%s] %s' % (self._name, text))

    def fail(self, *parts):
        text = ' '.join([str(p) for p in parts])
        self.failures.append(text)
        self._ctx.log('  [%s] FAIL %s' % (self._name, text))

    def path(self, *parts):
        return os.path.join(self.root, *parts)

    def data_file(self, name):
        return self._ctx.data_file(name)

    def data_out(self, name):
        return self._ctx.data_out(name)


def run(ctx):
    if ctx.apply:
        ctx.fail('dry_all only runs in dry. Nothing run. Apply each builder on its own, after its own dry.')
        return None
    only = ctx.args.get('only') if isinstance(ctx.args, dict) else None
    names = [n for n in ORDER if not only or n in only]
    unknown = [n for n in (only or []) if n not in ORDER]
    if unknown:
        ctx.fail('not a ported builder: ' + ', '.join(unknown))
    summary = []
    for name in names:
        path = os.path.join(ctx.root, 'builders', name + '.py')
        sub = Sub(ctx, name)
        ctx.log('==== %s (dry)' % name)
        t0 = time.time()
        result, crashed = None, ''
        try:
            f = open(path, encoding='utf-8')
            try:
                source = f.read()
            finally:
                f.close()
            forget_units()
            space = {'__name__': 'builder_' + name, '__file__': path}
            exec(compile(source, path, 'exec'), space)
            result = space['run'](sub)
        except BaseException as ex:
            crashed = tbs(ex)
            ctx.log('  [%s] CRASHED %s' % (name, crashed.replace('\n', ' | ')))
        if crashed:
            state = 'CRASHED'
        elif sub.failures:
            state = 'FAILED'
        elif sub.warnings:
            state = 'ok, %d lines to read (!!)' % sub.warnings
        else:
            state = 'ok'
        summary.append((name, state, result, time.time() - t0, crashed or '; '.join(sub.failures)))
    ctx.log('')
    ctx.log('SUMMARY  every builder ran in dry, nothing in the drawing changed')
    bad = []
    for name, state, result, secs, why in summary:
        ctx.log('  %-12s %-28s %5.1fs  %s' % (name, state, secs, result if result is not None else why.split('\n')[0]))
        if state in ('CRASHED', 'FAILED'):
            bad.append(name)
    if bad:
        ctx.fail('builders that did not finish clean: ' + ', '.join(bad))
        return None
    return 'DRY ALL OK: %d builders' % len(summary)
