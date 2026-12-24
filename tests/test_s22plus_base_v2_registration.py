"""BV2-30M without a task, transport, real credentials or a device."""
import base64
import contextlib
import hmac
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
PLATFORM = ROOT/"workspace/public/src/platform"
with patch.object(sys, "path", [str(PLATFORM/"controllers/fyg8_attended"),
                               str(PLATFORM/"soak12h"), str(PLATFORM/"base_v2"), *sys.path]), patch.dict(sys.modules):
    import attended
    import s22plus_approved_terminal_tasks_v1 as gateway
    import s22plus_soak12h_owner_v1 as owner
    import s22plus_early_station_v1 as station
    import s22plus_v2_attended_registry as reg
    import bv21
    import classify
    import probe
    import s22plus_autonomous_inspect_v1 as inspect
    import s22plus_mainline_task_v1 as tasks
m4 = attended.m4
KEY = bytes(range(32))


class AttendedOwners(unittest.TestCase):
    def test_all_registered_owners_reach_mainline_bundle(self):
        # Exercise the gateway's actual path check. Only the downstream
        # mainline reader is replaced, so no task or approval is needed.
        with tempfile.TemporaryDirectory() as tmp, patch.dict(
                sys.modules, s22plus_mainline_terminal_v1=attended.entry), patch.object(
                attended.entry, "bundle") as reader:
            root = Path(tmp).resolve()
            controller = gateway.Controller(root, bridge_check=lambda _: None)
            for version in m4.V2_ATTENDED:
                with self.subTest(owner=version.owner):
                    base = root / version.owner
                    self.assertEqual(base.parent, controller.outputs)
                    base.mkdir(parents=True, exist_ok=True)
                    (base / "connector-preparation.json").touch()
                    reader.reset_mock()
                    controller.bundle(str(base))
                    reader.assert_called_once_with(root, base, current=False,
                                                   approval=False, recovery=False)


