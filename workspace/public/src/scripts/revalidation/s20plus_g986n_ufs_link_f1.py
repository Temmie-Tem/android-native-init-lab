#!/usr/bin/env python3
"""One attended SM-G986N RAM PID 1 local attribute query and original-only return."""
from contextlib import contextmanager
import fcntl
from functools import cache
import hashlib
import json
import os
import re
import subprocess
import time
from pathlib import Path
import sys
import types

import s20plus_g986n_mainline_stage_f1 as stage

SCRIPT = Path(__file__).resolve()
ACTIVE = True
PREVIOUS = SCRIPT.with_name("s20plus_g986n_acm_nonce_chat_f1.py")
PREVIOUS_SHA = "6595f487f566b30ef9b6beb562251c67113c5b6054bb986a0229c1ffeca5efff"
chat = stage.load(PREVIOUS, "_s20_ufs_chat", PREVIOUS_SHA)
nonce, base, owner, require = chat.nonce, chat.base, chat.owner, chat.require
PROFILE = "s20plus-g986n-ufs-link-f1"
PREFIX = "S20PLUS-G986N-UFS-LOCAL-GET-F1-APPROVE:"
HEADING = "## S20+ attended retained-state UFS link trial\n"
OLD_HEADING = chat.HEADING
RUN_ROOT = chat.RUN_ROOT.with_name(PROFILE)
LAST = RUN_ROOT/"run-1796149402248346276"
EXP = chat.EXP.with_name("s20plus-y2q-ufs-local-get-h0-20261202")
PAIR, STAGE = EXP/"packaged/pair.json", EXP/"candidate/stage.json"
QUAL = EXP/"physical-preparation/qualification.json"
H0 = EXP/"qualification.json"
H0_SHA = "15a0d7f64da84ddb61ca6200c3a155e65f8319c283df6ed2ae02cdb0e61c834f"
HEADER, INIT_ELF = EXP/"candidate/build-id.h", EXP/"candidate/ramfs/init"
BOARD, INITRD = EXP/"candidate/handoff/bound-board.dtb", EXP/"candidate/handoff/bound-initrd.gz"
TEST = READER_TEST = nonce.live.parent.ROOT/"tests/test_s20plus_g986n_ufs_link_f1.py"
BUILD = nonce.live.SOURCE/"build_ufs_local_get_h0.py"
LINK_WIRE = nonce.live.SOURCE/"ufs_link_wire.py"
LINK_WIRE_SHA = "9cb3647deeafe4cd950ee0e2574e97df3248aa23bb104bf12f3e1857864fee49"
WIRE = nonce.live.SOURCE/"ufs_local_get_wire.py"
BUILD_SHA = "e713a685a42597d0459ac007955dce802a91a29dee07be9fd4c097ae30982fa0"
WIRE_SHA = "65bace9890f208c8fc7998a770971d986abf22bfa6e7afd68f6e5cde2590963b"
# Artifact pins
PAIR_SHA = "2f5aaffab470a43379c77d6d3eb1a469af85f3b73a4cdf9f9dd390d06453b222"
STAGE_SHA = "29475387f7977e185a6b42f5ea5374b309aa556e3ef9cdb78b003f417bb81c9b"
QUAL_SHA = "d25eb5310cf9c44cd800f0e5663e39d0d806876c2aa4aae1c483a687b881d251"
HEADER_SHA = "e41853be72c4886743a535bba48c20b3eff5573a8736428b30bb2f2949a6a7c9"
INIT_ELF_SHA = "fca9c5550aeac8328254e5a856b26f3b8bfa594c7647b8d74ab573c09c293e85"
BOARD_SHA = "f0beb484c5cf4bf24ddc9155a41825c191a50ba3ea1826567cabb0062b76fef3"
INITRD_SHA = "e8a2c23e6f60022456e9068cbf90b75d15ee1520fd94967be1858383291a1a54"
READER_TEST_SHA = "323a31b3233b6fd3d583b221fcc409ce12bd7afbe5d9b9919443eed0e10b4050"
PREDECESSOR = "f09ca9b1ab024babcf924ed8e1f1f58c589d08279d63146375164c3dd890b712"
CANDIDATE = "476e18529640651066ac7265c5cd7e84189b996d3546affc3e1c0cdce351e70f"
RAW = "f1546e22156ef8b6c345a028a16f07cf9970cf9e36c82f8010ac08850da4ff8d"
SOURCE_PINS = {
    LAST/"terminal.json": "3a3dd285d5290ff4b240321af4284c88798dca6b5514f2c97d8951cc8cb794a1",
    LAST/"final-health.json": "aa1035c2089ed2fe32d50831632be731c8b1d948abd1d897d1133d7dc1af6935",
    LAST/"rollback-result.json": "0ebe37be47dc18d6f3dea241b88037065b2cbcd0bd967e22135b0447bdbe8ca8",
    LAST/"candidate-result.json": "0f7c042c52ab2b6a9470f53967d17f132cfd7a5e19d3e6c7a9a8c8dc6ec560a0",
}
# End artifact pins
old_bind, old_review, old_scope = chat.bind, chat.review, nonce.scope
nonce_protocol = nonce.protocol
replug_setup = chat.setup
nonce_observer = nonce.observer
nonce_observer_source = nonce.observer_source
CUE_DELAY = 30
desktop_popup = nonce.replug.notice.popup
MAPPING_SHA = "d640b6e1d95765c01d8f0e8ef8738762a03ba72ad0db7383c761931c928e71e5"


