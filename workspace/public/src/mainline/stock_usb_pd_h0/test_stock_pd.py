"""Synthetic directories only. No adb, devices, real sysfs, or kernel log."""
from pathlib import Path
import os
import subprocess as sp
import tempfile
import time

here=Path(__file__).resolve().parent
private=here.parents[3]/"private"
flags=["-Os","-Wall","-Wextra","-Werror","-DFIXTURE"]
assert __debug__ and private.is_dir()
with tempfile.TemporaryDirectory(dir=private) as folder:
    root=Path(folder)
    env=dict(os.environ,TMPDIR=folder)
    def run(*args,**kwargs):
        return sp.run(args,env=env,cwd=root,capture_output=True,timeout=12,**kwargs)
    def put(path,data):
        f=root/path
        f.parent.mkdir(parents=True,exist_ok=True)
        f.write_text(data+"\n")
    def wait_for(s):
        for _ in range(90):
            if s in (root/"capture").read_text():return
            time.sleep(.05)
        raise AssertionError(s)
    put("class/typec/port0/power_role","source [sink]")
    put("class/typec/port0/data_role","[host] device")
    put("class/typec/port0/power_operation_mode","usb_power_delivery")
    put("class/typec/port0-partner/supports_usb_power_delivery","yes")
    put("class/usb_role/anon/role","host")
    put("class/power_supply/max77705-otg/online","0")
    put("class/power_supply/battery/current_now","-20")
    put("class/sec/switch/vbus_value","5")
    put("class/sec/ccic/water","0")
    put("class/sec/ccic/sbu_adc","forbidden")
    put("bus/usb/devices/1-1/idVendor","0bda")
    put("bus/usb/devices/1-1/idProduct","8153")
    put("bus/usb/devices/1-1/serial","forbidden")
    dev="bus/usb/devices/1-1:1.0/"
    put(dev+"net/forbidden/carrier","1")
    put(dev+"net/forbidden/address","forbidden")
    (root/dev/"driver").symlink_to("drivers/r8152")
    put("events","6,88,98765,-;ccstat : cc_SOURCE private forbidden")
    run("cc",*flags,here/"stock_pd.c","-o","test",check=True)
    for args in [(),("bad","1"),("S20","0"),("S22","11"),("S20","1x")]:
        assert run("./test",*args).returncode and not (root/"capture").exists()
    assert run("./test","S22","2",check=True).stdout==b"READY\n"
    # The controlling process and its pipes are gone. No replacement log.
    assert run("./test","S22","1").returncode
    put("class/typec/port0/power_role","[source] sink")
    wait_for("power_role=[source] sink")
    put("class/typec/port0/power_role","source [sink]")
    wait_for("END samples=")
    log=(root/"capture").read_text()
    assert (root/"capture").stat().st_mode & 0o777 == 0o600
    assert 2000<=int(log.splitlines()[-1].split()[0])<3000 and log.count("sample=")>=12
    for token in ("k_us=98765 CC_SOURCE","partner=1","driver=r8152","carrier=1","kmsg_lost",
                  "vbus_value=5","data_role=[host] device","current_now=-20","voltage_now=?",
                  "power_role=source [sink]","max_otg0 online=0","usb_role0 role=host"):
        assert token in log,token
    assert "forbidden" not in log
    # Keep the ARM64 guest in the foreground under a single host deadline.
    harness=b'''
#define main detached
#include "stock_pd.c"
#undef main
int main(void){
    out=fopen("arm.log","wx"); if (!out) return 9;
    start=ms(CLOCK_BOOTTIME);
    event(1,"Data Role: DFP Power Role: SNK State: ATTACHED forbidden");
    event(2,"psrdy_received=1, cc_status=1");
    event(3,"DR_SWAP received.");
    event(4,"PRSWAP_SNKTOSRC");
    event(5,"max77705_vbus_turn_on_ctrl : enable=1, auto_vbus_en=0");
    event(6,"CHG_CNFG_00(0x1e)");
    event(7,"current_pdo_num(3), PDO_Num[3] MAX_CURR(2000) MAX_VOLT(9000)");
    event(8,"vbus_type=HIGH");
    event(9,"CHGIN-OTG on");
    event(10,"otg_on(1)");
    event(11,"max77705: opcode_write: 00000000: 37 01 forbidden");
    event(12,"max77705: opcode_write: 00000010: 37 02 forbidden");
    event(13,"PPS PDO(4), voltage(9000), current(1500) is selected to change");
    event(14,"otg_accessory_power enable=1");
    return run(-1,1);
}
'''
    run("aarch64-linux-gnu-gcc","-static",*flags,"-I",here,"-x","c","-","-o","arm",
        input=harness,check=True)
    assert b"ARM aarch64" in run("file","arm",check=True).stdout
    run("timeout","-k","1","8","qemu-aarch64","./arm",check=True)
    data=(root/"arm.log").read_bytes()
    for token in (b"DFP_SINK",b"psrdy_received=1",b"DR_SWAP_RX",b"PR_TO_SOURCE",b"VBUS_REQUEST=1",
                  b"MAX_MODE=e",b"current_pdo_num=3",b"MAX_CURR=2000",b"MAX_VOLT=9000",b"VBUS_HIGH",
                  b"AP_INTENT=DR_SWAP",b"PPS_REQUEST slot=4 mV=9000 mA=1500",
                  b"OTG_ON_REQUEST",b"OTG_ON",b"END samples=",b"driver=r8152"):
        assert token in data,token
    assert b"forbidden" not in data and b"AP_INTENT=PR_SWAP" not in data
    print("PASS detached capture, duration, collisions, roles, event redaction and ARM64 fixture")
