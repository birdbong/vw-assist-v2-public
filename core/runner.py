# core/runner.py: runs one job per press of the menu command.
#
# What a press does (see docs/workflow.md):
#   1. read current.json: show, job, mode, args
#   2. load shows/<show>/show.json
#   3. guard: the open document's path must contain one of the show's
#      document names, otherwise nothing runs
#   4. find the job file: shows/<show>/jobs/, then builders/, then jobs/
#   5. mode rule: apply needs a clean dry of the same job on the same
#      document in the last 60 minutes (read-only jobs skip this)
#   6. run the job with a context object (ctx)
#   7. write one log in the show's logs/ folder and last_result.json at the root
#
# Rules for this file:
#   - no folder path in here. The folder comes in from run.py as `root`.
#   - no `import traceback` (it fails inside Vectorworks). Tracebacks are
#     built by hand, the way runjob.py in the old project does.
import os
import sys
import json
import time
import re

PROJECT_PACKAGES = ('core', 'vwa', 'builders')
DRY_WINDOW_MINUTES = 60
MODES = ('dry', 'apply')
_NAME_OK = re.compile(r'^[A-Za-z0-9_][A-Za-z0-9_.\- ]*$')
_READ_ONLY_LINE = re.compile(r'^READ_ONLY\s*=\s*True\b', re.M)


class Stop(Exception):
    """Raised inside the runner when a press must not run the job."""

    def __init__(self, reason, message):
        Exception.__init__(self, message)
        self.reason = reason
        self.message = message


# ---------------------------------------------------------------- helpers

def drop_project_modules():
    """Forget this project's modules so the next import reads the files again."""
    dropped = []
    for name in list(sys.modules):
        if name.split('.')[0] in PROJECT_PACKAGES:
            del sys.modules[name]
            dropped.append(name)
    try:
        import importlib
        importlib.invalidate_caches()
    except BaseException:
        pass
    return dropped


def traceback_lines(exc):
    """A traceback as a list of lines, built by hand."""
    lines = [repr(exc)]
    tb = exc.__traceback__
    while tb is not None:
        code = tb.tb_frame.f_code
        line = '%s:%d %s' % (code.co_filename, tb.tb_lineno, code.co_name)
        src = _source_line(code.co_filename, tb.tb_lineno)
        if src:
            line += ' | ' + src
        lines.append(line)
        tb = tb.tb_next
    return lines


def _source_line(path, lineno):
    try:
        if not os.path.isfile(path):
            return ''
        f = open(path, encoding='utf-8', errors='replace')
        try:
            for i, text in enumerate(f, 1):
                if i == lineno:
                    return text.strip()[:160]
        finally:
            f.close()
    except BaseException:
        pass
    return ''


def digest(data):
    """A fingerprint of some bytes. sha256 when hashlib works, crc32 if not."""
    try:
        import hashlib
        return 'sha256:' + hashlib.sha256(data).hexdigest()
    except BaseException:
        import zlib
        return 'crc32:%08x:%d' % (zlib.crc32(data) & 0xffffffff, len(data))


def _read_bytes(path):
    f = open(path, 'rb')
    try:
        return f.read()
    finally:
        f.close()


def _read_json(path):
    f = open(path, encoding='utf-8')
    try:
        return json.loads(f.read())
    finally:
        f.close()


def _write_text(path, text):
    f = open(path, 'w', encoding='utf-8')
    try:
        f.write(text)
    finally:
        f.close()


def _rel(root, path):
    if path and path.startswith(root):
        return path[len(root):].lstrip('/\\')
    return path


def _check_name(kind, value):
    if not isinstance(value, str) or not _NAME_OK.match(value) or '..' in value:
        raise Stop('setup', 'current.json: %s is not a usable name: %r' % (kind, value))


def guard_allows(document, names):
    """The name from the show's list that the document path contains, or ''."""
    for name in names:
        if isinstance(name, str) and name.strip() and name.strip() in document:
            return name.strip()
    return ''


def find_job(root, show, job):
    """Job lookup order: the show's own jobs, then builders, then root jobs."""
    places = []
    if show:
        places.append(os.path.join(root, 'shows', show, 'jobs', job + '.py'))
    places.append(os.path.join(root, 'builders', job + '.py'))
    places.append(os.path.join(root, 'jobs', job + '.py'))
    for path in places:
        if os.path.isfile(path):
            return path, places
    return '', places


