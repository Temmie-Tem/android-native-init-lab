"""L0-only meter and wire. Keep the consumed SK02 producers and observers intact."""
from contextlib import contextmanager, ExitStack
import hmac
from pathlib import Path
import shutil
import struct
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
MAGIC = b"BV21"
ROW = struct.Struct("<4I6i3I4i15I32I17I3I")
LIMIT = 32
MAX_REPLY = 192 + ROW.size * LIMIT
NAMES = {0:"charging",1:"charging",2:"charging",3:"full",4:"full",
         5:"not_charging",6:"not_charging",7:"not_charging",8:"discharging",10:"discharging"}
METER = {
    "Makefile":"4a0fc1196ca7f00dcd6482ab4c9d78e4473152aea876fabb7b92ddb3c441c502",
    "pc_service_power.c":"6bd46412fb02bb7353c841138c8b1a094818cd86f8fe1956542c3c238343c4be",
    "pc_power_overlay.h":"96fc7ae7bb1d59bbc17c6c8a6a73a59dd55e3db183e0fbe6d91df51344ca9be7",
    "telemetry_core.h":"e6ab76d07568c89e8ce84e0a09dfb35805a6b380768875a074f1175c192d43fe",
}


def module_source(s, only):
    # The device-side delta is one read of CHG_DETAILS_01 after the existing
    # identity and gauge checks. Never probe a bound client or read IRQ flags.
    s = only(s, "#define SAMPLE_COUNT 721\n#define LAST_SAMPLE_MS 43350000",
             "#define SAMPLE_COUNT 11\n#define LAST_SAMPLE_MS 410000")
    s = only(s, "previous_ms+55000 || now>previous_ms+65000",
             "previous_ms+25000 || now>previous_ms+35000")
    s = only(s, "read_gauge(struct s22_telemetry_sample *value,u64 deadline)",
             "read_gauge(struct s22_telemetry_sample *value,u64 deadline,int *detail)")
    s = only(s, "    i2c_unregister_device(bus.gauge);", """    if (!rc) {
        struct i2c_client *charger=i2c_new_dummy_device(adapter,0x69);
        if (IS_ERR(charger)) rc=PTR_ERR(charger);
        else {
            *detail=boot_ms()>=deadline ? -ETIMEDOUT :
                i2c_smbus_read_byte_data(charger,0xb4);
            if (*detail<0) rc=*detail;
            i2c_unregister_device(charger);
        }
    }
    i2c_unregister_device(bus.gauge);""")
    s = only(s, "int rc,processed=0,stage=1;", "int rc,processed=0,stage=1,detail=-1;")
    s = only(s, "read_gauge(&gauge,now+3000)", "read_gauge(&gauge,now+3000,&detail)")
    s = only(s, '"P1 %u %llu %llu %d %u %u %u', '"P2 %u %llu %llu %d %u %u %u %u')
    return only(s, "gauge.current_raw);", "gauge.current_raw,detail);")


def module(folder, sk):
    from mainline.s22plus_soak_h0 import completion
    completion.KERNEL = sk.build.PERF_KERNEL.parents[4]
    completion.model.KERNEL = sk.build.PERF_KERNEL
    root, dest = folder/"kernel", folder/"meter"
    dest.mkdir()
    for name, expected in METER.items():
        raw = sk.build.checked(sk.IN/"long/meter"/name,expected)
        if name.endswith(".c"):
            raw = module_source(raw.decode(),sk.only).encode()
        (dest/name).write_bytes(raw)
    completion.kbuild(root)
    return completion.module(dest,root)


