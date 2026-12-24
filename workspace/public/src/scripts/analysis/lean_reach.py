"""Measure a lean runner in a fresh CPython 3.12+ process. Host tests only."""
import argparse
import ast
import csv
import importlib
import inspect
import sys
import unittest
from collections import defaultdict
from pathlib import Path

SRC = Path(__file__).resolve().parents[2]
REVALIDATION = SRC / 'scripts/revalidation'


def imports(start):
    """Conservative source graph, including local imports inside unused functions."""
    seen = set()
    pending = [start]
    while pending:
        path = pending.pop()
        if path in seen:
            continue
        seen.add(path)
        names = set()
        for node in ast.walk(ast.parse(path.read_bytes())):
            if isinstance(node, ast.Import):
                names.update(alias.name for alias in node.names)
            if isinstance(node, ast.ImportFrom) and node.module and not node.level:
                names.add(node.module)
                names.update(node.module + '.' + alias.name for alias in node.names)
        for name in names:
            for root in (REVALIDATION, SRC):
                base = root.joinpath(*name.split('.'))
                candidates = (base.with_suffix('.py'), base / '__init__.py')
                found = next((item for item in candidates if item.is_file()), None)
                if found:
                    pending.append(found)
                    break
    return {str(path.relative_to(SRC)) for path in seen}


def trace(runner):
    # PY_START covers new threads too. A worker without a runner frame only
    # contributes to the whole suite column. Count qualified names once.
    hits = defaultdict(lambda: defaultdict(set))
    monitoring = sys.monitoring
    tool = monitoring.COVERAGE_ID
    prefix = str(SRC) + '/'
    phase = 'import'

    def started(code, offset):
        if not code.co_filename.startswith(prefix):
            return monitoring.DISABLE
        row = hits[code.co_filename[len(prefix):]]
        name = code.co_qualname.replace('.<locals>.', '.')
        if code.co_name == '<module>':
            row['loaded'].add(phase)
        if (code.co_flags & inspect.CO_NEWLOCALS and not code.co_name.startswith('<')
                and code.co_name != '__annotate__'):
            row[phase].add(name)
            if phase == 'test':
                frame = sys._getframe(1)
                while frame:
                    if frame.f_code.co_name in ('run', 'recover'):
                        if frame.f_code.co_filename.endswith('/' + runner + '.py'):
                            row['under'].add(name)
                            break
                        if frame.f_code.co_filename.endswith('plus_lean.py'):
                            return  # the peer concurrency fixture
                    frame = frame.f_back
                else:
                    # May yet be called from run or recover later in the suite.
                    return
        return monitoring.DISABLE

    monitoring.use_tool_id(tool, 'lean reach')
    monitoring.register_callback(tool, monitoring.events.PY_START, started)
    monitoring.set_events(tool, monitoring.events.PY_START)
    try:
        importlib.import_module(runner)
        phase = 'fixture'
        monitoring.restart_events()
        suite = unittest.defaultTestLoader.loadTestsFromName('test_' + runner)
        phase = 'test'
        monitoring.restart_events()
        if not unittest.TextTestRunner().run(suite).wasSuccessful():
            raise SystemExit('test failure, no measurement published')
    finally:
        monitoring.set_events(tool, 0)
        monitoring.free_tool_id(tool)
    return hits


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('target', choices=['s20plus', 's22plus'])
    args = parser.parse_args()
    runner = args.target + '_lean'
    sys.path[:0] = [str(REVALIDATION), str(SRC), str(SRC.parents[2] / 'tests')]
    graph = imports(REVALIDATION / (runner + '.py'))
    hits = trace(runner)
    writer = csv.writer(sys.stdout, lineterminator='\n')
    writer.writerow(['source', 'lines', 'static', 'loaded', 'import_calls', 'suite_calls', 'runner_stack'])
    for path in sorted(graph | hits.keys()):
        if not path.startswith('scripts/revalidation/') or not (SRC / path).is_file():
            continue
        row = hits[path]
        writer.writerow([path.rsplit('/', 1)[-1], len((SRC / path).read_bytes().splitlines()),
                         'yes' if path in graph else 'no',
                         *(' '.join(sorted(row[key])) for key in ('loaded', 'import', 'test', 'under'))])


if __name__ == '__main__':
    main()