def _extend(root, show_name, show, show_bytes):
    """A show can take its settings from another show: "extends": "<show folder>".
    The other show's settings are the base, this show's keys go on top.
    Never taken from the base: "documents" (the guard), "read_only", "extends".
    One level only. Returns (settings, bytes of both files for the dry rule)."""
    base_name = show.get('extends')
    if not base_name:
        return show, show_bytes
    _check_name('extends', base_name)
    base_path = os.path.join(root, 'shows', base_name, 'show.json')
    try:
        base_bytes = _read_bytes(base_path)
        base = json.loads(base_bytes.decode('utf-8'))
    except BaseException as e:
        raise Stop('setup', 'show %r extends %r, and that show.json could not be read: %r' % (show_name, base_name, e))
    if not isinstance(base, dict):
        raise Stop('setup', 'show %r extends %r, and that show.json is not an object' % (show_name, base_name))
    if base.get('extends'):
        raise Stop('setup', 'show %r extends %r, which extends another show. One level only.' % (show_name, base_name))
    merged = dict(base)
    for key in ('documents', 'read_only', 'extends'):
        merged.pop(key, None)
    merged.update(show)
    return merged, show_bytes + b'\n' + base_bytes


# ---------------------------------------------------------------- the log

class RunLog(object):
    """One log file per run, written line by line as the job goes."""

    def __init__(self, logs_dir, job, mode, started):
        self.path = ''
        self.lines = []
        self._file = None
        try:
            if not os.path.isdir(logs_dir):
                os.makedirs(logs_dir)
            stamp = time.strftime('%Y%m%d-%H%M%S', time.localtime(started))
            base = '%s_%s_%s' % (stamp, job, mode)
            path = os.path.join(logs_dir, base + '.log')
            n = 2
            while os.path.exists(path):
                path = os.path.join(logs_dir, '%s_%d.log' % (base, n))
                n += 1
            self._file = open(path, 'w', encoding='utf-8')
            self.path = path
        except BaseException as e:
            self.lines.append('LOG FILE NOT WRITTEN: ' + repr(e))

    def write(self, *parts):
        text = ' '.join([str(p) for p in parts])
        self.lines.append(text)
        if self._file is not None:
            try:
                self._file.write(text + '\n')
                self._file.flush()
            except BaseException:
                pass

    def close(self):
        if self._file is not None:
            try:
                self._file.close()
            except BaseException:
                pass
            self._file = None


# ---------------------------------------------------------------- context

class Context(object):
    """What a job gets: run(ctx).

    ctx.mode       'dry' or 'apply'. Nothing changes a drawing in dry.
    ctx.dry        True in dry mode
    ctx.apply      True in apply mode
    ctx.show       the show's settings (show.json as a dict), {} with no show
    ctx.show_name  the show folder name, '' with no show
    ctx.args       the args from current.json
    ctx.document   the open document's full path
    ctx.root       the project folder
    ctx.show_dir, ctx.logs_dir, ctx.dumps_dir   folders for this run
    ctx.data_dir   data files that go with the show's settings
    ctx.data_file(name)  where to read a data file (the show's own copy first)
    ctx.data_out(name)   where to write a data file (the show's own data folder)
    ctx.log(...)   write a line to this run's log
    ctx.fail(...)  mark the run as failed without stopping it
    """

    def __init__(self, root, show_name, show, job, mode, args, document, log, settings_show=''):
        self.root = root
        self.show_name = show_name or ''
        self.show = show
        self.job = job
        self.mode = mode
        self.dry = mode != 'apply'
        self.apply = mode == 'apply'
        self.args = args
        self.document = document
        self.show_dir = os.path.join(root, 'shows', show_name) if show_name else ''
        self.logs_dir = os.path.join(self.show_dir, 'logs') if show_name else os.path.join(root, 'logs')
        self.dumps_dir = os.path.join(self.show_dir, 'dumps') if show_name else os.path.join(root, 'dumps')
        # data files that go with the settings (shows/<show>/data). For a show that
        # extends another, this is the other show's folder, where the settings are.
        self.settings_show = settings_show or self.show_name
        self.data_dir = os.path.join(root, 'shows', self.settings_show, 'data') if self.settings_show else os.path.join(root, 'data')
        # A show that extends another keeps the data files it writes itself in its
        # own folder, so a test show never rewrites the base show's files.
        self.own_data_dir = os.path.join(root, 'shows', self.show_name, 'data') if self.show_name else self.data_dir
        self.log_path = log.path
        self.failures = []
        self._log = log

    def log(self, *parts):
        self._log.write(*parts)

    def fail(self, *parts):
        text = ' '.join([str(p) for p in parts])
        self.failures.append(text)
        self._log.write('FAIL ' + text)

    def data_file(self, name):
        """Where to READ a data file: this show's own copy when it has one,
        else the copy that goes with the settings."""
        own = os.path.join(self.own_data_dir, name)
        return own if os.path.isfile(own) else os.path.join(self.data_dir, name)

    def data_out(self, name):
        """Where to WRITE a data file: always this show's own data folder."""
        if not os.path.isdir(self.own_data_dir):
            os.makedirs(self.own_data_dir)
        return os.path.join(self.own_data_dir, name)

    def path(self, *parts):
        """A path inside the project folder."""
        return os.path.join(self.root, *parts)


