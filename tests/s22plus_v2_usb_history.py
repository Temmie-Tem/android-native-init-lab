"""Offline FYG8 comparison. Requires the retained lab artifacts. No device transport."""
import errno
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import uuid

TEST=Path(__file__).resolve().parent
ROOT=TEST.parent
SRC=ROOT/'workspace/public/src'
OUT=ROOT/'workspace/private/outputs'
sys.path[:0]=[str(f) for f in (TEST,SRC,SRC/'platform/targets/s22plus_fyg8',SRC/'platform/v2',
    SRC/'scripts/revalidation',SRC/'scripts/host_tools',SRC/'mainline/s22plus_wdt_h0/session')]
import archive
import s22plus_early_station_v1 as station
from s22plus_native_records_v3 import Journal,read,verify,pin
from s22plus_native_target_io_v3 import health_projection
from s22plus_mainline_access_v1 import endpoint,raw
from mainline.s22plus_canary_h0.max77705_route_record import decode
from mainline.s22plus_native_data_backup_h0.receive_tls import verify_route_signature,admit_route
from cryptography import x509
from cryptography.hazmat.primitives import hashes


def station_timeline(folder, delivery, terminal, permit, cert, hello, closed):
    """Verify historical STA1 captures without opening any live channel."""
    proof = terminal["observation"]["proof"]
    assert proof == read(verify(terminal["observation"]["receipt"]))["proof"]
    assert proof["consumed"] == pin(folder/"consumed.json") and permit["virtual"] is False
    assert proof["virtual"] is False and proof["send_accepted"] is True and proof["next_unconfirmed"] is None
    assert all(permit["owner"][k] == closed[k] for k in ("operation", "grant", "task"))
    boot, chain = station.hello_info(delivery, cert, bytes.fromhex(permit["nonce"]), hello)
    assert boot == proof["boot"] == permit["boot"] and chain.hex() == permit["context"]
    assert len(proof["events"]) == len(station.ORDER) == len(list(folder.glob("event-*.json")))
    times = {}
    prior, last = 0, permit["at"]
    for i, event in enumerate(proof["events"]):
        assert event["ref"] == pin(folder/f"event-{i:02}.json")
        record = read(verify(event["ref"]))
        body = bytes.fromhex(record["body"])
        chain, prior = station.stage(cert, chain, i, prior, body, bytes.fromhex(record["signature"]))
        assert body[1] == station.ORDER[i] and event["stage"] == station.STAGES[i]
        assert event["ms"] == prior and last <= record["at"] < permit["owner"]["end_ns"]
        times[event["stage"]] = prior
        last = record["at"]
    assert proof["packet_received"] == pin(folder/"received.json")
    packet = read(verify(proof["packet_received"]))
    wire = bytes.fromhex(packet["packet"])
    station.check_packet(delivery, boot, wire, packet["source"], body[10:])
    assert times["request-start"] <= int.from_bytes(wire[92:100],"big") <= times["send-accepted"]
    assert proof["finished"] == pin(folder/"finished.json")
    final = read(verify(proof["finished"]))
    assert final["chain"] == chain.hex() and last <= packet["at"] <= final["at"] < permit["owner"]["end_ns"]
    return dict(stages_ms=times, packet_bytes=len(wire))


# The diagnostic is a sidecar, separate from the raw capture index.
DEPARTURES = {
    "control": ("2278bbc385706cf840d8adda13274047bf99edcb4344c9e36b59145efedc9077",
                "e6b80213850b5b5c88e7ee890f6b504e8e0e014d980fbc00f0698135904cad6b"),
    "readyfd": ("2af0241e457da66a465a7b6cbbd3fc78347de4a70d5086a762971ecf345f0d39",
                "bb8273d50013b3578ffa7a17d54fd4d3831692777140d53b7a31eef8c4390b05"),
}


