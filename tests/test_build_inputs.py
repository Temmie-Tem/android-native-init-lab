"""Host-only, synthetic inputs. No worktree, device or production records required."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'workspace/public/src/scripts/lab'))
import build_inputs as inputs


class Store(unittest.TestCase):
    def setUp(self):
        (ROOT / 'workspace/private/scratch').mkdir(exist_ok=True, parents=True)
        self.base = Path(self.enterContext(tempfile.TemporaryDirectory(
            dir=ROOT / 'workspace/private/scratch')))
        self.directory = self.base / 'workspace/private/inputs/lab-builds'
        self.enterContext(patch.dict(os.environ, LAB_INPUT_STORE=str(self.directory)))
        self.donor = self.base / 'fixture'
        self.donor.write_bytes(b'input fixture')
        self.donor.chmod(0o700)

    def populate(self):
        groups = {k: {member: str(self.donor) for member in ['dir/tool', *names.split()]}
                  for k, names in inputs.REQUIRED.items()}
        groups['s22-ram'].update({'support/tool': str(self.donor), 'qemu/tool': str(self.donor)})
        for version in {inputs.revision(k) for k in groups}:
            inputs.ingest({k: v for k, v in groups.items() if inputs.revision(k) == version},
                          self.directory)
        self.donor.rename(self.base / 'moved')
        return groups

    def test_plans_resolve_with_only_the_store(self):
        groups = self.populate()
        for profile in ('server5', 'server5-73', 'server7-30', 'server30', 'o1b', 'ct4'):
            paths = inputs.plan(profile)
            self.assertTrue(paths)
            for root in paths.values():
                tool = root / 'dir/tool'
                self.assertTrue(tool.is_relative_to(self.directory))
                self.assertEqual(tool.read_bytes(), b'input fixture')
                self.assertEqual(tool.stat().st_nlink, 1)
                self.assertEqual(tool.stat().st_mode & 0o777, 0o500)
                self.assertFalse(tool.samefile(self.base / 'moved'))
        with self.assertRaises(ValueError):
            inputs.ingest(groups, self.directory)

    def test_builder_imports_do_not_need_donor_checkouts(self):
        # Load the actual entry modules with no store or previous run log present.
        src = ROOT / 'workspace/public/src'
        for where, statement in (
            ('platform/base_v2/air60', 'import air_build'),
            ('platform/base_v2/home_server', 'import lab'),
            ('platform/base_v2/home_server', 'import phone'),
            ('mainline/kernel73_h0/s22', 'import server573'),
        ):
            subprocess.run([sys.executable, '-B', '-c', statement], cwd=src / where, check=True)

    def test_restart_builder_can_import_the_stored_reference(self):
        self.populate()
        trial = ROOT / 'workspace/public/src/platform/base_v2/restart_trials'
        # The entry point runs as a script. Importing it as "build" shadows a
        # different module used in the original board preparation code.
        probe = """
