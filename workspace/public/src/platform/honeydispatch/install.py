"""Build a new, inert root overlay. No chroot, account creation or service calls."""

import argparse
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
MODULES = """__init__ app archive canary config log_store malware_collector masking
migrate_logs paths patterns rate_limit summary_state tracking utils watch_logs""".split()


def replace_once(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f"unexpected upstream source near {old[:32]!r}")
    return text.replace(old, new)


def source_text(source, relative):
    path = source / relative
    if path.resolve(strict=True) != path or not path.is_file() or path.stat().st_nlink != 1:
        raise ValueError(f"expected plain source file: {relative}")
    text = path.read_text(encoding="utf-8")
    if relative == "honeypot/__init__.py":
        # The two short-lived jobs need no web routes or application imports.
        text = replace_once(text, "from .app import HoneypotApp", """def __getattr__(name):
    if name == "HoneypotApp":
        from .app import HoneypotApp
        return HoneypotApp
    raise AttributeError(name)
""")
    if relative == "run.py":
        # The proxy needs a listening socket and the collector needs ingest.
        text = replace_once(text, "            server.serve_forever()", """            address = os.environ.pop("NOTIFY_SOCKET")
            with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as notify:
                notify.sendto(b"READY=1", address)
            server.serve_forever()""")
    if path.name in ("config.py", "canary.py"):
        # Never stage the sibling's fallback seed.
        text, n = re.subn(r"^DEFAULT_CANARY_SEED = .*?$", 'DEFAULT_CANARY_SEED = ""',
                          text, flags=re.MULTILINE)
        if n != 1:
            raise ValueError("unexpected upstream seed definition")
    if path.name == "config.py":
        # Only traverse parents and read ingest. Keep app and archive owner-only.
        text = replace_once(text, "os.chmod(path, LOG_DIR_MODE)", """mode = LOG_DIR_MODE
            if path in (self.storage_root, self.storage_root / "logs"):
                mode = 0o710
            elif path == self.ingest_dir:
                mode = 0o750
            os.chmod(path, mode)""")
        text = replace_once(text, "os.chmod(path, LOG_FILE_MODE)",
                            'os.chmod(path, 0o640 if path.parent.name == "ingest" else LOG_FILE_MODE)')
    if path.name == "app.py":
        text = replace_once(text, "import logging\n", "import logging.handlers\n")
        text = replace_once(text, "logging.FileHandler(", "logging.handlers.WatchedFileHandler(")
        # Let the existing 500 handler respond if the log volume is full.
        text = replace_once(text, '''            try:
                self._write_request_log(
                    request, response, flow, rate, delay, route_family
                )
            except Exception:
                self.app_logger.exception("request logging failed")
''', "")
        text = replace_once(text, '            start_response(\n                f"{response.status_code}',
                            '''            self._write_request_log(request, response, flow, rate, delay, route_family)
            start_response(
                f"{response.status_code}''')
    if path.name == "malware_collector.py":
        # Sealing renames the same file. Reuse the active cursor, including
        # when the writer appended more records just before the rename.
        text = replace_once(text, "from .utils import JsonRecord",
                            "from .log_store import SEALED_RE\nfrom .utils import JsonRecord")
        text = replace_once(text, "        known_file = state_key in state", '''        sealed = SEALED_RE.fullmatch(path.name)
        if sealed and state_key not in state:
            active = path.with_name(path.name.rsplit("-", 1)[0] + ".active.jsonl")
            if not active.exists() and str(active) in state:
                state[state_key] = state.pop(str(active))
        known_file = state_key in state''')
        text = replace_once(text, "        if (\n            offset == 0", """        if known_file and offset == stat_result.st_size:
            continue
        if offset > stat_result.st_size:
            offset = 0
        if (
            offset == 0""")
        # A malformed URL must not strand the scan at the same line every cycle.
        text = replace_once(text, "    parsed = urlsplit(value)", '''    try:
        parsed = urlsplit(value)
    except ValueError:
        return ""''')
        # Oversized HTTP error bodies raise inside the upstream except block.
        text = replace_once(text, "        body = read_limited_body(exc, headers, options.max_bytes)",
                            """        with exc:
            try:
                body = read_limited_body(exc, headers, options.max_bytes)
            except (OSError, ValueError) as error:
                return FetchResult(variant.name, url, exc.code, error=str(error))""")
    compile(text, relative, "exec")
    return text


def assemble(source, root):
    source = source.resolve(strict=True)
    if root.resolve().is_relative_to(source):
        raise ValueError("output inside source")
    sources = {p: source_text(source, p)
               for p in ["run.py", *(f"honeypot/{m}.py" for m in MODULES)]}
    root.mkdir(mode=0o755)  # Never merge into an existing root or follow its links.

    def put(relative, contents):
        dest = root / relative
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(contents, encoding="utf-8")
        dest.chmod(0o644)

    for name, text in sources.items():
        put(f"opt/honeydispatch/{name}", text)
    put("opt/honeydispatch/start.py", (HERE / "start.py").read_text())
    put("usr/lib/sysusers.d/honeydispatch.conf", (HERE / "sysusers.conf").read_text())
    for name in ("honey.nft", "nginx.conf", "logrotate.conf", "placeholders.conf"):
        put(f"etc/honeydispatch/{name}", (HERE / name).read_text())
    sandbox = (HERE / "sandbox.conf").read_text()
    for unit in (HERE / "units").iterdir():
        if unit.suffix not in {".service", ".timer", ".mount", ".slice"}:
            continue
        text = unit.read_text()
        if unit.suffix == ".service" and unit.name != "honey-firewall.service":
            text += "\n" + sandbox
        put(f"etc/systemd/system/{unit.name}", text)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="read-only HoneyDispatch checkout")
    parser.add_argument("root", type=Path, help="new overlay directory under an existing parent")
    args = parser.parse_args()
    assemble(args.source, args.root)
