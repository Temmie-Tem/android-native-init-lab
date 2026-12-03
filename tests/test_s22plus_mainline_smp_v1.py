"""Successor wire qualification using a cross-built rendered producer."""
import errno
import hashlib
from pathlib import Path
import shutil
import struct
import socket
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT/'workspace/public/src'
CANARY = SRC/'mainline/s22plus_canary_h0'
UFS = SRC/'mainline/s22plus_ufs_link_h0'
HANDOFF = SRC/'mainline/s22plus_root_handoff_h0'
sys.path[:0] = [str(SRC), str(SRC/'scripts/revalidation'), str(HANDOFF)]
from mainline.s22plus_canary_h0 import smp_render, smp_wire, verify
from mainline.s22plus_ufs_link_h0 import link_wire as wire
import device_action_raw_capture_v1 as capture
import smp_kernel
import s22plus_mainline_download_access_v1 as download
import s22plus_mainline_goal_v1 as goal
import s22plus_mainline_profile_v1 as profile
import s22plus_mainline_smp_v1 as smp_v1
import s22plus_mainline_smp_v1_review_record as smp_review
import s22plus_mainline_ufs_access_v1 as ufs
from mainline.s22plus_canary_h0 import download_ram
from s22plus_native_records_v3 import SessionError, clock, publish, read, verify as verify_receipt


class Stop(Exception):
    """Ends a framing fixture after the base frame."""


