#!/usr/bin/env python3
"""Private host console for the two lean runners. See docs/operations/LAB.md."""
import argparse
from contextlib import redirect_stdout
from datetime import datetime
import importlib
import json
import os
from pathlib import Path
import re
import sys
import threading
import time
import uuid
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
sys.path[:0] = [str(HERE), str(HERE.parent / 'revalidation'), str(HERE.parents[1])]
from s22plus_native_records_v3 import (digest, pin, private_path, publish,
                                      read, read_bytes, require, verify)
import client

TARGETS = ('s20plus', 's22plus')
HEALTHY = 'ANDROID_CLOSED_HEALTHY'
KST = ZoneInfo('Asia/Seoul')


def local(path, exists=True):
    return private_path(ROOT, ROOT / path, exists=exists)


def ops():
    return local('workspace/private/ops', False)


def runs(target):
    return local(f'workspace/private/runs/{target}-lean', False)


def owner(target):
    import lean_boot
    return local(lean_boot.S20_OWNER if target == 's20plus' else lean_boot.registry.F1_OWNER, False)


def image(target, name):
    require(re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9._-]{0,80}', name), 'bad image name')
    return local(f'workspace/private/outputs/{target}-lean-images/{name}', False)


def copy_input(src, dest, receipt=None, maximum=256 << 20):
    data = read_bytes(src, maximum=maximum)
    if receipt is not None:
        require(receipt['size'] == len(data) and receipt['sha256'] == digest(data), 'changed delivery file')
    with dest.open('xb') as out:
        out.write(data)
    dest.chmod(0o400)
    return dict(path=str(dest), size=len(data), sha256=digest(data))


def relocate(value, src, dest):
    """Only copy pinned files in this delivery. Never follow arbitrary JSON paths."""
    prefix = Path(value['ap']['path']).parent
    require(prefix.is_absolute(), 'expected absolute delivery path')

    def walk(item):
        if isinstance(item, dict):
            if set(item) == {'path', 'size', 'sha256'}:
                rel = Path(item['path']).relative_to(prefix)
                require('..' not in rel.parts and rel.parts, 'unsafe receipt')
                path = dest / rel
                path.parent.mkdir(parents=True, exist_ok=True)
                return copy_input(src / rel, path, item)
            return {k: walk(v) for k, v in item.items()}
        if isinstance(item, list):
            return [walk(v) for v in item]
        require(not isinstance(item, str) or not item.startswith('/'), 'unbound delivery path')
        return item
    return walk(value)


