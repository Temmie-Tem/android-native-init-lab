"""Guest entry points. Run with Python isolated mode, from immutable code."""

import ipaddress
import os
import sys
import time
from pathlib import Path
from urllib.parse import urlsplit

LOGS = Path("/var/lib/hdlogs")
STORE = Path("/var/lib/hdstore")


def check_volume(path, mib):
    info = os.statvfs(path)
    required = os.ST_NOEXEC | os.ST_NODEV | os.ST_NOSUID
    if (not path.is_mount() or info.f_flag & required != required
            or info.f_blocks * info.f_frsize > mib * 1024**2):
        raise RuntimeError(f"unsafe or oversized volume: {path}")


def public_literal(url):
    # No DNS, userinfo, noncanonical port, alternate transport or proxy.
    try:
        parsed = urlsplit(url)
        addr = ipaddress.IPv4Address(parsed.hostname)
        port = {"http": 80, "https": 443}[parsed.scheme]
    except (ValueError, KeyError):
        return False, "unsupported endpoint"
    if (parsed.netloc not in (str(addr), f"{addr}:{port}") or not addr.is_global
            or addr.is_multicast or addr.is_reserved):
        return False, "forbidden endpoint"
    return True, ""


def collect():
    from honeypot import malware_collector as collector

    check_volume(STORE, 256)
    for name in list(os.environ):
        if name.lower().endswith("_proxy"):
            del os.environ[name]
    data = STORE / "data"
    collector.COLLECTOR_VARIANTS = (("verified", {}, True),)
    collector.is_safe_fetch_url = public_literal
    return collector.main([
        "--once", "--collect", "--ingest-dir", str(LOGS / "data/logs/ingest"),
        "--queue-db", str(data / "queue.db"), "--state-file", str(data / "offsets.json"),
        "--artifact-dir", str(data / "artifacts"), "--max-redirects", "0",
        "--max-attempts", "1", "--limit", "2", "--max-bytes", "4194304",
        "--timeout-seconds", "5",
    ])


def expire(directory, now):
    for path in directory.glob("archive-????????.jsonl"):
        if path.lstat().st_mtime < now - 31 * 86400:
            path.unlink()


def main(role):
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    check_volume(LOGS, 384)
    if role == "collector":
        return collect()

    from honeypot import config

    # Do not put the live seed in WSGI's environment.
    os.environ.pop("HONEYDISPATCH_CANARY_SEED", None)
    if role == "app":
        import run

        seed = Path(os.environ["CREDENTIALS_DIRECTORY"]) / "seed"
        config.DEFAULT_CANARY_SEED = seed.read_text().strip()
        if not os.environ.get("HONEYDISPATCH_UNIX_SOCKET", "").strip():
            raise RuntimeError("Unix socket required")
        return run.main()
    if role == "archive":
        from honeypot import archive

        config.DEFAULT_CANARY_SEED = "unused-by-archive"
        expire(LOGS / "data/logs/archive", time.time())
        return archive.main()
    raise ValueError("unknown role")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
