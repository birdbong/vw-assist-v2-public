# jobs/selfcheck.py
# READ ONLY. Checks that vw-assist-v2 works from inside Vectorworks.
# Changes nothing in the open document. Modelled on vw_rename_check.py
# in the old project. The log ends with RESULT ALL OK or the failures.
import os
import sys

READ_ONLY = True

SKIP_DIRS = ('.git', '__pycache__', 'legacy', 'backups', 'dumps', 'logs')


def _files(root, endings):
    found = []
    for folder, dirs, names in os.walk(root):
        dirs[:] = sorted([d for d in dirs if d not in SKIP_DIRS])
        for name in sorted(names):
            if name.endswith(endings):
                found.append(os.path.join(folder, name))
    return found


def _read(path):
    f = open(path, encoding='utf-8', errors='replace')
    try:
        return f.read()
    finally:
        f.close()


def run(ctx):
    root = ctx.root
    failed = []

    def ck(name, ok, detail=''):
        ctx.log(('ok   ' if ok else 'FAIL ') + name + (' | ' + str(detail) if detail != '' else ''))
        if not ok:
            failed.append(name)

    def rel(path):
        return path[len(root):].lstrip('/')

    ctx.log('python   ' + sys.version.split()[0])
    ctx.log('document ' + ctx.document)
    ctx.log('folder   ' + root)

    # the folder and the entry point
    ck('project folder exists', os.path.isdir(root))
    run_py = os.path.join(root, 'run.py')
    ck('run.py is in the folder', os.path.isfile(run_py))
    if os.path.isfile(run_py):
        ck('run.py names this folder', repr(root) in _read(run_py) or ('"%s"' % root) in _read(run_py))
    for name in ('current.json', 'core/runner.py', 'core/__init__.py', 'CLAUDE.md'):
        ck('file ' + name, os.path.isfile(os.path.join(root, name)))

    # every script compiles under this Python
    scripts = _files(root, ('.py',))
    bad = []
    for path in scripts:
        try:
            compile(_read(path), path, 'exec')
        except BaseException as e:
            bad.append(rel(path) + ': ' + repr(e)[:80])
    ck('scripts found', len(scripts) >= 4, len(scripts))
    ck('all scripts compile in this Python', not bad, bad[:5])

    # no folder path written into any file except run.py
    home_marker = '/' + 'Users' + '/'
    hits = []
    for path in scripts + _files(root, ('.json',)):
        if path == run_py or os.path.basename(path) == 'last_result.json':
            continue
        text = _read(path)
        if root in text or home_marker in text:
            hits.append(rel(path))
    ck('no folder path in any file except run.py', not hits, hits[:5])

    # settings files parse
    import json
    broken = []
    for path in _files(root, ('.json',)):
        try:
            json.loads(_read(path))
        except BaseException as e:
            broken.append(rel(path) + ': ' + repr(e)[:60])
    ck('all .json files parse', not broken, broken[:5])

    # imports
    ck('project folder is on sys.path', root in sys.path)
    try:
        import importlib
        runner = importlib.import_module('core.runner')
        where = os.path.realpath(runner.__file__)
        ck('core.runner imports from this folder', where.startswith(os.path.realpath(root)), where)
    except BaseException as e:
        ck('core.runner imports from this folder', False, repr(e)[:120])
    for name in ('json', 'time', 're', 'hashlib', 'zlib', 'importlib'):
        try:
            __import__(name)
            ck('import ' + name, True)
        except BaseException as e:
            # hashlib has a fallback in the runner, so it is a note, not a failure
            if name == 'hashlib':
                ctx.log('note import hashlib fails here, the runner falls back to crc32 | ' + repr(e)[:80])
            else:
                ck('import ' + name, False, repr(e)[:120])
    try:
        import vs
        ck('import vs', True)
        ck('vs.GetFPathName answers', isinstance(vs.GetFPathName(), str))
    except BaseException as e:
        ck('import vs', False, repr(e)[:120])
    try:
        __import__('traceback')
        ctx.log('note import traceback works in this Python')
    except BaseException as e:
        ctx.log('note import traceback fails here (expected in Vectorworks) | ' + repr(e)[:80])

    # writing
    for folder in (root, ctx.logs_dir):
        try:
            if not os.path.isdir(folder):
                os.makedirs(folder)
            tmp = os.path.join(folder, '_write_test.tmp')
            f = open(tmp, 'w', encoding='utf-8')
            f.write('x')
            f.close()
            os.remove(tmp)
            ck('can write in ' + (rel(folder) or 'the project folder'), True)
        except BaseException as e:
            ck('can write in ' + (rel(folder) or 'the project folder'), False, repr(e)[:120])

    if failed:
        ctx.fail(', '.join(failed))
        return None
    return 'ALL OK'
