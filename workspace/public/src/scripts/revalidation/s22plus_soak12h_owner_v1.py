"""One SK02 or BV21 observation after same-owner STA1. No task creation, flash or recovery API."""
import hmac
import ipaddress
import json
from pathlib import Path
import socket
import sys
import time
import uuid

from s22plus_native_records_v3 import clock, host_boot, pin, publish, read, require, verify
from s22plus_v2_attended_registry import SOAK_GRANT, SOAK_STATUS, BV2_ID, BV2_SCHEMA, BV2_SECONDS, BV2_GRANT
from mainline.s22plus_root_handoff_h0 import apt_release_owner

SOURCE = Path(__file__).resolve().parents[2]/"platform/soak12h"
sys.path.insert(0, str(SOURCE))
import probe
import classify

require(all(Path(lib.__file__).resolve() == SOURCE/(lib.__name__+".py") for lib in (probe, classify)),
        "unexpected soak decoder")
NS=10**9
TRACE_MAX = 32 << 20  # 72 h of authenticated rows plus probe framing.


def permitted(station, value, bound):
    """Use only the address from the already authenticated same-boot datagram."""
    receipt = station["packet_received"]
    require(station["send_accepted"] and receipt and not station["virtual"] and
            len(station["events"])==27 and station["events"][-1]["ms"]<103000,
            "incomplete or late STA1")
    packet=read(verify(receipt))
    context=read(verify(station["consumed"]))
    require(context["owner"]==bound and context["boot"]==station["boot"], "wrong station owner")
    nonce=uuid.UUID(station["boot"]).bytes
    key=hmac.digest(verify(value["wifi_key"]).read_bytes(), b"SK02"+nonce, "sha256")
    return packet["source"], nonce, key


class Observer(probe.Probe):
    # A is one request. Its reply waits for the first legal meter read
    # (boot +60 s) and the one-time promotion before boot +105 s.
    permit_seconds = 100
    station_slots = True

    def __init__(self, folder, key, watch, routes, boot, duration=43200):
        super().__init__(folder, key, (8080,8080,2222), watch, duration, 1)
        self.routes, self.boot = routes, boot

    def exchange(self, op, due):
        result = super().exchange(op, due)
        if self.protocol and op=="U" and result and not self.ring.reset:
            self.protocol.retain(self)
        return result

    def wait_until(self, end, marker=None):
        if marker:
            self.watch()
            if marker == b"VM_STATION_READY":
                require(self.ring.boot==self.boot, "permit boot differs from STA1")
            return
        # No traffic during the wait. Check for local operator stop each
        # second. Preserve the full original guard before every connection.
        while clock()<end:
            self.stop_check()
            time.sleep(min(1, max(0, (end-clock())/NS)))

    def stop_check(self):
        stop = self.trace.parent/"STOP"
        require(not stop.exists() and not stop.is_symlink(), "local SK02 stop requested")

    def connect(self, stream, slot):
        self.stop_check()
        self.watch()
        iface,index,source,peer = self.routes[int(slot!=0)]
        same=socket.if_nametoindex(iface)==index
        if not same and slot and getattr(self,"server5",False):
            raise OSError("server5 WLAN unavailable")
        require(same, "changed soak interface")
        stream.setsockopt(socket.SOL_SOCKET,socket.SO_BINDTODEVICE,iface.encode()+b"\0")
        stream.setsockopt(socket.SOL_SOCKET,socket.SO_DONTROUTE,1)
        stream.bind((source,0))
        stream.connect((peer,self.ports[slot]))
        # The initial permit connection alone can block for 100 s.
        # Refuse a withdrawn or expired session before sending its request.
        self.stop_check()
        self.watch()


def active(adapter, request, value):
    grant,bound=apt_release_owner.binding(adapter,request,value)
    bv2 = request["N"].get("schema")==BV2_SCHEMA
    if bv2:
        require(value.get("study")==BV2_ID and value.get("duration")==BV2_SECONDS, "wrong BV2 run")
    require(grant["recovery_mode"]=="attended" and grant["operation_budget"]==1 and
            grant["deadline_ns"]-grant["opened_ns"]==(BV2_GRANT if bv2 else SOAK_GRANT)*NS and
            request["N"]["ap"]==value["ap"] and value["variant"]==("BV21" if bv2 else "SK02"),"not the soak owner")
    return bound


def collect(adapter,request,value,folder,guard,found,station,bound,*,udp=None):
    collect_bound(value,folder,guard,found,station,bound,active(adapter,request,value),udp)


