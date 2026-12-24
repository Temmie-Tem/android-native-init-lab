"""Run from a checkout with /usr/bin/python3 -B tests/lean_host.py.

Each suite has a fresh interpreter because the two targets and older fixtures
use conflicting top-level imports. Only suite names, counts and times go to CI.
"""
from ipaddress import IPv4Address
import os
import py_compile
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'workspace/public/src'
BASE = SRC / 'platform/base_v2'
Y2Q = SRC / 'mainline/s20plus_y2q_h0'
PYTHON = '/usr/bin/python3'
MODULES = (
    's22plus_home_server', 's22plus_server5', 's22plus_server6',
    's22plus_v2_soak12h_h0', 's22plus_v2_soak12h_hold', 's22plus_v2_soak12h_registration',
    's22plus_base_v2_delivery', 's22plus_base_v2_registration',
    's20plus_lean', 's22plus_lean', 's22plus_server5_runner',
)
# Always exclude these, even on a maintainer's machine with the tools installed.
EXCLUDE = {
    's22plus_v2_soak12h_h0.Evidence.test_run1_trace_would_continue': 'private run 1 trace',
    's22plus_v2_soak12h_h0.Callbacks.test_arm64_inputs': 'ARM compiler and QEMU',
    's22plus_v2_soak12h_hold.Hold.test_arm64_preflight': 'private ARM Python and QEMU',
    's22plus_v2_soak12h_hold.Hold.test_arm64_control_loss': 'ARM compiler and QEMU',
}
PRIVATE = {
    'resident_ram': 'armed_check exercise server1_vm server2_vm server3_vm server3_stock '
                    'server4_vm server4_hot server4_thermal server5_vm server5_clock',
    'home_server': 'checks station station_fixture archives timing gate qualify lab',
    'standalone_h0': 'evidence replay',
    'restart_trials': 'checks.previous checks.vetoes checks.importer checks.trace vm',
    'soak12h': 'qualify_ram review_soak station_model station_faults station_renewal_vm station_soak_vm virt',
    'base_v13': 'audit host recorded stay reproduce receipt results slots guest vm',
    'ct1': 'phone audit guest results vm base_v1/slots',
    'ct4': 'phone recorded audit results vm ct1/guest ct3/clock ct3/receipt base_v1/slots',
    'v13p': 'host noise audit receipt results vm base_v13/slots',
}


def unit(name):
    sys.path.insert(0, str(ROOT))
    suite = unittest.defaultTestLoader.loadTestsFromName('tests.test_' + name)
    for key, reason in EXCLUDE.items():
        module, cls, method = key.split('.')
        if module == name:
            target = getattr(sys.modules['tests.test_' + name], cls)
            setattr(target, method, unittest.skip(reason)(getattr(target, method)))
    result = unittest.TextTestRunner(verbosity=2, failfast=True).run(suite)
    expected = {'tests.test_' + k for k in EXCLUDE if k.startswith(name + '.')}
    observed = {test.id() for test, _ in result.skipped}
    if not result.wasSuccessful() or observed != expected or result.testsRun <= len(expected):
        raise SystemExit(1)


def base_sources():
    """The public part of base_v13/tests/host.py, without its two image imports."""
    src = Y2Q / 'base_v13'
    sys.path.insert(0, str(src))
    from power import plan, TRIALS
    for path in src.rglob('*.py'):
        py_compile.compile(str(path), cfile=str(Path(tempfile.gettempdir())/'check.pyc'), doraise=True)
    for path in [*(src/'guest').glob('*'), *(src/'tests').glob('vm-*'), src/'check.sh']:
        if path.is_file() and path.read_bytes().startswith(b'#!/bin/'):
            subprocess.run(['bash' if path.suffix == '.sh' else 'dash', '-n', path], check=True)
    for name in TRIALS:
        subprocess.run(['patch', '--dry-run', '--batch', '--fuzz=0', '-s', '-p1'],
                       input=plan(name).encode(), cwd=src, check=True)