def attended_return(folder, closed, main, grant, expected):
    """Keep successful station evidence independent of the stopped USB inventory."""
    recovery = folder / "io-mainline-auto-recovery"
    window = read(recovery / "window.json")
    assert window["operation"] == closed["operation"] and window["phase"] == "N_INTENDED"
    assert grant["recovery_mode"] == "attended" and closed["recovered"] is True
    assert not (recovery / "observation.json").exists()
    assert not main.get("automatic_original_a_dispatched")
    assert not main.get("automatic_download_arrival_observed")
    diagnostic, = (recovery / "endpoints").rglob("odin-diagnostic-failure-*.json")
    receipt = pin(diagnostic)
    assert (pin(folder.parent / "closed.json")["sha256"], receipt["sha256"]) == expected
    failure = read(verify(receipt))
    assert failure["failure_kind"] == "usbfs-endpoint-departed"
    assert failure["observation_stage"] == "initial-inventory-before-enumeration"
    assert failure["attempted_snapshot_sequence"] == failure["ordinal"] == 0
    assert failure["snapshot_persisted"] is False and not failure["added"] and not failure["removed"]
    assert not (diagnostic.parent / "station-departure-reobserved.json").exists()
    rows = Journal(folder / "journal").rows()
    assert len(rows) == closed["journal_rows"] and closed["journal_tail"] == pin(
        folder / "journal" / ("%04d.json" % (len(rows)-1)))
    stop, = [r for r in rows if r["event"] == "stopped"]
    assert stop["data"]["error_type"] == "OdinMeasuredEvidenceFailure"
    transfers = [r for r in rows if r["event"] == "effect-intent" and r["data"]["action"] == "transfer"]
    assert [r["data"]["role"] for r in transfers] == ["N","A"]
    assert transfers[1]["data"]["step"] == "recover-android"
    assert transfers[0]["boottime_ns"] < stop["boottime_ns"] < transfers[1]["boottime_ns"]
    return dict(initial_usb_inventory_stopped=True, automatic_restore=False,
                attended_original_restore=True, diagnostic_sha256=receipt["sha256"])


def history():
    rows={}
    for n in ['pilot','loss','lan','observed','station','bridge','link','control','readyfd']:
        station_run = n in ('station', 'control', 'readyfd')
        suffix = '2' if n in ('observed','station','bridge') else '1'
        p=OUT/f's22plus-v2-{n}-attended-h0-20261216-{suffix}/task-1'
        c=read(p/'closed.json')
        t=read(verify(c['task']))
        g=read(verify(c['grant']))
        start=g['opened_ns']
        o=p/'operation-0001'
        op=read(verify(c['operation']))
        end=read(verify(c['current_android_terminal']))
        v=read(verify(t['N']['qualification']))
        m=end['mainline']
        assert op['task']==c['task']==pin(p/'task.json') and c['current_android_terminal']==pin(o/'terminal.json') and op['N']==t['N'] and v['ap']==op['N']['ap']
        assert c['terminal_state']==end['terminal_state']=='ANDROID_CLOSED_HEALTHY' and end['research_closed'] and m['original_a_return_proved'] and not m['replay_authorized'] and c['original_A_transfers_total']==c['original_N_transfers_total']==1
        h=read(verify(read(verify(end['terminal_result']))['health']))
        assert h==health_projection(h['captures'],t['target'],t['A']) and h['rooted_android_health'] and len(h['captures'])==7
        index=[x['receipt'] for x in read(verify(c['raw_captures']))['captures']]
        archive.transfers(o,op,index)
        archive.check_health(o,end,op,t,index)
        times=read(verify(c['canonical_timeline']))['events']
        archive.timeline(times,c['scientific_status']=='NO_PROOF')
        if not rows:
            anchor=t
            epoch=g['host_boot']
        assert g['host_boot']==epoch
        assert all(t[k]==anchor[k] for k in ('A','target','lane'))
        f=o/'io-mainline-evidence'
        folder=f/('station' if station_run else 'watchdog')
        network=folder/'network' if station_run else f/'network-W'
        samples=[]
        for rec in network.glob('usb-*.capture.json'):
            assert pin(rec) in index
            x=raw.load_handle(rec)
            e=endpoint(x,dict(candidate_id=v['ap']['sha256'],network=v['network'],port=v['port']))
            captures=[json.loads(line) for line in raw.read_stdout(x,maximum=262144).splitlines()]
            samples.append((round((captures[0]['boottime_ns']-start)/1e9,3),'match' if e else 'absent' if captures[1]['errno']==errno.ENOENT else 'other'))
        report=dict(ap=v['ap']['sha256'],elapsed=round(times[-1]['seconds'],3),authenticated=m['authenticated_usb'],
                    sampled=len(samples),absent=sum(x=='absent' for _,x in samples),first=min((s for s,x in samples if x=='match'),default=None),
                    components={k:v['runtime_sources'][k]['sha256'] for k in ['init','transport','kernel','dtb']},
                    transfers=[1,1],healthy=True,closure=pin(p/'closed.json')['sha256'])
        if station_run:
            assert c["scientific_status"] == m["status"] == station.STATUS
            assert m["authenticated_usb"] is True and m["station_send_accepted"] is True
            assert m["station_host_received"] is True and report["first"] is not None
        if m['authenticated_usb']:
            pmt=read(folder/'consumed.json')
            hello=bytes.fromhex(pmt['hello'] if station_run else read(verify(pmt['hello']))['hello'])
            cert=x509.load_pem_x509_certificate(verify(v['credentials']['server.crt']).read_bytes())
            assert hello[8:40]==verify(v['binding']).read_bytes() and len(hello)==973+hello[972] and pmt['context']==hashlib.sha256(hello).hexdigest()
            boot=hello[104:140].decode()
            assert boot==str(uuid.UUID(boot))==pmt['boot']
            r=dict(raw=hello[140:972].hex(),signature=hello[973:].hex(),boot_id=boot,nonce=hello[40:72].hex(),peer=cert.fingerprint(hashes.SHA256()).hex())
            verify_route_signature(cert,r)
            admit_route(r)
            x=decode(hello[140:972],before_client=True)
            report.update(ms_configured=next((q['t_ms'] for q in x['events'] if q['udc']=='configured'),None),
                       ms_begin_to_write=x['write_ms'],gate=x['gate'],ms_to_hello=x['elapsed_ms'],commands=x['commands'],raw_io_errors=x['io_errors'])
            if station_run:
                report["station"] = station_timeline(folder, v, m, pmt, cert, hello, c)
        if n == "station":
            reference = v
        if n == "control":
            assert report["components"] == rows["station"]["components"]
            assert report["ap"] != rows["station"]["ap"] and v["network"] == reference["network"]
            assert v["predecessor"]["sha256"] == rows["link"]["closure"]
            assert read(verify(v["qualification"]))["usb_identity"]["reference"]["sha256"] == rows["station"]["closure"]
        if n == "readyfd":
            prior = rows["control"]
            assert {k for k,v0 in report["components"].items() if v0 != prior["components"][k]} == {"init"}
            assert report["ap"] != prior["ap"] and v["network"] == reference["network"]
            assert v["predecessor"]["sha256"] == prior["closure"]
            assert read(verify(v["qualification"]))["usb_identity"]["reference"] == v["predecessor"]
        if n in DEPARTURES:
            report["return_path"] = attended_return(o, c, m, g, DEPARTURES[n])
        rows[n]=report
    assert len({r['components']['kernel'] for r in rows.values()})==len({r['components']['dtb'] for r in rows.values()})==1
    return rows