class Registration(unittest.TestCase):
    def setUp(self):
        self.catalog = reg.read(ROOT/reg.BV2_CATALOG)
        self.catalog.update(ap=None,boot=None,seal=None,previous=None,parse=None,state="PENDING_DELIVERY")
        read = reg.read
        self.enterContext(patch.object(reg,"read",side_effect=lambda p:
            self.catalog if p==ROOT/reg.BV2_CATALOG else read(p)))
        self.enterContext(patch.dict(sys.modules,s22plus_v2_attended_registry=reg,
                                     s22plus_mainline_m4_v1=m4))

    def test_no_task_even_when_adopted(self):
        self.assertFalse(reg.load_bv2(m4.Release)[0])
        for mode in ("prepare","inspect","verify-readiness"):
            buf = io.StringIO()
            with (patch.object(reg,"bv2_adopted",return_value=True),
                  patch.object(attended,"prepare",side_effect=AssertionError),
                  patch.object(attended,"inspect",side_effect=AssertionError),
                  patch.object(sys,"argv",["attended.py",mode,"--study","BV2-30M"]),
                  contextlib.redirect_stdout(buf), self.assertRaises(SystemExit) as exc):
                attended.main()
            status = json.loads(buf.getvalue())
            self.assertEqual(exc.exception.code,2)
            self.assertFalse(status["authority"] or status["device_actions"])
            self.assertIn("delivery seal",str(status["missing"]))

    def test_milestone_shape_retained_without_reenrollment(self):
        self.assertEqual(reg.BV2_SHAPES["BV2-12H"],(43200,46500,1800,"after-attended-start"))
        self.assertEqual(reg.BV2_SHAPES["BV2-30M"],(1800,5100,1800,"none"))
        self.assertNotIn(reg.BV2_MILESTONE,m4.BV2)
        self.assertEqual({s.grant_seconds-s.duration_seconds for s in reg.BV2_SHAPES.values()},{3300})

    def test_wrong_scope_lineage_and_placeholders(self):
        for key,bad in (("target","other"),("id",reg.SOAK_ID),("operation_budget",True),
                        ("operation_budget",2),("recovery_mode","automatic"),
                        ("id",reg.BV2_MILESTONE),("duration_seconds",43200),("duration_seconds",1800.0),
                        ("absence","after-attended-start"),("grant_seconds",46500),("duration_seconds",300),("grant_seconds",45900),
                        ("attended_seconds",1799),("epoch","wall time"),
                        ("panel","optional"),("wifi","00"*32),("previous","00"*32),
                        ("previous_task","ff"*32),("diagnostic","required"),("owner",reg.BV2_PRIOR_OWNER),
                        ("kernel","aa"*32),("reference",{}),("h0",{}),("after",self.catalog["station"]),
                        ("ap","ff"*32),("state","READY")):
            with self.subTest(key=key),patch.dict(self.catalog,{key:bad}),self.assertRaises(ValueError):
                reg.bv2_catalog(ROOT)
        for fixture in ("reference","h0"):
            with patch.dict(self.catalog,state="PENDING_CONTRACT",ap=self.catalog[fixture]["ap"],
                            boot=self.catalog[fixture]["boot"],seal="ff"*32),self.assertRaises(ValueError):
                reg.load_bv2(m4.Release)

    def test_delivery_cannot_replace_adoption_or_closure(self):
        self.catalog.update(state="PENDING_CONTRACT",ap="11"*32,boot="22"*32,seal="33"*32)
        with (patch.object(reg,"bv2_adopted",return_value=False),
              patch.object(Path,"is_file",return_value=False)):
            status=reg.pending_bv2(ROOT)
        self.assertEqual(status["missing"],["exact SK02 run 2 healthy closure in execution checkout",
                                            "exact rev169 early ACM healthy closure in execution checkout",
                                            "isolated parse of final ACM AP",
                                            "base v2 contract adoption"])
        self.assertFalse(status["authority"] or status["device_actions"])

    def test_feature_grant_and_distinct_owner(self):
        self.catalog.update(state="PENDING_CONTRACT",ap="11"*32,boot="22"*32,seal="33"*32)
        versions, _ = reg.load_bv2(m4.Release)
        release = versions[reg.BV2_ID]
        self.assertEqual(release.previous_owner,reg.BV2_PRIOR_OWNER)
        self.assertNotIn(release.owner,(reg.SOAK_OWNER,reg.BV2_PRIOR_OWNER))
        self.assertIsNone(release.previous)
        self.assertRegex(Path(release.owner).name, r"^s22plus-[a-z0-9-]+-h0-[0-9]{8}-[0-9]+$")
        others = tuple(v for v in m4.V2_ATTENDED if v.schema != reg.BV2_SCHEMA)
        image=dict(schema=release.schema,ap=dict(sha256=release.ap),
                   qualification=dict(sha256=release.seal))
        with (patch.object(m4,"SOAK",versions), patch.object(m4,"BV2",versions),
              patch.dict(m4.V2_DATA,versions), patch.dict(m4.EARLY,versions),
              patch.object(m4,"V2_ATTENDED",(*others,release))):
            self.assertEqual(m4.release(image),release)
            self.assertTrue(tasks.needs_properties(dict(N=image)))
            self.assertEqual(tasks.task_seconds(image,tasks.profile),5100)
            self.assertTrue(tasks.profile.timed_return(image))
            with self.assertRaises(ValueError):
                m4.session_study(ROOT,image)
            for field in ("ap","qualification"):
                with self.assertRaises(ValueError):
                    m4.release(dict(image,**{field:dict(sha256=release.previous)}))
            self.assertEqual(m4.watchdog_minutes(release),30)
            self.assertIn(reg.ACM_COLLECTOR,m4.watchdog_sources(release))
            self.assertTrue(set(reg.BV2_SOURCES) <= set(m4.watchdog_sources(release)))
        with patch.object(tasks.target,"session_precondition",return_value=True):
            for temp,ok in ((0,True),(449,True),(450,False),(-1,False)):
                self.assertEqual(tasks.session_precondition(dict(N=dict(schema=reg.BV2_SCHEMA)),
                                                           dict(battery_temp_decic=temp)),ok)

    def test_prior_operation_is_consumed(self):
        old=reg.bv2_prior(ROOT)
        self.catalog.update(state="PENDING_CONTRACT",ap="11"*32,boot="22"*32,seal="33"*32)
        for field in ("ap","seal","boot"):
            with patch.dict(self.catalog,{field:old[field]}),self.assertRaises(ValueError):
                reg.bv2_catalog(ROOT)
        with patch.dict(self.catalog,previous=reg.BV2_PREVIOUS),self.assertRaises(ValueError):
            reg.bv2_catalog(ROOT)

    def test_superseded_board_cannot_be_enrolled(self):
        self.catalog.update(state="PENDING_CONTRACT",ap="11"*32,boot="22"*32,seal="33"*32)
        for old in reg.BV2_RETIRED:
            for key in ("ap","boot","seal"):
                with patch.dict(self.catalog,{key:old}), self.assertRaises(ValueError):
                    reg.load_bv2(m4.Release)

    def test_both_execution_pins_required(self):
        self.catalog.update(state="PENDING_CONTRACT",ap="11"*32,boot="22"*32,seal="33"*32)
        with self.assertRaises(ValueError):
            reg.bv2_parse(ROOT)
        for change in (dict(previous="aa"*32),dict(parse="bb"*32),
                       dict(previous="aa"*32,parse="bb"*32),
                       dict(previous=reg.BV2_RUN1_CLOSED,parse="bb"*32),
                       dict(previous="aa"*32,parse="aa"*32)):
            with patch.dict(self.catalog,change), self.assertRaises(ValueError):
                reg.load_bv2(m4.Release)
        with patch.dict(self.catalog,previous=reg.BV2_PRIOR_CLOSED,parse="bb"*32):
            versions,_=reg.load_bv2(m4.Release)
            self.assertEqual(versions[reg.BV2_ID].previous,reg.BV2_PRIOR_CLOSED)
            original=reg.pin
            path=ROOT/reg.BV2_BASE/"parse/result.json"
            with patch.object(reg,"pin",side_effect=lambda p:dict(sha256="cc"*32) if p==path else original(p)):
                with self.assertRaisesRegex(ValueError,"parse changed"):
                    reg.bv2_parse(ROOT)

    def test_parent_pin_and_healthy_return_both_required(self):
        root=Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        parent=root/reg.BV2_PRIOR_OWNER/"task-1"
        op=parent/"operation-0001"
        op.mkdir(parents=True)

        def save(path, value):
            path.write_text(json.dumps(value))
            return reg.pin(path)

        prior=reg.bv2_prior(ROOT)
        task=save(parent/"task.json",dict(target={},A={},lane=dict(target=reg.TARGET),
            N=dict(schema=reg.BV2_PRIOR_SCHEMA,ap=dict(sha256=prior["ap"]),
                   qualification=dict(sha256=prior["seal"]))))
        self.enterContext(patch.dict(sys.modules,s22plus_native_target_io_v3=tasks.target))
        self.enterContext(patch.object(reg,"bv2_prior",return_value=prior))
        self.enterContext(patch.object(reg,"bv2_catalog",return_value=(self.catalog,"dd"*32)))
        self.enterContext(patch.object(m4,"delivery",return_value=(None,dict(after=prior["ap"]))))
        for count,status,terminal,valid in ((7,"NO_PROOF","ANDROID_CLOSED_HEALTHY",True),
                (7,"AUTHENTICATED_BV21_TRACE","ANDROID_CLOSED_HEALTHY",True),
                (6,"NO_PROOF","ANDROID_CLOSED_HEALTHY",False),
                (7,"OTHER","ANDROID_CLOSED_HEALTHY",False),(7,"NO_PROOF","OPEN",False)):
            with self.subTest(count=count,status=status,terminal=terminal):
                health=dict(captures=[{}]*count,rooted_android_health=True)
                result=save(op/"result.json",dict(health=save(op/"health.json",health)))
                end=save(op/"terminal.json",dict(terminal_state=terminal,terminal_result=result,
                         research_closed=True,mainline=dict(status=status,
                         original_a_return_proved=True,replay_authorized=False)))
                close=save(parent/"closed.json",dict(task=task,current_android_terminal=end,
                           operation=save(op/"operation.json",{}),terminal_state=terminal,
                           scientific_status=status,original_A_transfers_total=1,original_N_transfers_total=1))
                self.catalog.update(state="PENDING_CONTRACT",ap="11"*32,boot="22"*32,seal="33"*32,
                                    previous=close["sha256"],parse="cc"*32)
                versions,_=reg.load_bv2(m4.Release)
                version=versions[reg.BV2_ID]
                args=(root,root/version.owner,close,version)
                with (patch.object(m4,"SOAK",versions), patch.object(m4,"BV2",versions),
                      patch.dict(m4.V2_DATA,versions),patch.object(m4,"V2_ATTENDED",(version,)),
                      patch.object(tasks.target,"health_projection",return_value=health)):
                    with self.assertRaises(ValueError):
                        m4.verify_predecessor(*args)
                    with patch.object(reg,"BV2_PRIOR_TASK",task["sha256"]):
                        if valid:
                            m4.verify_predecessor(*args)
                        else:
                            with self.assertRaises(ValueError):
                                m4.verify_predecessor(*args)

    def adopted(self, *, revision=170, previous=reg.BV2_PRIOR_TASK, seal="33"*32,
                stale_scope=False, stale_details=False, old_rule=False, no_skip=False, bad_fsa=False):
        # Recompute the enclosing pins even for an incorrect policy identity.
        bound="at most one COM_USB write per operation" if old_rule else "at most one COM_USB write per boot"
        skip="" if no_skip else "CONTROL1_R shows COM_USB, skip the write"
        fsa="Only the three FSA4480 reads at 0x00, 0x04 and 0x05 are diagnostic"
        scope=(f"{bound} {skip} {fsa} closure SHA-256 `{reg.BV2_PRIOR_CLOSED}`\nBV2-30M revision 170 · L0 and L1 active.\n"
               f"{reg.BV2_OWNER} {Path(reg.BV2_CATALOG).name} {'11'*32} {'22'*32}\n"
               f"predecessor task SHA-256 `{previous}`\ndelivery seal SHA-256 `{seal}`\n"
               "## Inactive draft only").encode()
        details=(b"### One FYG8 base v2 soak\nBV2-30M one 5,100 s fully attended successor\n"+fsa.encode()+
                 bound.encode()+reg.digest(scope).encode())
        agents=(f"Contract-Revision: **{revision}**\n{fsa} {reg.BV2_CAPABILITY}\n{reg.digest(details)}").encode()
        texts={ROOT/reg.BV2_CAPABILITY:scope+b" " if stale_scope else scope,
               ROOT/"AGENTS.md":agents,
               ROOT/"docs/operations/DEVICE_ACTION_CONTRACT_DETAILS.md":details+b" " if stale_details else details,
               ROOT/"docs/operations/targets/S22PLUS_FYG8_TARGET_CONTRACT.md":
                   b"### FYG8 base v2\nBV2-30M #one-fyg8-base-v2-soak\n"+
                   (b"FSA4480" if bad_fsa else fsa.encode())}
        with patch.object(reg,"read_bytes",side_effect=texts.__getitem__):
            return reg.bv2_adopted(ROOT)

    def test_single_successor_adoption(self):
        self.enterContext(patch.object(reg,"BV2_ACM_SEAL","33"*32))
        self.catalog.update(state="PENDING_CONTRACT",ap="11"*32,boot="22"*32,
                            previous_task=reg.BV2_PRIOR_TASK,seal=reg.BV2_ACM_SEAL)
        self.assertTrue(self.adopted())
        old=reg.bv2_prior(ROOT)
        for change in (dict(revision=169),dict(previous=reg.BV2_PREVIOUS),dict(seal=old["seal"]),
                       dict(stale_scope=True),dict(stale_details=True),dict(old_rule=True),dict(no_skip=True),dict(bad_fsa=True)):
            with self.subTest(policy=change):
                self.assertFalse(self.adopted(**change))
        for change in (dict(previous_task=reg.BV2_PREVIOUS),dict(seal=None),dict(seal=old["seal"]),dict(seal="ab"*32)):
            with self.subTest(catalog=change),patch.dict(self.catalog,change):
                self.assertFalse(self.adopted())
                if "seal" in change:
                    self.assertFalse(self.adopted(**change))

    def test_no_cross_protocol_owner(self):
        grant = dict(recovery_mode="attended",operation_budget=1,opened_ns=0,deadline_ns=5100*10**9)
        with patch.object(owner.apt_release_owner,"binding",return_value=(grant,7)):
            req = dict(N=dict(schema=reg.BV2_SCHEMA,ap={}))
            value = dict(study=reg.BV2_ID,duration=1800,variant="BV21",ap={})
            self.assertEqual(owner.active(None,req,value),7)
            with patch.dict(grant, deadline_ns=46500*10**9),self.assertRaises(ValueError):
                owner.active(None,req,value)
            for change in (dict(study=reg.BV2_MILESTONE),dict(duration=43200),dict(study=reg.SOAK_ID),dict(variant="SK02"),dict(duration=300)):
                with self.assertRaises(ValueError):
                    owner.active(None,req,dict(value,**change))

    def test_inconsistent_boot_carrier(self):
        with (patch.dict(sys.modules,s22plus_autonomous_inspect_v1=inspect),
              patch.object(reg,"verify",return_value=Path(__file__)),
              patch.object(inspect,"unpack_boot",return_value=dict(image_sha256="11"*32)),
              self.assertRaisesRegex(ValueError,"BOOT/AP mismatch")):
            reg.verify_bv2_payload(dict(boot=dict(sha256="22"*32),ap={}), {})

    def test_member_exclusion(self):
        # check_delta is pure. Do not load the private ARM loader emulator
        # when other suites import sample(). Any actual packaging call fails.
        with patch.object(sys, "path", [str(PLATFORM/"base_v2"), *sys.path]), \
                patch.dict(sys.modules, package_l0=object()):
            import bv2_12h as build
        a = {"init":(b"before",1), "other":(b"same",1)}
        b = dict(a,init=(b"after",1))
        build.check_delta(a,b,True)
        for changed in (a,dict(b,other=(b"drift",1)),dict(b,init=(b"after",2)),dict(b,extra=(b"x",1))):
            with self.assertRaises(ValueError):
                build.check_delta(a,changed,True)


