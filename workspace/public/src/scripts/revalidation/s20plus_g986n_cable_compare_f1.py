#!/usr/bin/env python3
"""One attended, same-boot cable comparison on the bound SM-G986N connector."""
import ast
from functools import cache
import hashlib
import json
from pathlib import Path
import re
import sys

import s20plus_g986n_mainline_stage_f1 as stage

ACTIVE = True
SCRIPT = Path(__file__).resolve()
UI_SOURCE = SCRIPT.with_name("s20plus_g986n_ufs_link_f1.py")
UI_SHA = "23f821e3b1a519d293c38fbdc1e5ec9a07ed2a3916ef1e0a6130727b3fdccb5e"
ui = stage.load(UI_SOURCE, "_s20_cable_desktop", UI_SHA)
chat, nonce, base, owner, require = ui.chat, ui.nonce, ui.base, ui.owner, ui.require
PROFILE = "s20plus-g986n-cable-compare-f1"
PREFIX = "S20PLUS-G986N-CABLE-COMPARE-F1-APPROVE:"
HEADING = "## S20+ attended three-phase USB cable comparison\n"
SOURCE = nonce.live.SOURCE/"cable-compare"
PINS = SOURCE/"qualification.json"
PINS_SHA = "567d3a8bcf6668f475412cd89441ca978e29c97293c73a0b3f02c0fbbeb4e223"
pins = json.loads(base.pinned(PINS,PINS_SHA))
EXP = chat.EXP.with_name("s20plus-y2q-cable-return-tty-20261203")
RUN_ROOT = chat.RUN_ROOT.with_name(PROFILE)
LAST = chat.RUN_ROOT.with_name("s20plus-g986n-usb-route-receipt-f1")/"run-1796252050076040770"
HEADER, INIT_ELF = EXP/"candidate/build-id.h", EXP/"candidate/ramfs/init"
BOARD, INITRD = EXP/"candidate/handoff/bound-board.dtb", EXP/"candidate/handoff/bound-initrd.gz"
PAIR, STAGE, QUAL = EXP/"packaged/pair.json", EXP/"candidate/stage.json", EXP/"physical-preparation/qualification.json"
TEST = READER_TEST = stage.ROOT/"tests/test_s20plus_cable_compare_f1.py"
BUILD, WIRE = SOURCE/"build.py", SOURCE/"wire.py"
CANDIDATE = "a89ef3f1c2786a8cb5b40e43c3011da541a87c7c835168a7711a30afd52d34d0"
RAW = pins["raw"]
SOURCE_PINS = {stage.ROOT/path: digest for path,digest in pins["history"].items()}
hook = stage.load(SCRIPT.with_name("s20plus_g986n_cable_observer.py"),"_s20_cable_hooks",pins["observer"])
postcheck = stage.load(SOURCE/"postcheck.py","_s20_cable_postcheck",pins["source"]["postcheck.py"])
close = stage.load(SCRIPT.with_name("s20plus_g986n_route_incident_close.py"),"_s20_cable_close",pins["close_owner"])
wire = stage.load(WIRE,"_s20_cable_wire",pins["source"]["wire.py"])
old_review, old_scope, old_source = chat.review, nonce.scope, nonce.observer_source
old_observer, old_pair, old_heading = nonce.observer, nonce.pair, chat.HEADING
replug_setup = nonce.replug.setup
chat_watcher = chat.await_chat


def adapted(fn, substitutions, **bindings):
    path = Path(fn.__code__.co_filename)
    source = base.pinned(path,pins["adapters"][path.name]).decode()
    tree = ast.parse(source)
    node, = (n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name == fn.__name__)
    body = ast.get_source_segment(source,node)
    for old,new in substitutions:
        require(body.count(old)==1,"unexpected retained "+fn.__name__)
        body = body.replace(old,new)
    env = dict(fn.__globals__, **bindings)
    exec(compile(body,str(path),"exec"),env)
    return env[fn.__name__]


def calibrated_identity():
    record = close.released()
    for path,digest in SOURCE_PINS.items():
        base.pinned(path,digest)
    health = json.loads(base.pinned(LAST/"final-health.json",SOURCE_PINS[LAST/"final-health.json"]))["health"]
    require(health["boot_id_sha256"]==record["healthy_returned_boot"] and health["target"]==owner.TARGET,
            "current-BOOT comparison source differs")
    return base.source_fields(health)


def pair():
    return adapted(old_pair,[('"acm-nonce-h0"','"usb-cable-compare-h0"')])()


