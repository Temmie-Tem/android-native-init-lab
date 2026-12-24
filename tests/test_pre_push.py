"""Fail on drift from any Actions run step, including the V2 isolation recipe."""
from pathlib import Path
import sys
import textwrap
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'workspace/public/src/scripts/security'))
import pre_push


class PrePush(unittest.TestCase):
    def test_all_public_checks(self):
        steps = []
        for workflow in sorted((ROOT / '.github/workflows').glob('*.y*ml')):
            lines = workflow.read_text().splitlines()
            for i, line in enumerate(lines):
                if not line.lstrip().startswith('run:'):
                    continue
                command = line.split(':', 1)[1].strip()
                if command == '|':
                    body = []
                    for part in lines[i+1:]:
                        if part and not part.startswith(' ' * (len(line)-len(line.lstrip())+1)):
                            break
                        body.append(part)
                    command = textwrap.dedent('\n'.join(body)).strip()
                steps.append(command)
        self.assertEqual(tuple(steps), pre_push.CHECKS)

    def test_failed_pin_audit_still_runs_other_job_and_fails_command(self):
        with patch.object(pre_push.subprocess, 'run') as run:
            run.side_effect = [pre_push.subprocess.CompletedProcess([], int('audit.py' in cmd))
                               for cmd in pre_push.CHECKS]
            with self.assertRaisesRegex(SystemExit, 'audit.py'):
                pre_push.run_checks(ROOT, {})
            self.assertEqual(run.call_count, len(pre_push.CHECKS))
