"""Run with python3 -IB test_package.py /path/to/HoneyDispatch."""

import io
import ipaddress
import json
import os
import sqlite3
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from urllib.error import HTTPError

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import install

SCRATCH = HERE.parents[3] / "private/scratch"
SOURCE = HERE.parents[5] / "HoneyDispatch"


def offline(event, args):
    if event.startswith("socket.") or event in {"subprocess.Popen", "os.system"}:
        raise AssertionError(event)


class Package(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not SOURCE.is_dir():
            raise unittest.SkipTest("requires a read-only HoneyDispatch source checkout")
        tmp = tempfile.TemporaryDirectory(dir=SCRATCH)
        cls.addClassCleanup(tmp.cleanup)
        cls.root = Path(tmp.name) / "overlay"
        install.assemble(SOURCE, cls.root)
        cls.units = cls.root / "etc/systemd/system"
        cls.code = cls.root / "opt/honeydispatch"
        sys.path.insert(0, str(cls.code))
        import start
        cls.start = start

    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=SCRATCH)
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)
        self.enterContext(patch.dict(os.environ, {}, clear=True))

    def test_inert_tree(self):
        self.assertFalse(any(p.is_symlink() for p in self.root.rglob("*")))
        self.assertEqual({p.suffix for p in self.code.rglob("*") if p.is_file()}, {".py"})
        self.assertFalse((self.root / "etc/honeydispatch/canary.seed").exists())
        self.assertFalse((self.root / "var").exists())
        for module in ("canary.py", "config.py"):
            self.assertIn('DEFAULT_CANARY_SEED = ""', (self.code / "honeypot" / module).read_text())
        with self.assertRaises(FileExistsError):
            install.assemble(SOURCE, self.root)

    def test_no_linked_input(self):
        (self.path / "run.py").symlink_to(self.code / "run.py")
        with self.assertRaises(ValueError):
            install.assemble(self.path, self.path.parent / "unused")

    def test_units(self):
        for role, user in (("app", "hdapp"), ("archive", "hdapp"),
                           ("collector", "hdfetch"), ("proxy", "hdproxy")):
            unit = (self.units / f"honey-{role}.service").read_text()
            for line in (f"User={user}", "NoNewPrivileges=yes", "ProtectSystem=strict",
                         "CapabilityBoundingSet=", "MemoryDenyWriteExecute=yes"):
                self.assertIn(line, unit.splitlines())
            for key in ("BindsTo", "After"):
                self.assertRegex(unit, rf"{key}=.*honey-firewall.service")
            self.assertIn("MemoryMax=", unit)
            self.assertIn("CPUQuota=", unit)

    def test_firewall_scope(self):
        rules = (self.root / "etc/honeydispatch/honey.nft").read_text()
        self.assertNotIn("flush ruleset", rules)
        for name in ("clients", "destinations", "gateways"):
            self.assertIn("set " + name + " { type ipv4_addr; }", rules)
        self.assertIn('skuid "hdapp" counter drop', rules)
        self.assertIn('skuid "hdproxy" counter drop', rules)
        self.assertIn("ct direction reply ct state established", rules)
        self.assertIn('skuid "hdfetch" jump collector', rules)
        self.assertLess(rules.index("ip daddr @home"), rules.index("ip daddr @destinations"))
        self.assertIn("rt ip nexthop @gateways", rules)

    def test_volume_limits(self):
        for name, cap in (("hdlogs", 384), ("hdstore", 256)):
            unit = (self.units / f"var-lib-{name}.mount").read_text()
            self.assertIn(f"sizelimit={cap * 1024**2},nodev,nosuid,noexec,nosymfollow", unit)
        flags = os.ST_NOEXEC | os.ST_NODEV | os.ST_NOSUID
        info = SimpleNamespace(f_blocks=256, f_frsize=1024**2, f_flag=flags)
        with patch("os.statvfs", return_value=info), patch.object(Path, "is_mount", return_value=True):
            self.start.check_volume(self.path, 256)
            with self.assertRaises(RuntimeError):
                self.start.check_volume(self.path, 255)
            for bit in (os.ST_NODEV, os.ST_NOEXEC, os.ST_NOSUID):
                info.f_flag = flags ^ bit
                with self.assertRaises(RuntimeError):
                    self.start.check_volume(self.path, 256)
        with self.assertRaises(RuntimeError):
            self.start.check_volume(self.path, 256)

    def test_seed_and_unix_only(self):
        from honeypot import config
        import run
        os.environ["CREDENTIALS_DIRECTORY"] = str(self.path)
        with patch.object(self.start, "check_volume"), patch.object(run, "main") as main, \
                patch.object(config, "DEFAULT_CANARY_SEED", ""):
            with self.assertRaises(FileNotFoundError):
                self.start.main("app")
            (self.path / "seed").write_text("fixture")
            with self.assertRaises(RuntimeError):
                self.start.main("app")
            main.assert_not_called()
            os.environ["HONEYDISPATCH_UNIX_SOCKET"] = "/run/hdapp/http.sock"
            self.start.main("app")
            self.assertEqual(config.HoneypotConfig.from_root(self.code).canary_seed, "fixture")
            main.assert_called_once()

    def test_wsgi_to_archive(self):
        from honeypot import HoneypotApp, HoneypotConfig, archive
        os.environ.update(HONEYDISPATCH_STORAGE_ROOT=str(self.path),
                          HONEYDISPATCH_CANARY_SEED="fixture", HONEYDISPATCH_APPLY_DELAYS="0")
        cfg = HoneypotConfig.from_root(self.code)
        app = HoneypotApp(cfg)
        self.addCleanup(app.app_logger.handlers[0].close)
        statuses = []
        app({"REQUEST_METHOD": "GET", "PATH_INFO": "/", "wsgi.input": io.BytesIO()},
            lambda status, headers: statuses.append(status))
        self.assertEqual(len(statuses), 1)
        self.assertFalse(statuses[0].startswith("5"))
        active, = cfg.ingest_dir.glob("*.active.jsonl")
        for path, mode in ((cfg.storage_root, 0o710), (cfg.ingest_dir, 0o750),
                           (active, 0o640), (cfg.archive_dir, 0o700)):
            self.assertEqual(path.stat().st_mode & 0o777, mode)
        now = datetime.now(timezone.utc)
        archive.archive_due_events(cfg, now + timedelta(hours=1))
        report = archive.archive_due_events(cfg, now + timedelta(hours=74))
        self.assertEqual(report.archived, 1)
        archived, = cfg.archive_dir.glob("*.jsonl")
        self.assertEqual(json.loads(archived.read_text())["storage_tier"], "archive")
        self.start.expire(cfg.archive_dir, archived.stat().st_mtime + 32 * 86400)
        self.assertFalse(archived.exists())

    def test_notify_after_bind(self):
        import run
        os.environ.update(HONEYDISPATCH_STORAGE_ROOT=str(self.path),
                          HONEYDISPATCH_CANARY_SEED="fixture",
                          HONEYDISPATCH_UNIX_SOCKET="/run/hdapp/http.sock",
                          NOTIFY_SOCKET="/run/systemd/notify")
        with patch.object(run, "HoneypotApp"), patch.object(run, "_build_unix_server") as bind, \
                patch.object(run.socket, "socket") as sock, patch("sys.stdout", io.StringIO()):
            send = sock.return_value.__enter__.return_value.sendto
            def on_bind(*args):
                send.assert_not_called()
                return bind.return_value

            bind.side_effect = on_bind
            run.main()
            bind.assert_called_once()
            send.assert_called_once_with(b"READY=1", "/run/systemd/notify")
            bind.return_value.serve_forever.assert_called_once()

    def test_literal_policy(self):
        for url in ("http://example.invalid", "https://[::1]", "file:///tmp/x",
                    "http://127.1", "http://10.0.0.1", "http://169.254.1.1", "http://224.1.1.1",
                    "https://user@example.invalid", "https://1.0.0.1:80", "http://1.0.0.1:22"):
            self.assertFalse(self.start.public_literal(url)[0], url)

    def test_log_error_is_not_success(self):
        from honeypot import HoneypotApp, HoneypotConfig
        os.environ.update(HONEYDISPATCH_STORAGE_ROOT=str(self.path),
                          HONEYDISPATCH_CANARY_SEED="fixture", HONEYDISPATCH_APPLY_DELAYS="0")
        app = HoneypotApp(HoneypotConfig.from_root(self.code))
        self.addCleanup(app.app_logger.handlers[0].close)
        statuses = []
        with patch.object(app, "_write_request_log", side_effect=OSError("full")):
            app({"REQUEST_METHOD": "GET", "PATH_INFO": "/", "wsgi.input": io.BytesIO()},
                lambda status, headers: statuses.append(status))
        self.assertEqual(statuses, ["500 Internal Server Error"])

    def test_collector_skips_bad_input(self):
        from honeypot import malware_collector as c
        url = f"http://{ipaddress.IPv4Address(1 << 24)}/fixture.bin"
        record = {"c2_urls": ["http://[broken", url]}
        self.assertEqual(c.candidate_urls_from_record(record), [url])
        error = HTTPError(url, 404, "missing", {"Content-Length": "5"}, io.BytesIO(b"inert"))
        with patch.object(c.urllib.request, "build_opener") as opener:
            opener.return_value.open.side_effect = error
            result = c.fetch_once(url, c.FetchVariant("verified", {}),
                                  SimpleNamespace(max_bytes=4, timeout_seconds=1))
        self.assertFalse(result.success)
        self.assertIn("exceeds_limit", result.error)
        self.assertEqual(result.body, b"")

    def test_scan_across_seal(self):
        from honeypot import HoneypotConfig, log_store, malware_collector as c
        os.environ.update(HONEYDISPATCH_STORAGE_ROOT=str(self.path), HONEYDISPATCH_CANARY_SEED="fixture")
        cfg = HoneypotConfig.from_root(self.code)
        opts = c.CollectorOptions(ingest_dir=cfg.ingest_dir, queue_db=self.path / "queue.db",
                                  artifact_dir=self.path / "store", state_file=self.path / "state.json")
        c.init_queue(opts.queue_db)
        record = {"c2_urls": [f"http://{ipaddress.IPv4Address(1 << 24)}/fixture.bin"]}
        now = datetime.now(timezone.utc)
        active = log_store.append_ingest_record(cfg, record, now)
        c.scan_ingest_once(opts)
        log_store.append_ingest_record(cfg, record, now)
        sealed, = log_store.seal_due_active_logs(cfg, now + timedelta(hours=1))
        c.scan_ingest_once(opts)
        c.scan_ingest_once(opts)
        state = c.load_watch_state(opts.state_file)
        self.assertNotIn(str(active), state)
        self.assertEqual(state[str(sealed)], sealed.stat().st_size)
        conn = sqlite3.connect(opts.queue_db)
        self.addCleanup(conn.close)
        self.assertEqual(conn.execute("SELECT source_count FROM url_queue").fetchall(), [(2,)])

    def test_synthetic_quarantine(self):
        from honeypot import malware_collector as c
        data = self.path / "data"
        data.mkdir()
        db = data / "queue.db"
        c.init_queue(db)
        url = f"https://{ipaddress.IPv4Address(1 << 24)}/fixture"
        c.enqueue_candidate(db, c.MalwareUrlCandidate(url, c.url_hash(url), 1, "test",
                                                     "", "", 0, "", "", "", "", ""))
        os.environ["Http_Proxy"] = "invalid"
        fake = c.FetchResult("verified", url, 200, body=b"inert test data")
        with patch.object(c, "fetch_once", return_value=fake) as fetch, \
                patch.object(self.start, "check_volume"), patch.object(self.start, "STORE", self.path), \
                patch.object(self.start, "LOGS", self.path), patch("sys.stdout", io.StringIO()):
            self.assertEqual(self.start.collect(), 0)
        self.assertNotIn("Http_Proxy", os.environ)
        fetch.assert_called_once()
        endpoint, variant, options = fetch.call_args.args
        self.assertEqual(endpoint, url)
        self.assertTrue(variant.tls_verify)
        self.assertEqual((options.max_redirects, options.max_bytes, options.limit), (0, 4194304, 2))
        body, = data.rglob("body.bin")
        self.assertEqual(body.read_bytes(), fake.body)
        self.assertEqual(body.stat().st_mode & 0o777, 0o600)


if __name__ == "__main__":
    if len(sys.argv) > 1 and not sys.argv[1].startswith("-"):
        SOURCE = Path(sys.argv.pop(1)).resolve(strict=True)
    sys.addaudithook(offline)
    unittest.main()
