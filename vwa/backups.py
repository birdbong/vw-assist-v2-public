# vwa/backups.py: a copy of the saved file on disk, before an apply.
# Source: cabread.py:337.
# This copies the file as it was LAST SAVED. It does not save. Claude never
# saves a Vectorworks file. Anything not saved yet is not in the backup.
import os
import time
import shutil
import vs


def backup(ctx, label):
    """Copy the open document's saved file to backups/<show>/ in the project.
    If the saved file has not changed since the last backup with this label,
    that backup is reused.
    Only runs in apply. In dry it logs what it would do and returns ''.
    Returns the backup's path."""
    src = vs.GetFPathName()
    folder = ctx.path('backups', ctx.show_name or '_no_show')
    stem = os.path.splitext(os.path.basename(src))[0]
    mark = ' - pre ' + label + ' '
    if not ctx.apply:
        ctx.log('dry: would back up', os.path.basename(src), 'to', folder)
        return ''
    if not os.path.isfile(src):
        raise IOError('backup: the document has never been saved, there is no file to copy: %r' % src)
    if not os.path.isdir(folder):
        os.makedirs(folder)
    # reuse an earlier backup when the saved file has not changed since
    # (copy2 keeps the saved file's date on the copy, so date and size match)
    same = [f for f in sorted(os.listdir(folder))
            if f.startswith(stem + mark)
            and os.path.getsize(os.path.join(folder, f)) == os.path.getsize(src)
            and abs(os.path.getmtime(os.path.join(folder, f)) - os.path.getmtime(src)) < 2]
    if same:
        dst = os.path.join(folder, same[-1])
        ctx.log('backup of this saved file already made')
    else:
        dst = os.path.join(folder, stem + mark + time.strftime('%Y-%m-%d %H%M%S') + '.vwx')
        shutil.copy2(src, dst)
    ctx.log('backup', dst, os.path.getsize(dst), 'bytes. Saved file dated',
            time.strftime('%H:%M:%S', time.localtime(os.path.getmtime(src))))
    return dst