def ingest(args):
    src = args.source.absolute()
    require(src.resolve(strict=True) == src and src.is_dir(), 'use a direct source directory')
    dest = image(args.target, args.name)
    base = read(local(args.base) if args.base else src / 'task.json')
    task = {k: base[k] for k in ('target', 'scope', 'min_battery_pct', 'return_seconds')}
    if args.battery is not None:
        task['min_battery_pct'] = args.battery
    if args.seconds is not None:
        task['return_seconds'] = args.seconds
    if args.reason is not None:
        require(args.reason.strip(), 'empty unchanged-return explanation')
        task['unattended'] = args.reason
    dest.mkdir(mode=0o700, parents=True)
    if args.target == 's20plus':
        task['recovery'] = base['recovery']
        pair = read(src / 'pair.json')
        receipt = copy_input(src / 'pair.json', dest / 'pair.json')
        require(read(dest / 'pair.json') == pair, 'pair changed during copy')
        if not args.base:
            require(base['pair']['sha256'] == receipt['sha256'], 'wrong pair for supplied task')
        ap = pair['archives']['candidate']['ap']
        copy_input(src / 'AP.tar.md5', dest / 'AP.tar.md5', ap)
        task['pair'] = dict(path=str((dest / 'pair.json').relative_to(ROOT)), sha256=receipt['sha256'])
    else:
        from s22plus_lean_station import RETURN_MARGIN
        if not args.base:
            require(pin(src / 'delivery.json')['sha256'] == base['station']['sha256'], 'wrong station')
        station = relocate(read(src / 'delivery.json'), src, dest)
        ap = station['ap']
        task.update(ap=ap, boot_sha256=station['boot']['sha256'], acm_serial=station['network']['serial'],
                    recovery_evidence=base['recovery_evidence'], station=publish(dest / 'delivery.json', station))
        if args.seconds is None:
            task['return_seconds'] = max(task['return_seconds'], station['duration'] + max(1600, RETURN_MARGIN))
        require(task['return_seconds'] >= station['duration'] + RETURN_MARGIN, 'short return window')
    if not args.base and 'ap' in base:
        require(base['ap']['sha256'] == ap['sha256'], 'wrong AP')
    require(type(task['min_battery_pct']) is int and 1 <= task['min_battery_pct'] <= 100 and
            type(task['return_seconds']) is int and 0 < task['return_seconds'] <= 72*3600+3300,
            'invalid task bounds')
    plan = None
    source = args.client or src / 'client.json'
    if args.client or os.path.lexists(source):
        plan = read(source.absolute())
        client.validate(plan, args.target, ap['sha256'])
        for key in ('key', 'known_hosts'):
            plan[key] = copy_input(source.absolute().parent / key, dest / key, plan[key], 65536)
    # Publish the receipt last. A partial import cannot start.
    publish(dest / 'lab.json', dict(target=args.target, ap=ap['sha256'], client=plan,
                                    task=publish(dest / 'task.json', task)))
    print(dest.relative_to(ROOT))


def job(path):
    path = local(path)
    require(path.parent.parent == ops() and re.fullmatch('[0-9]{8}', path.parent.name) and
            re.fullmatch(r's2[02]plus-[a-f0-9]{32}', path.name), 'expected a lab run directory')
    return path


def wait(folder, seconds, follow=False):
    end = time.monotonic() + seconds
    offset = 0
    while True:
        finished = (folder / 'end.json').exists()
        if follow:
            with local(folder / 'events.log').open('rb') as stream:
                stream.seek(offset)
                for line in stream:
                    print(line.decode(errors='replace'), end='', flush=True)
                offset = stream.tell()
        if finished:
            return read(folder / 'end.json')
        require(time.monotonic() < end, 'wait expired, owner unchanged')
        time.sleep(0.5)


def healthy(folder, target):
    start = read(folder / 'start.json')
    end = read(folder / 'end.json')
    require(start['target'] == target and folder.name.startswith(target + '-') and
            end['status'] == HEALTHY, 'predecessor did not close cleanly')
    record = local(verify(end['result']))
    require(record.name == 'result.json' and record.parent.parent == runs(target)
            and re.fullmatch('[a-f0-9]{32}', record.parent.name), 'wrong runner evidence')
    value = read(record)
    require(value['status'] == HEALTHY and value['ap_sha256'] == start['ap']
            and value['attendance'] == start['attendance'] and not os.path.lexists(owner(target)),
            'inconsistent close or pending owner')
    require(not any(p.stat().st_mtime_ns > record.stat().st_mtime_ns
                    for p in runs(target).glob('*/download.json')), 'superseded close')
    return value


def evidence(target, summary, task, mode):
    path = local(ROOT / summary['evidence'] / 'result.json')
    require(path.parent.parent == runs(target) and re.fullmatch('[a-f0-9]{32}', path.parent.name),
            'wrong target or resumed result')
    result = read(path)
    require(result['status'] == summary['status'] and result['target'] == task['target']
            and result['scope'] == task['scope'] and result['attendance'] == mode == summary['attendance']
            and result['ap_sha256'] == task['ap']['sha256'], 'runner result disagrees')
    return pin(path)