class TestSmpWire(unittest.TestCase):
    KEY = b'\x01' + bytes(31)
    ID = b'\x02' + bytes(31)
    N0 = b'\x03' + bytes(31)
    N1 = b'\x04' + bytes(31)

    @classmethod
    def setUpClass(cls):
        scratch = ROOT/'workspace/private'
        cls.temp = tempfile.TemporaryDirectory(prefix='smp-wire-', dir=scratch)
        cls.addClassCleanup(cls.temp.cleanup)
        cls.folder = Path(cls.temp.name)
        text = (CANARY/'init.c').read_text()
        smp_source = smp_render.base(text)
        fixture = Path(__file__).with_name('s22plus_smp_observer_fixture.c')
        for label, source in [('smp', smp_source), ('legacy', text)]:
            work = cls.folder/label
            work.mkdir()
            (work/'observer.c').write_text(source)
            # The fixture needs the CPU directory definition to redirect reads even for legacy.
            (work/'seal.h').write_text('''
#define CANARY_PORT 47649
#ifndef SMP_FIXTURE
#define SMP_CPU_ROOT "/sys/devices/system/cpu"
#endif
static const unsigned char canary_key[32] = {1}, canary_id[32] = {2};
static const char canary_serial[] = "fixture", canary_udc[] = "fixture";
static const char canary_device_ip[] = "192.0.2.2", canary_host_ip[] = "192.0.2.1";
static const char canary_netmask[] = "255.255.255.0";
static const char canary_device_mac[] = "02:00:00:00:00:02", canary_host_mac[] = "02:00:00:00:00:01";
''')
            command = ['aarch64-linux-gnu-gcc', '-static', '-O2', '-DCANARY_H0_VM', '-DCANARY_DEBIAN_RAM',
                       '-DCANARY_DOWNLOAD_RAM', '-ffunction-sections', '-Wl,--gc-sections',
                       '-I', work, '-I', CANARY, '-I', UFS]
            command += ['-Wl,--wrap='+name for name in
                        ('open', 'opendir', 'stat', 'sysconf', 'getpid', 'getppid', 'clock_gettime', 'uname')]
            if label == 'smp':
                command.append('-DSMP_FIXTURE')
            subprocess.run(command+[fixture, '-o', work/'fixture'], check=True)
            info = subprocess.check_output(['file', work/'fixture'], text=True)
            if 'ARM aarch64' not in info or 'statically linked' not in info:
                raise AssertionError(info)
        subprocess.run(['dtc', '-I', 'dts', '-O', 'dtb', '-o', cls.folder/'fixture.dtb'],
                       input=b'/dts-v1/; / { compatible = "linux,dummy-virt"; };\n',check=True)

    def setUp(self):
        self.addCleanup(self.clean)
        self.root = Path(tempfile.mkdtemp(dir=self.folder))
        self.put('key', self.KEY)
        self.put('sys/firmware/fdt', (self.folder/'fixture.dtb').read_bytes())
        (self.root/'sys/class/block').mkdir(parents=True)
        self.put('proc/sys/kernel/random/boot_id', b'01234567-89ab-cdef-0123-456789abcdef\n')
        self.put('proc/1/exe', b'fixed PID1')
        self.put('proc/self/exe', b'fixed observer')
        self.put('etc/inittab', b'fixed init config')
        self.put('proc/1/status', b'NSpid:\t1\n')
        self.put('proc/self/status', b'NSpid:\t2\n')
        self.put('proc/1/ns/pid', b'namespace fixture')
        target = self.root/'proc/self/ns/pid'
        target.parent.mkdir(parents=True)
        target.symlink_to(self.root/'proc/1/ns/pid')
        self.manifest = dict(vm=True, key_path=str(self.root/'key'), candidate_id=self.ID.hex(),
            kernel_release='fixture-smp', init={'sha256':self.hash('proc/1/exe')},
            debian_ram=dict(schema=verify.SMP_SCHEMA, observer={'sha256':self.hash('proc/self/exe')},
                            inittab_sha256=self.hash('etc/inittab')))

    def clean(self):
        shutil.rmtree(self.root)

    def put(self, relative, data):
        target = self.root/relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)

    def hash(self, relative):
        return hashlib.sha256((self.root/relative).read_bytes()).hexdigest()

    def produce(self, first, count, late, later_count, *, legacy=False):
        for name, value in (('first',first),('late',late)):
            if value is None:
                (self.root/name).unlink(missing_ok=True)
            else:
                self.put(name,value)
        return subprocess.run(['qemu-aarch64', self.folder/('legacy' if legacy else 'smp')/'fixture',
                               self.root, str(count), str(later_count)],capture_output=True, check=False)

    def split(self, result):
        self.assertEqual(result.returncode,0,result.stderr)
        start = verify.response_size(self.manifest)+(self.root/'sys/firmware/fdt').stat().st_size
        end = start+168
        return result.stdout[:start], result.stdout[start:end], result.stdout[end:-32], result.stdout[-32:]

    def decode(self, raw, n0=N0, n1=N1):
        handles = [capture.publish_captured_bytes(self.root, f'raw-{len(list(self.root.glob("*.capture.json")))}',
                                                  stdout=data,stderr=b'') for data in raw]
        proof = smp_wire.rederive(*handles,self.manifest,n0,n1,vm=True)
        reopened = [capture.load_handle(h.receipt_path) for h in handles]
        self.assertEqual(proof,smp_wire.rederive(*reopened,self.manifest,n0,n1,vm=True))
        return proof

    def test_single(self):
        first, late, cpu, _ = self.split(self.produce(b'0\n',1,b'0\n',1))
        proof = self.decode((first,late,cpu))
        self.assertEqual((proof['cpu_result'],proof['first']['ids']), ('PARTIAL_MASK',[0]))
        with self.assertRaises(ValueError):
            smp_wire.return_digest(bytes(32),proof)

    def test_four(self):
        first, late, cpu, _ = self.split(self.produce(b'0-3\n',4,b'0-3\n',4))
        proof = self.decode((first,late,cpu))
        self.assertEqual((proof['cpu_result'],proof['late']['ids']), ('PARTIAL_MASK',[0,1,2,3]))

    def test_eight_and_digest_chain(self):
        first, late, cpu, digest = self.split(self.produce(b'0-7\n',8,b'0-7\n',8))
        proof = self.decode((first,late,cpu))
        self.assertTrue(proof['stable_eight'])
        self.assertEqual(proof['first']['mask'],255)
        self.assertEqual(digest,smp_wire.return_digest(b'\x05'+bytes(31),proof))

    def test_noncontiguous(self):
        first, late, cpu, _ = self.split(self.produce(b'0,2-3,7\n',4,b'0,2-3,7\n',4))
        proof = self.decode((first,late,cpu))
        self.assertEqual(proof['late']['ids'],[0,2,3,7])
        self.assertFalse(proof['stable_eight'])

    def test_both_directions_of_change(self):
        for start, first_count, end, late_count in ((b'0-3\n',4,b'0-7\n',8),(b'0-7\n',8,b'0-3\n',4)):
            with self.subTest(start=start,end=end):
                raw = self.split(self.produce(start,first_count,end,late_count))[:3]
                proof = self.decode(raw)
                self.assertEqual(proof['cpu_result'],'CHANGED_MASK')
                self.assertNotEqual(proof['first']['mask'],proof['late']['mask'])
                self.assertFalse(proof['stable_eight'])

    def test_invalid_first_or_second(self):
        bad = [(b'1-3\n',3,errno.EINVAL), (b'0,0\n',2,errno.EINVAL), (b'0-3,2-4\n',5,errno.EINVAL),
               (b'0,8\n',2,errno.EINVAL), (b'0-3\n',3,errno.EINVAL), (b'0-7\n',9,errno.EINVAL),
               (b'0,\n',1,errno.EINVAL), (b'0-7',8,errno.EINVAL), (None,1,errno.ENOENT)]
        for value, count, status in bad:
            with self.subTest(value=value,count=count):
                self.assertEqual(self.produce(value,count,b'0\n',1).returncode,status)
                self.assertEqual(self.produce(b'0\n',1,value,count).returncode,status)

    def test_authenticated_bindings_and_truncation(self):
        first, late, cpu, _ = self.split(self.produce(b'0-7\n',8,b'0-7\n',8))
        other_first, _, _, _ = self.split(self.produce(b'0-3\n',4,b'0-7\n',8))
        changed_boot = bytearray(cpu[:-32])
        changed_boot[104] ^= 1
        signed_wrong_boot = bytes(changed_boot)+wire.tag(self.KEY,self.ID,23,changed_boot)
        changed_count = bytearray(cpu[:-32])
        struct.pack_into('<I',changed_count,168,7)
        signed_wrong_count = bytes(changed_count)+wire.tag(self.KEY,self.ID,23,changed_count)
        wrong_tag = cpu[:-1]+bytes([cpu[-1]^1])
        for variant in [(first,late,signed_wrong_boot),(first,late,signed_wrong_count),(first,late,wrong_tag),
                        (other_first,late,cpu),
                        (first[:-1],late,cpu),(first,late[:-1],cpu),(first,late,cpu[:-1])]:
            with self.subTest(lengths=list(map(len,variant))), self.assertRaises(ValueError):
                self.decode(variant)
        with self.assertRaises(ValueError):
            self.decode((first,late,cpu),n0=bytes(32))
        with self.assertRaises(ValueError):
            self.decode((first,late,cpu),n1=bytes(32))

    def test_diagnostics_and_absence(self):
        p = 'sys/devices/system/cpu/cpu0/cpufreq/'
        self.put(p+'related_cpus',b'0 1 2 3\n')
        self.put(p+'scaling_driver',b'qcom-cpufreq-hw\n')
        self.put(p+'scaling_cur_freq',b'1234567\n')
        self.put('sys/class/thermal/thermal_zone7/type',b'cpu5-top-thermal\n')
        self.put('sys/class/thermal/thermal_zone7/temp',b'-1200\n')
        self.put('sys/class/thermal/thermal_zone0/type',b'cpu0-thermal\n')
        self.put('sys/class/thermal/thermal_zone0/temp',b'invalid\n')
        raw = self.split(self.produce(b'0-7\n',8,b'0-7\n',8))
        diagnostics = self.decode(raw[:3])['diagnostics']
        policy = diagnostics['cpufreq']['policy0']
        self.assertEqual(policy['related_cpus']['cpu_ids'],[0,1,2,3])
        self.assertEqual(policy['driver']['value'],'qcom-cpufreq-hw')
        self.assertEqual(policy['current_khz']['value'],1234567)
        self.assertEqual(diagnostics['cpufreq']['policy7']['driver']['errno'],errno.ENOENT)
        thermal = diagnostics['tsens_millidegrees']
        self.assertEqual(thermal['cpu5-top-thermal']['value'],-1200)
        self.assertEqual(thermal['cpu0-thermal']['errno'],errno.EINVAL)
        self.assertEqual(thermal['cpu7-top-thermal']['errno'],errno.ENOENT)

    def test_policy_alias_when_first_domain_cpu_is_offline(self):
        self.put('sys/devices/system/cpu/cpu5/cpufreq/related_cpus',b'4 5 6\n')
        raw = self.split(self.produce(b'0,5,7\n',3,b'0,5,7\n',3))
        diagnostics = self.decode(raw[:3])['diagnostics']
        self.assertEqual(diagnostics['cpufreq']['policy4']['related_cpus']['cpu_ids'],[4,5,6])

    def test_legacy_frames_and_eight_refusal(self):
        self.manifest['debian_ram']['schema'] = verify.LINK_SCHEMA
        self.assertEqual(verify.response_size(self.manifest),384)
        good = self.produce(b'0\n',1,b'0\n',1,legacy=True)
        self.assertEqual(good.returncode,0)
        self.put('legacy-raw',good.stdout)
        proof = verify.verify(self.root/'legacy-raw',self.manifest,self.N0,vm=True)
        self.assertEqual(proof['online_cpus'],1)
        self.assertNotIn('smp_first',proof)
        bad = self.produce(b'0-7\n',8,b'0-7\n',8,legacy=True)
        self.assertEqual(bad.returncode,errno.EINVAL)
        body = bytearray(good.stdout[:352])
        struct.pack_into('<I',body,228,8)
        self.put('legacy-raw',body+verify.tag(self.KEY,self.ID,1,body,manifest=self.manifest)+good.stdout[384:])
        with self.assertRaisesRegex(ValueError,'health fields'):
            verify.verify(self.root/'legacy-raw',self.manifest,self.N0,vm=True)


    def framed(self, base, manifest):
        """Run the production base framing against a loopback guest stand-in."""
        folder = Path(tempfile.mkdtemp(dir=self.root))
        manifest = dict(manifest, network={'host_ip': '127.0.0.1', 'device_ip': '127.0.0.1'}, port=1)
        listener = socket.socket()
        listener.bind(('127.0.0.1', 0))
        listener.listen(1)
        listener.settimeout(2)
        address = listener.getsockname()
        requests = []

        def serve():
            try:
                with listener.accept()[0] as client:
                    client.settimeout(2)
                    query = b''
                    while len(query) < 72:
                        chunk = client.recv(72 - len(query))
                        if not chunk:
                            break
                        query += chunk
                    requests.append(query)
                    client.sendall(base)
                    client.recv(1)
            except OSError:
                pass
            finally:
                listener.close()

        thread = threading.Thread(target=serve)
        thread.start()
        seen = []

        def after_base(client, proof, nonce):
            seen.append(proof)
            raise Stop()

        vm_entry = lambda handle, value, nonce: verify.verify_vm_capture(handle, value, nonce)
        with patch.object(download.secrets, 'token_bytes', return_value=self.N0), \
                patch.object(download.profile.codec, 'verify_capture', side_effect=vm_entry):
            with self.assertRaises(Stop):
                download.capture_connection(folder, manifest, {'interface': 'lo'},
                                            deadline_ns=clock() + 3_000_000_000, guard=lambda phase: None,
                                            before_control=lambda *args: None,
                                            connect=lambda client: client.connect(address), after_base=after_base)
        thread.join(3)
        self.assertFalse(thread.is_alive())
        self.assertEqual(requests, [verify.request(self.KEY, self.ID, self.N0, manifest=manifest)])
        return folder, seen[0]

    def test_live_base_prefix_is_388_for_smp_and_384_for_legacy(self):
        result = self.produce(b'0-7\n', 8, b'0-7\n', 8)
        size = (self.root/'sys/firmware/fdt').stat().st_size
        base = result.stdout[:388 + size]
        self.assertEqual(download.prefix_size(self.manifest), 388)
        folder, proof = self.framed(base, self.manifest)
        self.assertEqual(proof['smp_first']['mask'], 0xff)
        prefix = capture.read_stdout(capture.load_handle(folder/'prefix.capture.json'), maximum=388)
        response = capture.read_stdout(capture.load_handle(folder/'response.capture.json'), maximum=388 + size)
        self.assertEqual((prefix, response), (base[:388], base))
        self.assertTrue((folder/'base-complete.json').exists())
        legacy = dict(self.manifest, debian_ram=dict(self.manifest['debian_ram'], schema=verify.LINK_SCHEMA))
        self.assertEqual(download.prefix_size(legacy), 384)
        old = self.produce(b'0\n', 1, b'0\n', 1, legacy=True).stdout
        folder, proof = self.framed(old, legacy)
        self.assertEqual(proof['online_cpus'], 1)
        self.assertEqual(capture.read_stdout(capture.load_handle(folder/'prefix.capture.json'), maximum=384), old[:384])

    def test_legacy_frame_size_is_unchanged(self):
        prefix = bytearray(388)
        struct.pack_into('<I', prefix, 248, 100)
        self.assertEqual(download_ram.frame_size(bytes(prefix[:384])), 484)
        self.assertEqual(download_ram.frame_size(bytes(prefix), 388), 488)
        for value, size in ((bytes(prefix), 384), (bytes(prefix[:384]), 388), (bytes(prefix[:386]), 386)):
            with self.assertRaises(ValueError):
                download_ram.frame_size(value, size)

    def test_sidecar_capture_and_clean_pre_permit_close(self):
        _, _, sidecar, _ = self.split(self.produce(b'0-3\n', 4, b'0-3\n', 4))
        for extra in (b'', b'G'):
            with self.subTest(extra=extra):
                folder = Path(tempfile.mkdtemp(dir=self.root))
                publish(folder/'witness-complete.json', {'fixture': 'witness'})
                host, guest = socket.socketpair()
                with host:
                    guest.sendall(sidecar + extra)
                    guest.close()
                    deadline = clock() + 2_000_000_000
                    done = ufs.capture_smp(host, folder, deadline)
                    self.assertEqual(read(verify_receipt(done))['witness']['path'], str(folder/'witness-complete.json'))
                    self.assertEqual(capture.read_stdout(capture.load_handle(folder/'smp-cpu.capture.json'),
                                                         maximum=smp_wire.LATE_SIZE), sidecar)
                    if extra:
                        with self.assertRaisesRegex(SessionError, 'carried bytes'):
                            ufs.smp_close(host, folder, deadline)
                        self.assertEqual(read(folder/'smp-close.json')['extra_bytes'], 1)
                    else:
                        ufs.smp_close(host, folder, deadline)
                        self.assertTrue(read(folder/'smp-close.json')['eof'])