def setup(run,approval):
    fn = adapted(replug_setup,[
        ('port.empty() and time.time()', 'matches(observer(),run,intent) and time.time()'),
        ('"at_unix": stamp}', '"at_unix": stamp, "monotonic_ns": time.monotonic_ns()}')],
        matches=hook.baseline_matches,observer=observer)
    return fn(run,approval)


def await_chat(run):
    fn = adapted(chat_watcher,[('ports.superspeed.vacant() and ports.usb2.vacant()',
                                 'matches(observer(),run,offer)')],
                 matches=hook.baseline_matches,observer=observer)
    fn(run)


def observer_source():
    source = old_source()
    for old,new in [
        (b"chosen = lookup(port, serial)", b"chosen = select_return(run,intent,port,serial,completed)"),
        (b"            if not cue_checked and time.time() >= completed + 15:\n"
         b"                cue_checked = True\n                if timely(completed, time.time()):\n"
         b"                    offer(run, intent)\n", b""),
        (b"mark_selected(run, intent)", b"record_return(run,intent,chosen[1])"),
        (b"    fd = os.open(endpoint, os.O_RDWR", b"    check_return(run,intent,now[1])\n"
         b"    fd = os.open(endpoint, os.O_RDWR"),
        (b"left = min(remaining(intent), READ_SECONDS)", b"left = min(remaining(intent), 70)"),
        (b"ask_once(run, intent, fd, chosen, raw, io_end)", b"ask_once(run, intent, fd, chosen, raw, "
         b"min(deadline,time.monotonic()+min(remaining(intent),READ_SECONDS)))")]:
        require(source.count(old)==1,"unexpected retained observation source")
        source = source.replace(old,new)
    return source


@cache
def observer():
    obs = old_observer()
    obs.connector = nonce.prior.checked_connector
    obs.select_return = lambda *args: hook.selection(obs,*args)
    def record_return(run,intent,generation):
        obs.base.put(obs.ticket(run),"cable-return",dict(intent=obs.sha(obs.canonical(intent)),generation=generation))
        obs.mark_selected(run,intent)
    obs.record_return = record_return
    def check_return(run,intent,generation):
        t = obs.ticket(run)
        require(obs.saved(t/"cable-return.json")==dict(intent=obs.sha(obs.canonical(intent)),generation=generation)
                and obs.saved(t/"replug-selected.json")==intent and hook.edge_evidence(obs,run,intent,generation),
                "no confirmed return for this descriptor")
        return nonce.exchange.confirmation(obs,run,t,intent)
    obs.check_return = check_return
    return obs


def request(serial):
    require(re.fullmatch(r"y2q-[0-9a-f]{32}",serial),"invalid cable build")
    query = wire.Query.fresh(serial[4:].encode())
    return query.nonce, query.packet()


def exchange():
    return ui.variant(nonce.EXCHANGE,nonce.EXCHANGE_SHA,"_s20_cable_exchange",[
        (b'find(b"\\nY2Q6 ")', b'find(b"\\nY2QC ")'),
        (b'q = b"\\nY2Q6 Q "', b'q = b"\\nY2QC Q "'),
        (b'started = verified = None', b'started = verified = mono_start = mono_end = None'),
        (b'        current = obs.lookup(intent["topology_sha256"], serial)\n        obs.tty_reader.verify_descriptor',
         b'        live_grant, live_key = obs.base.accepted(run, fresh=True)\n'
         b'        if live_grant != grant or live_key != grant_key or obs.check_return(run,intent,generation) != confirmed:\n'
         b'            raise ValueError("cable grant or return changed")\n'
         b'        current = obs.lookup(intent["topology_sha256"], serial)\n        obs.tty_reader.verify_descriptor'),
        (b'            written = os.write', b'            mono_start = time.monotonic_ns()\n            written = os.write'),
        (b'                    after = generation', b'                    mono_end = time.monotonic_ns()\n                    after = generation'),
        (b'started_us=started, verified_us=verified', b'mono_start=mono_start, mono_end=mono_end, started_us=started, verified_us=verified'),
        (b'value, facts = protocol.response(frame or b"", serial, challenge)',
         b'facts = hook.interpret(obs,protocol,run,ticket,acm,owner,raw,frame or b"",serial,challenge)'),
        (b'return dict(state="matched", value=f"{value:03x}", reply_bytes=len(frame), **facts)',
         b'return dict(state="matched", comparison=facts, reply_bytes=len(frame))')], hook=hook)


