"""Diskless station harness, only in a new loopback-only network namespace."""
import os
import socket
import sys
from pathlib import Path
from provision import (EARLY, LAB, HERE, SK, l1, only, read, require, sha, pin, publish,
                       board_layout, same_layout, donor, sk, layout_check)
import bv21


def check_view(src):
    """Compare the unbooted fixture to the inert board without private identities."""
    info=read(src/"build-sk02.json")
    require(info["vm"] and info["credentials"]=="PUBLIC_VM" and info["wire"]=="BV21",
            "public VM only")
    blob=(src/"init.cpio.gz").read_bytes()
    require(info["archive"]==l1.build.sha(blob),"VM archive drift")
    ram=sk.unpack(blob)
    same_layout(board_layout(),ram)
    public=sk.unpack((donor("vm")[0]/"init.cpio.gz").read_bytes())
    for name in (*sk.MEMBERS,"network/ssid","hostkey"):
        require(ram[name]==public[name],"non-fixture identity")
    require(ram["network/station.conf"][0]==l1.l0.h0_identity.SENTINEL,"non-fixture station")
    return layout_check.Layout(layout_check.decode(blob)).audit()


def run(src,folder,mode):
    require(os.environ["OUTER_NET"]!=os.readlink("/proc/self/ns/net") and
            set(n for i,n in socket.if_nameindex())=={"lo"},"isolated loopback only")
    info=read(src/"build-sk02.json")
    check_view(src)
    lab=l1.bind()
    sta=lab.sta.station
    program=Path(lab.__file__).read_text()
    # SLIRP's virtual gateway maps to this namespace's isolated loopback.
    # No TAP, disk, public interface or routed connection.
    program=only(program,"cmd[idx] = spec", """cmd[idx] = spec.replace("restrict=on","restrict=off") if name=="lan" else spec""")
    program=only(program,'            while b"SOAK VM listening" not in watch():','''            permitted=sta.station.consume_route(udp,value,folder,guard,bound,virtual=True)
            while b"SOAK VM listening" not in watch():''')
    program=only(program,'            boot=uuid.UUID(station["boot"]).bytes','''            require(permitted==station["boot"],"VM route boot")
            boot=uuid.UUID(station["boot"]).bytes''')
    program=only(program,'                station_slots=True','''                station_slots=True
                protocol=bv21.Service''')
    program=only(program,'permit_seconds=100)\n    report=', '''permit_seconds=100,key=key)
    replay.protocol=bv21.Service
    report=''')
    program=only(program,'    publish(folder/"verified.json",dict(','''    udp.settimeout(2)
    packet,peer=udp.recvfrom(165)
    require(packet==raw_frame(folder),"different LAN witness")
    note,peer=udp.recvfrom(109)
    publish(folder/"shutdown.json",dict(raw=note.hex(),source=peer[0],at=probe.clock()))
    shutdown=sta.station.verify_shutdown(value,folder,bound,station,virtual=True)
    require(shutdown["kicks"]>=replay.ring.rows[-1]["kicks"],"kick regression")
    publish(folder/"verified.json",dict(shutdown=shutdown,''')
    if info["scale"]==40:
        program=only(program,'watch,info["duration"],1).observe()', 'watch,info["duration" ],40).observe()')
        program=only(program,'trace.read_bytes().splitlines()],1,', 'trace.read_bytes().splitlines() ],40,')
        program=only(program,'(info["duration"]+170)*SECOND','(info["duration"]//40+170)*SECOND')
    if EARLY or mode=="binding":
        # Additionally exercise the BV21 live owner's boot check inside
        # the TLS exchange before the station acknowledgment is emitted.
        program=only(program,'dict(sta.config(src),lan_plan=net)',
                     'dict(sta.config(src),lan_plan=net,variant="BV21",study="%s")' % ("BV2-30M" if EARLY else "BV2-12H"))
    source=folder/"station_lab.py"
    source.write_text(program)
    with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as udp:
        udp.bind(("127.0.0.1",sta.LAN_PORT))
        scope=dict(vars(lab),__file__=str(source),HOME=folder,bv21=bv21,udp=udp,
                   raw_frame=lambda d:bytes.fromhex(read(d/"vm-frame.json")["raw"]))
        exec(compile(program,"station_lab.py","exec"),scope)
        scope["HOME"]=folder
        scope["run"](src)


if __name__=="__main__":
    os.umask(0o077)
    a,b,mode=sys.argv[1:]
    require(mode in ("normal","binding"),"VM mode")
    src,folder=LAB/a,LAB/b
    require(all(p.parent==LAB and p.resolve()==p for p in (src,folder)),"indirect VM directory")
    run(src,folder,mode)
