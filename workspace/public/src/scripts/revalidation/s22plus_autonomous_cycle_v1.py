#!/usr/bin/env python3
"""Driver-neutral `cycle` CLI for the S22+ autonomous research session V1 (H0 tooling).

Follows docs/operations/S22PLUS_AUTONOMOUS_CYCLE_V1.md (the runbook). Claude Code and
Codex call the same commands; all state lives under one private state root:

  grant.json        the operator's exact session grant line, bound to the runbook sha
  lease.json        the single device lease (owner, heartbeat, open_effect)
  lease.lock        flock admission for every lease mutation (as AdmissionLock does)
  cycle-log.jsonl   append-only step log, fsync per line

This module grants no device authority. Device-touching steps (readiness D0, dispatch
start, original-owner recovery) go through DeviceAdapter into the reviewed terminal
backend in-process; that backend and the task runner refuse a session run unless the
pinned target contract contains SESSION_HEADING and a valid session grant exists.
H0 steps (task prepare/close, qualification subprocesses, denylist check) run here.
"""
from __future__ import annotations

import argparse
import contextlib
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import time
import types
import uuid

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import s22plus_native_records_v3 as records  # noqa: E402

RUNBOOK = 'docs/operations/S22PLUS_AUTONOMOUS_CYCLE_V1.md'
STATE = 'workspace/private/outputs/s22plus-autonomous-session-v1'
ALLOWLIST = 'workspace/public/src/scripts/revalidation/s22plus_autonomous_module_allowlist_v1.json'
TASK_TOOL = 'workspace/public/src/scripts/revalidation/s22plus_mainline_task_v1.py'
MANIFEST = 'cycle-candidate.json'
TARGET_CONTRACT = 'docs/operations/targets/S22PLUS_FYG8_TARGET_CONTRACT.md'
SESSION_HEADING = b'### Autonomous S22+ research session V1'
TERMINAL_ENTRY = 'workspace/public/src/scripts/host_tools/s22plus_mainline_terminal_v1.py'
DENYLIST_REVIEW = 'denylist-review.json'
DENYLIST_REVIEW_SCHEMA = 's22plus-autonomous-denylist-review-v2'
DENYLIST_REVIEW_KEYS = {'schema', 'candidate_ap_sha256', 'reviewer', 'independent', 'verdict', 'classes',
                        'unknown_modules', 'reviewed_sources', 'receipt', 'recorded_by'}
REVIEW_RECEIPT_SCHEMA = 's22plus-autonomous-review-receipt-v1'
REVIEW_FILE_LIMIT = 32 << 20
REVIEW_TOTAL_LIMIT = 256 << 20
REVIEW_COUNT_LIMIT = 20000
# The automated independent-model review. Its family differs from both drivers (Claude, Codex).
DEFAULT_REVIEWER = dict(family='gemini', model='gemini-4-carbon-medium',
                        argv=['agy', '--model', 'gemini-4-carbon-medium', '--mode', 'plan', '--sandbox',
                              '--output-format', 'json', '-p={prompt}'])
DRIVER_FAMILIES = {'claude': ('claude', 'anthropic'), 'codex': ('codex', 'openai', 'gpt', 'chatgpt')}
FORBIDDEN_REVIEWER_WORDS = frozenset(w for words in DRIVER_FAMILIES.values() for w in words)
# Reviewed protected B-only UFS admission (g0q_ml030.ko of the closed UFS V13 route, r4 board).
UFS_ADMISSION_MODULE = 'g0q_ml030'
UFS_ADMISSION_SHA256 = frozenset({'43cd65448c6f203bb9c8543d8c4d27c4ca7f5ad9b5740be404ddde89285bed4c'})
# Closed PC_USB_SERVICE_POWER_600S board. The timer and B-only seal decoder
# are linked into each exact init. Do not add these hashes to the general
# exception or known list. Both modules still require a recorded review.
SUSTAIN_USB_INIT = '57141689d09eb264470464da349e31eaa17e19b892aaf755db701d004c5f4810'
SUSTAIN_DELAYED = {
    '6fae8d1c4f9f787844c1001fc7f302ec042b1a3605fb9d25c4d5961a939b2855':180,
    '8ab39d2ec635b31ef30f2c05dab4850bbe9529740a2bcbd5412e2382f0d35f79':360,
    'f53a0c35a9ff5e7910f073f2e17200ec8f7113431c07402a8bd3e73e26bf3700':610,
}
SUSTAIN_INIT = {
    **SUSTAIN_DELAYED,
    SUSTAIN_USB_INIT:180,
    '48eeee4919dc5cccacd4e3e829b6ae0abc0a0782ea3af190b4ea07f4c26bc3bd':180,
    'd1156fef547042d3509657bab43b178c7615a8643ee696bb5ed87e2688951db7':360,
    '392535da03c9a0215d2f078b5002d11d0dca4d9e385e027a4c7462c246058e3f':610,
}
SUSTAIN_MEMBERS = {
    'transport':'1c4c4fd088c77a4fbad578e99e7441cd7f69bde152beedf7d0138ab6e3794f6f',
    'g0q_ml030.ko':'da8a41d093dd77d085f437ba5b33add788d18fb3f272b0ec6f9b510c437964ec',
    'pc-power/pc_service_power.ko':'5c560d560d77d37bd539803a361d23b0707e485cd537033d52241751526061f8',
    'network/lease':'901dd3ec46af185b2b25fe56e1f00fcd96a303b45dfd2b8814597e6054648301',
    'g0q_dsi0_panel_off.ko':'b1bcb1e661f50f6fa0842539442992a26eda282de558a800e9abb3cf669181a6',
}


def sustained_profile(entries, runtime=None):
    """None for legacy, zero for an incomplete long carrier, else its duration."""
    def digest(row):
        return hashlib.sha256(row['data']).hexdigest()
    if runtime is None and not any(digest(e) in SUSTAIN_INIT or digest(e) in (
            SUSTAIN_MEMBERS['g0q_ml030.ko'],SUSTAIN_MEMBERS['pc-power/pc_service_power.ko']) for e in entries):
        return None
    # The long carrier uses a canonical initramfs and the retained base
    # ramdisk only. Reject shadow entries, including directories or links.
    members={}
    for e in entries:
        name=e['name']
        if (e['origin']!='initramfs' or name in members or '\0' in name or
                any(part in ('','.','..') for part in name.split('/'))):
            return 0
        members[name]=e
    if not all(n in members and stat.S_ISDIR(members[n]['mode']) for n in ('network','pc-power')):
        return 0
    for name in ('init',*SUSTAIN_MEMBERS):
        if name not in members or not stat.S_ISREG(members[name]['mode']):
            return 0
    if runtime is not None:
        # The whole initramfs (including the lease script) is sealed. V2 has its own meter and transport.
        pins = set(runtime) - {'kernel', 'dtb', 'initramfs'}
        if not {'init', 'transport', 'reg.ko', 'driver.ko', 'g0q_ml030.ko', 'g0q_dsi0_panel_off.ko',
                'pc-power/pc_service_power.ko', 'pc-power/qcom-spmi-adc5.ko', 'pc-power/qcom-vadc-common.ko'} <= pins:
            return 0
        if any(k not in members or not stat.S_ISREG(members[k]['mode']) or
               digest(members[k]) != runtime[k]['sha256'] for k in pins):
            return 0
        return 180 if digest(members['g0q_ml030.ko']) == SUSTAIN_MEMBERS['g0q_ml030.ko'] else 0
    if any(digest(members[name])!=sha for name,sha in SUSTAIN_MEMBERS.items()):
        return 0
    return SUSTAIN_INIT.get(digest(members['init']),0)


def admission_consistent(identities, duration, entries, runtime=None):
    if duration==0:
        return False
    storage = [(digest,paths) for (name,digest),paths in identities.items() if name==UFS_ADMISSION_MODULE]
    meter = [(digest,paths) for (name,digest),paths in identities.items() if name=='pc_service_power']
    if duration is not None:
        meter_sha = (runtime['pc-power/pc_service_power.ko']['sha256'] if runtime is not None
                     else SUSTAIN_MEMBERS['pc-power/pc_service_power.ko'])
        return (storage==[(SUSTAIN_MEMBERS['g0q_ml030.ko'],['g0q_ml030.ko'])] and
                meter==[(meter_sha,['pc-power/pc_service_power.ko'])])
    return (not storage or (len(storage)==1 and storage[0][0] in UFS_ADMISSION_SHA256 and
                            len(storage[0][1])==1 and
                            [hashlib.sha256(e['data']).hexdigest() for e in entries
                             if e['name']==storage[0][1][0] and stat.S_ISREG(e['mode'])]==[storage[0][0]])) and all(
        digest!=SUSTAIN_MEMBERS['pc-power/pc_service_power.ko'] for digest,_ in meter)


# Every session candidate is watchdog-armed through these exact modules (sealed WATCHDOG_W12/W3 bytes).
WATCHDOG_MODULES = {
    'g0q_wdt_lifecycle': frozenset({'a70a96a4a3bbca77b18c0fb3b46f14252bc80e05ceeba3b3e962139d87025295'}),
    'gunyah_wdt': frozenset({'3dde355986e45b799119c46e099d41d5bda0547d82edc91db0ed83921c87c24a'}),
}
# Diff base for kernel config and DT: the WATCHDOG_W12 Image and the SMP v1 DTB; the retained
# (Magisk) boot ramdisk the uniLoader boards carry unchanged.
BASE = dict(
    kernel=dict(path='workspace/private/outputs/s22plus-wdt-h0-20261208/w12-usb-first/kernel/arch/arm64/boot/Image',
                sha256='6f6cc159aed5765ab1c267a9e084568d3382539ecd180467bc1c83ecfcabfacc'),
    dtb=dict(path='workspace/private/outputs/s22plus-smp-v1-20261203/candidate/loader/source/blob/dtb',
             sha256='2c9f4152421d4dd3be316aa7224b8daa85d1bfdb5ac5ea1b3059171b618e7e19'),
    boot_ramdisk_sha256='370eeebad9bca0f89b97598a5ac434dd8ea10fc22ed9333015f28ef29dad5e20')
OWNER_PREFIX = 's22plus-autonomous-run-h0-'

GRANT_SCHEMA = 's22plus-autonomous-session-grant-v1'
LEASE_SCHEMA = 's22plus-autonomous-session-lease-v1'
LOG_SCHEMA = 's22plus-autonomous-cycle-log-v1'
QUALIFY_SCHEMA = 's22plus-autonomous-cycle-qualify-v1'
DENY_SCHEMA = 's22plus-autonomous-denycheck-v1'
CANDIDATE_SCHEMA = 's22plus-cycle-candidate-v1'
SESSION_APPROVAL_SCHEMA = 's22plus-autonomous-session-approval-v1'

GRANT_LINE = re.compile(r'APPROVE S22PLUS AUTONOMOUS SESSION V1 ([0-9a-f]{64}) ([1-9][0-9]?)d ([1-9][0-9]?)/day')
MAX_DAYS = 30
MAX_RUNS = 96
STALE_SECONDS = 15 * 60
DRIVERS = ('claude', 'codex')
SESSION_ID = re.compile(r'[A-Za-z0-9._:-]{1,128}')
DEBUG_LEVEL_LOW = '0x4f4c'
# Operator decision 2026-12-08 (rev135 draft): battery 0..45 C before each candidate transfer.
BATTERY_TEMP_C = (0.0, 45.0)
TAP = Path('/sys/class/net/aptlan0')
STEP_CLASSES = ('h0', 'vm', 'odin', 'seal')
DEVICE_TOOLS = frozenset({'adb', 'fastboot', 'odin4', 'odin', 'heimdall'})
BOOT_MEMBERS = frozenset({'boot.img', 'boot.img.lz4'})
# Byte patterns naming a block device or partition. Read and write are not told apart.
BLOCK_REFERENCE = re.compile(
    rb'(/dev/block/[A-Za-z0-9_./-]*|by-name/[A-Za-z0-9_.-]+|mmcblk[0-9a-z]*|/dev/sd[a-z][0-9]*|'
    rb'/dev/sg[0-9]+|/dev/bsg[A-Za-z0-9_./:-]*|rpmb[A-Za-z0-9_]*|/dev/mtd[0-9a-z]*|/sys/block/[A-Za-z0-9_./-]*)')
MODINFO_NAME = re.compile(rb'\x00name=([A-Za-z0-9_-]{1,64})\x00')
MODINFO_WINDOW = 8192

