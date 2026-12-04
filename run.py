# run.py: the entry point for vw-assist-v2.
# The Vectorworks menu command executes this file with exec(open(...).read()),
# so __file__ may not exist here. That is why the folder is written below.
# This is the ONLY file in the project that holds the folder path.
# If the folder moves or is renamed: change ROOT here and the one line in the
# menu command. Nothing else.
import os
ROOT = os.path.expanduser('~/vw-assist-v2')  # set to where you cloned this

import sys as _sys

try:
    if ROOT not in _sys.path:
        _sys.path.insert(0, ROOT)
    # Vectorworks keeps Python modules loaded between presses. Drop this
    # project's modules so edits always take effect.
    for _name in list(_sys.modules):
        if _name.split('.')[0] in ('core', 'vwa', 'builders'):
            del _sys.modules[_name]
    import importlib as _importlib
    _importlib.invalidate_caches()
    import core.runner as _runner
    _runner.press(ROOT)
except BaseException as _e:
    # The runner itself could not start. Leave a result file by hand.
    # (import traceback fails inside Vectorworks, so walk the traceback.)
    _lines = [repr(_e)]
    _tb = _e.__traceback__
    while _tb is not None:
        _lines.append('%s:%d %s' % (_tb.tb_frame.f_code.co_filename, _tb.tb_lineno, _tb.tb_frame.f_code.co_name))
        _tb = _tb.tb_next
    try:
        import json as _json
        _f = open(ROOT + '/last_result.json', 'w', encoding='utf-8')
        _f.write(_json.dumps({'result': 'fail', 'ok': False, 'reason': 'runner',
                              'message': 'The runner could not start: ' + repr(_e),
                              'traceback': _lines}, indent=2))
        _f.close()
    except BaseException:
        pass