def report(folder, start, end):
    text = (f"## Run N · {start['target']} · {start['time']} KST\n\n"
            f"AP `{start['ap'][:8]}` · {start['attendance']} · client {end['client']}\n\n"
            f"Observation and limits pending. Runner outcome `{end['status']}`.\n\n"
            "Return evidence and next question pending. Redact before publication.\n")
    with (folder / 'report.md').open('x') as stream:
        stream.write(text)


class CueOutput:
    def __init__(self, terminal, stream):
        self.terminal = terminal
        self.stream = stream

    def write(self, text):
        try:
            self.stream.write(text)
        except OSError:
            pass
        return self.terminal.write(text)

    def flush(self):
        try:
            self.stream.flush()
        except OSError:
            pass
        self.terminal.flush()


def launch(args):
    target = args.target
    delivery = image(target, args.name)
    receipt = pin(delivery / 'lab.json')
    previous = None
    if args.command == 'queue':
        previous = job(args.after)
        wait(previous, args.timeout)
        healthy(previous, target)
    module = importlib.import_module(target + '_lean')
    require(module.ROOT == ROOT and ROOT / module.RUNS == runs(target), 'runner checkout mismatch')
    spec = read(verify(receipt))
    task_path = local(verify(spec['task']))
    require(spec['target'] == target and task_path == delivery / 'task.json', 'wrong task')
    task = module.load_task(task_path)
    require(task['ap']['sha256'] == spec['ap'], 'image changed')
    grant = ROOT / module.SESSION
    mode = 'attended' if args.attended else 'unattended'
    # Fixed grants ignore present. Refuse a contradictory request before dispatch.
    session = module._grant(grant)
    require(module._authorize(task, session, present=args.attended) == mode,
            'requested attendance differs from grant')
    plan = spec['client']
    if plan is not None:
        client.validate(plan, target, spec['ap'])
        for key in ('key', 'known_hosts'):
            require(local(verify(plan[key])) == delivery / key, 'wrong client input')
    now = datetime.now(KST)
    folder = local(ops() / now.strftime('%Y%m%d') / (target + '-' + uuid.uuid4().hex), False)
    folder.mkdir(mode=0o700, parents=True)
    start = dict(time=now.strftime('%F %T'), target=target, ap=spec['ap'], attendance=mode, delivery=receipt)
    publish(folder / 'start.json', start)
    end = dict(status='STOPPED', client='NONE')
    done = threading.Event()
    with (folder / 'events.log').open('x', buffering=1) as stream:
        def log(message):
            stream.write(f'{datetime.now(KST):%T} {message}\n')

        def observe():
            try:
                end['client'] = client.observe(module, task, session, plan, folder, done, log)
            except Exception as exc:
                end['client'] = 'ERROR'
                log('client error ' + type(exc).__name__)

        print(folder.relative_to(ROOT), flush=True)
        worker = threading.Thread(target=observe) if plan is not None else None
        try:
            if previous:
                healthy(previous, target)
                publish(previous / 'next.json', dict(job=folder.name, image=receipt))
            verify(spec['task'])
            require(module._grant(grant) == session, 'session changed before dispatch')
            log('START ' + mode)
            if worker:
                worker.start()
            # Keep the physical cue on the launch terminal and in the private follow stream.
            with redirect_stdout(CueOutput(sys.stdout, stream)):
                summary = module.run(task_path, grant, present=args.attended)
            end['result'] = evidence(target, summary, task, mode)
            end['status'] = summary['status']
            log('RESULT ' + end['status'])
        except BaseException as exc:
            log('STOPPED ' + type(exc).__name__)
            raise
        finally:
            done.set()
            if worker and worker.ident is not None:
                worker.join()
            publish(folder / 'end.json', end)
            report(folder, start, end)
    print(end['status'], end['client'])
    return exit_code(end)


def exit_code(end):
    return 0 if end['status'] == HEALTHY and end['client'] != 'ERROR' else 1