import inspect
import runpy
trial = runpy.run_path('build.py')
assert (trial['REF'] / 'Image').read_bytes() == b'input fixture'
inspect.signature(trial['base'].extract).bind(trial['DONOR'])
"""
        subprocess.run([sys.executable, '-B', '-c', probe], cwd=trial, check=True)

    def test_changed_bytes_and_writable_inputs_are_refused(self):
        self.populate()
        file = inputs.resolve('s20-base') / 'dir/tool'
        file.chmod(0o700)
        with self.assertRaises(ValueError):
            inputs.plan('ct4')
        file.write_bytes(b'changed')
        file.chmod(0o500)
        with self.assertRaises(ValueError):
            inputs.plan('ct4')

    def test_wrong_name_and_manifest(self):
        self.populate()
        index = self.directory / inputs.VERSION / 'catalog.json'
        content = json.loads(index.read_bytes())
        content['s20-base'] = content['s22-watch']
        index.chmod(0o600)
        index.write_bytes(inputs.encode(content))
        index.chmod(0o400)
        with self.assertRaises((OSError, ValueError)):
            inputs.plan('server30')
        with self.assertRaises(ValueError):
            inputs.resolve('../foreign')
        manifest = inputs.resolve('s22-watch').parent / 'manifest.json'
        manifest.chmod(0o600)
        manifest.write_bytes(b'{}')
        manifest.chmod(0o400)
        with self.assertRaises(ValueError):
            inputs.plan('server5-73')

    def test_reject_links_and_escaping_members(self):
        alias = self.base / 'alias'
        alias.symlink_to(self.donor)
        with self.assertRaises(ValueError):
            inputs.ingest({'s20-base': {'tool': str(alias)}}, self.directory)
        with self.assertRaises(ValueError):
            inputs.ingest({'s20-base': {'../tool': str(self.donor)}}, self.directory)
        self.populate()
        file = inputs.resolve('s20-base') / 'dir/tool'
        os.link(file, self.base / 'other')
        with self.assertRaises(ValueError):
            inputs.plan('server30')

    def test_no_replacement_or_dependency_on_working_copy(self):
        self.populate()
        original = inputs.resolve('s20-base')
        work = self.base / 'working'
        inputs.materialize(original, work)
        inputs.materialize(original, work)
        copy = work / 'dir/tool'
        copy.write_bytes(b'local edit')
        with self.assertRaises(ValueError):
            inputs.materialize(original, work)
        self.assertEqual(copy.read_bytes(), b'local edit')
        self.assertEqual((original / 'dir/tool').read_bytes(), b'input fixture')

    def test_install_an_independent_copy_once(self):
        self.populate()
        destination = self.base / 'new/workspace/private/inputs/lab-builds'
        inputs.replicate(self.directory, destination)
        file = inputs.plan('ct4', directory=destination)['s20-base'] / 'lz4'
        self.assertFalse(file.samefile(inputs.resolve('s20-base') / 'lz4'))
        with self.assertRaises(ValueError):
            inputs.replicate(self.directory, destination)

    def test_plan_requires_the_actual_recipe_members(self):
        inputs.ingest({k: {'file': str(self.donor)} for k in inputs.PROFILES['ct4']}, self.directory)
        with self.assertRaisesRegex(ValueError, 'missing manifest'):
            inputs.plan('ct4')

    def test_working_layouts_are_local_and_separate(self):
        self.populate()
        private = self.base / 'fresh/workspace/private'
        inputs.prepare('ct4', private=private)
        self.assertTrue((private / 'analysis/s20plus-y2q-ct4-20261224/input/lz4').is_file())
        self.assertFalse((private / 'analysis/s20plus-y2q-ct3-20261224').exists())
        inputs.prepare('server5', private=private)
        self.assertTrue((private / 'build-inputs/armed/rdx.dtb').is_file())
        self.assertTrue((private / 'l2ro/kbuild/Module.symvers').is_file())
        inputs.prepare('server7-30', private=private)
        self.assertTrue((private / 'diskroot/support/tool').is_file())
        self.assertTrue((private / 'build-inputs/l2/l2export/board/tar_worker.inc').is_file())
        self.assertFalse(any(p.is_symlink() for p in private.rglob('*')))

    def test_receipt_relocation_preserves_the_donor(self):
        old = dict(inputs.fingerprint(self.donor), path='original')
        new = inputs.local_receipt(old, self.donor)
        self.assertEqual(old['path'], 'original')
        self.assertEqual(new, dict(old, path=str(self.donor)))
        self.donor.write_bytes(b'different')
        with self.assertRaises(ValueError):
            inputs.local_receipt(old, self.donor)

    def test_limit_fails_before_publication(self):
        with self.assertRaises(ValueError):
            inputs.ingest({'s20-base': {'file': str(self.donor)}}, self.directory, limit=1)
        self.assertFalse((self.directory / inputs.VERSION).exists())


if __name__ == '__main__':
    unittest.main()