class TestRender(unittest.TestCase):
    def test_vm_and_handset_serve_bind_return_once(self):
        sys.path.insert(0, str(UFS))
        import link_initramfs
        plain = link_initramfs.observer_source()
        inline = link_initramfs.observer_source(route=True, witness_floor=True)
        # The handset applies both edits; the VM copies the dwell section and binds its own serve().
        self.assertEqual(smp_render.late(inline), smp_render.bind_return(smp_render.late_witness(inline)))
        for rendered in (smp_render.late(smp_render.base(inline)), smp_render.bind_return(smp_render.base(plain))):
            self.assertEqual(rendered.count('smp_bind_return(ml030_result_digest);'), 1)
            self.assertLess(rendered.index('smp_bind_return(ml030_result_digest);'),
                            rendered.index('error=download_finish(client,response);'))
        with self.assertRaises(ValueError):
            smp_render.bind_return((CANARY/'init.c').read_text())  # no Download-return anchor


class TestConfig(unittest.TestCase):
    def test_exactly_one_removed_token(self):
        original = (CANARY/'g0q.fragment').read_bytes()
        expected = original.replace(b' maxcpus=1 ', b' ')
        self.assertEqual(smp_kernel.uncapped_config(original),expected)
        with self.assertRaises(ValueError):
            smp_kernel.uncapped_config(expected)

    def test_stale_image_and_exports_are_rejected(self):
        with tempfile.TemporaryDirectory(dir=ROOT/'workspace/private') as directory:
            folder = Path(directory)
            source, build = folder/'station', folder/'smp'
            pin = smp_kernel.digest
            (source/'out').mkdir(parents=True)
            build.mkdir()
            seed = source/'out/.config'
            seed.write_bytes((CANARY/'g0q.fragment').read_bytes())
            config = build/'.config'
            config.write_bytes(smp_kernel.uncapped_config(seed.read_bytes()))
            image = build/'Image'
            exports = build/'Module.symvers'
            vmlinux = build/'vmlinux.symvers'
            for path in (image, exports, vmlinux):
                path.write_text(path.name)
            with patch.multiple(smp_kernel, BUILD=build, IMAGE=image, IMAGE_SHA256=pin(image),
                                CONFIG_SHA256=pin(config), VMLINUX_EXPORTS_SHA256=pin(vmlinux)):
                station_config, station_exports = pin(seed), pin(exports)
                self.assertEqual(smp_kernel.validate(source,station_config,station_exports)[image],pin(image))
                for path in (image,vmlinux,exports):
                    before = path.read_bytes()
                    path.write_bytes(b'stale')
                    with self.assertRaisesRegex(ValueError,'Image, config or exports'):
                        smp_kernel.validate(source,station_config,station_exports)
                    path.write_bytes(before)

    def test_module_is_bound_to_new_kernel_and_overlay(self):
        pins = {Path('/fixture/Image'):'smp-image', Path('/fixture/Module.symvers'):'exports'}
        module = {'sha256':'rebuilt'}
        component = dict(schema=smp_kernel.COMPONENT_SCHEMA,module=module,
                         inputs={str(path):sha for path,sha in pins.items()},
                         overlay={'overlay_sha256':smp_kernel.OVERLAY_SHA256})
        smp_kernel.verify_component(component,module,pins)
        with self.assertRaisesRegex(ValueError,'module'):
            smp_kernel.verify_component(component,{'sha256':'stale'},pins)
        component['inputs']['/fixture/Image'] = 'base-v1-image'
        with self.assertRaisesRegex(ValueError,'kernel'):
            smp_kernel.verify_component(component,module,pins)