def status():
    import lean_boot
    for target in TARGETS:
        path = owner(target)
        guard = lean_boot.S20_CAMPAIGN if target == 's20plus' else lean_boot.registry.RESEARCH_PENDING
        records = sorted(runs(target).glob('*/download.json'), key=lambda p: p.stat().st_mtime_ns)
        if os.path.lexists(path) or os.path.lexists(local(guard, False)):
            state = 'OWNER PRESENT'
        elif records:
            result = records[-1].with_name('result.json')
            recovered = sorted(result.parent.glob('recover-*/result.json'), key=lambda p: p.stat().st_mtime_ns)
            if recovered:
                state = 'recovery ' + read(recovered[-1])['status']
            else:
                state = read(result)['status'] if result.is_file() else 'NO ORIGINAL RESULT'
        else:
            state = 'NO LOCAL RECORD'
        jobs = list(ops().glob(f'????????/{target}-*/start.json'))
        last = max(jobs, key=lambda p: p.stat().st_mtime_ns).parent if jobs else None
        print(target, state, 'latest lab job', last.relative_to(ROOT) if last else 'none')


def replay(path):
    """Compare the old chain grep to archived lean results. Cannot enqueue."""
    path = path.absolute()
    lines = path.read_text(errors='replace').splitlines()
    legacy = any(line.startswith('RESULT') and HEALTHY in line for line in lines)
    outcomes = [line for line in lines if line.startswith(('RESULT', 'STOPPED'))]
    verdict = 'hold'
    if len(outcomes) == 1 and outcomes[0].startswith('RESULT '):
        try:
            value = json.loads(outcomes[0].split(' ', 3)[3])
            require(re.fullmatch(r'workspace/private/runs/s2[02]plus-lean/[a-f0-9]{32}',
                                 value['evidence']), 'wrong evidence path')
            private = next(p for p in path.parents if p.name == 'private' and p.parent.name == 'workspace')
            result = read(private.parent.parent / value['evidence'] / 'result.json')
            if (value['status'] == result['status'] == HEALTHY
                    and value['attendance'] == result['attendance']
                    and value['candidate'] == result['candidate']):
                verdict = 'healthy result'
        except (StopIteration, IndexError, KeyError, TypeError, ValueError, OSError):
            pass
    print(path.name, 'legacy', 'next' if legacy else 'hold', '| lab', verdict)
    return verdict


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    for action in ('import', 'start', 'queue', 'wait', 'follow', 'status', 'replay'):
        sub = commands.add_parser(action)
        if action in ('import', 'start', 'queue'):
            sub.add_argument('target', choices=TARGETS)
            if action == 'import':
                sub.add_argument('source', type=Path)
                sub.add_argument('--base', type=Path, help='private same-target task with recovery inputs')
                sub.add_argument('--client', type=Path)
                sub.add_argument('--battery', type=int)
                sub.add_argument('--seconds', type=int)
                sub.add_argument('--reason', help='checked unchanged-return explanation for mixed away')
            sub.add_argument('name')
        if action in ('start', 'queue'):
            mode = sub.add_mutually_exclusive_group(required=True)
            mode.add_argument('--attended', action='store_true', help="operator confirms presence for this run")
            mode.add_argument('--away', action='store_true', help="caller checked return, review and all exclusions")
        if action in ('wait', 'follow', 'queue'):
            sub.add_argument('after', type=Path)
            sub.add_argument('--timeout', type=int, default=76*3600)
        if action == 'replay':
            sub.add_argument('logs', type=Path, nargs='+')
    args = parser.parse_args(argv)
    if args.command == 'import':
        ingest(args)
    elif args.command == 'status':
        status()
    elif args.command == 'replay':
        for path in args.logs:
            replay(path)
    elif args.command in ('follow', 'wait'):
        result = wait(job(args.after), args.timeout, args.command == 'follow')
        print(result['status'], result['client'])
        return exit_code(result)
    else:
        return launch(args)
    return 0


if __name__ == '__main__':
    os.umask(0o077)
    try:
        sys.exit(main())
    except Exception as exc:
        sys.exit(f'Lab stopped ({type(exc).__name__}): {exc}')
