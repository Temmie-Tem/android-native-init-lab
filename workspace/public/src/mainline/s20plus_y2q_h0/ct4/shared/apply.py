"""Return a passive HoneyDispatch RAM overlay with bounded logging."""
from pathlib import Path

def replace_once(data,old,new):
    assert data.count(old)==1,old
    return data.replace(old,new)

def bounded(app,store,unit):
    # Never rely on renaming an open diagnostic stream. journald owns it.
    app=replace_once(app,'logging.handlers.WatchedFileHandler(log_path, encoding="utf-8")','logging.StreamHandler()')
    app=replace_once(app,'        secure_log_file(log_path)\n','')
    app=replace_once(app,'        log_path = app_log_dir / "server.log"\n','')
    store=replace_once(store,'        path = _select_active_path(config, current_time)',
                       '''        from retention import prune
        prune(config.ingest_dir, SEALED_RE)
        path = _select_active_path(config, current_time)''')
    unit=replace_once(unit,'HONEYDISPATCH_ACTIVE_MAX_FILE_BYTES=2097152',
                      'HONEYDISPATCH_ACTIVE_MAX_FILE_BYTES=1048576 HONEYDISPATCH_ACTIVE_MAX_AGE_SECONDS=3600')
    return app,store,unit