# ---------------------------------------------------------------- dry record

def _dry_file(logs_dir):
    return os.path.join(logs_dir, 'dry_runs.json')


def _dry_key(job, document):
    return job + ' | ' + document


def _load_dry(logs_dir):
    try:
        data = _read_json(_dry_file(logs_dir))
        if isinstance(data, dict):
            return data
    except BaseException:
        pass
    return {}


def _save_dry(logs_dir, data):
    if not os.path.isdir(logs_dir):
        os.makedirs(logs_dir)
    _write_text(_dry_file(logs_dir), json.dumps(data, indent=2, sort_keys=True))


def check_apply_allowed(logs_dir, job, document, prints, now):
    """'' if apply may run, otherwise the reason it is refused."""
    rec = _load_dry(logs_dir).get(_dry_key(job, document))
    if not rec:
        return 'no clean dry run of %s on this document is on record. Run it in dry mode first.' % job
    age = (now - float(rec.get('time', 0))) / 60.0
    if age > DRY_WINDOW_MINUTES:
        return 'the last clean dry run of %s on this document was %d minutes ago (limit %d). Run dry again.' % (
            job, int(age), DRY_WINDOW_MINUTES)
    changed = [k for k in ('job_file', 'args', 'show_json') if rec.get(k) != prints.get(k)]
    if changed:
        return 'changed since the dry run: %s. Run dry again.' % ', '.join(changed)
    return ''


# ---------------------------------------------------------------- one press

def press(root):
    """Run what current.json asks for. Never raises. Returns the result dict."""
    started = time.time()
    drop_project_modules()
    result = {
        'result': 'fail', 'ok': False, 'reason': '', 'message': '',
        'show': '', 'job': '', 'mode': '', 'read_only': False,
        'document': '', 'job_file': '', 'log': '',
        'started': time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(started)),
        'seconds': 0, 'python': sys.version.split()[0], 'traceback': [],
    }
    log = None
    try:
        log = _press(root, started, result)
    except Stop as e:
        result['reason'] = e.reason
        result['message'] = e.message
    except BaseException as e:
        result['reason'] = 'runner'
        result['message'] = 'runner error: ' + repr(e)
        result['traceback'] = traceback_lines(e)

    result['seconds'] = round(time.time() - started, 3)
    if log is None:
        # stopped before a log was open: still leave one log for this press
        logs_dir = os.path.join(root, 'logs')
        if result['show']:
            logs_dir = os.path.join(root, 'shows', result['show'], 'logs')
        log = RunLog(logs_dir, result['job'] or 'nojob', result['mode'] or 'nomode', started)
        _header(log, result)
    result['log'] = _rel(root, log.path)
    for line in result['traceback']:
        log.write('TRACEBACK ' + line)
    if result['ok']:
        log.write('RESULT ' + (result['message'] or 'OK'))
    else:
        log.write('RESULT FAILED: [%s] %s' % (result['reason'], result['message']))
    log.close()
    try:
        _write_text(os.path.join(root, 'last_result.json'), json.dumps(result, indent=2))
    except BaseException:
        pass
    return result


def _header(log, result):
    log.write('vw-assist-v2 run ' + result['started'])
    log.write('python   ' + result['python'])
    log.write('show     ' + (result['show'] or '(none)'))
    log.write('job      ' + result['job'] + ('  (read-only)' if result['read_only'] else ''))
    log.write('mode     ' + result['mode'])
    log.write('document ' + result['document'])
    log.write('job file ' + result['job_file'])
    log.write('-' * 60)