def specialize(folder, sk):
    for name in ("meter.c","meter.h"):
        shutil.copyfile(sk.HERE/name,folder/name)
    shutil.copyfile(HERE/"battery.inc",folder/"battery.inc")
    live = (folder/"board_live.inc").read_text()
    gauge = sk.part(live, "        char line[128], extra;", "    }\n    for (;;) pause();")
    replacement = """        char line[128];
        uint64_t before=now_ms();
#ifdef STATION_VM
        battery_fixture(line,sizeof line,k,before);
#else
        if (meter_line(line,sizeof line)) fail_helper();
#endif
        struct battery_reading *r=&life->readings[k];
        if (!battery_decode(r,line,k+1,before,now_ms())) fail_helper();
        uint64_t published=now_ms();
        if (!fresh(r->end_ms,published,35000) ||
            (k && !fresh(life->gauge_end,published,35000))) fail_helper();
        life->battery=r->battery_mc;
        life->acquired=k+1;
        life->gauge_end=r->end_ms;
"""
    edits = {
        "meter.h":[("/* H0 wire v2", "/* BV21"), ("324, \"wire v2\"", '336, "BV21"'),
                   ("};\n_Static_assert", "    uint32_t voltage_uv, gauge_ms, charger_detail;\n};\n_Static_assert")],
        "board_guard.inc":[("struct life {", 'static void fail_helper(void);\n#include "pc_power_calibration.h"\n#include "battery.inc"\nstruct life {'),
                           ("battery, peak, soc, current;", "battery, peak;\n    _Atomic unsigned acquired;\n    struct battery_reading readings[SOAK_DURATION/30+1];")],
        "board_live.inc":[('#include "pc_power_calibration.h"', ''), (gauge,replacement),
                          ("k<721", "k<SOAK_DURATION/30+1"), ("base+60000ULL*k", "base+30000ULL*k"),
                          ("fresh(gauge,now,65000)", "fresh(gauge,now,35000)"),
                          ("now>=life->gauge_end+65000", "now>=life->gauge_end+35000"),
                          ("int soc=life->soc, current=life->current;",
                           "const struct battery_reading *r=&life->readings[life->acquired-1];"),
                          ("life->battery,skin<0?0:skin,soc,current,soc==100?2:current>0,zones",
                           "r->battery_mc,skin<0?0:skin,r->soc,r->current_ua,r->charging,zones"),
                          ("if (now>=sample_at && sample_at<=", "if (life->acquired>life->head && now>=sample_at && sample_at<="),
                          ("            row.elapsed_ms=now-start;", """            r=&life->readings[row.seq-1];
            if (!fresh(r->end_ms,row.boot_ms,5000)) break;
            row.battery_mc=r->battery_mc;
            row.soc=r->soc;
            row.current_ua=r->current_ua;
            row.charging=r->charging;
            row.voltage_uv=r->voltage_uv;
            row.gauge_ms=r->end_ms;
            row.charger_detail=r->detail;
            row.elapsed_ms=now-start;""")],
        "endpoint.inc":[('memcpy(h.version, "SK02", 4)', 'memcpy(h.version, "BV21", 4)')],
    }
    for name, changes in edits.items():
        path = folder/name
        s = path.read_text()
        for old,new in changes:
            s = sk.only(s,old,new)
        path.write_text(s)


def decode(raw, token, key):
    import probe
    check = probe.check
    line, sep, body = raw.partition(b"\r\n\r\n")
    check(sep and line == f"HTTP/1.0 200 OK\r\nContent-Length: {len(body)}".encode()
          and 64 <= len(body) <= MAX_REPLY-128 and (len(body)-64)%ROW.size==0,"BV21 framing")
    if key is not None:
        check(hmac.compare_digest(body[-32:],hmac.digest(key,token+body[:-32],"sha256")),"BV21 MAC")
    version,boot,seq,age,stop = probe.HEADER.unpack_from(body)
    check(version==MAGIC and boot!=bytes(16) and stop<=5,"BV21 header")
    rows=[]
    for v in ROW.iter_unpack(body[32:-32]):
        r=dict(zip(probe.FIELDS,v))
        r["rss"]=list(zip(v[32:64:2],v[33:64:2]))
        r["zones"]=v[64:81]
        uv,stamp,detail=v[81:]
        code=detail&15
        check(2000000<=uv<=5000000 and stamp and 0<=r["boot"]-stamp<5000 and
              0<=r["battery"]<45000 and 0<=r["soc"]<=100 and
              -25600000<=r["current"]<=25599218 and detail<=255 and code in NAMES and
              r["charging"]==(1 if code<=2 else 2 if code<=4 else 0),"BV21 battery")
        r.update(voltage_uv=uv,gauge_ms=stamp,charger_detail=detail,charger_status=NAMES[code])
        rows.append(r)
    return boot,seq,age,stop,rows


@contextmanager
def observer():
    """Scope the new framing to the isolated H0 VM and its replay only."""
    import probe, classify
    with ExitStack() as stack:
        for target in (probe,classify):
            stack.enter_context(patch.object(target,"decode",decode))
            stack.enter_context(patch.object(target,"MAX_REPLY",MAX_REPLY))
        yield