def simulate(d):
    """Compare original generated route code, substituting only its existing fake bus."""
    import test_s22plus_max77705_route_h0 as test
    fake=(test.SOURCE/"max77705_route_fake.c").read_text()
    assert '#define MX_FAKE 1' in fake
    outputs={}
    for name,path in (("station","s22plus-v2-station-qualification-20261216/02"),
                      ("control","s22plus-v2-control-qualification-20261216/01"),
                      ("readyfd","s22plus-v2-readyfd-qualification-20261216/01"),
                      ("pilot","s22plus-soak-12h-h0-20261214/pilot"),
                      ("bridge","s22plus-v2-bridge-qualification-20261216/02"),
                      ("link","s22plus-v2-link-qualification-20261216/01")):
        board=OUT/path/"build/board"
        text=(board/"board.inc").read_text()
        i=text.index("/* ---- rendered max77705-usb-route.h")
        header=text[i:]
        flag="static int w12_route_authorized;" in text[:i]
        prefix="static uint64_t deadline=120000;\n"
        if flag:
            prefix+="static int w12_route_authorized;\n"
            assert "w12_route_authorized=1;" in (board/"owner.c").read_text()
        assert "#ifndef MX_FAKE" in header
        src=fake.replace('#include "max77705-usb-route.h"', prefix+header)
        if flag:
            src=src.replace("    mx_begin();","    w12_route_authorized=1;\n    mx_begin();")
        p=d/(name+".c")
        p.write_text(src)
        subprocess.run(["gcc","-std=gnu11","-O2","-Wall","-Werror","-Wno-unused-function",p,"-o",d/name],check=True)
        data={}
        for case in test.EXPECTED:
            result=subprocess.check_output([d/name,case],timeout=2).decode().splitlines()
            assert len(result)==2 and "bad_writes=0" in result[0]
            record=bytes.fromhex(result[1])
            test.rec.decode(record)
            data[case]=(result[0],hashlib.sha256(record).hexdigest())
        outputs[name]=data
        assert outputs[name]==outputs["station"], "different simulator result in "+name
    return len(outputs)*len(test.EXPECTED)


if __name__=="__main__":
    if not __debug__ or not sys.flags.isolated:
        raise SystemExit("Use python3 -I -B without optimization")
    with TemporaryDirectory(dir=OUT) as tmp:
        print(json.dumps(dict(physical_history=history(), synthetic_comparisons=simulate(Path(tmp)),
                              new_device_actions=0),indent=2))
