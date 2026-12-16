"""Offline enrollment and terminal observer fixtures. No worker, network or handset."""
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch
from uuid import UUID

ROOT = Path(__file__).resolve().parents[1]
HERE = ROOT/"workspace/public/src/platform/controllers/fyg8_attended/link02"
sys.path[:0] = [str(HERE), str(ROOT/"tests")]
import observe as side
import test_s22plus_v2_link02 as frames
from s22plus_native_records_v3 import Journal, clock, host_boot, pin, publish, read, verify

m4, backend, rx = side.m4, side.backend, side.rx
reg = m4.attended_registry


def load_fixture(**changes):
    path = ROOT/reg.LINK02_CATALOG
    row = dict(read(path), seal="ee"*32)
    row.update(changes)
    with patch.object(reg, "read", side_effect=lambda p: row if p == path else read(p)):
        return reg.load_link02(m4.Release, m4.LISTENER, m4.LINK)[0]


def replace_release(version):
    # release() resolves by schema. Keep the test fixture independent of the
    # local catalog's current delivery without registering a duplicate schema.
    others = tuple(v for v in m4.V2_ATTENDED if v.schema != version.schema)
    return patch.object(m4, "V2_ATTENDED", (*others, version))


class Registration(unittest.TestCase):
    def test_unsealed_has_no_release_or_reread(self):
        self.assertEqual(load_fixture(seal=None), {})
        version = load_fixture()[reg.LINK02_ID]
        self.assertEqual(version.previous_owner, m4.LISTENER["listener-20261216-1"].owner)
        self.assertEqual(version.scope, reg.BRIDGE_SCOPE)
        self.assertFalse(m4.is_session(version))
        owner = SimpleNamespace(request=dict(operation="mainline-ram", N=dict(schema=version.schema)))
        self.assertFalse(side.recovery._reread_owner(owner, "N_INTENDED"))

    def test_wrong_lineage_or_legacy_reuse(self):
        old = read(ROOT/reg.LINK_CATALOG)
        for field in ("ap", "init", "previous", "after", "transport", "network_sha256", "id", "family"):
            value = old[field] if field in ("ap","init","previous","after","id") else "aa"*32
            with self.subTest(field=field), self.assertRaises(ValueError):
                load_fixture(**{field:value})

    def test_review_coverage(self):
        sources = {reg.LINK02_CATALOG, *reg.LINK02_OBSERVER}
        releases = load_fixture()
        with patch.object(m4, "LINK02", releases):
            self.assertLessEqual(sources, set(m4.watchdog_sources(releases[reg.LINK02_ID])))
        self.assertLessEqual({ROOT/path for path in sources}, set(backend.review_sources(ROOT)))

    def test_reject_old_image_or_delivery_even_with_right_schema(self):
        releases = load_fixture()
        version = releases[reg.LINK02_ID]
        image = dict(schema=version.schema, ap=dict(sha256=version.ap), qualification=dict(sha256=version.seal))
        with patch.dict(m4.V2_DATA, releases), replace_release(version):
            self.assertEqual(m4.release(image), version)
            self.assertEqual(side.entry.mainline.task_seconds(image, side.entry.mainline.profile), 2100)
            self.assertTrue(side.entry.mainline.needs_properties(dict(N=image)))
            for field in ("ap", "qualification"):
                with self.subTest(field=field), self.assertRaises(ValueError):
                    m4.release(dict(image, **{field:dict(sha256=version.previous)}))

    def test_detached_and_only_exact_attended_task(self):
        releases = load_fixture()
        version = releases[reg.LINK02_ID]
        bound = dict(operation="mainline-ram", base=ROOT/version.owner,
                     task_value=dict(N=dict(schema=version.schema), recovery_mode="attended"))
        intent = dict(sha256="ab"*32)
        with patch.object(m4, "LINK02", releases), patch.object(backend.subprocess, "Popen") as spawn:
            for wrong in (dict(bound, operation="other"), dict(bound, base=ROOT/version.previous_owner),
                          dict(bound, task_value=dict(N=dict(schema=version.schema), recovery_mode="automatic")),
                          dict(bound, task_value=dict(N=dict(schema="other"), recovery_mode="attended"))):
                backend.start_link02_observer(ROOT, wrong, intent)
            spawn.assert_not_called()
            backend.start_link02_observer(ROOT, bound, intent)
            spawn.assert_called_once()
            args, kwargs = spawn.call_args
            self.assertEqual(args[0][-2:], [str(HERE/"observe.py"), intent["sha256"]])
            self.assertTrue(kwargs["start_new_session"] and kwargs["close_fds"])
            spawn.return_value.wait.assert_not_called()
            spawn.side_effect = OSError()
            with patch.object(backend.records, "publish") as record:
                backend.start_link02_observer(ROOT, bound, intent)
                record.assert_called_once()
            self.assertEqual(spawn.call_count, 2)