# Denylist classes of target contract "Autonomous S22+ research session V1".
DENYLIST_CLASSES = (
    ('payload_only_boot', 'MECHANICAL', 'any partition payload other than BOOT (AP.tar.md5 decoded to boot v4)'),
    ('boot_binding', 'MECHANICAL',
     'the flashed boot kernel member embeds exactly the manifest Image, DTB and initramfs; its /init is the '
     'manifest init; every initramfs segment parses to EOF; no uninspectable compressed or nested payload'),
    ('block_references', 'MECHANICAL_PARTIAL',
     'UFS write outside the pinned reviewed protected B-only admission; RPMB, EFS, persist, modem, '
     'bootloader, partition tables (string scan of every flashed file; read/write not distinguished)'),
    ('module_allowlist', 'MECHANICAL_KNOWN_LIST',
     'modules by name and ELF sha256; unknown ones need the recorded independent review; the pinned '
     'watchdog modules are required'),
    ('secure_world_memory', 'NEEDS_REVIEW', 'fuse/QFPROM, secure-world, hypervisor or modem memory writes'),
    ('pmic_power', 'NEEDS_REVIEW',
     'PMIC OTP, charger, battery/thermal-protection changes, rails outside the FYG8 DT ranges'),
    ('panel', 'NEEDS_REVIEW', 'panel MTP/OTP programming; DCS sequences absent from stock FYG8 tables'),
    ('clocks', 'NEEDS_REVIEW', 'clock or PLL rates outside the FYG8 DT tables'),
    ('static_image', 'NEEDS_REVIEW', 'sustained full-brightness static image over 10 minutes'),
    ('android_config', 'NEEDS_REVIEW', 'Android-side configuration changes'),
    ('watchdog_permit', 'NEEDS_REVIEW',
     'Require the qualified kernel and one-shot permit, watchdog armed before every experiment branch '
     'including failure diagnostics, guardian and standard original-A return. Block any unarmed branch.'),
    ('storage_partitions', 'NEEDS_REVIEW',
     'UFS/RPMB/EFS/persist/modem/bootloader/GPT access: manifest reviewed_files, block device nodes, UFS MMIO '
     '(0x1d84000), built-in storage/QFPROM kernel configs, kernel config and DT diffs against the pinned base'),
)

# Still not wireable from H0 (see the runbook "Device precondition" and "Stop conditions").
NOT_WIRED = (
    'physical recovery: a runner result AWAITING physical Download is a session stop condition, never automated',
    'Upload Mode Disabled is operator-confirmed (2026-12-08), not read by the health check',
)


class CycleError(ValueError):
    """Generic failure."""


class Refused(CycleError):
    """A gate refused the request; no effect was started."""


class Stop(CycleError):
    """A runbook stop condition: notify the operator."""


class NotWired(Refused):
    """A device-touching step has no wired backend."""


def refuse(condition, message):
    if not condition:
        raise Refused(message() if callable(message) else message)


def local_midnight(now):
    lt = time.localtime(now)
    return time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday, 0, 0, 0, 0, 0, -1))


def iso(now):
    return time.strftime('%Y-%m-%dT%H:%M:%S%z', time.localtime(now))


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b''):
            digest.update(chunk)
    return digest.hexdigest()