def collect_bound(value,folder,guard,found,station,bound,window,udp):
    ip,boot,key=permitted(station,value,bound)
    lan=value["lan_plan"]
    net=value["network"]
    interface=found["interface"]
    routes=((interface,found["ifindex"],net["host_ip"],net["device_ip"]),
            (lan["interface"],lan["ifindex"],str(ipaddress.IPv4Interface(lan["host"]).ip),ip))

    def live():
        guard()
        require(host_boot()==window["host_boot"] and clock()<window["end_ns"],"soak deadline")
        return b""

    live()
    # STA1 sends its last ACK just before the child exits and the observer
    # binds its independent HTTP sockets. Wait once before opening the permit.
    time.sleep(1)
    live()
    require(clock()<bound["end_ns"],"expired STA1")
    intent=publish(folder/"soak-intent.json",dict(owner=window,station=station,at=clock()))
    duration=value["duration"] if value["variant"]=="BV21" else 43200
    prober=Observer(folder,key,live,routes,boot,duration)
    from s22plus_early_station_v1 import server5
    prober.server5=server5(value,window)
    if value["variant"]=="BV21":
        import bv21
        prober.protocol=bv21.Service
    if "study" in window and value["study"] in ("BV2-LOAD-30M", "BV2-SLAB-72H"):
        sys.path.insert(0, str(SOURCE.parent/"load72_h0"))
        try:
            import lab_pc
        finally:
            sys.path.pop(0)
        result=lab_pc.observe(prober,value,folder,ip,station,live)
    else:
        result=prober.observe()
    if prober.protocol and result["end"]==duration and result["samples"]==duration//30+1:
        # One best-effort report, never a request or retry. It cannot hold
        # the guardian, which has its own independent return channel.
        live()
        udp.settimeout(12)
        try:
            # One byte beyond the larger frame so a suffix cannot be truncated away.
            raw,peer=udp.recvfrom(117)
        except TimeoutError:
            pass
        except OSError:
            if not prober.server5:
                raise
        else:
            publish(folder/"shutdown.json",dict(raw=raw.hex(),source=peer[0],at=clock()))
    publish(folder/"soak-end.json",dict(intent=intent,trace=pin(prober.trace, maximum=TRACE_MAX),result=result,at=clock()))


def proof(adapter,request,value,folder,station,bound):
    return proof_bound(value,folder,station,bound,active(adapter,request,value))


def proof_bound(value,folder,station,bound,window):
    _,boot,key=permitted(station,value,bound)
    intent=pin(folder/"soak-intent.json")
    planned=read(verify(intent))
    receipt=pin(folder/"soak-end.json")
    end=read(verify(receipt))
    require(planned["station"]==station and planned["owner"]==window and
            end["intent"]==intent and end["trace"]==pin(folder/"trace.jsonl", maximum=TRACE_MAX),"changed soak intent")
    events=[json.loads(line) for line in verify(end["trace"], maximum=TRACE_MAX).read_bytes().splitlines()]
    require(events and read(verify(station["finished"]))["at"]<=planned["at"]<bound["end_ns"] and
            planned["at"]<=events[0]["ns"]<=events[-1]["ns"]<=end["at"]<window["end_ns"],
            "soak trace time")
    replay=classify.Replay(events,1,permit_seconds=Observer.permit_seconds,key=key)
    if value["variant"]=="BV21":
        import bv21
        replay.protocol=bv21.Service
    duration=value["duration"] if replay.protocol else 43200
    from s22plus_early_station_v1 import server5
    replay.server5=server5(value,window)
    report=replay.assess(duration)
    if replay.protocol:
        bv21.validate(replay.ring.rows)
        # The shared classifier reserves HEALTHY_12H for milestones. Its
        # complete short schedule still needs the bound shutdown evidence.
        if replay.server5 and report["verdict"] is None and not (folder/"shutdown.json").exists():
            # The final U is a pull, never evidence of an armed finish.
            report["verdict"]="NO_PROOF_6H"
        if report["verdict"] in (None, "HEALTHY_12H"):
            require(report["end"]==duration and report["samples"]==duration//30+1
                    and report["elapsed_s"]>=duration, "incomplete feature trace")
            from s22plus_early_station_v1 import verify_shutdown
            note=verify_shutdown(value,folder,bound,station,window=window if "study" in window else None)
            stamp=read(verify(note["shutdown"]))["at"]
            last=replay.ring.rows[-1]
            require(events[-1]["ns"]<=stamp<=end["at"] and last["kicks"]<=note["kicks"] and
                    0<=note["ms"]-last["boot"]<20000, "shutdown chronology")
            report["shutdown"]=note
            if note["disabled"]:
                report["verdict"]={1800:"HEALTHY_30M",43200:"HEALTHY_12H",259200:"HEALTHY_72H"}.get(duration,"HEALTHY")
            else:
                # The terminal U/B request precedes the finish. Cap the
                # interval from that request too, so queued UDP or slow
                # cleanup cannot extend it beyond the 32 s timer.
                # Kick zero is counted by the coordinator only. Subsequent
                # kicks increment both counts, at least 5 s apart. A kick
                # after snapshot() can share that sample's millisecond.
                extra=note["kicks"]-last["kicks"]-1
                feed=note["last_feed_ms"]
                require(note["armed"] and feed>=60000+5000*(note["kicks"]-1) and
                        ((extra==0 and feed<=last["boot"]) or
                         (extra>0 and feed>=last["boot"]+5000*(extra-1))) and
                        type(stamp) is int and type(replay.starts["U"]) is int,
                        "invalid armed finish chronology")
                note.update(received_ns=stamp, download_before_ns=min(
                    stamp+12*NS, replay.starts["U"]+15*NS, window["end_ns"]))
                report["verdict"]="AWAITING_DOWNLOAD"
    require(replay.ring.boot==boot and not report["reset"] and report["verdict"] and
            all(report[k]==end["result"][k] for k in ("end","samples","counts","reset","transient")),
            "unbound soak observation")
    status = "AUTHENTICATED_BV21_TRACE" if replay.protocol else SOAK_STATUS
    return dict(status=status,station=station,report=report,receipt=receipt,
                virtual=False,boot=station["boot"],send_accepted=True,packet_received=station["packet_received"])