class TestSmpAdapter(unittest.TestCase):
    def test_sources_are_tracked_relative_paths(self):
        self.assertEqual(len(smp_v1.SOURCES), len(set(smp_v1.SOURCES)))
        for path in smp_v1.SOURCES:
            self.assertFalse(Path(path).is_absolute() or 'smp-out' in path or 'private' in path, path)
            self.assertTrue((ROOT/path).is_file(), path)
        for path in (smp_v1.POLICY, 'workspace/public/src/mainline/s22plus_canary_h0/smp_wire.py',
                     'workspace/public/src/scripts/revalidation/s22plus_mainline_ufs_access_v1.py'):
            self.assertIn(path, smp_v1.SOURCES)
        self.assertTrue(set(goal.base_v1.SOURCES) <= set(smp_v1.SOURCES))
        self.assertEqual(str(smp_v1.RETAINED), 'workspace/private/outputs/s22plus-smp-v1-20261203/candidate')

    def test_topic_profile_and_reviewed_enrollment(self):
        image = {'schema': profile.SMP_SCHEMA}
        self.assertEqual(profile.goal_topic(image), profile.SMP_TOPIC)
        self.assertEqual(goal.TOPICS[goal.TOPICS.index(profile.BASE_V1_TOPIC):goal.TOPICS.index(profile.SMP_TOPIC)+1], (profile.BASE_V1_TOPIC, profile.SMP_TOPIC))
        self.assertTrue(profile.pid1_exchange(image) and profile.base1_exchange(image) and not profile.base_v1(image))
        self.assertEqual(profile.goal_review(profile.SMP_TOPIC), profile.SMP_REVIEW)
        self.assertTrue((ROOT/profile.SMP_REVIEW).is_file())
        # The historical on-disk review may have been superseded by a common
        # contract change. Exact fixture enrollment is exercised below.
        self.assertEqual(profile.SMP_TOPIC in goal.ADAPTERS, goal.reviewed_smp_v1(ROOT) is not None)

    def test_review_generator_and_guarded_enrollment(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            for name in smp_v1.SOURCES:
                path = root/name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(name)
            output = root/profile.SMP_REVIEW
            output.parent.mkdir(parents=True, exist_ok=True)
            verdict = root/'verdict.json'
            self.assertIsNone(goal.reviewed_smp_v1(root))
            for bad in (dict(verdict='HOLD', findings=[]), dict(verdict='PASS_GO', findings=[{'severity': 'BLOCKING'}])):
                verdict.write_text(__import__('json').dumps(bad))
                with self.assertRaises(ValueError):
                    smp_review.generate(root, 'fixture', smp_v1.SCOPE, verdict, output)
            verdict = root/'verdict-pass.json'
            publish(verdict, dict(verdict='PASS_GO', findings=[dict(severity='NIT')]))
            with self.assertRaises(ValueError):
                smp_review.generate(root, 'fixture', 'S22PLUS_MAINLINE_GOAL_INSTALLED_BASE_V1', verdict, output)
            receipt = smp_review.generate(root, 'fixture', smp_v1.SCOPE, verdict, output)
            review = read(verify_receipt(receipt))
            self.assertEqual([row['path'] for row in review['sources']], list(smp_v1.SOURCES))
            adapter = goal.reviewed_smp_v1(root)
            self.assertIs(adapter.classify, smp_v1.classify)
            with patch.object(smp_v1, 'IMAGE_SHA', None):
                self.assertIsNone(goal.reviewed_smp_v1(root))
            (root/smp_v1.SOURCES[0]).write_text('changed after review')
            self.assertIsNone(goal.reviewed_smp_v1(root))


class TestSmpClassify(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        directory = Path(temporary.name)/'task-1'/'operation-0001'
        directory.mkdir(parents=True)
        self.operation = dict(task=dict(path=str(directory.parent/'task.json')), N={'schema': profile.SMP_SCHEMA})
        publish(directory/'operation.json', self.operation)

    def cpu(self, result):
        return dict(cpu=dict(stable_eight=result == 'STABLE_EIGHT', cpu_result=result), complete={'fixture': 1})

    def classify(self, smp, terminal, *, returned=None):
        with patch.object(ufs, 'rederive_smp', return_value=smp), \
                patch.object(ufs, 'rederive_return', return_value=returned), \
                patch('s22plus_native_adapter_v3.Adapter', Mock()):
            return smp_v1.classify(ROOT, self.operation, dict(mainline=terminal))

    def test_partial_or_changed_mask_without_owner_closure_is_unresolved(self):
        for result in smp_v1.NEGATIVE:
            smp = self.cpu(result)
            terminal = dict(status='SMP_'+result, smp_cpu=smp, smp_cpu_result=result, smp_pre_permit_close={'close': 1},
                            automatic_download_return_proved=False, original_a_return_proved=True)
            with self.subTest(result=result), self.assertRaisesRegex(SessionError, 'previous journal is unresolved'):
                self.classify(smp, terminal)

    def test_stable_eight_requires_the_full_base_v1_pass(self):
        smp = self.cpu('STABLE_EIGHT')
        proof = dict(smp=smp, verdict='INSTALLED_BASE_V1_OBSERVED', installed_pid1=True, wifi_ok=True,
                     usb_ssh=True, lan_ssh=True, write_free=True)
        link = dict(result=proof)
        terminal = dict(status='PASS_KERNEL_SMP_V1', smp_cpu=smp, smp_cpu_result='STABLE_EIGHT', ufs_evidence=link,
                        installed_pid1=True, installed_wifi_gateway=True, installed_usb_ssh=True,
                        installed_lan_ssh=True, ufs_gate_write_free=True,
                        automatic_download_return_proved=True, original_a_return_proved=True)
        self.assertEqual(self.classify(smp, terminal, returned=dict(link=link)), 'proved')
        for change in (dict(status='PASS_INSTALLED_BASE_V1'), dict(automatic_download_return_proved=False),
                       dict(installed_lan_ssh=False)):
            with self.subTest(change=change), self.assertRaises(SessionError):
                self.classify(smp, dict(terminal, **change), returned=dict(link=link))
        with self.assertRaises(SessionError):
            self.classify(self.cpu('NO_PROOF'), dict(terminal, smp_cpu=self.cpu('NO_PROOF'), smp_cpu_result='NO_PROOF'))