def variant(path, digest, name, changes, **bound):
    """Adapt the pinned transport while preserving its FD and one-write checks."""
    source = base.pinned(path, digest)
    for old, new in changes:
        require(source.count(old) == 1, "unexpected source for " + name)
        source = source.replace(old, new)
    result = types.ModuleType(name)
    vars(result).update(bound)
    exec(compile(source, str(path), "exec"), vars(result))
    return result


@cache
def protocol():
    link = variant(LINK_WIRE, LINK_WIRE_SHA, "_s20_link_wire", [
        (b"from acm_nonce_h0 import build_id", b"")], build_id=nonce_protocol().build_id)
    return variant(WIRE, WIRE_SHA, "_s20_local_get_wire", [
        (b"from acm_nonce_h0 import build_id", b""),
        (b"from ufs_link_wire import request", b"")], build_id=link.build_id, request=link.request)



def timely(completed, now):
    return CUE_DELAY <= now - completed < CUE_DELAY + 5


@contextmanager
def selection_lock(ticket):
    # The execution owner holds the directory flock through recovery. Both
    # selectors share the immutable observation receipt published before polling.
    fd = os.open(ticket / "acm-intent.json", os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        os.close(fd)


def setup(run, approval):
    cue, validate, claim, show = replug_setup(run, approval)
    def claim_if_vacant():
        with selection_lock(base.ticket_dir(run)):
            return validate() and claim()
    return cue, validate, claim_if_vacant, show


def observer_source():
    source = nonce_observer_source()
    for old, new in ((b"mark_selected(run, intent)", b"mark_selected(run, intent, chosen[1])"),
                     (b"completed + 15", f"completed + {CUE_DELAY}".encode())):
        require(source.count(old) == 1, "unexpected selection loop")
        source = source.replace(old, new)
    return source


@cache
def observer():
    obs = nonce_observer()
    def select(run, intent, generation):
        ticket = obs.ticket(run)
        with selection_lock(ticket):
            base.put(ticket, "replug-selected", intent)
            if not os.path.lexists(ticket / "replug-intent.json"):
                base.put(ticket, "auto-selection", dict(observation=intent, endpoint=generation,
                                                        selected_us=time.time_ns() // 1000))
    obs.mark_selected = select
    return obs


def attachment(obs, run, ticket, intent, generation, confirmation):
    if not os.path.lexists(ticket / "auto-selection.json"):
        return "confirmed-replug", confirmation(obs, run, ticket, intent)
    selection = obs.saved(ticket / "auto-selection.json")
    selected_us = selection["selected_us"]
    if (selection["observation"] != intent or selection["endpoint"] != generation
            or obs.saved(ticket / "replug-selected.json") != intent
            or any(os.path.lexists(ticket / (n + ".json")) for n in
                   ("replug-intent", "replug-shown", "replug-operator-confirmed"))
            or type(selected_us) is not int
            or not intent["start_us"] <= selected_us < intent["start_us"] + obs.WINDOW * 1000000
            or not obs.completion_time(obs.saved(run / "candidate-result.json")) <= selected_us / 1e6 <= time.time()):
        raise ValueError("automatic ACM selection differs")
    return "automatic-before-cue", selected_us / 1e6


@cache
def link_exchange():
    return variant(nonce.EXCHANGE, nonce.EXCHANGE_SHA, "_s20_link_exchange", [
        (b'while not os.path.lexists(ticket/"replug-operator-confirmed.json"):',
         b'while not (os.path.lexists(ticket/"auto-selection.json") or os.path.lexists(ticket/"replug-operator-confirmed.json")):'),
        (b'confirmed = confirmation(obs, run, ticket, intent)',
         b'route, confirmed = attachment(obs, run, ticket, intent, endpoint[1], confirmation)'),
        (b'confirmed_at=confirmed, challenge=', b'attachment=route, confirmed_at=confirmed, challenge='),
        (b'confirmed = confirmation(obs, run, ticket, acm)',
         b'route, confirmed = attachment(obs, run, ticket, acm, owner["endpoint"], confirmation)'),
        (b'and grant["issued"] <= accepted', b'and owner["attachment"] == route and grant["issued"] <= accepted'),
        (b'find(b"\\nY2Q6 ")', b'find(b"\\nY2Q7 ")'),
        (b'q = b"\\nY2Q6 Q "', b'q = b"\\nY2Q7 L "'),
        (b'        current = obs.lookup(intent["topology_sha256"], serial)\n        obs.tty_reader.verify_descriptor',
         b'        live_grant, live_key = obs.base.accepted(run, fresh=True)\n'
         b'        if live_key != grant_key or live_grant != grant:\n            raise ValueError("link grant changed")\n'
         b'        if attachment(obs, run, ticket, intent, generation, confirmation) != (route, confirmed):\n'
         b'            raise ValueError("UFS route changed before write")\n'
         b'        current = obs.lookup(intent["topology_sha256"], serial)\n        obs.tty_reader.verify_descriptor'),
        (b'value, facts = protocol.response(', b'facts = protocol.response('),
        (b'return dict(state="matched", value=f"{value:03x}", reply_bytes=len(frame), **facts)',
         b'return dict(state="matched", attachment=route, reply_bytes=len(frame), link=facts)'),
    ], attachment=attachment)


def window_visible(pid, title):
    # XWayland can create an unmapped helper window with the same title.
    env = dict(os.environ, LC_ALL="C.UTF-8")
    until = time.monotonic() + .4

    def query(*args):
        remaining = until - time.monotonic()
        if remaining <= 0:
            return b""
        return subprocess.run(args, capture_output=True, env=env, timeout=min(.3, remaining)).stdout
    clients = query("/usr/bin/xprop", "-root", "_NET_CLIENT_LIST_STACKING")
    for xid in reversed(re.findall(rb"0x[0-9a-fA-F]+", clients)):
        prop = query("/usr/bin/xprop", "-id", xid, "_NET_WM_PID")
        if prop.strip().endswith(b"= "+str(pid).encode()):
            info = query("/usr/bin/xwininfo", "-id", xid)
            if b"Map State: IsViewable" in info and title.encode() in info:
                return True
    return False


def popup(current, report, *, observing, test=False, spawn=subprocess.Popen):
    notify = nonce.replug.notice
    title = notify.TITLE + (" · 알림 시험" if test else "")
    window = None

    def start(cmd, **kwargs):
        nonlocal window
        if cmd[0] == "/usr/bin/zenity":
            window = spawn(cmd, **kwargs)
            return window
        if cmd[0] != "/usr/bin/paplay" or window is None:
            raise ValueError("unexpected replug presentation")
        while current() and observing() and window.poll() is None:
            if window_visible(window.pid, title) and current() and observing() and window.poll() is None:
                return spawn(cmd, **kwargs)
            time.sleep(.04)
        raise ValueError("replug window did not become visible during its cue")

    return desktop_popup(current, report, observing=observing, test=test, spawn=start)


def calibrated_identity():
    terminal, final, rollback, candidate = (
        json.loads(base.pinned(LAST/name, SOURCE_PINS[LAST/name]))
        for name in ("terminal.json", "final-health.json", "rollback-result.json", "candidate-result.json"))
    require(terminal["binding_sha256"] == final["binding_sha256"] == rollback["binding_sha256"] == candidate["binding_sha256"]
            and terminal["version"] == final["version"] == rollback["version"] == candidate["version"] == PROFILE
            and terminal["verdict"] == "PROVED_UFS_H8_WINDOW_ORIGINAL_RETURNED"
            and terminal["experiment_pass"] is True
            and candidate["classification"] == "odin_transfer_completed" and candidate["replay_permitted"] is False
            and candidate["receipt"]["ap"]["sha256"] == PREDECESSOR != CANDIDATE
            and terminal["candidate_attempts"] == terminal["rollback_attempts"] == 1
            and terminal["candidate_replay_permitted"] is terminal["rollback_replay_permitted"] is False
            and rollback["classification"] == "odin_transfer_completed" and rollback["replay_permitted"] is False
            and rollback["receipt"]["ap"]["sha256"] == nonce.live.parent.ORIGINAL
            and rollback["receipt"]["ap"]["path"] == str(nonce.live.parent.ORIGINAL_AP)
            and final["resident_boot_healthy"] is final["rollback_outcome_proved"] is final["rollback_transfer_completed"] is True
            and final["health"]["target"] == owner.TARGET, "prior UFS trial closure differs")
    return base.source_fields(final["health"])


def pair():
    report = json.loads(base.pinned(H0, H0_SHA))
    packaged = json.loads(base.pinned(PAIR, PAIR_SHA))
    meta = json.loads(base.pinned(STAGE, STAGE_SHA))
    reader = nonce.live.parent.inherited().profile.reader()
    key = packaged["nonce"]
    require(report["ap"] == CANDIDATE and report["predecessor"] == PREDECESSOR and report["original"] == nonce.live.parent.ORIGINAL
            and report["device_commands"] == packaged["device_commands"] == 0
            and packaged["target"] == "SM-G986N/y2q/G986NKSS8IYC2"
            and packaged["clear_frames_absent_from_both_boots"] is True
            and meta["profile"] == "ufs-local-get-h0" and meta["nonce"] == key != reader.PREVIOUS_KEY
            and meta["image"] == report["kernel"] and meta["raw"] == packaged["raw"] == RAW
            and meta["init_elf"] == report["init"] == INIT_ELF_SHA and meta["initrd"] == INITRD_SHA
            and meta["board"] == BOARD_SHA and meta["stages"] == {k:hashlib.sha256(v).hexdigest() for k,v in reader.frames(key).items()}
            and packaged["offline_reader_sha256"] == nonce.live.prior.prior.sha_file(nonce.live.SOURCE/"tlmm_live_h0.py")
            and base.pinned(HEADER, HEADER_SHA) == f'#define Y2Q_BUILD_ID "{key}"\n'.encode(),
            "qualified UFS image, handoff or PID 1 differs")
    for role, path, digest in (("candidate",PAIR.with_name("AP.tar.md5"),CANDIDATE),
                               ("rollback",nonce.live.parent.ORIGINAL_AP,nonce.live.parent.ORIGINAL)):
        archive = packaged["archives"][role]
        require(archive["ap"]["path"] == str(path) and archive["ap"]["sha256"] == digest
                and archive["only_member"]["name"] == "boot.img.lz4" and archive["decoded_boot"]["size"] == 67108864,
                "wrong boot-only archive")
    return dict(**packaged["archives"],nonce=key)


def scope():
    fields = old_scope()
    del fields["reply_bytes"]
    return dict(fields, passive_acm="one-fixed-Y2Q7-L-after-automatic-or-confirmed-replug-ready",
                phone_end_replug="once-if-both-ports-vacant-30-to-under-35s", operator="leave cable untouched until cued",
                uic_max=7, uic_opcode=1, selector_index=0,
                local_get_attributes=[0x41,0x1571,0x1568,0x1583,0x1560,0x1580,0x41],
                hci_writes=["IS W1C 0x400 only", "ARG1 selector", "ARG2 zero", "ARG3 zero", "UICCMD 0x01"],
                hci_write_max=35, media_commands=0,
                reply_format="Y2Q7 R initial IS plus seven query-time u32s, or a bounded stop")


def verdict(classification, claim, rollback):
    require(claim == "NO_PROOF" and rollback is True, "original return is unproved")
    run = stage.CURRENT_RUN.get() or Path(owner.runtime._require_live_transaction()["run_dir"])
    result = nonce.proof(run, classification == "odin_transfer_completed")["roundtrip"]
    if result["state"] != "matched":
        return "NO_PROOF_UFS_LOCAL_GET_ORIGINAL_RETURNED", False
    state = result["link"]["state"]
    if state == "attributes":
        return "PROVED_UFS_LOCAL_GET_ATTRIBUTES_ORIGINAL_RETURNED", True
    if state == "stop":
        state = "local-get-" + result["link"]["reason"]
    return "OBSERVED_UFS_" + state.upper().replace("-", "_") + "_ORIGINAL_RETURNED", False


def review():
    record = old_review()
    common = base.view.read_file(nonce.live.parent.ROOT/"docs/operations/DEVICE_ACTION_CONTRACT_DETAILS.md")
    first = b"   For SM-G986N/y2q/G986NKSS8IYC2 only, the operator may adopt one\n"
    last = b"   No other candidate, target, unattended scope or previous grant is admitted.\n"
    start = common.find(first)
    end = common.find(last, start)
    require(start >= 0 and end > start and common.count(first) == 1
            and hashlib.sha256(common[start:end+len(last)]).hexdigest()
            == "0886429bfde0eafa24814e1e97edfbd7eb660f51f934903918f33aa1772294a6",
            "reviewed S20+ hardware scope missing")
    section = base.view.read_file(owner.CONTRACT).decode().split(OLD_HEADING, 1)[1].split("\n## ",1)[0]
    record["inherited_target_sections"][OLD_HEADING.strip()] = hashlib.sha256(section.encode()).hexdigest()
    record["frozen"].update({str(PREVIOUS): PREVIOUS_SHA, str(WIRE): WIRE_SHA, str(BUILD): BUILD_SHA,
                             str(LINK_WIRE): LINK_WIRE_SHA, str(QUAL): QUAL_SHA})
    record["schema"] = "s20plus_one_attended_ufs_local_get_v1"
    return record


def _configure_runtime(module):
    chat._configure_runtime(module)


def bind():
    for name in ("ACTIVE","SCRIPT","PROFILE","PREFIX","HEADING","RUN_ROOT","EXP","LAST","PAIR","STAGE","QUAL",
                 "TEST","READER_TEST","HEADER","INIT_ELF","BOARD","INITRD","PAIR_SHA","STAGE_SHA","QUAL_SHA",
                 "READER_TEST_SHA","HEADER_SHA","INIT_ELF_SHA","INITRD_SHA","BOARD_SHA","CANDIDATE","RAW",
                 "SOURCE_PINS","calibrated_identity","review"):
        setattr(chat, name, globals()[name])
    nonce.prior.MAPPING_SHA = MAPPING_SHA
    chat.setup = setup
    nonce.observer, nonce.observer_source = observer, observer_source
    nonce.replug.notice.timely = timely
    nonce.replug.notice.popup = popup
    nonce.BUILD, nonce.BUILD_SHA, nonce.pair = BUILD, BUILD_SHA, pair
    nonce.exchange, nonce.protocol = link_exchange(), protocol
    nonce.scope, nonce.verdict = scope, verdict
    old_bind()
    owner.ACTIVATION = RUN_ROOT/"activation-local-get-4c123647.json"
    stage._configure_runtime = _configure_runtime
    stage.APPROVAL = "S20PLUS-G986N-UFS-LINK-BOUND:"
    stage.CONFIRM = "S20PLUS-G986N-UFS-LINK-ARRIVAL:"


if __name__ == "__main__":
    nonce.ACTIVE, nonce.bind = ACTIVE, bind
    try:
        if len(sys.argv) == 3 and sys.argv[1] == "--await-chat":
            bind()
            chat.await_chat(Path(sys.argv[2]))
        else:
            nonce.main(sys.argv[1:])
    except Exception as error:
        if "--validate-host" in sys.argv:
            import traceback
            traceback.print_exc()
        print(json.dumps(dict(status="STOP_UFS_LINK", error=type(error).__name__,
                              reason=str(error)[:180] if isinstance(error,(owner.Stop,ValueError)) else "")))
        raise SystemExit(2)