def main(tmp):
    # Never inherit CI tokens, user Python packages, agent sockets or client config.
    (tmp/'home').mkdir()
    env = dict(PATH='/usr/bin:/bin', HOME=str(tmp/'home'), TMPDIR=str(tmp), LANG='C.UTF-8',
               PYTHONPATH='tests:workspace/public/src:workspace/public/src/scripts/revalidation',
               PYTHONDONTWRITEBYTECODE='1')
    for key, reason in EXCLUDE.items():
        print('SKIP tests.test_' + key, '-', reason)
    for group, names in PRIVATE.items():
        print('SKIP', group, names, '- private captures, built images or ARM VM inputs')

    def run(label, *args, cwd=ROOT):
        started = time.monotonic()
        try:
            proc = subprocess.run(args, env=env, cwd=cwd, stdin=subprocess.DEVNULL,
                                  stdout=subprocess.PIPE,
                                  stderr=subprocess.STDOUT, timeout=210)
        except (OSError, subprocess.TimeoutExpired):
            raise SystemExit('FAIL ' + label + ' (launch or timeout)') from None
        # Keep tracebacks, assertion payloads, fixture paths and child output private.
        if proc.returncode:
            failed = re.search(rb'^(?:FAIL|ERROR): (test_\w+) \(', proc.stdout, re.M)
            detail = failed[1].decode() if failed else 'exit ' + str(proc.returncode)
            raise SystemExit(f'FAIL {label} {detail}')
        count = re.search(rb'^Ran (\d+) tests? in ', proc.stdout, re.M)
        if label.startswith('tests.') and not count:
            raise SystemExit('FAIL ' + label + ' missing summary')
        suffix = ' total=' + count[1].decode() if count else ''
        print(f'PASS {label} {time.monotonic()-started:.2f}s{suffix}', flush=True)

    def native(name, src, *flags):
        exe = tmp / name
        run(name + ' compile', 'cc', '-std=gnu11', '-Wall', '-Werror', *flags, src, '-lm', '-o', exe)
        run(name, exe, cwd=tmp)

    native('standalone_h0', BASE/'standalone_h0/attempt.c', '-DFIXTURE_SEED')
    for stall in (0, 1):
        native(('restart1', 'stall1')[stall], ROOT/'tests/lean_restart.c',
               '-I', BASE/'restart_trials', f'-DTRIAL_STALL={stall}')
    native('v13p', Y2Q/'v13p/tests/proof.c')
    # Reconstruct only the input files needed by the shipped, mocked PC tests.
    for area in ('ct1', 'ct4', 'base_v13'):
        src = Y2Q / area
        folder = tmp / area
        folder.mkdir()
        client = (src/'client.py').read_text()
        if area == 'ct1':
            client = client.replace('BOUND_HOST', str(IPv4Address(1)))
        else:
            (folder/'link.env').write_text('HOST_IP=pc.invalid\nDEVICE_IP=guest.invalid\n')
            run(area + ' time_and_logs', PYTHON, src/'tests/time_and_logs.py')
        (folder/'ct1-client').write_text(client)
        if area == 'base_v13':
            shutil.copyfile(folder/'ct1-client', folder/'s20')
            for duration in ('552', '1800'):
                (folder/'duration').write_text(duration)
                run(area + ' client ' + duration, PYTHON, src/'tests/client.py', folder)
        else:
            run(area + ' client', PYTHON, src/'tests/client.py', folder)
    run('base_v13 syntax and power plans', PYTHON, Path(__file__).resolve(), 'sources')
    run('ct4 continue', PYTHON, Y2Q/'ct3/tests/continue.py')
    for name in MODULES:
        run('tests.test_' + name, PYTHON, Path(__file__).resolve(), name)


if __name__ == '__main__':
    os.umask(0o077)
    if len(sys.argv) == 1:
        with tempfile.TemporaryDirectory() as directory:
            main(Path(directory))
    elif sys.argv[1:] == ['sources']:
        base_sources()
    elif len(sys.argv) == 2 and sys.argv[1] in MODULES:
        unit(sys.argv[1])
    else:
        raise SystemExit('Unknown test suite')