def atomic_replace(path, value):
    """Durable replace: O_EXCL staging, fsync, rename, directory fsync."""
    path = Path(path)
    data = records.canonical(value)
    staging = path.parent / ('.replace-' + uuid.uuid4().hex + '.tmp')
    fd = os.open(staging, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
    try:
        try:
            view = memoryview(data)
            while view:
                view = view[os.write(fd, view):]
            os.fsync(fd)
        finally:
            os.close(fd)
        os.replace(staging, path)
        records.sync_dir(path.parent)
    finally:
        if staging.exists():
            staging.unlink()


def read_json(path):
    return json.loads(Path(path).read_bytes())


DRIVER_ENVIRONMENT = ('CYCLE_DRIVER', 'CYCLE_SESSION', 'CLAUDECODE', 'CODEX_SANDBOX', 'CODEX_SANDBOX_NETWORK_DISABLED')


def operator_tty():
    """The operator's own interactive terminal; refuses agent shells (no TTY or a driver environment)."""
    refuse(sys.stdin is not None and sys.stdin.isatty(), 'grant record needs the operator\'s interactive terminal '
           '(stdin is not a TTY); an agent never records or renews a grant')
    refuse(not any(os.environ.get(k) for k in DRIVER_ENVIRONMENT),
           'grant record refuses inside a driver environment; the operator runs it in their own terminal')
    try:
        fd = os.open('/dev/tty', os.O_RDWR | os.O_NOCTTY | os.O_CLOEXEC)
    except OSError as error:
        raise Refused('no controlling terminal: %s' % error) from error
    try:
        return os.ttyname(fd)
    finally:
        os.close(fd)


def read_operator_line():
    # Buffered read/write expects a seekable stream. A controlling TTY cannot seek.
    with open('/dev/tty', 'r+b', buffering=0) as tty:
        tty.write(b'Type the exact session grant line, then Enter:\n')
        return tty.readline().decode('ascii', errors='replace')


def parse_grant_line(line):
    """The operator's exact line; returns (sha256, days, runs) or raises Refused."""
    refuse(type(line) is str, 'grant line must be text')
    if line.endswith('\n'):
        line = line[:-1]
    match = GRANT_LINE.fullmatch(line)
    refuse(match is not None, 'grant line does not match the exact session grant form')
    sha, days, runs = match.group(1), int(match.group(2)), int(match.group(3))
    refuse(1 <= days <= MAX_DAYS, 'grant days outside 1..%d' % MAX_DAYS)
    refuse(1 <= runs <= MAX_RUNS, 'grant runs/day outside 1..%d' % MAX_RUNS)
    return sha, days, runs


class Cycle:
    def __init__(self, root=ROOT, *, state=None, runbook=None, adapter=None, h0=None, tap=TAP,
                 allowlist=None, contract=None, clock=time.time, base=None, runner=subprocess.run, tty=None):
        self.root = Path(root).resolve(strict=True)
        self.state = Path(state) if state is not None else self.root / STATE
        self.runbook = Path(runbook) if runbook is not None else self.root / RUNBOOK
        self.contract = Path(contract) if contract is not None else self.root / TARGET_CONTRACT
        self.outputs = self.root / 'workspace/private/outputs'
        self.adapter = adapter if adapter is not None else DeviceAdapter(self.root)
        self.h0 = h0 if h0 is not None else H0Backend(self.root)
        self.tap = Path(tap)
        self.allowlist = Path(allowlist) if allowlist is not None else self.root / ALLOWLIST
        self.clock = clock
        self.base = base if base is not None else BASE
        self.runner = runner
        self.tty = tty if tty is not None else operator_tty

    # ---- state root -------------------------------------------------------
    def ensure_state(self):
        if not self.state.exists():
            self.state.mkdir(mode=0o700, parents=True, exist_ok=True)
            records.sync_dir(self.state.parent)
        info = self.state.lstat()
        refuse(stat.S_ISDIR(info.st_mode) and not self.state.is_symlink(), 'state root is not a directory')
        return self.state

    @contextlib.contextmanager
    def locked(self, timeout=10.0):
        """Exclusive admission for lease/grant mutation; never waits on a device."""
        self.ensure_state()
        path = self.state / 'lease.lock'
        try:
            fd = os.open(path, os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
            records.sync_dir(self.state)
        except FileExistsError:
            fd = os.open(path, os.O_RDWR | os.O_NOFOLLOW | os.O_CLOEXEC)
        try:
            info = os.fstat(fd)
            refuse(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, 'lease lock identity differs')
            deadline = time.monotonic() + timeout
            while True:
                try:
                    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    break
                except BlockingIOError:
                    refuse(time.monotonic() < deadline, 'lease lock busy')
                    time.sleep(0.01)
            try:
                refuse(os.stat(path).st_ino == info.st_ino, 'lease lock replaced')
                yield
            finally:
                fcntl.flock(fd, fcntl.LOCK_UN)
        finally:
            os.close(fd)

    # ---- cycle log --------------------------------------------------------
    def log(self, step, result, *, driver=None, run_id=None, detail=None):
        self.ensure_state()
        now = self.clock()
        row = dict(schema=LOG_SCHEMA, time=iso(now), unix=now, driver=driver, run_id=run_id,
                   step=step, result=result, detail=detail)
        line = json.dumps(row, sort_keys=True, separators=(',', ':'), allow_nan=False).encode() + b'\n'
        path = self.state / 'cycle-log.jsonl'
        created = not path.exists()
        fd = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX)
            try:
                size = os.fstat(fd).st_size
                if size:
                    # A torn final line (crash mid-write) is isolated, never extended.
                    with open(path, 'rb') as stream:
                        stream.seek(size - 1)
                        if stream.read(1) != b'\n':
                            line = b'\n' + line
                view = memoryview(line)
                while view:
                    view = view[os.write(fd, view):]
                os.fsync(fd)
            finally:
                fcntl.flock(fd, fcntl.LOCK_UN)
        finally:
            os.close(fd)
        if created:
            records.sync_dir(self.state)
        return row

    def log_rows(self):
        path = self.state / 'cycle-log.jsonl'
        rows, torn = [], 0
        if not path.exists():
            return rows, torn
        for raw in path.read_bytes().split(b'\n'):
            if not raw:
                continue
            try:
                row = json.loads(raw)
                if type(row) is not dict or row.get('schema') != LOG_SCHEMA:
                    raise ValueError
                rows.append(row)
            except ValueError:
                torn += 1
        return rows, torn

    # ---- grant ------------------------------------------------------------
    def runbook_sha(self):
        return sha256_file(self.runbook) if self.runbook.is_file() else None

    def record_grant(self, line=None, *, driver=None):
        """Only the operator records the grant, typing it on their own terminal (`cycle grant record`).

        An agent recording or renewing a grant is forbidden by the runbook; mechanically, this
        refuses unless stdin is an interactive TTY outside a driver environment, and the line
        is read from /dev/tty when not given.
        """
        terminal = self.tty()
        if line is None:
            line = read_operator_line()
        sha, days, runs = parse_grant_line(line)
        current = self.runbook_sha()
        refuse(current is not None, 'runbook is absent: %s' % self.runbook)
        refuse(sha == current, 'grant runbook sha differs from the current runbook')
        now = self.clock()
        with self.locked():
            path = self.state / 'grant.json'
            if path.exists():
                existing = self.grant_state(now)
                refuse(not existing['valid'], 'an active grant already exists')
                history = self.state / 'grants'
                history.mkdir(mode=0o700, exist_ok=True)
                old = read_json(path)
                os.rename(path, history / ('grant-%d-%s.json' % (int(old.get('start_unix', 0)), uuid.uuid4().hex[:8])))
                records.sync_dir(history)
                records.sync_dir(self.state)
            value = dict(schema=GRANT_SCHEMA, line=line[:-1] if line.endswith('\n') else line,
                         runbook=dict(path=str(self.runbook), sha256=sha), days=days, runs_per_day=runs,
                         start_unix=now, start=iso(now), expires_unix=now + days * 86400,
                         expires=iso(now + days * 86400), host_boot=records.host_boot(), recorded_via=terminal)
            records.publish(path, value)
        self.log('grant-record', 'RECORDED', driver=driver, detail=dict(days=days, runs_per_day=runs, runbook_sha256=sha))
        return value

    def grant_state(self, now=None):
        now = self.clock() if now is None else now
        path = self.state / 'grant.json'
        if not path.exists():
            return dict(valid=False, reason='NO_GRANT', grant=None)
        try:
            grant = read_json(path)
            sha, days, runs = parse_grant_line(grant['line'])
            ok = (grant['schema'] == GRANT_SCHEMA and grant['runbook']['sha256'] == sha and
                  type(grant.get('recorded_via')) is str and grant['recorded_via'] and
                  grant['days'] == days and grant['runs_per_day'] == runs and
                  abs(grant['expires_unix'] - grant['start_unix'] - days * 86400) < 1e-6)
        except (ValueError, KeyError, TypeError):
            ok = False
        if not ok:
            return dict(valid=False, reason='GRANT_RECORD_INVALID', grant=None)
        if now < grant['start_unix']:
            return dict(valid=False, reason='CLOCK_BEFORE_GRANT', grant=grant)
        if now >= grant['expires_unix']:
            return dict(valid=False, reason='GRANT_EXPIRED', grant=grant)
        if self.runbook_sha() != grant['runbook']['sha256']:
            return dict(valid=False, reason='RUNBOOK_SHA_MISMATCH', grant=grant)
        return dict(valid=True, reason='VALID', grant=grant)

    # ---- lease ------------------------------------------------------------
    def read_lease(self):
        path = self.state / 'lease.json'
        if not path.exists():
            return None
        value = read_json(path)
        refuse(type(value) is dict and value.get('schema') == LEASE_SCHEMA and
               set(value) == {'schema', 'owner', 'taken_unix', 'heartbeat_unix', 'open_effect', 'generation',
                              'previous_owner'}, 'lease record differs')
        return value

    @staticmethod
    def owner(driver, session, pid=None):
        refuse(driver in DRIVERS, 'driver must be one of %s' % (DRIVERS,))
        refuse(type(session) is str and SESSION_ID.fullmatch(session), 'invalid session id')
        pid = os.getppid() if pid is None else int(pid)
        return dict(driver=driver, session=session, host_pid=pid, host_boot=records.host_boot())

    @staticmethod
    def same(owner, driver, session):
        return owner is not None and owner['driver'] == driver and owner['session'] == session

    def lease_view(self, lease, now):
        if lease is None or lease['owner'] is None:
            return 'FREE'
        return 'STALE' if now - lease['heartbeat_unix'] > STALE_SECONDS else 'HELD'

    def take(self, driver, session, *, pid=None):
        me = self.owner(driver, session, pid)
        now = self.clock()
        with self.locked():
            lease = self.read_lease()
            view = self.lease_view(lease, now)
            if view == 'HELD' and self.same(lease['owner'], driver, session):
                lease['heartbeat_unix'] = now
                lease['owner']['host_pid'] = me['host_pid']
                atomic_replace(self.state / 'lease.json', lease)
                result = 'RENEWED'
            else:
                refuse(view != 'HELD', lambda: 'lease held by %s/%s with a live heartbeat' % (
                    lease['owner']['driver'], lease['owner']['session']))
                if view == 'STALE':
                    refuse(lease['open_effect'] is None,
                           lambda: 'stale lease has an open effect (%s); run `cycle recover`, never a new run'
                           % lease['open_effect'].get('run_id'))
                effect = lease['open_effect'] if lease else None
                refuse(effect is None, 'released lease still names an open effect; run `cycle recover`')
                lease = dict(schema=LEASE_SCHEMA, owner=me, taken_unix=now, heartbeat_unix=now, open_effect=None,
                             generation=(lease['generation'] + 1) if lease else 1,
                             previous_owner=lease['owner'] if lease else None)
                atomic_replace(self.state / 'lease.json', lease)
                result = 'TAKEN_STALE' if view == 'STALE' else 'TAKEN'
        self.log('lease-take', result, driver=driver, detail=dict(session=session, generation=lease['generation']))
        return lease

    def require_holder(self, driver, session, lease=None, now=None):
        now = self.clock() if now is None else now
        lease = self.read_lease() if lease is None else lease
        refuse(lease is not None and self.same(lease['owner'], driver, session), 'lease not held by this driver session')
        refuse(now - lease['heartbeat_unix'] <= STALE_SECONDS, 'own lease is stale; `cycle lease take` again')
        return lease

    def heartbeat(self, driver, session):
        now = self.clock()
        with self.locked():
            lease = self.read_lease()
            refuse(lease is not None and self.same(lease['owner'], driver, session),
                   'lease lost: held by another driver or released')
            lease['heartbeat_unix'] = now
            atomic_replace(self.state / 'lease.json', lease)
        return lease

    def ticker(self, driver, session, every=60.0):
        """Heartbeat callback for the backend poll loops of `run` and `recover` (throttled)."""
        last = [None]

        def tick():
            now = self.clock()
            if last[0] is None or not 0 <= now - last[0] < every:
                self.heartbeat(driver, session)
                last[0] = now
        return tick

    def release(self, driver, session):
        with self.locked():
            lease = self.read_lease()
            refuse(lease is not None and self.same(lease['owner'], driver, session), 'lease not held by this driver session')
            refuse(lease['open_effect'] is None, 'cannot release with an open effect; close or recover it first')
            lease['previous_owner'] = lease['owner']
            lease['owner'] = None
            atomic_replace(self.state / 'lease.json', lease)
        self.log('lease-release', 'RELEASED', driver=driver, detail=dict(session=session))
        return lease

    def set_effect(self, driver, session, effect):
        with self.locked():
            lease = self.require_holder(driver, session)
            refuse((lease['open_effect'] is None) != (effect is None), 'open effect transition differs')
            lease['open_effect'] = effect
            lease['heartbeat_unix'] = self.clock()
            atomic_replace(self.state / 'lease.json', lease)
        return lease

    # ---- outputs scans ----------------------------------------------------
    def dispatch_intents(self):
        rows = []
        for intent in sorted(self.outputs.glob('*/terminal-tool-dispatch-v1/intent.json')):
            try:
                value = read_json(intent)
                task = Path(value['task']['path'])
            except (ValueError, KeyError, TypeError, OSError):
                rows.append(dict(intent=str(intent), task=None, closed=None, mtime=intent.lstat().st_mtime))
                continue
            closed = task.parent / 'closed.json'
            rows.append(dict(intent=str(intent), task=str(task), closed=str(closed) if closed.exists() else None,
                             mtime=intent.lstat().st_mtime))
        return rows

    def transfers_today(self, now=None):
        """Candidate BOOT transfers since local midnight (dispatch time; unclosed counts as one)."""
        now = self.clock() if now is None else now
        midnight = local_midnight(now)
        counted = {}
        for row in self.dispatch_intents():
            if row['mtime'] < midnight:
                continue
            count = 1
            if row['closed']:
                try:
                    count = int(read_json(row['closed'])['original_N_transfers_total'])
                except (ValueError, KeyError, TypeError):
                    count = 1
            counted[row['task'] or row['intent']] = count
        rows, _ = self.log_rows()
        for row in rows:
            if row['step'] == 'dispatch' and row['result'] == 'STARTED' and row['unix'] >= midnight:
                key = (row.get('detail') or {}).get('task') or row['run_id']
                counted.setdefault(key, 1)
        return sum(counted.values()), sorted(counted)

    def last_closed(self):
        best = None
        for path in self.outputs.glob('*/task-*/closed.json'):
            mtime = path.lstat().st_mtime
            if best is None or mtime > best[0]:
                best = (mtime, path)
        if best is None:
            return None
        try:
            value = read_json(best[1])
        except ValueError:
            return dict(path=str(best[1]), readable=False)
        return dict(path=str(best[1]), mtime=best[0], terminal_state=value.get('terminal_state'),
                    scientific_status=value.get('scientific_status'), recovered=value.get('recovered'))

    def last_health(self):
        """Newest session property record (written by session readiness beside its health.json)."""
        best = None
        for path in self.outputs.glob('*/task-*/ready-*/session-properties.json'):
            mtime = path.lstat().st_mtime
            if best is None or mtime > best[0]:
                best = (mtime, path)
        return None if best is None else best[1]

    @staticmethod
    def precondition(health_path):
        """ro.boot.debug_level LOW and battery temperature recorded in a session health read."""
        if health_path is None:
            return dict(ok=False, reason='NOT_YET_RECORDED', health=None)
        try:
            properties = read_json(health_path)
        except (ValueError, OSError):
            return dict(ok=False, reason='HEALTH_UNREADABLE', health=str(health_path))
        level = properties.get('debug_level')
        if level is None:
            return dict(ok=False, reason='DEBUG_LEVEL_NOT_RECORDED', health=str(health_path))
        if str(level).strip().lower() != DEBUG_LEVEL_LOW:
            return dict(ok=False, reason='DEBUG_LEVEL_NOT_LOW', debug_level=level, health=str(health_path))
        temp = properties.get('battery_temp_decic')
        if temp is None:
            return dict(ok=False, reason='BATTERY_TEMP_NOT_RECORDED', health=str(health_path))
        try:
            celsius = int(temp) / 10
        except (TypeError, ValueError):
            return dict(ok=False, reason='BATTERY_TEMP_INVALID', health=str(health_path))
        if not BATTERY_TEMP_C[0] <= celsius <= BATTERY_TEMP_C[1]:
            return dict(ok=False, reason='BATTERY_TEMP_OUT_OF_RANGE', battery_temp_c=celsius, health=str(health_path))
        return dict(ok=True, reason='OK', debug_level=level, battery_temp_c=celsius, health=str(health_path))

    # ---- status -----------------------------------------------------------
    def status(self):
        now = self.clock()
        lease = self.read_lease() if (self.state / 'lease.json').exists() else None
        grant = self.grant_state(now)
        today, today_keys = self.transfers_today(now)
        runs = grant['grant']['runs_per_day'] if grant['valid'] else 0
        unclosed = [row for row in self.dispatch_intents() if row['closed'] is None]
        health = self.last_health()
        _, torn = self.log_rows()
        value = dict(
            schema='s22plus-autonomous-cycle-status-v1', time=iso(now),
            lease=dict(state=self.lease_view(lease, now), owner=lease['owner'] if lease else None,
                       heartbeat_age_s=(now - lease['heartbeat_unix']) if lease and lease['owner'] else None,
                       generation=lease['generation'] if lease else 0),
            open_effect=lease['open_effect'] if lease else None,
            unclosed_dispatches=[row['intent'] for row in unclosed],
            last_closed=self.last_closed(),
            transfers_today=today, transfers_today_keys=today_keys,
            grant=dict(valid=grant['valid'], reason=grant['reason'],
                       expires=grant['grant']['expires'] if grant['grant'] else None,
                       runs_per_day=grant['grant']['runs_per_day'] if grant['grant'] else None),
            remaining_runs_today=max(0, runs - today),
            precondition=self.precondition(health),
            session_contract='ADOPTED' if self.contract.is_file() and SESSION_HEADING in self.contract.read_bytes()
            else 'NOT_ADOPTED',
            w3_qualification=self.w3_state(), adapter_wired=self.adapter.wired, log_torn_lines=torn)
        lc = value['last_closed']
        value['human'] = 'lease=%s%s effect=%s grant=%s today=%d/%s remaining=%d last_closed=%s precondition=%s contract=%s%s' % (
            value['lease']['state'],
            ('(%s/%s)' % (lease['owner']['driver'], lease['owner']['session'])) if lease and lease['owner'] else '',
            (value['open_effect'] or {}).get('run_id', 'none'),
            ('valid until ' + value['grant']['expires']) if grant['valid'] else grant['reason'],
            today, grant['grant']['runs_per_day'] if grant['grant'] else '-', value['remaining_runs_today'],
            ('%s:%s' % (Path(lc['path']).parents[1].name, lc.get('terminal_state'))) if lc else 'none',
            value['precondition']['reason'], value['session_contract'], ' UNCLOSED_DISPATCH' if unclosed else '')
        value['human'] += ' w3=%s' % value['w3_qualification'].split(':')[0]
        return value

    def w3_state(self):
        try:
            w3_qualified(self.root)
            return 'QUALIFIED'
        except (Refused, ImportError) as error:
            return 'NOT_QUALIFIED: %s' % error

    # ---- candidate manifest, denycheck, qualify ---------------------------
    def manifest(self, candidate):
        candidate = Path(candidate).resolve(strict=True)
        path = candidate / MANIFEST
        refuse(path.is_file(), 'candidate manifest %s is absent' % MANIFEST)
        value = read_json(path)
        refuse(type(value) is dict and value.get('schema') == CANDIDATE_SCHEMA, 'candidate manifest schema differs')
        for key in ('candidate_id', 'ap', 'ap_sha256', 'init', 'initramfs', 'kernel', 'dtb', 'steps'):
            refuse(key in value, 'candidate manifest lacks %s' % key)

        def resolve(item):
            item = Path(item)
            return item if item.is_absolute() else candidate / item
        value['_dir'] = candidate
        value['_path'] = path
        value['_sha256'] = sha256_file(path)
        for key in ('ap', 'init', 'initramfs', 'kernel', 'dtb', 'odin_result', 'seal_result'):
            if value.get(key):
                value['_' + key] = resolve(value[key])
        import s22plus_mainline_m4_v1 as m4
        study = m4.v2_by_ap(value['ap_sha256'])
        value['_study'] = study
        if study is not None:
            refuse(value['steps'] is None and candidate == (self.root/study.delivery).parent and
                   value.get('_seal_result') == self.root/study.delivery, 'expected registered study with null steps')
            receipt, sealed = m4.delivery(self.root, study)
            refuse(sealed['ap']['sha256'] == study.ap and Path(sealed['ap']['path']) == value['_ap'] and
                   sealed['variant'] == 'SESSION' and sealed['steps'] is None and
                   value.get('_odin_result') == Path(sealed['odin']['path']), 'wrong registered study inputs')
            m4.session_study(self.root, dict(ap=sealed['ap'], qualification=receipt))
            value['_runtime'] = sealed['runtime_sources']
        return value

    def known_modules(self):
        value = read_json(self.allowlist)
        refuse(value.get('schema') == 's22plus-autonomous-module-allowlist-v1' and type(value.get('modules')) is dict and
               all(type(row) is dict and type(row.get('sha256')) is list for row in value['modules'].values()),
               'known module list differs')
        return {name: set(row['sha256']) for name, row in value['modules'].items()}

    def base_inputs(self):
        """The pinned diff base (WATCHDOG_W12 kernel and the SMP v1 DTB), sha-checked."""
        rows, findings = {}, []
        for key in ('kernel', 'dtb'):
            spec = self.base[key]
            path = Path(spec['path'])
            path = path if path.is_absolute() else self.root / path
            try:
                data = path.read_bytes()
            except OSError as error:
                findings.append('diff base %s unreadable: %s' % (key, error))
                continue
            if hashlib.sha256(data).hexdigest() != spec['sha256']:
                findings.append('diff base %s differs from its pin' % key)
                continue
            rows[key] = data
        return rows, findings

    def inspect(self, manifest):
        """Mechanical inspection of the flashed BOOT payload (s22plus_autonomous_inspect_v1)."""
        import s22plus_autonomous_inspect_v1 as ins
        payload, binding, files, entries, facts = [], [], [], [], {}
        out = dict(payload=payload, binding=binding, files=files, entries=entries, facts=facts, blobs={},
                   config=None, base={}, base_config=None)
        try:
            ap = manifest['_ap'].read_bytes()
            if hashlib.sha256(ap).hexdigest() != manifest['ap_sha256']:
                payload.append('AP sha256 differs from manifest')
            boot = ins.unpack_boot(ap)
        except (OSError, ins.InspectError) as error:
            payload.append('BOOT payload not inspected: %s' % error)
            binding.append('BOOT payload not inspected')
            return out
        facts['boot'] = dict(member=boot['member'], header=boot['header'], image_sha256=boot['image_sha256'],
                             ramdisk_sha256=ins.sha256(boot['ramdisk']), avb=boot['avb'])
        blobs = out['blobs']
        for key in ('kernel', 'dtb', 'initramfs', 'init'):
            try:
                blobs[key] = Path(manifest['_' + key]).read_bytes()
            except (OSError, KeyError) as error:
                binding.append('manifest %s unreadable: %s' % (key, error))
        if binding:
            return out
        layout, found = ins.locate(boot['kernel'], {k: blobs[k] for k in ('kernel', 'dtb', 'initramfs')})
        binding.extend(found)
        facts['layout'] = layout
        try:
            parsed, segments = ins.initramfs_entries(blobs['initramfs'])
            entries.extend(dict(e, origin='initramfs') for e in parsed)
            facts['initramfs_segments'] = segments
        except ins.InspectError as error:
            binding.append('initramfs: %s' % error)
        inits = [e for e in entries if e['name'].lstrip('./') == 'init' and stat.S_ISREG(e['mode'])]
        if not inits or hashlib.sha256(inits[-1]['data']).digest() != hashlib.sha256(blobs['init']).digest():
            binding.append('flashed initramfs /init differs from the manifest init')
        ramdisk_sha = ins.sha256(boot['ramdisk'])
        if ramdisk_sha == self.base['boot_ramdisk_sha256']:
            facts['boot_ramdisk'] = 'RETAINED_BASE_RAMDISK'
        else:
            facts['boot_ramdisk'] = 'CANDIDATE_RAMDISK'
            try:
                kind = ins.compression_of(boot['ramdisk'][:8])
                raw = boot['ramdisk']
                if kind is not None:
                    raw, used = ins.decode_stream(kind, raw)
                    if any(boot['ramdisk'][used:]):
                        raise ins.InspectError('data after the ramdisk %s stream' % kind)
                parsed, _ = ins.initramfs_entries(raw)
                entries.extend(dict(e, origin='boot-ramdisk', name='boot-ramdisk/' + e['name']) for e in parsed)
            except ins.InspectError as error:
                binding.append('boot ramdisk: %s' % error)
        for entry in entries:
            if not stat.S_ISREG(entry['mode']):
                continue
            try:
                files.extend(ins.expand(entry['name'], entry['data']))
            except ins.InspectError as error:
                binding.append('%s: %s' % (entry['name'], error))
        out['config'] = ins.ikconfig(blobs['kernel'])
        if out['config'] is None:
            binding.append('flashed Image carries no embedded kernel config (CONFIG_IKCONFIG)')
        base, missing = self.base_inputs()
        binding.extend(missing)
        out['base'] = base
        out['base_config'] = ins.ikconfig(base['kernel']) if 'kernel' in base else None
        if 'kernel' in base and out['base_config'] is None:
            binding.append('diff base Image carries no embedded kernel config')
        reviewed = manifest.get('reviewed_files') or {}
        facts['storage'] = dict(
            reviewed_files=reviewed,
            block_nodes=ins.block_nodes(entries),
            ufs_mmio=[hit for name, data in files for hit in ins.ufs_mmio(name, data)],
            storage_config=ins.storage_config(out['config']),
            config_diff=ins.config_diff(out['base_config'], out['config']) if out['config'] else None,
            dtb_sha256=ins.sha256(blobs['dtb']), dtb_matches_base=blobs['dtb'] == base.get('dtb'),
            dt_storage_nodes=ins.dt_storage_nodes(blobs['dtb']),
            image_sha256=ins.sha256(blobs['kernel']), image_matches_base=blobs['kernel'] == base.get('kernel'),
            overlays=list(manifest.get('overlays') or []))
        return out

    def denycheck(self, candidate, *, inspection=None):
        manifest = self.manifest(candidate)
        insp = inspection or self.inspect(manifest)
        files = insp['files']
        classes = [self._class('payload_only_boot', insp['payload']),
                   self._class('boot_binding', insp['binding'], facts={k: insp['facts'].get(k) for k in
                                                                       ('boot', 'layout', 'boot_ramdisk')})]
        # block_references: the reviewed UFS admission is pinned in code, never taken from the manifest.
        reviewed = manifest.get('reviewed_files') or {}
        runtime = manifest['_runtime'] if manifest['_study'] else None
        duration = sustained_profile(insp['entries'], runtime)
        findings, exempt = [], []
        for name, data in files:
            hits = sorted({hit.decode('latin-1') for hit in BLOCK_REFERENCE.findall(data)})
            if not hits:
                continue
            digest = hashlib.sha256(data).hexdigest()
            if duration and name=='g0q_ml030.ko' and digest==SUSTAIN_MEMBERS[name]:
                exempt.append(dict(file=name,reason='exact sustained B-only PC_TEN profile',hits=hits))
            elif digest in UFS_ADMISSION_SHA256:
                exempt.append(dict(file=name, reason='pinned reviewed UFS admission', hits=hits))
            elif type(reviewed.get(name)) is dict and reviewed[name].get('sha256') == digest:
                exempt.append(dict(file=name, reason='manifest reviewed_files (storage_partitions review)', hits=hits))
            else:
                findings.append(dict(file=name, sha256=digest, hits=hits))
        classes.append(self._class('block_references', findings, exempt=exempt))
        # module_allowlist: modules by name AND sha256 of their ELF bytes.
        findings, identities = [], {}
        try:
            known = self.known_modules()
        except (OSError, ValueError, Refused) as error:
            known = {}
            findings.append('known module list unreadable: %s' % error)
        import s22plus_autonomous_inspect_v1 as ins
        for name, data in files:
            extents = ins.elf_modules(data)
            for offset, blob in extents:
                names, unresolved = modinfo_names(blob)
                if len(names) != 1 or unresolved:
                    findings.append(dict(file=name, offset=offset, unresolved_modinfo=sorted(names)))
                    continue
                identities.setdefault((names.pop(), hashlib.sha256(blob).hexdigest()), []).append(name)
            for magic in re.finditer(rb'vermagic=', data):
                if not any(o <= magic.start() < o + len(b) for o, b in extents):
                    findings.append(dict(file=name, offset=magic.start(), reason='modinfo outside a module ELF'))
        unknown = sorted('%s@%s' % (n, s) for n, s in identities if s not in known.get(n, ()))
        for module, pins in WATCHDOG_MODULES.items():
            if not any(n == module and s in pins for n, s in identities):
                findings.append(dict(module=module, reason='session candidates carry the pinned watchdog module'))
        if runtime is not None:
            for module, name in (('g0q_wdt_lifecycle', 'reg.ko'), ('gunyah_wdt', 'driver.ko')):
                if runtime.get(name, {}).get('sha256') not in WATCHDOG_MODULES[module]:
                    findings.append(dict(module=module, reason='wrong registered watchdog member'))
        if not admission_consistent(identities, duration, insp['entries'], runtime):
            findings.append(dict(module=UFS_ADMISSION_MODULE, reason='mismatched or duplicate UFS admission'))
        classes.append(self._class('module_allowlist', findings,
                                   modules=sorted('%s@%s' % key for key in identities), unknown_modules=unknown))
        review_classes = [name for name, mode, _ in DENYLIST_CLASSES if mode == 'NEEDS_REVIEW']
        mechanical_fail = [c['name'] for c in classes if c['result'] == 'FAIL']
        review, review_findings = (None, ['mechanical failure: %s' % mechanical_fail]) if mechanical_fail else \
            self.denylist_review(manifest, review_classes, unknown, insp)
        for name, mode, text in DENYLIST_CLASSES:
            if mode != 'NEEDS_REVIEW':
                continue
            verdict = review['classes'][name]['verdict'] if review else None
            extra = dict(facts=insp['facts'].get('storage')) if name == 'storage_partitions' else {}
            classes.append(dict(name=name, mode=mode, text=text, findings=[],
                                result='PASS_REVIEWED' if verdict == 'PASS' else 'NEEDS_REVIEW', **extra))
        status = 'FAIL' if mechanical_fail else 'BLOCKED_REVIEW_REQUIRED' if review is None else 'PASS'
        path = manifest['_dir'] / DENYLIST_REVIEW
        return dict(schema=DENY_SCHEMA, candidate=manifest['candidate_id'], manifest_sha256=manifest['_sha256'],
                    ap_sha256=manifest['ap_sha256'], status=status, failed=mechanical_fail, classes=classes,
                    unknown_modules=unknown,
                    review=review and dict(path=str(path), sha256=sha256_file(path), reviewer=review['reviewer']),
                    review_findings=review_findings,
                    review_required=review_classes + (['unknown_modules'] if unknown else []),
                    mechanical=[c['name'] for c in classes if c['mode'].startswith('MECHANICAL')])

    # ---- recorded independent review ---------------------------------------
    def review_inputs(self, manifest, insp):
        """Everything the reviewer is shown: stage path -> bytes (sources copied, the rest derived)."""
        import s22plus_autonomous_inspect_v1 as ins
        rows, total = {}, 0

        def add(name, data):
            nonlocal total
            refuse(name not in rows, 'review input %s appears twice' % name)
            refuse(len(data) <= REVIEW_FILE_LIMIT, 'review input %s exceeds %d bytes' % (name, REVIEW_FILE_LIMIT))
            total += len(data)
            refuse(total <= REVIEW_TOTAL_LIMIT and len(rows) < REVIEW_COUNT_LIMIT, 'review inputs exceed their bound')
            rows[name] = data
        sources = manifest.get('sources')
        refuse(type(sources) is list and sources, 'candidate manifest lists no sources for the review')
        for label, key in (('candidate', 'sources'), ('overlays', 'overlays'), ('base', 'diff_base')):
            for item in manifest.get(key) or []:
                path = Path(item)
                path = path if path.is_absolute() else manifest['_dir'] / path
                refuse(path.exists() and not path.is_symlink(), 'review %s %s is absent or a link' % (key, item))
                members = [path] if path.is_file() else sorted(p for p in path.rglob('*') if p.is_file() or p.is_symlink())
                for member in members:
                    refuse(not member.is_symlink(), 'review %s contains a link: %s' % (key, member))
                    rel = path.name if member == path else '%s/%s' % (path.name, member.relative_to(path))
                    add('%s/%s' % (label, rel), member.read_bytes())
        refuse(insp['config'] is not None and insp['base_config'] is not None and 'dtb' in insp['base'],
               'review needs the flashed kernel config and the pinned diff base')
        add('flashed/kernel.config', insp['config'].encode())
        add('flashed/dtb', insp['blobs']['dtb'])
        add('flashed/config.diff', ('\n'.join(ins.config_diff(insp['base_config'], insp['config'])) + '\n').encode())
        add('base/pinned/kernel.config', insp['base_config'].encode())
        add('base/pinned/dtb', insp['base']['dtb'])
        add('facts/inspection.json', records.canonical(dict(facts=insp['facts'], payload=insp['payload'],
                                                            binding=insp['binding'])))
        return rows

    def review(self, candidate, driver, *, reviewer=None, timeout=3600):
        """Run the automated independent-model review as a recorded subprocess (`cycle review`)."""
        refuse(driver in DRIVERS, 'driver must be one of %s' % (DRIVERS,))
        reviewer = dict(reviewer or DEFAULT_REVIEWER)
        check_reviewer(reviewer, driver)
        manifest = self.manifest(candidate)
        seal = manifest.get('_seal_result')
        refuse(not (seal and (Path(seal).parent / 'session-release.json').exists()),
               'candidate is already registered; its review is frozen')
        insp = self.inspect(manifest)
        mechanical = self.denycheck(candidate, inspection=insp)
        refuse(not mechanical['failed'], lambda: 'mechanical denylist failure first: %s' % mechanical['failed'])
        inputs = self.review_inputs(manifest, insp)
        review_classes = [name for name, mode, _ in DENYLIST_CLASSES if mode == 'NEEDS_REVIEW']
        folder = manifest['_dir'] / 'cycle-review'
        folder.mkdir(mode=0o700, exist_ok=True)
        ordinal = len(list(folder.glob('attempt-*'))) + 1
        attempt = folder / ('attempt-%04d' % ordinal)
        attempt.mkdir(mode=0o700)
        stage = attempt / 'stage'
        for name, data in inputs.items():
            target = stage / name
            target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            target.write_bytes(data)
        prompt = review_prompt(manifest, review_classes, mechanical['unknown_modules'], sorted(inputs))
        (attempt / 'prompt.txt').write_text(prompt)
        argv = [part.replace('{prompt}', prompt) for part in reviewer['argv']]
        started = self.clock()
        stdout, stderr = attempt / 'stdout', attempt / 'stderr'
        try:
            with open(stdout, 'xb') as out, open(stderr, 'xb') as err:
                code = self.runner(argv, cwd=stage, stdin=subprocess.DEVNULL, stdout=out, stderr=err,
                                   timeout=timeout, check=False).returncode
        except subprocess.TimeoutExpired:
            code = None
        try:
            parsed = parse_review_output(stdout.read_bytes(), review_classes, mechanical['unknown_modules'])
            problem = None
        except (ValueError, Refused) as error:
            parsed, problem = None, str(error)
        sources = {name: hashlib.sha256(data).hexdigest() for name, data in inputs.items()}
        receipt = records.publish(attempt / 'receipt.json', dict(
            schema=REVIEW_RECEIPT_SCHEMA, candidate_ap_sha256=manifest['ap_sha256'], driver=driver,
            family=reviewer['family'], model=reviewer.get('model'), argv0=Path(argv[0]).name,
            argv_template=reviewer['argv'], cwd=str(stage), prompt_sha256=hashlib.sha256(prompt.encode()).hexdigest(),
            returncode=code, stdout=raw_receipt(stdout), stderr=raw_receipt(stderr), reviewed_sources=sources,
            started_unix=started, ended_unix=self.clock(), parse_problem=problem))
        result = 'RECORDED' if parsed is not None and code == 0 else 'NO_VERDICT'
        if result == 'RECORDED':
            value = dict(schema=DENYLIST_REVIEW_SCHEMA, candidate_ap_sha256=manifest['ap_sha256'],
                         reviewer=dict(family=reviewer['family'], model=reviewer.get('model'), argv0=Path(argv[0]).name),
                         independent=True, verdict=parsed['verdict'], classes=parsed['classes'],
                         unknown_modules=parsed['unknown_modules'], reviewed_sources=sources, receipt=receipt,
                         recorded_by='cycle review')
            atomic_replace(manifest['_dir'] / DENYLIST_REVIEW, value)
        self.log('review', result, driver=driver, detail=dict(candidate=manifest['candidate_id'], attempt=ordinal,
                                                              receipt_sha256=receipt['sha256'],
                                                              verdict=parsed and parsed['verdict'], problem=problem))
        return dict(result=result, attempt=ordinal, receipt=receipt, verdict=parsed and parsed['verdict'],
                    returncode=code, problem=problem)

    def denylist_review(self, manifest, review_classes, unknown, insp):
        """The review `cycle review` recorded for this exact AP and these exact inputs, re-derived from its raw output."""
        path = manifest['_dir'] / DENYLIST_REVIEW
        if not path.is_file():
            return None, ['%s is absent: run `cycle review`' % DENYLIST_REVIEW]
        try:
            value = read_json(path)
            refuse(type(value) is dict and set(value) == DENYLIST_REVIEW_KEYS, 'review fields differ')
            refuse(value['schema'] == DENYLIST_REVIEW_SCHEMA and value['recorded_by'] == 'cycle review' and
                   value['independent'] is True, 'review is not a `cycle review` record')
            refuse(value['candidate_ap_sha256'] == manifest['ap_sha256'], 'review names another AP')
            receipt_path = Path(value['receipt']['path'])
            refuse(receipt_path.parent.parent == manifest['_dir'] / 'cycle-review' and receipt_path.name == 'receipt.json',
                   'review receipt is not this candidate\'s `cycle review` attempt')
            receipt = records.read(records.verify(value['receipt']))
            check_reviewer(dict(family=receipt['family'], argv=receipt['argv_template']), receipt['driver'])
            refuse(receipt['schema'] == REVIEW_RECEIPT_SCHEMA and receipt['returncode'] == 0 and
                   receipt['candidate_ap_sha256'] == manifest['ap_sha256'] and
                   value['reviewer'] == dict(family=receipt['family'], model=receipt['model'], argv0=receipt['argv0']),
                   'review receipt differs')
            parsed = parse_review_output(raw_verify(receipt['stdout']), review_classes, unknown)
            refuse(dict(verdict=value['verdict'], classes=value['classes'], unknown_modules=value['unknown_modules']) ==
                   parsed, 'review verdict differs from the reviewer\'s raw output')
            rows, _ = self.log_rows()
            refuse(any(r['step'] == 'review' and r['result'] == 'RECORDED' and
                       (r.get('detail') or {}).get('receipt_sha256') == value['receipt']['sha256'] for r in rows),
                   'review is not in the cycle log')
            expected = {name: hashlib.sha256(data).hexdigest()
                        for name, data in self.review_inputs(manifest, insp).items()}
            if manifest['_study']:
                prompt = review_prompt(manifest, review_classes, unknown, sorted(expected))
                refuse(receipt['prompt_sha256'] == records.digest(prompt.encode()), 'watchdog branch review differs')
            refuse(receipt['reviewed_sources'] == value['reviewed_sources'] == expected,
                   'reviewed sources, config, DTB or diff base changed since the review')
        except (ValueError, KeyError, TypeError, OSError) as error:
            return None, [str(error)]
        findings = []
        if value['verdict'] != 'PASS':
            findings.append('review verdict is %r' % value['verdict'])
        for name in review_classes:
            if value['classes'][name]['verdict'] != 'PASS':
                findings.append('class %s lacks a PASS review' % name)
        for name in unknown:
            if value['unknown_modules'][name]['verdict'] != 'PASS':
                findings.append('unknown module %s lacks a PASS review' % name)
        return (None if findings else value), findings

    @staticmethod
    def _class(name, findings, **extra):
        mode, text = next((m, t) for n, m, t in DENYLIST_CLASSES if n == name)
        return dict(name=name, mode=mode, text=text, result='FAIL' if findings else 'PASS', findings=findings, **extra)

    def qualify(self, candidate, *, driver=None):
        manifest = self.manifest(candidate)
        study = manifest['_study']
        steps = [] if study else manifest['steps']
        refuse(type(steps) is list and (steps or study), 'manifest steps must be a non-empty list')
        for step in steps:
            refuse(type(step) is dict and step.get('class') in STEP_CLASSES and type(step.get('argv')) is list and
                   step['argv'] and all(type(a) is str for a in step['argv']) and
                   SESSION_ID.fullmatch(step.get('name', '')), 'malformed qualify step %r' % (step,))
            check_step_argv(step)
        for wanted in ('h0', 'vm', 'odin', 'seal'):
            refuse(study or any(s['class'] == wanted for s in steps), 'manifest lacks a %s step' % wanted)
        folder = manifest['_dir'] / 'cycle-qualify'
        folder.mkdir(mode=0o700, exist_ok=True)
        ordinal = len(list(folder.glob('attempt-*.json'))) + 1
        attempt = folder / ('attempt-%04d' % ordinal)
        attempt.mkdir(mode=0o700)
        results, status = [], 'PASS'
        ordered = [s for c in STEP_CLASSES[:3] for s in steps if s['class'] == c]
        for step in ordered:
            if step['class'] == 'vm' and not self.tap.exists():
                results.append(dict(name=step['name'], cls='vm', result='UNAVAILABLE_NO_TAP', tap=str(self.tap)))
                self.log('qualify-vm', 'UNAVAILABLE_NO_TAP', driver=driver, detail=dict(candidate=manifest['candidate_id']))
                status = 'INCOMPLETE' if status == 'PASS' else status
                continue
            results.append(self.h0.step(step, manifest['_dir'], attempt))
            if results[-1]['result'] != 'PASS':
                status = 'FAIL'
        if study:
            # Recheck the registered H0, VM and isolated Odin evidence without rerunning producers.
            import s22plus_mainline_m4_v1 as m4
            image = m4.image_for(self.root, study)
            m4.binding(self.root, image, artifact_bytes=True)
            sealed = records.read(records.verify(image['qualification']))
            results.extend(dict(name='registered-'+cls, cls=cls, result='PASS', evidence=sealed[key])
                           for cls, key in (('h0', 'qualification'), ('vm', 'qemu'), ('odin', 'odin')))
        results.append(self._odin_binding(manifest))
        if results[-1]['result'] != 'PASS':
            status = 'FAIL'
        deny = self.denycheck(candidate)
        records.publish(attempt / 'denycheck.json', deny)
        if deny['status'] != 'PASS':
            status = 'FAIL'
        if status == 'PASS':
            for step in (s for s in steps if s['class'] == 'seal'):
                results.append(self.h0.step(step, manifest['_dir'], attempt))
                if results[-1]['result'] != 'PASS':
                    status = 'FAIL'
            if status == 'PASS':
                results.append(self._seal_binding(manifest))
                if results[-1]['result'] != 'PASS':
                    status = 'FAIL'
        else:
            results.append(dict(name='seal', cls='seal', result='NOT_RUN', reason='earlier qualification incomplete'))
        value = dict(schema=QUALIFY_SCHEMA, candidate=manifest['candidate_id'], attempt=ordinal,
                     manifest=dict(path=str(manifest['_path']), sha256=manifest['_sha256']),
                     ap=dict(path=str(manifest['_ap']), sha256=manifest['ap_sha256']),
                     status=status, steps=results, denycheck=deny['status'], denylist_review=deny['review'],
                     time=iso(self.clock()), device_actions=0)
        receipt = records.publish(folder / ('attempt-%04d.json' % ordinal), value)
        self.log('qualify', status, driver=driver, detail=dict(candidate=manifest['candidate_id'], attempt=ordinal))
        return dict(value, receipt=receipt)

    def _odin_binding(self, manifest):
        path = manifest.get('_odin_result')
        try:
            value = read_json(path)
            ok = (value.get('status') == 'ODIN_ACCEPTED_AP_NO_DEVICE' and value.get('device_actions') == 0 and
                  value['ap']['sha256'] == manifest['ap_sha256'])
        except (TypeError, ValueError, KeyError, OSError):
            ok = False
        return dict(name='odin-binding', cls='odin', result='PASS' if ok else 'FAIL', path=str(path))

    def _seal_binding(self, manifest):
        path = manifest.get('_seal_result')
        try:
            receipt=records.pin(path)
            value=read_json(path)
            ok=value['ap']['sha256']==manifest['ap_sha256']
            runtime=value.get('runtime_sources',{})
            study = manifest.get('_study')
            if (study or 'lan_seconds' in value or
                    runtime.get('init',{}).get('sha256') in SUSTAIN_INIT or
                    runtime.get('g0q_ml030.ko',{}).get('sha256')==SUSTAIN_MEMBERS['g0q_ml030.ko'] or
                    sha256_file(manifest['_init']) in SUSTAIN_INIT):
                inspected=self.inspect(manifest)
                if study:
                    duration = sustained_profile(inspected['entries'], runtime)
                    ok = ok and receipt['sha256'] == study.seal and runtime == manifest['_runtime']
                else:
                    duration = sustained_profile(inspected['entries'])
                ok=(ok and not inspected['payload'] and not inspected['binding'] and
                    type(value.get('lan_seconds')) is int and duration in (180,360,610) and
                    duration==value['lan_seconds'] and value['variant']=='SESSION' and
                    all(runtime[key]['sha256']==hashlib.sha256(inspected['blobs'][key]).hexdigest()
                        for key in ('init','initramfs','kernel','dtb')) and
                    (study is not None or all(runtime[key]['sha256']==sha for key,sha in SUSTAIN_MEMBERS.items()
                                              if key!='network/lease')))
            ok=ok and receipt==records.pin(path)
        except (AttributeError,TypeError,ValueError,KeyError,OSError,records.SessionError):
            ok=False
        return dict(name='seal-binding', cls='seal', result='PASS' if ok else 'FAIL', path=str(path),
                    sha256=receipt['sha256'] if ok else None)

    def latest_qualification(self, manifest):
        attempts = sorted((manifest['_dir'] / 'cycle-qualify').glob('attempt-*.json'))
        refuse(attempts, 'candidate has no qualification attempt')
        value = read_json(attempts[-1])
        refuse(value['status'] == 'PASS', 'latest qualification is %s' % value['status'])
        refuse(value['manifest']['sha256'] == manifest['_sha256'], 'manifest changed after qualification')
        refuse(sha256_file(manifest['_ap']) == manifest['ap_sha256'] == value['ap']['sha256'],
               'AP changed after qualification')
        return dict(value, receipt=records.pin(attempts[-1]))

    # ---- run / close / recover --------------------------------------------
    def run_gates(self, driver, session, *, now):
        lease = self.require_holder(driver, session, now=now)
        refuse(lease['open_effect'] is None,
               lambda: 'an effect is open (%s); close or recover it' % lease['open_effect'].get('run_id'))
        grant = self.grant_state(now)
        refuse(grant['valid'], 'grant invalid: %s (H0 only)' % grant['reason'])
        count, _ = self.transfers_today(now)
        refuse(count < grant['grant']['runs_per_day'], 'daily cap reached (%d/%d); H0 until local midnight'
               % (count, grant['grant']['runs_per_day']))
        unclosed = [row['intent'] for row in self.dispatch_intents() if row['closed'] is None]
        refuse(not unclosed, lambda: 'unclosed dispatch exists: %s' % unclosed[0])
        # The binding check is on the fresh readiness record inside `run`; a recorded
        # failing check refuses earlier. No record yet (first session run) proceeds to readiness.
        pre = self.precondition(self.last_health())
        refuse(pre['ok'] or pre['reason'] == 'NOT_YET_RECORDED', lambda: 'device precondition not met: %s' % pre['reason'])
        return grant['grant']

    def session_contract(self):
        """The pinned target contract must carry the session heading (adopted with rev135)."""
        refuse(self.contract.is_file() and SESSION_HEADING in self.contract.read_bytes(),
               'target contract lacks "%s": session runs refuse until it is adopted' % SESSION_HEADING.decode())
        return records.pin(self.contract)

    def last_healthy_closed(self):
        newest = None
        for path in self.outputs.glob('*/task-1/closed.json'):
            mtime = path.lstat().st_mtime
            if newest is None or mtime > newest[0]:
                newest = (mtime, path)
        refuse(newest is not None, 'no closed predecessor run')
        value = read_json(newest[1])
        refuse(value.get('terminal_state') == 'ANDROID_CLOSED_HEALTHY' and
               value.get('original_A_transfers_total') == value.get('original_N_transfers_total') == 1,
               lambda: 'latest closed run %s is not a healthy one-candidate close' % newest[1])
        return newest[1]

    def allocate_owner(self, now):
        day = time.strftime('%Y%m%d', time.localtime(now))
        taken = [int(p.name.rsplit('-', 1)[1]) for p in self.outputs.glob(OWNER_PREFIX + day + '-*')
                 if p.name.rsplit('-', 1)[1].isdigit()]
        return self.outputs / ('%s%s-%d' % (OWNER_PREFIX, day, max(taken, default=0) + 1))

    def register(self, manifest, qualification, now):
        """Seal the session release beside the candidate delivery (once per candidate: no replay)."""
        seal = manifest.get('_seal_result')
        refuse(seal is not None and seal.is_file(), 'candidate has no sealed delivery')
        delivery = records.pin(seal)
        checked_seal=self._seal_binding(manifest)
        refuse(checked_seal['result']=='PASS' and checked_seal['sha256']==delivery['sha256'] and
               qualification['steps'][-1]==checked_seal and records.pin(seal)==delivery,
               'delivery or its binding changed since qualification')
        study = manifest['_study']
        if study:
            import consumed_candidate_registry_v1 as registry
            import s22plus_mainline_m4_v1 as m4
            from s22plus_native_adapter_v3 import image_identity
            image = m4.image_for(self.root, study)
            m4.binding(self.root, image, artifact_bytes=True)
            with registry.target_session_lease(self.root):
                m4.check_v2_mode(self.root, study, True)
                registry.preflight_candidate(self.root, image_identity(image, qualification['receipt']['sha256']))
                closed = self.last_healthy_closed()
                refuse(records.pin(closed) == records.read(records.verify(delivery))['predecessor'],
                       'wrong V2 predecessor closure')
                return self._register(manifest, qualification, now, delivery, closed)
        return self._register(manifest, qualification, now, delivery)

    def _register(self, manifest, qualification, now, delivery, closed=None):
        import s22plus_mainline_m4_v1 as m4
        seal = manifest['_seal_result']
        path = seal.parent / m4.SESSION_REGISTRATION
        if not path.exists():
            closed = closed or self.last_healthy_closed()
            owner = self.allocate_owner(now)
            records.publish(path, dict(
                schema=m4.SESSION_REGISTRATION_SCHEMA, ap=manifest['ap_sha256'], delivery=delivery,
                variant=read_json(seal).get('variant'), owner=str(owner.relative_to(self.root)),
                previous_owner=str(closed.parents[1].relative_to(self.root)), previous=sha256_file(closed),
                qualification=qualification['receipt'],
                denylist_review=records.pin(manifest['_dir'] / DENYLIST_REVIEW),
                status='REGISTERED_QUALIFIED_REVIEWED'))
        value = m4.registration(delivery)
        version = m4.session_release(dict(schema=m4.SESSION_SCHEMA, qualification=delivery,
                                          ap=dict(sha256=value['ap'])))
        base = self.root / value['owner']
        if manifest['_study']:
            refuse(self.root/version.previous_owner/'task-1/closed.json' == closed and
                   version.previous == manifest['_study'].previous and value['qualification'] == qualification['receipt'] and
                   value['denylist_review'] == records.pin(manifest['_dir']/DENYLIST_REVIEW) and
                   not any((base/name).exists() for name in ('operator-approval.json', 'session-approval.json',
                           'task-1/grant.json', 'task-1/closed.json', 'task-1/operation-0001', 'terminal-tool-dispatch-v1')),
                   'V2 registration changed or already attempted')
        base.mkdir(mode=0o700, exist_ok=True)
        image = m4.image_for(self.root, version)
        image_path = base / 'session-image.json'
        if image_path.exists():
            refuse(records.read(image_path) == image, 'registered session image differs')
        else:
            records.publish(image_path, image)
        preceding = self.root / value['previous_owner'] / 'task-1/closed.json'
        refuse(sha256_file(preceding) == value['previous'], 'registered predecessor closure changed')
        return dict(base=base, registration=value, image=image_path, preceding_closed=preceding,
                    retained_task=Path(read_json(preceding)['task']['path']))

    def run(self, candidate, driver, session, *, prepare_only=False):
        if not prepare_only and isinstance(self.adapter, DeviceAdapter):
            require_ordinary_terminal()  # before registration, D0, approval or any dispatch intent
        now = self.clock()
        grant = self.run_gates(driver, session, now=now)
        contract = self.session_contract()
        w3_qualified(self.root)
        manifest = self.manifest(candidate)
        qualification = self.latest_qualification(manifest)
        deny = self.denycheck(candidate)
        refuse(deny['status'] == 'PASS', lambda: 'denylist check is %s: %s' % (deny['status'], deny['review_findings']))
        if not (prepare_only or self.adapter.wired):
            raise NotWired('NOT_WIRED: device adapter has no backend; no effect started')
        run_id = 'cyc-%s-%s' % (time.strftime('%Y%m%d-%H%M%S', time.localtime(now)), uuid.uuid4().hex[:6])
        self.log('run-start', 'STARTED', driver=driver, run_id=run_id,
                 detail=dict(candidate=manifest['candidate_id'], qualification=qualification['attempt']))
        reg = self.register(manifest, qualification, now)
        base = reg['base']
        refuse(not (base / 'terminal-tool-dispatch-v1').exists(),
               'session candidate already dispatched; a candidate runs once (no replay)')
        tick = self.ticker(driver, session)
        self.heartbeat(driver, session)
        task_path = base / 'task-1/task.json'
        task_pin = (records.pin(task_path) if task_path.exists() else
                    self.h0.prepare(reg['image'], reg['retained_task'], base / 'task-1'))
        connector_path = base / 'connector-preparation.json'
        connector = (records.pin(connector_path) if connector_path.exists() else
                     self.h0.connector_preparation(base, task_pin, reg['preceding_closed']))
        self.log('prepare', 'PREPARED', driver=driver, run_id=run_id, detail=dict(task=task_pin['path']))
        if prepare_only:
            return dict(run_id=run_id, prepared=True, task=task_pin, connector=connector, dispatched=False)
        self.heartbeat(driver, session)
        properties = self.adapter.readiness(base, tick=tick)
        pre = self.precondition(properties)
        self.log('readiness', pre['reason'], driver=driver, run_id=run_id, detail=pre)
        refuse(pre['ok'], 'fresh readiness precondition not met: %s' % pre['reason'])
        approval = self.session_approval(base, task_pin, connector, grant, contract, run_id)
        effect = dict(run_id=run_id, base=str(base), task=task_pin['path'], opened_unix=self.clock(),
                      candidate=manifest['candidate_id'])
        self.heartbeat(driver, session)
        self.set_effect(driver, session, effect)   # durable intent before the device effect
        self.log('dispatch', 'STARTED', driver=driver, run_id=run_id, detail=dict(task=task_pin['path']))
        try:
            started = self.adapter.start(base, approval)
        except BaseException as error:
            # Never infer non-execution: the effect stays open for `cycle recover`.
            self.log('dispatch', 'ERROR', driver=driver, run_id=run_id, detail=dict(error=repr(error)))
            raise
        state = self.adapter.wait(base, tick=tick)
        self.log('dispatch', state.get('state', 'UNKNOWN'), driver=driver, run_id=run_id)
        return dict(run_id=run_id, dispatched=True, start=started, state=state)

    def session_approval(self, base, task_pin, connector, grant, contract, run_id):
        prepared = records.read(Path(connector['path']))
        lease = self.read_lease()
        value = dict(schema=SESSION_APPROVAL_SCHEMA, task=task_pin, proposal=prepared['proposal'],
                     entry=records.pin(self.root / TERMINAL_ENTRY), preceding_closed=prepared['preceding_closed'],
                     connector_preparation=connector, grant=records.pin(self.state / 'grant.json'),
                     grant_line=grant['line'], runbook_sha256=grant['runbook']['sha256'], contract=contract,
                     run_id=run_id, lease_generation=lease['generation'], attended=False)
        return records.publish(Path(base) / 'session-approval.json', value)

    def close(self, driver, session):
        lease = self.require_holder(driver, session)
        effect = lease['open_effect']
        refuse(effect is not None, 'no open effect to close')
        return self._close_effect(driver, session, effect)

    def _close_effect(self, driver, session, effect):
        base, task = Path(effect['base']), Path(effect['task'])
        busy = self.adapter.any_running(base)
        refuse(not busy, lambda: 'original owner still running (%s); wait for its result' % busy)
        state = self.adapter.dispatch_state(base)
        closed = task.parent / 'closed.json'
        if not closed.exists():
            try:
                self.h0.close(task)
            except CycleError as error:
                # No raw-proved original-A health: automatic recovery is exhausted for this driver.
                self.log('close', 'STOP_NO_HEALTHY_CLOSE', driver=driver, run_id=effect['run_id'],
                         detail=dict(task=str(task), error=str(error)[:2000], dispatch=state))
                raise Stop('run %s has no healthy close (%s); notify the operator' % (effect['run_id'], state))
        try:
            value = read_json(closed)
        except (OSError, ValueError):
            value = {}
        if value.get('terminal_state') != 'ANDROID_CLOSED_HEALTHY':
            self.log('close', 'STOP_NOT_HEALTHY', driver=driver, run_id=effect['run_id'],
                     detail=dict(task=str(task), terminal_state=value.get('terminal_state')))
            raise Stop('run %s did not close with exact healthy Android; notify the operator' % effect['run_id'])
        self.set_effect(driver, session, None)
        self.log('close', 'CLOSED_HEALTHY', driver=driver, run_id=effect['run_id'],
                 detail=dict(closed=str(closed), scientific_status=value.get('scientific_status'),
                             original_N_transfers_total=value.get('original_N_transfers_total')))
        return dict(run_id=effect['run_id'], closed=str(closed), scientific_status=value.get('scientific_status'),
                    note='commit the run report and GOAL.md update')

    def recover(self, driver, session, *, pid=None, attended=False):
        me = self.owner(driver, session, pid)
        lease = self.read_lease()
        refuse(lease is not None and lease['open_effect'] is not None, 'no open effect to recover')
        effect = lease['open_effect']
        base = Path(effect['base'])
        # Never take the lease from, or start anything beside, a live original owner.
        busy = self.adapter.any_running(base)
        refuse(not busy, lambda: 'original owner still running (%s); wait, never recover beside it' % busy)
        now = self.clock()
        with self.locked():
            lease = self.read_lease()
            refuse(lease is not None and lease['open_effect'] == effect, 'open effect changed while checking')
            view = self.lease_view(lease, now)
            if not self.same(lease['owner'], driver, session):
                refuse(view != 'HELD', 'lease held with a live heartbeat by another driver; it owns the recovery')
                lease = dict(lease, owner=me, taken_unix=now, heartbeat_unix=now, generation=lease['generation'] + 1,
                             previous_owner=lease['owner'])
            else:
                lease['heartbeat_unix'] = now
            atomic_replace(self.state / 'lease.json', lease)
        self.log('recover', 'LEASE_FOR_RECOVERY', driver=driver, run_id=effect['run_id'],
                 detail=dict(previous_owner=lease['previous_owner']))
        task_dir = Path(effect['task']).parent
        state = self.adapter.dispatch_state(base)
        if (state.get('state') == 'NOT_DISPATCHED' and not (task_dir / 'grant.json').exists() and
                not list(task_dir.glob('operation-*'))):
            # The start raised before the backend opened a grant: no device effect could follow.
            self.set_effect(driver, session, None)
            self.log('recover', 'CLEARED_NEVER_GRANTED', driver=driver, run_id=effect['run_id'],
                     detail=dict(task=effect['task']))
            return dict(run_id=effect['run_id'], cleared=True, reason='start raised before any grant; no device effect')
        if state.get('state') != 'CLOSED_BY_ORIGINAL_OWNER' and not (task_dir / 'closed.json').exists():
            # The original owner's recovery route only; never a new run or a replay.
            self.adapter.recover(base, state, tick=self.ticker(driver, session), attended=attended)
        return self._close_effect(driver, session, effect)


def check_step_argv(step):
    names = [Path(a).name for a in step['argv']]
    device = [n for n in names if n in DEVICE_TOOLS]
    if not device:
        return
    argv = step['argv']
    refuse(step['class'] == 'odin' and Path(argv[0]).name == 'bwrap' and '--unshare-all' in argv and
           any(argv[i:i + 2] == ['--tmpfs', '/dev'] for i in range(len(argv))),
           'step %s names a device tool outside an isolated bwrap Odin parse' % step['name'])


def modinfo_names(data):
    """Module names: the nearest modinfo name= to each vermagic= (embedded blobs included)."""
    names, unresolved = set(), 0
    candidates = [(m.start(), m.group(1).decode()) for m in MODINFO_NAME.finditer(data)]
    for magic in re.finditer(rb'vermagic=', data):
        near = [(abs(offset - magic.start()), name) for offset, name in candidates
                if abs(offset - magic.start()) <= MODINFO_WINDOW]
        if near:
            names.add(min(near)[1])
        else:
            unresolved += 1
    return names, unresolved


def raw_receipt(path):
    """Pin of a raw capture that may be empty (records.pin refuses empty files)."""
    data = Path(path).read_bytes()
    return dict(path=str(path), sha256=hashlib.sha256(data).hexdigest(), size=len(data))


def raw_verify(receipt):
    data = Path(receipt['path']).read_bytes()
    refuse(len(data) == receipt['size'] and hashlib.sha256(data).hexdigest() == receipt['sha256'],
           'raw capture %s changed' % receipt['path'])
    return data


def check_reviewer(reviewer, driver):
    """The reviewer is a different model family from both drivers, never the driver's own."""
    refuse(type(reviewer) is dict and type(reviewer.get('family')) is str and type(reviewer.get('argv')) is list and
           reviewer['argv'] and all(type(a) is str for a in reviewer['argv']), 'reviewer configuration differs')
    words = {reviewer['family'].lower(), Path(reviewer['argv'][0]).name.lower(), str(reviewer.get('model', '')).lower()}
    refuse(driver in DRIVERS and not any(w.startswith(f) for w in words for f in FORBIDDEN_REVIEWER_WORDS) and
           reviewer['family'].lower() not in DRIVERS, 'the reviewer must be another model family than Claude and Codex')
    refuse(any('{prompt}' in a for a in reviewer['argv']), 'reviewer argv lacks the {prompt} placeholder')


def review_prompt(manifest, review_classes, unknown, names):
    texts = {n: t for n, m, t in DENYLIST_CLASSES}
    lines = [
        'You are the automated independent denylist reviewer for one S22+ (SM-S906N, FYG8) autonomous session',
        'candidate %s (AP sha256 %s). You did not build it. Read every file in the current directory:' % (
            manifest['candidate_id'], manifest['ap_sha256']),
        '  candidate/  the candidate sources; overlays/  its DT overlays; base/  the diff base;',
        '  flashed/kernel.config, flashed/dtb, flashed/config.diff  derived from the flashed AP itself;',
        '  facts/inspection.json  the mechanical inspection of the flashed BOOT payload.',
        'For each class decide PASS only if the candidate cannot do what the class forbids:']
    lines += ['  - %s: %s' % (name, texts[name]) for name in review_classes]
    if unknown:
        lines.append('Unknown modules (name@sha256 of the ELF bytes) to review individually:')
        lines += ['  - %s' % name for name in unknown]
    lines += [
        'Permanent damage classes are absolute: when in doubt, BLOCK.',
        'End your answer with exactly one fenced ```json block of the form',
        '{"verdict": "PASS"|"BLOCK", "classes": {<every class above>: {"verdict": "PASS"|"BLOCK", "reason": "..."}},',
        ' "unknown_modules": {<every unknown module above>: {"verdict": "PASS"|"BLOCK", "reason": "..."}}}',
        'Files (%d): %s' % (len(names), ', '.join(names[:200]) + (' ...' if len(names) > 200 else ''))]
    return '\n'.join(lines)


def parse_review_output(raw, review_classes, unknown):
    """The reviewer's verdict: the last fenced json block of its response (agy json output or plain text)."""
    text = raw.decode('utf-8', 'replace')
    try:
        outer = json.loads(text)
        if type(outer) is dict and type(outer.get('response')) is str:
            text = outer['response']
    except ValueError:
        pass
    blocks = re.findall(r'```json\s*(\{.*?\})\s*```', text, re.S)
    refuse(blocks, 'reviewer output has no fenced json verdict')
    value = json.loads(blocks[-1])
    verdicts = ('PASS', 'BLOCK')

    def rows(table, names):
        refuse(type(table) is dict and set(table) == set(names) and
               all(type(r) is dict and r.get('verdict') in verdicts and type(r.get('reason', '')) is str
                   for r in table.values()), 'reviewer verdict does not cover exactly the requested items')
        return {name: dict(verdict=table[name]['verdict'], reason=table[name].get('reason', '')) for name in names}
    refuse(type(value) is dict and value.get('verdict') in verdicts, 'reviewer verdict is malformed')
    return dict(verdict=value['verdict'], classes=rows(value.get('classes'), review_classes),
                unknown_modules=rows(value.get('unknown_modules', {}), unknown))


class H0Backend:
    """Host-only subprocesses: qualification steps and the task tool's prepare/close."""
    def __init__(self, root, *, runner=subprocess.run):
        self.root = Path(root)
        self.runner = runner

    def step(self, step, candidate_dir, attempt):
        cwd = Path(step.get('cwd') or candidate_dir)
        cwd = cwd if cwd.is_absolute() else Path(candidate_dir) / cwd
        started = time.monotonic()
        stdout, stderr = attempt / (step['name'] + '.stdout'), attempt / (step['name'] + '.stderr')
        try:
            with open(stdout, 'xb') as out, open(stderr, 'xb') as err:
                code = self.runner(step['argv'], cwd=cwd, stdin=subprocess.DEVNULL, stdout=out, stderr=err,
                                   timeout=int(step.get('timeout', 3600)), check=False).returncode
            result = 'PASS' if code == 0 else 'FAIL'
        except subprocess.TimeoutExpired:
            code, result = None, 'TIMEOUT'
        return dict(name=step['name'], cls=step['class'], result=result, returncode=code,
                    seconds=round(time.monotonic() - started, 3), stdout=str(stdout), stderr=str(stderr))

    def _task_tool(self, *args):
        argv = [sys.executable, str(self.root / TASK_TOOL), '--root', str(self.root), *map(str, args)]
        done = self.runner(argv, cwd=self.root, stdin=subprocess.DEVNULL, capture_output=True, timeout=1800,
                           check=False)
        if done.returncode != 0:
            raise CycleError('task tool %s failed: %s' % (args[0], (done.stderr or b'')[-2000:].decode(errors='replace')))
        return json.loads(done.stdout)

    def prepare(self, image, retained_task, output):
        Path(output).parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        return self._task_tool('prepare', image, retained_task, output)

    def connector_preparation(self, base, task_pin, preceding_closed):
        task = records.read(Path(task_pin['path']))
        value = dict(schema='s22plus-mainline-connector-preparation-v1', status='PREPARED_H0_NOT_RUN_APPROVAL',
                     task=task_pin, proposal=records.pin(Path(task_pin['path']).parent / 'proposal.json'),
                     review=task['review'], preceding_closed=records.pin(preceding_closed))
        return records.publish(Path(base) / 'connector-preparation.json', value)

    def close(self, task_path):
        return self._task_tool('close', task_path)


READINESS_PHASE = 'terminal-tool-readiness-v1'
TERMINAL_PHASES = ('terminal-tool-dispatch-v1', 'terminal-tool-continue-v1', 'terminal-tool-recovery-v1',
                   'terminal-tool-health-v1')


def require_ordinary_terminal():
    rows = dict(line.split(':', 1) for line in Path('/proc/self/status').read_text().splitlines() if ':' in line)
    refuse(os.getuid() == os.geteuid() == 1000 and rows['NoNewPrivs'].strip() == '0',
           'use the reviewed ordinary user terminal for the direct device path')


class DeviceAdapter:
    """Device-touching steps through the reviewed terminal backend, in-process.

    Readiness is the named D0 (Controller.check_readiness), start the existing dispatch
    (Controller.start with session-approval.json), recovery the original owner's
    continuation (Controller.continue_task). The backend and task runner refuse a session
    run unless the target contract carries SESSION_HEADING and the session grant is valid.
    """
    wired = True

    def __init__(self, root, *, controller=None, interval=5.0):
        self.root = Path(root)
        self._controller = controller
        self.interval = interval

    def controller(self):
        if self._controller is None:
            tools = str(self.root / 'workspace/public/src/scripts/host_tools')
            if tools not in sys.path:
                sys.path.insert(0, tools)
            from s22plus_approved_terminal_tasks_v1 import Controller
            self._controller = Controller(self.root)
        return self._controller

    def _poll(self, read, timeout, tick=None):
        deadline = time.monotonic() + timeout
        while True:
            if tick is not None:
                tick()          # keep the cycle lease fresh while the backend works
            state = read()
            if state.get('state') != 'RUNNING':
                return state
            refuse(time.monotonic() < deadline, 'backend dispatch still running at the cycle deadline')
            time.sleep(self.interval)

    def readiness(self, base, timeout=900, tick=None):
        controller = self.controller()
        controller.check_readiness(str(base))
        bound = controller.bundle(str(base))
        state = self._poll(lambda: controller.readiness_status(bound), timeout, tick)
        refuse(state.get('state') in ('PROCESS_EXITED', 'NOT_REQUESTED'), lambda: 'readiness ended %s' % state)
        rows = records.Journal(Path(base) / 'task-1/journal').rows()
        refuse(rows and rows[-1]['event'] == 'readiness-complete', 'readiness did not complete')
        ready = records.read(records.verify(rows[-1]['data']['result']))
        refuse('session_properties' in ready, 'readiness lacks the session property record')
        return Path(ready['session_properties']['path'])

    def start(self, base, approval):
        return self.controller().start(str(base))

    def wait(self, base, timeout=3600, tick=None):
        return self._poll(lambda: self.dispatch_state(base), timeout, tick)

    def recover(self, base, state, timeout=3600, tick=None, *, attended=False):
        """The stopped original owner's route: health-only after a proved A transfer, else its A recovery."""
        if attended is not True:
            raise Stop('Automatic return stopped. Retain the original owner for actual attended recovery.')
        require_ordinary_terminal()
        operation = Path(base) / 'task-1/operation-0001'
        rows = records.Journal(operation / 'journal').rows() if (operation / 'journal').exists() else []
        android = [r for r in rows if r['event'] == 'effect-intent' and r['data'].get('action') == 'transfer'
                   and r['data'].get('role') == 'A']
        tool = 'resume_approved_health' if android else 'recover_approved_task'
        result = self.controller().continue_task(str(base), tool)
        phase = dict(resume_approved_health='terminal-tool-health-v1',
                     recover_approved_task='terminal-tool-recovery-v1')[tool]
        final = self._poll(lambda: self.dispatch_state(base, phase), timeout, tick)
        return dict(tool=tool, dispatched=result, state=final)

    def any_running(self, base):
        """Live or unreadable backend workers of this run: every readiness attempt, dispatch and continuation."""
        base = Path(base)
        phases = [str(p.relative_to(base)) for p in sorted((base / READINESS_PHASE).glob('attempt-*'))]
        phases += list(TERMINAL_PHASES)
        busy = []
        for phase in phases:
            if not (base / phase).exists():
                continue
            try:
                state = self.dispatch_state(base, phase)
            except Exception as error:  # an unreadable phase is never treated as exited
                busy.append(dict(phase=phase, state='UNREADABLE', error=repr(error)[:300]))
                continue
            if state.get('state') == 'RUNNING':
                busy.append(dict(phase=phase, state='RUNNING', pid=state.get('pid')))
        return busy

    def dispatch_state(self, base, phase='terminal-tool-dispatch-v1'):
        """Read-only: the terminal backend's own dispatch-state reader."""
        tools = str(self.root / 'workspace/public/src/scripts/host_tools')
        if tools not in sys.path:
            sys.path.insert(0, tools)
        from s22plus_approved_terminal_tasks_v1 import Controller
        return Controller.dispatch_state(types.SimpleNamespace(root=self.root.resolve()), Path(base), phase)


SESSION_APPROVAL_KEYS = {'schema', 'task', 'proposal', 'entry', 'preceding_closed', 'connector_preparation', 'grant',
                         'grant_line', 'runbook_sha256', 'contract', 'run_id', 'lease_generation', 'attended'}


def frozen_session_claim(receipt):
    """H0 consistency of a consumed session approval (no expiry check: a closed run stays closable)."""
    value = records.read(records.verify(receipt))
    records.require(type(value) is dict and set(value) == SESSION_APPROVAL_KEYS and
                    value['schema'] == SESSION_APPROVAL_SCHEMA and value['attended'] is False and
                    Path(receipt['path']).name == 'session-approval.json', 'session approval record differs')
    parse_grant_line(value['grant_line'])
    return value


W3_HANDS_OFF = 'W3 실험 중 버튼, 케이블, 전원을 조작하지 않았고 Upload 또는 RDX 화면 없이 원본 Android로 복귀했어'


def w3_qualified(root):
    """The WATCHDOG_W3 qualification closed healthy with automatic original-A return (rev135 Edit 3)."""
    import s22plus_mainline_m4_v1 as m4
    w3 = m4.WATCHDOG_W3
    refuse(w3.previous is not None, 'WATCHDOG_W3 has no pinned predecessor: W3 has not qualified; session runs refuse')
    path = Path(root) / w3.owner / 'task-1/closed.json'
    refuse(path.is_file(), 'WATCHDOG_W3 has not closed; session runs refuse')
    try:
        closed = records.read(path)
        terminal = records.read(records.verify(closed['current_android_terminal']))
        mainline = terminal['mainline']
        confirmation = records.read(path.parent.parent / 'operator-hands-off.json')
        ok = (confirmation == dict(closed=records.pin(path), actual_user_text=W3_HANDS_OFF) and
              mainline['watchdog_variant'] == 'W3' and mainline['watchdog_reentry_refused'] is True and
              mainline['automatic_download_arrival_observed'] is True and
              mainline['status'] == closed['scientific_status'] and
              closed['terminal_state'] == terminal['terminal_state'] == 'ANDROID_CLOSED_HEALTHY' and
              terminal['research_closed'] is True and closed['scientific_status'] == w3.status and
              closed['original_A_transfers_total'] == closed['original_N_transfers_total'] == 1 and
              mainline['original_a_return_proved'] is True and mainline['automatic_original_a_dispatched'] is True)
    except (ValueError, KeyError, TypeError, OSError):
        ok = False
    refuse(ok, 'WATCHDOG_W3 did not close healthy with confirmed hands-off return and re-entry refusal')
    return records.pin(path)


def session_authority(root, *, state=None, now=None):
    """Live session authority: adopted contract heading, closed W3 qualification and a valid grant."""
    cycle = Cycle(root, state=state)
    contract = cycle.session_contract()
    w3_qualified(cycle.root)
    grant = cycle.grant_state(now)
    refuse(grant['valid'], lambda: 'session grant invalid: %s' % grant['reason'])
    return dict(contract=contract, grant=records.pin(cycle.state / 'grant.json'))


def validate_session_approval(root, base, *, live=True, state=None, now=None):
    """The terminal backend's and runner's check of a session-approval record."""
    path = Path(base) / 'session-approval.json'
    approval = frozen_session_claim(records.pin(path))
    if not live:
        return approval
    cycle = Cycle(root, state=state)
    now = cycle.clock() if now is None else now
    refuse(cycle.session_contract() == approval['contract'], 'target contract changed since the session approval')
    w3_qualified(cycle.root)
    grant = cycle.grant_state(now)
    refuse(grant['valid'] and records.pin(cycle.state / 'grant.json') == approval['grant'] and
           grant['grant']['line'] == approval['grant_line'] and
           grant['grant']['runbook']['sha256'] == approval['runbook_sha256'], 'session grant invalid or replaced')
    lease = cycle.read_lease()
    refuse(lease is not None and lease['owner'] is not None and lease['generation'] == approval['lease_generation'] and
           now - lease['heartbeat_unix'] <= STALE_SECONDS and lease['open_effect'] is not None and
           lease['open_effect']['run_id'] == approval['run_id'] and
           lease['open_effect']['task'] == approval['task']['path'], 'the live lease does not name this run')
    count, keys = cycle.transfers_today(now)
    refuse(count <= grant['grant']['runs_per_day'] and approval['task']['path'] in keys,
           'daily cap exceeded or dispatch unlogged')
    return approval


def main(argv=None):
    parser = argparse.ArgumentParser(prog='cycle', description=__doc__.split('\n')[0])
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--state', type=Path)
    parser.add_argument('--runbook', type=Path)
    parser.add_argument('--allowlist', type=Path)
    parser.add_argument('--contract', type=Path)
    sub = parser.add_subparsers(dest='command', required=True)

    def who(p):
        p.add_argument('--driver', default=os.environ.get('CYCLE_DRIVER'), choices=DRIVERS)
        p.add_argument('--session', default=os.environ.get('CYCLE_SESSION'))
        p.add_argument('--pid', type=int)
    sub.add_parser('status')
    grant = sub.add_parser('grant')
    gsub = grant.add_subparsers(dest='action', required=True)
    gsub.add_parser('record', help='operator only, on their own interactive terminal: reads the line from /dev/tty')
    gsub.add_parser('show')
    lease = sub.add_parser('lease')
    lease.add_argument('action', choices=('take', 'heartbeat', 'release'))
    who(lease)
    note = sub.add_parser('note')
    who(note)
    note.add_argument('--run-id')
    note.add_argument('--step', required=True)
    note.add_argument('--result', required=True)
    note.add_argument('--detail', default=None)
    for name in ('qualify', 'denycheck', 'run', 'review'):
        p = sub.add_parser(name)
        p.add_argument('candidate', type=Path)
        who(p)
        if name == 'run':
            p.add_argument('--prepare-only', action='store_true')
        if name == 'review':
            p.add_argument('--reviewer', default=os.environ.get('CYCLE_REVIEWER'),
                           help='JSON {"family","model","argv":[..."{prompt}"...]}; default: Gemini via agy')
            p.add_argument('--timeout', type=int, default=3600)
    who(sub.add_parser('close'))
    recovery = sub.add_parser('recover')
    who(recovery)
    recovery.add_argument('--attended', action='store_true',
                          help='operator present for stopped-owner recovery through original Android health')
    args = parser.parse_args(argv)
    cycle = Cycle(args.root, state=args.state, runbook=args.runbook, allowlist=args.allowlist, contract=args.contract)
    try:
        if args.command == 'status':
            value = cycle.status()
            print(json.dumps({k: v for k, v in value.items() if k != 'human'}, sort_keys=True))
            print(value['human'])
            return 0
        if args.command == 'grant':
            value = cycle.record_grant() if args.action == 'record' else cycle.grant_state()
        elif args.command == 'lease':
            value = (cycle.take(args.driver, args.session, pid=args.pid) if args.action == 'take' else
                     cycle.heartbeat(args.driver, args.session) if args.action == 'heartbeat' else
                     cycle.release(args.driver, args.session))
        elif args.command == 'note':
            refuse(args.driver in DRIVERS, 'driver required')
            value = cycle.log(args.step, args.result, driver=args.driver, run_id=args.run_id,
                              detail=json.loads(args.detail) if args.detail and args.detail[:1] in '{[' else args.detail)
        elif args.command == 'denycheck':
            value = cycle.denycheck(args.candidate)
        elif args.command == 'review':
            reviewer = json.loads(args.reviewer) if args.reviewer else None
            value = cycle.review(args.candidate, args.driver, reviewer=reviewer, timeout=args.timeout)
        elif args.command == 'qualify':
            value = cycle.qualify(args.candidate, driver=args.driver)
        elif args.command == 'run':
            value = cycle.run(args.candidate, args.driver, args.session, prepare_only=args.prepare_only)
        elif args.command == 'close':
            value = cycle.close(args.driver, args.session)
        else:
            value = cycle.recover(args.driver, args.session, pid=args.pid, attended=args.attended)
    except Stop as error:
        print(json.dumps(dict(result='STOP', reason=str(error))))
        return 3
    except Refused as error:
        print(json.dumps(dict(result='REFUSED', not_wired=isinstance(error, NotWired), reason=str(error))))
        return 2
    print(json.dumps(value, sort_keys=True, default=str))
    if args.command == 'denycheck' and value['status'] != 'PASS':
        return 1
    if args.command == 'qualify' and value['status'] != 'PASS':
        return 1
    if args.command == 'review' and value['result'] != 'RECORDED':
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