class Observer(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=ROOT/"workspace/private/outputs")
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.directory = self.base/"task-1"
        self.op = self.directory/"operation-0001"
        self.op.mkdir(parents=True)
        (self.directory/"journal").mkdir()
        self.out = self.base/"evidence"
        self.out.mkdir(mode=0o700)
        self.epoch = host_boot()
        self.now = clock()
        self.intent = dict(host_boot=self.epoch, boottime_ns=self.now-2)
        self.ref = publish(self.base/"intent.json", self.intent)
        self.delivery = publish(self.base/"delivery.json", dict(
            lan_plan=dict(host=str(frames.LAN), interface="fixture", ifindex=2)))
        releases = load_fixture(seal=self.delivery["sha256"])
        version = releases[reg.LINK02_ID]
        self.enterContext(replace_release(version))
        self.enterContext(patch.dict(m4.V2_DATA, releases))
        image = dict(schema=version.schema, qualification=self.delivery, member="test", ap=dict(sha256=version.ap))
        task = dict(N=image)
        task_ref = publish(self.directory/"task.json", task)
        self.bound = dict(directory=self.directory, base=self.base, task=task_ref, task_value=task)
        self.grant = publish(self.directory/"grant.json", dict(task=task_ref, host_boot=self.epoch,
                             opened_ns=self.now-1, deadline_ns=self.now+2100*rx.SECOND-1))
        request = dict(operation="mainline-ram", grant=self.grant, N=image, task=task_ref)
        publish(self.op/"operation.json", request)
        folder = self.op/"io-install-native-first/attempt-0001"
        folder.mkdir(parents=True)
        self.launch = publish(folder/"launch.json", dict(boottime_ns=self.now, step="install-native-first",
            role="N", member=image["member"], ap=image["ap"], ticket=True, revalidation=True))
        self.journal = Journal(self.op/"journal")
        self.journal.append("effect-intent", action="download", step="android-download", role="A")
        self.transfer()
        self.validate = self.enterContext(patch.object(side, "validate_grant"))

    def test_approval_dispatch_is_joined_before_collecting(self):
        release = load_fixture()[reg.LINK02_ID]._replace(owner=self.base.name)
        folder = self.base/backend.DISPATCH
        folder.mkdir()
        task = dict(self.bound["task_value"], operations=["mainline-ram"], seconds=2100,
                    operation_budget=1, recovery_mode="attended")
        bound = dict(self.bound, entry=dict(path="terminal"), entry_args=["start","task"],
                     task_value=task, approval=self.ref, review=self.ref, preceding_closed=self.ref)
        intent = dict(self.intent, task=bound["task"], approval=self.ref, entry_review=self.ref,
                      entry=bound["entry"], preceding_closed=self.ref, bridge_review=self.ref,
                      schema="s22plus-terminal-dispatch-v1", command=["/usr/bin/python3","terminal","start","task"])
        ref = publish(folder/"intent.json", intent)
        publish(folder/"spawned.json", dict(intent=ref))
        with patch.object(side, "ROOT", self.base.parent), patch.dict(m4.LINK02, {reg.LINK02_ID:release}), \
             patch.object(side.entry, "bundle", return_value=bound) as bundle, \
             patch.object(backend, "verify_bridge") as check, patch.object(m4, "image_for", return_value=task["N"]):
            with self.assertRaises(ValueError):
                side.dispatch("ab"*32)
            self.assertEqual(side.dispatch(ref["sha256"]), (bound, ref))
            bundle.assert_called_once_with(self.base.parent, self.base, approval=True)
            check.assert_called_once_with(self.base.parent, expected=self.ref)
            bound["approval"] = self.delivery
            with self.assertRaises(ValueError):
                side.dispatch(ref["sha256"])

    def transfer(self):
        self.journal.append("effect-intent", action="transfer", step="install-native-first",
                            role="N", detail=dict(launch=self.launch))

    def test_only_original_native_intent(self):
        request, basis, window = side.await_launch(self.bound, self.intent)
        self.validate.assert_called_once()
        self.assertEqual(request["grant"], self.grant)
        self.assertEqual(basis["basis"], self.launch)
        self.assertEqual(window.launch, self.now)
        self.assertEqual(window.end, self.now+240*rx.SECOND)
        self.assertEqual(window.closed, self.directory/"closed.json")
        self.transfer()
        with self.assertRaisesRegex(ValueError, "multiple native intents"):
            side.await_launch(self.bound, self.intent)

    def test_wrong_task_epoch_or_closed(self):
        with self.assertRaisesRegex(ValueError, "foreign grant"):
            side.await_launch(dict(self.bound, task=self.ref), self.intent)
        with self.assertRaisesRegex(ValueError, "foreign grant"):
            side.await_launch(self.bound, dict(self.intent, host_boot="other"))
        (self.directory/"closed.json").touch()
        with self.assertRaisesRegex(ValueError, "no live"):
            side.await_launch(self.bound, self.intent)

    def collect(self, witness=None):
        with patch.object(rx.Identity, "from_delivery", return_value=frames.ID), \
             patch.object(rx.socket, "if_nametoindex", return_value=2), patch.object(rx.socket, "socket") as sock:
            if witness is not None:
                self.enterContext(patch.object(side, "usb_witness", return_value=(witness, self.ref)))
            udp = sock.return_value.__enter__.return_value
            def recv(size):
                self.assertEqual(size, 184)
                if udp.recvfrom.call_count > 1:
                    (self.directory/"closed.json").touch()
                return frames.packet(), frames.PEER
            udp.recvfrom.side_effect = recv
            report = side.observe(self.out, self.bound, self.ref)
            udp.bind.assert_called_once_with((str(frames.LAN.ip), 48480))
            udp.send.assert_not_called()
            udp.sendto.assert_not_called()
            self.assertFalse(report["authority"])
            self.assertEqual(report["retained"], 1)
            raw = rx.raw.load_handle(verify(report["captures"][0]))
            self.assertEqual(rx.raw.read_stdout(raw, maximum=184), frames.packet())
            return report

    def test_passive_guest_assertion_and_raw_receipt(self):
        result = self.collect()
        self.assertEqual(result["result"], "DIAG_WRITE_NO_ACCEPT")
        self.assertEqual(result["boot_provenance"], "guest-asserted")
        self.assertEqual(result["record_boot"], str(frames.BOOT))

    def test_foreign_boot_cannot_override_authenticated_usb(self):
        result = self.collect(UUID(int=2))
        self.assertEqual(result["result"], "ATTACHED")
        self.assertIsNone(result["record_boot"])

    def test_signed_hello_even_without_service_permit(self):
        from cryptography import x509
        from cryptography.exceptions import InvalidSignature
        from cryptography.hazmat.primitives import hashes
        from cryptography.hazmat.primitives.asymmetric import ec
        from mainline.s22plus_native_data_backup_h0 import receive_tls
        request, basis, _ = side.await_launch(self.bound, self.intent)
        peer, nonce = b"P"*32, b"C"*32
        key = ec.generate_private_key(ec.SECP256R1())
        cert = Mock()
        cert.fingerprint.return_value = peer
        cert.public_key.return_value = key.public_key()
        value = dict(credentials={"server.crt":self.ref})
        boot = str(frames.BOOT).encode()
        route = b"\x02"+bytes(831)
        signed = b"S22-FYG8-USB-ROUTE-v1"+peer+nonce+boot+route
        sig = key.sign(signed, ec.ECDSA(hashes.SHA256()))
        raw = b"W12HEL01"+frames.ID.task+nonce+b"B"*32+boot+route+bytes([len(sig)])+sig
        owner = dict(operation=basis["operation"], host_boot=self.epoch, runner_task=request["task"],
                     grant=self.grant, station_start="USB1", server_sha256=peer.hex(), task=frames.ID.task.hex(),
                     image=frames.ID.image, from_ns=self.now, end_ns=self.now+120*rx.SECOND)
        with patch.object(x509, "load_pem_x509_certificate", return_value=cert), \
             patch.object(receive_tls, "admit_route") as admit:
            for valid in (True, False):
                folder = self.out/str(valid)
                folder.mkdir()
                publish(folder/"owner.json", owner)
                wire = raw if valid else raw[:-1]+bytes([raw[-1]^1])
                ref = publish(folder/("hello-"+nonce.hex()+".json"), dict(hello=wire.hex(), at=self.now))
                if valid:
                    self.assertEqual(side.usb_witness(folder, request, basis, value, frames.ID), (frames.BOOT, ref))
                else:
                    with self.assertRaises(InvalidSignature):
                        side.usb_witness(folder, request, basis, value, frames.ID)
            admit.assert_called_once()


if __name__ == "__main__":
    unittest.main()