def sample(n):
    elapsed = (n-1)*30000
    fields = dict(seq=n,elapsed=elapsed,boot=60000+elapsed,uptime=60+elapsed//1000,
                  battery=31000,soc=97,current=-6250,available=1024,slab=512,processes=1,
                  cpu=42000,kick_ok=1,kicks=6*n,link=1,rssi=-50,bitrate=60000,lease=50000-elapsed//1000)
    return bv21.battery.ROW.pack(*(fields.get(k,0) for k in probe.FIELDS),
        1,123,*([0]*30),*([42000]*17),3906250,59990+elapsed,0x38)


def trace(duration=43200):
    events=[]
    cursor=0
    def exchange(op,due,ns):
        nonlocal cursor
        token=f"{op}/{cursor:08x}/{len(events):032x}"
        if op=="S":
            raw=b"SSH-2.0-OpenSSH_fixture\r\n"
        else:
            head=0 if op=="A" else due//30+1
            body=probe.HEADER.pack(b"BV21",b"B"*16,head,0 if op=="A" else due*1000+5000,0)
            if op=="U":
                body+=b"".join(sample(i) for i in range(cursor+1,head+1))
                cursor=head
            body+=hmac.digest(KEY,token.encode()+body,"sha256")
            raw=f"HTTP/1.0 200 OK\r\nContent-Length: {len(body)}\r\n\r\n".encode()+body
        events.extend([dict(ns=ns,start=op,due=due,token=token),
                       dict(ns=ns+1,end=op,raw=base64.b64encode(raw).decode(),error=None)])
    exchange("A",0,1)
    events.append(dict(ns=4,epoch=3))
    for t in range(0,duration+1,60):
        at=3+(t+5)*10**9
        exchange("H",t,at)
        exchange("S",t,at+2)
        if not t%300:
            exchange("U",t,at+4)
    events.append(dict(ns=at+6,finished=duration))
    return events


class Schedule(unittest.TestCase):
    def test_short_owner_requires_authenticated_disarm(self):
        # Reuse the synthetic radio trace. Only the startup extension and
        # preceding TLS phase are replaced. Exercise the live shutdown decoder.
        import uuid
        self.enterContext(patch.dict(sys.modules,probe=probe,bv21=bv21,
                                     s22plus_early_station_v1=station,s22plus_v2_attended_registry=reg))
        self.enterContext(patch.object(bv21,"Service",bv21))
        folder=Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        key=folder/"fixture"
        key.write_bytes(KEY)
        boot=str(uuid.UUID(bytes=b"B"*16))
        raw=b"BV2ROUTE"+boot.encode()+b"x"*12+(50000).to_bytes(8,"big")
        bound=dict(from_ns=0,end_ns=240*owner.NS)
        window=dict(end_ns=3000*owner.NS)
        value=dict(variant="BV21",study=reg.BV2_ID,duration=1800,wifi_key=reg.pin(key))
        witness=dict(boot=boot,consumed=owner.publish(folder/"consumed.json",dict(at=1)),
                     finished=owner.publish(folder/"finished.json",dict(at=1)),
                     packet_received=owner.publish(folder/"packet.json",dict(source="fixture")))
        owner.publish(folder/"route-consumed.json",dict(raw=(raw+hmac.digest(KEY,raw,"sha256")).hex(),
            boot=boot,owner=bound,virtual=False,at=0,source="fixture"))
        self.enterContext(patch.object(owner,"active",return_value=window))
        self.enterContext(patch.object(owner,"permitted",return_value=("fixture",b"B"*16,KEY)))
        events=trace(1800)
        path=folder/"trace.jsonl"
        path.write_bytes(b"".join(json.dumps(e).encode()+b"\n" for e in events))
        intent=owner.publish(folder/"soak-intent.json",dict(station=witness,owner=window,at=1))
        reply=dict(end=1800,samples=61,counts=dict(A=1,H=31,S=31,U=7,W=0),
                   reset=False,transient=dict(H=0,S=0,U=0))
        end=events[-1]["ns"]+2
        owner.publish(folder/"soak-end.json",dict(intent=intent,trace=reg.pin(path),result=reply,at=end))
        def verify():
            return owner.proof(None,None,value,folder,witness,bound)
        with self.assertRaises((OSError,ValueError)):
            verify()
        for stamp,kicks,when in [(1865000,365,end),(1865000,366,end-3),(43269000,366,end),(1865000,366,end)]:
            payload=b"BV2CLOSE"+raw[8:]+stamp.to_bytes(8,"big")+kicks.to_bytes(4,"big")
            note=folder/"shutdown.json"
            owner.publish(note,dict(at=when,source="fixture",raw=(payload+hmac.digest(KEY,payload,"sha256")).hex()))
            if (stamp,kicks,when)==(1865000,366,end):
                self.assertEqual(verify()["report"]["verdict"],"HEALTHY_30M")
            else:
                with self.assertRaises(ValueError):
                    verify()
            note.unlink()

    def test_short_schedule_requires_its_own_complete_trace(self):
        self.enterContext(patch.dict(sys.modules,probe=probe))
        for duration,good in [(1800,True),(1500,False),(43200,False)]:
            replay=classify.Replay(trace(duration),1,key=KEY,permit_seconds=100)
            replay.protocol=bv21
            if good:
                report=replay.assess(reg.BV2_SECONDS)
                self.assertEqual((report["samples"],report["verdict"]),(61,None))
                self.assertEqual(report["counts"],dict(A=1,H=31,S=31,U=7,W=0))
                bv21.validate(replay.ring.rows)
            else:
                with self.assertRaises(ValueError):
                    replay.assess(reg.BV2_SECONDS)

    def test_complete_bv21_schedule_and_bad_key(self):
        self.enterContext(patch.dict(sys.modules,probe=probe))
        events=trace()
        decoder=classify.Replay(events,1,key=KEY,permit_seconds=100)
        decoder.protocol=bv21
        report=decoder.assess(43200)
        self.assertEqual(report["counts"],dict(A=1,H=721,S=721,U=145,W=0))
        self.assertEqual((report["samples"],report["wraps"],report["verdict"]),(1441,45,"HEALTHY_12H"))
        with self.assertRaises(ValueError):
            bv21.validate([*decoder.ring.rows[:-1],dict(decoder.ring.rows[-1],
                           gauge_ms=decoder.ring.rows[-2]["gauge_ms"])])
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp).resolve()
            path=folder/"trace.jsonl"
            path.write_bytes(b"".join(json.dumps(e).encode()+b"\n" for e in events))
            decoder.folder,decoder.trace,decoder.boot=folder,path,decoder.ring.boot
            tail=reg.read(Path(bv21.retain(decoder)["path"]))
            self.assertEqual([r["seq"] for r in tail["rows"]],list(range(1410,1442)))
        for key,protocol in ((None,bv21),(bytes(32),bv21),(KEY,None)):
            replay=classify.Replay(events,1,key=key,permit_seconds=100)
            replay.protocol=protocol
            with self.assertRaises(ValueError):
                replay.assess(43200)