def scope():
    fields = old_scope()
    fields.update(candidate_host_commands=1,phone_end_replug="one confirmed original-connector replug at cue",
                  passive_acm="one fresh Y2QC query on returned generation",reply_bytes=256,
                  max_power_samples=480,max_control1_reads=4,host_download_commands=0)
    return fields


def verdict(classification,claim,rollback):
    require(claim=="NO_PROOF" and rollback is True,"original return unproved")
    run = stage.CURRENT_RUN.get() or Path(owner.runtime._require_live_transaction()["run_dir"])
    outcome = nonce.proof(run,classification=="odin_transfer_completed")["roundtrip"]
    state = outcome["comparison"]["state"] if outcome["state"]=="matched" else "no_proof"
    return state.upper()+"_CABLE_COMPARISON_ORIGINAL_RETURNED", state=="three_phases_timing_compatible"


def review():
    result = old_review()
    common = base.view.read_file(stage.ROOT/"docs/operations/DEVICE_ACTION_CONTRACT_DETAILS.md")
    start = b"   The S20+ three-phase cable comparison on "
    require(common.count(start)==1 and hashlib.sha256(common[common.index(start):].split(b"\n\n",1)[0]).hexdigest()
            ==pins["common"],"missing exact cable hardware scope")
    target = base.view.read_file(owner.CONTRACT).decode()
    section = target.split(old_heading,1)[1].split("\n## ",1)[0]
    result["inherited_target_sections"][old_heading.strip()] = hashlib.sha256(section.encode()).hexdigest()
    for path,digest in {UI_SOURCE:UI_SHA,PINS:PINS_SHA,Path(hook.__file__):pins["observer"],
                        Path(close.__file__):pins["close_owner"],
                        **{SOURCE/name:h for name,h in pins["source"].items()},
                        **{SCRIPT.with_name(name):h for name,h in pins["adapters"].items()}}.items():
        base.pinned(path,digest)
        result["frozen"][str(path)] = digest
    result["schema"] = "s20plus_attended_cable_compare_v1"
    return result


def _configure_runtime(module):
    # Install the reviewed post-transfer ENOENT handling inside the retained grant wrapper.
    engine = module.engine
    node, = (n for n in ast.parse(postcheck.prospective_source()).body
             if isinstance(n,ast.FunctionDef) and n.name=="execute_odin_exact")
    require(engine.execute_odin_exact.__code__.co_filename==str(postcheck.ENGINE),
            "unexpected transport before installing post-check")
    exec(compile(ast.Module([node],[]),str(postcheck.ENGINE),"exec"),vars(engine))
    chat._configure_runtime(module)


def bind():
    for name in ("SCRIPT","ACTIVE","PROFILE","PREFIX","HEADING","RUN_ROOT","LAST","EXP","PAIR","STAGE","QUAL",
                 "HEADER","INIT_ELF","BOARD","INITRD","TEST","READER_TEST","CANDIDATE","RAW","SOURCE_PINS",
                 "calibrated_identity","review"):
        setattr(chat,name,globals()[name])
    for name,digest in pins["artifacts"].items():
        setattr(chat,name,digest)
    nonce.prior.MAPPING_SHA = "cfd84da833ba73cc159ca653c29d62fdac746f8d78072fdcd05d62bdf03ec3b8"
    nonce.BUILD, nonce.BUILD_SHA, nonce.pair = BUILD,pins["source"]["build.py"],pair
    nonce.replug.notice.timely,nonce.replug.notice.popup = hook.timely,ui.popup
    chat.old_setup = setup
    nonce.observer,nonce.observer_source = observer,observer_source
    wire.request = request
    nonce.exchange,nonce.protocol = exchange(),lambda:wire
    nonce.scope,nonce.verdict = scope,verdict
    chat.bind()
    owner.ACTIVATION = RUN_ROOT/"activation-cable-comparison.json"
    stage._configure_runtime = _configure_runtime
    stage.APPROVAL = "S20PLUS-G986N-CABLE-COMPARE-BOUND:"
    stage.CONFIRM = "S20PLUS-G986N-CABLE-COMPARE-ARRIVAL:"


if __name__=="__main__":
    nonce.ACTIVE,nonce.bind = ACTIVE,bind
    if len(sys.argv)==3 and sys.argv[1]=="--await-chat":
        bind()
        await_chat(Path(sys.argv[2]))
    else:
        nonce.main(sys.argv[1:])