def _press(root, started, result):
    import vs
    try:
        result['document'] = str(vs.GetFPathName() or '')
    except BaseException as e:
        raise Stop('setup', 'could not read the open document path: ' + repr(e))
    document = result['document']

    # 1. current.json
    current_path = os.path.join(root, 'current.json')
    try:
        current = _read_json(current_path)
    except BaseException as e:
        raise Stop('setup', 'current.json could not be read: ' + repr(e))
    if not isinstance(current, dict):
        raise Stop('setup', 'current.json must be an object with show, job, mode, args')
    show_name = current.get('show') or ''
    job = current.get('job') or ''
    mode = current.get('mode') or 'dry'
    args = current.get('args')
    if args is None:
        args = {}
    _check_name('job', job)
    result['job'] = job
    if show_name:
        _check_name('show', show_name)
    result['show'] = show_name
    if mode not in MODES:
        raise Stop('setup', 'current.json: mode must be "dry" or "apply", not %r' % (mode,))
    result['mode'] = mode

    # 2. show settings
    show = {}
    show_bytes = b''
    settings_show = ''
    if show_name:
        show_path = os.path.join(root, 'shows', show_name, 'show.json')
        if not os.path.isfile(show_path):
            raise Stop('setup', 'no show.json for show %r (looked for %s)' % (show_name, _rel(root, show_path)))
        try:
            show_bytes = _read_bytes(show_path)
            show = json.loads(show_bytes.decode('utf-8'))
        except BaseException as e:
            raise Stop('setup', 'show.json for %r could not be read: %r' % (show_name, e))
        if not isinstance(show, dict) or not isinstance(show.get('documents'), list):
            raise Stop('setup', 'show.json for %r needs a "documents" list (the guard)' % show_name)
        settings_show = show.get('extends') or show_name
        show, show_bytes = _extend(root, show_name, show, show_bytes)

    # 3. guard
    if show_name:
        if not guard_allows(document, show['documents']):
            raise Stop('guard', 'GUARD: the open document is %r. It is not one of the documents of show %r %r. Nothing run.'
                       % (document, show_name, show['documents']))
        if show.get('read_only') and mode == 'apply':
            raise Stop('apply_refused', 'APPLY REFUSED: show %r is marked "read_only" in its show.json. '
                       'No apply runs on its documents. Nothing run.' % show_name)

    # 4. job file
    job_file, places = find_job(root, show_name, job)
    if not job_file:
        raise Stop('setup', 'job %r not found. Looked in: %s' % (job, ', '.join([_rel(root, p) for p in places])))
    result['job_file'] = _rel(root, job_file)
    job_bytes = _read_bytes(job_file)
    source = job_bytes.decode('utf-8')
    read_only = bool(_READ_ONLY_LINE.search(source))
    result['read_only'] = read_only

    # with no show there is no guard list, so only read-only jobs may run
    if not show_name and not read_only:
        raise Stop('guard', 'GUARD: current.json names no show, and %r is not a read-only job. Nothing run.' % job)

    # 5. mode rule
    logs_dir = os.path.join(root, 'shows', show_name, 'logs') if show_name else os.path.join(root, 'logs')
    prints = {
        'job_file': digest(job_bytes),
        'args': digest(json.dumps(args, sort_keys=True).encode('utf-8')),
        'show_json': digest(show_bytes),
    }
    if mode == 'apply' and not read_only:
        why = check_apply_allowed(logs_dir, job, document, prints, started)
        if why:
            raise Stop('apply_refused', 'APPLY REFUSED: ' + why + ' Nothing run.')

    # 6. run
    log = RunLog(logs_dir, job, mode, started)
    _header(log, result)
    ctx = Context(root, show_name, show, job, mode, args, document, log, settings_show)
    summary = None
    error = None
    if mode == 'apply' and not read_only:
        # an apply uses up its dry run: the drawing is about to change
        dry = _load_dry(logs_dir)
        dry.pop(_dry_key(job, document), None)
        _save_dry(logs_dir, dry)
    try:
        space = {'__name__': 'vwa_job_' + job, '__file__': job_file}
        exec(compile(source, job_file, 'exec'), space)
        run = space.get('run')
        if not callable(run):
            raise Stop('setup', 'job %r has no run(ctx) function' % job)
        summary = run(ctx)
    except Stop as e:
        result['reason'] = e.reason
        result['message'] = e.message
        return log
    except BaseException as e:
        error = e

    if error is not None:
        result['reason'] = 'exception'
        result['message'] = 'job raised ' + repr(error)
        result['traceback'] = traceback_lines(error)
    elif ctx.failures:
        result['reason'] = 'job'
        result['message'] = '; '.join(ctx.failures)
    else:
        result['ok'] = True
        result['result'] = 'ok'
        result['message'] = summary if isinstance(summary, str) and summary else 'OK'
        if mode == 'dry' and not read_only:
            dry = _load_dry(logs_dir)
            rec = dict(prints)
            rec['time'] = started
            rec['log'] = _rel(root, log.path)
            dry[_dry_key(job, document)] = rec
            _save_dry(logs_dir, dry)
    return log
