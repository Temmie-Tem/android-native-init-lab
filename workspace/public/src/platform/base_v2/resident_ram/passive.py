"""Guest entry point for the RAM trial. Only the Unix backend runs."""
import os
from pathlib import Path
import secrets
import sys

LOGS = Path('/var/lib/hdlogs')
COUNT = Path('/run/hdapp/recorded')


def publish(ingest):
    # Called under the writer's lock, after close and before HTTP success.
    # Expose only the number of complete records, never the source files.
    total = sum(p.read_bytes().count(b'\n') for p in ingest.glob('requests-*.jsonl'))
    tmp = COUNT.with_suffix('.tmp')
    tmp.write_text(f'{total}\n')
    tmp.chmod(0o444)
    tmp.replace(COUNT)


if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).parent))
    from honeypot import config
    import run

    v = os.statvfs(LOGS)
    flags = os.ST_NOEXEC | os.ST_NODEV | os.ST_NOSUID
    if not (LOGS.is_mount() and v.f_flag & flags == flags and v.f_blocks * v.f_frsize == 8 << 20
            and os.environ.get('HONEYDISPATCH_UNIX_SOCKET') == '/run/hdapp/http.sock'):
        raise RuntimeError('missing RAM volume or Unix listener')
    config.DEFAULT_CANARY_SEED = secrets.token_hex(32)
    publish(LOGS / 'data/logs/ingest')
    run.main()
