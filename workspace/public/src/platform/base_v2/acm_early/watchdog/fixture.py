"""Diskless H0 variant. Keep WREG2, the no-restart driver and watchdog core."""
import os
import shutil
import subprocess
import sys

from early_build import (ARMED_FINISH, BOARD, DONORS, HERE, IMAGE, KERNEL, OUT, PRIVATE, SRC, compile_init,
                         edit, only, pin, prepare, publish, require, sha, sk)

WDT = SRC/"mainline/s22plus_wdt_h0"
DRIVER = PRIVATE/"outputs/s22plus-wdt-h0-20261208/w12-usb-first/hw-module/gunyah_wdt.c"


def modules(dest):
    require(sha(KERNEL/".config")=="97274b74568f7b73275557e9a60f708c9f223bd0d6f7e6b17cd8354ecc90c148"
            and sha(DRIVER)=="0cf1549827ee8168438d929538ceb4c8b0810818a522f9e6240bb48eb6700b1e",
            "wrong config or W12 driver")
    shutil.copyfile(DRIVER, dest/"gunyah_wdt.c")
    shutil.copyfile(WDT/"model_smc.h", dest/"model_smc.h")
    # Reuse W1's hrtimer and hypercall model, with W12's actual CPU passes.
    source = (WDT/"g0q_gunyah_wdt_reg.c").read_text()
    model = source[source.index("#include <linux/hrtimer.h>"):source.index("#endif\n\n#define G0Q_HYP")]
    model += source[source.index("#define G0Q_HYP"):source.index("/* FYG8 hypvm")]
    model += source[source.index("static DEFINE_SPINLOCK"):source.index("#define g0q_smc")]
    model = only(model, "model_enabled = a1 & 1;", """model_enabled = a1 & 1;
        if (model_enabled) { arm_us = ktime_to_us(ktime_get_boottime()); starts++; }
        else stops++;
        """)
    model = only(model, "case G0Q_WDT_PING:", "case G0Q_WDT_PING:\n        pings++;")
    model = only(model, "model_enabled ? 1 : 0", "model_enabled ? 0x80000001U : 0")
    model = """
void g0q_model_smc(unsigned long, unsigned long, unsigned long, struct arm_smccc_res *);
static unsigned long arm_us, starts, stops, pings;
module_param(arm_us, ulong, 0444);
module_param(starts, ulong, 0444);
module_param(stops, ulong, 0444);
module_param(pings, ulong, 0444);
""" + model + """
#undef arm_smccc_smc
#define arm_smccc_smc(fn,a,b,c,d,e,f,g,res) g0q_model_smc(fn,a,b,res)
"""
    reg = (WDT/"g0q_wdt_lifecycle.c").read_text()
    reg = only(reg, "const char *method, *why", "const char *why")
    reg = only(reg, "struct snapshot {", model+"\nstruct snapshot {")
    reg = reg[:reg.index("struct device_node *np;")] + """if (!of_machine_is_compatible("linux,dummy-virt") ||
        strcmp(init_utsname()->release, "7.2.11-g0q-ram-h0")) goto done;
    hrtimer_setup(&model_bite, model_fire, CLOCK_BOOTTIME, HRTIMER_MODE_REL_PINNED);
    model_last=ktime_get_boottime();
    """ + reg[reg.index("cpus_read_lock();"):]
    (dest/"g0q_wdt_lifecycle.c").write_text(reg)
    (dest/"Makefile").write_text("obj-m := g0q_wdt_lifecycle.o gunyah_wdt.o\n"
                                 "CFLAGS_gunyah_wdt.o := -include $(src)/model_smc.h\n")
    subprocess.run(["make","-s","-C",KERNEL,"-j4",f"M={dest}","ARCH=arm64",
                    "CROSS_COMPILE=aarch64-linux-gnu-","modules"], check=True)
    for obj in (dest/"g0q_wdt_lifecycle.ko",dest/"gunyah_wdt.ko"):
        result = subprocess.check_output(["file",obj],text=True)
        require("ARM aarch64" in result, "wrong module ABI")
        print(result.strip())


def instrument(dest, armed_finish):
    shutil.copyfile(HERE/"observe.inc", dest/"observe.inc")
    init = dest/"init.c"
    code = init.read_text()
    guardian = "    if (life==MAP_FAILED || m4_start_return_owner()) park(4);"
    init.write_text(only(code, guardian, ""))
    edit(init,
         ('#include "board_guard.inc"', '#include "observe.inc"\n#include "board_guard.inc"'),
         ("    if(!begin_watchdog()", r'''    vm_mode=args;
    if (life==MAP_FAILED || m4_start_return_owner()) park(4);
    dprintf(2,"VM guardian ready ms=%lu mode=%s\n",now_ms(),vm_mode);
    if(!strcmp(vm_mode,"before")) for (;;) pause();
    if(!begin_watchdog()'''),
         (" || !early_console()){", ' || !strcmp(vm_mode,"stop") || !early_console()){'),
         ("        child_pid=fork();", '        vm_fds("queued",0);\n        child_pid=fork();'),
         ("            struct ram_ready ticket=", '''            vm_fds("parent",1);
            struct ram_ready ticket='''),
         ("    if(!bootstrap_wait(32000", '''    if(!strcmp(vm_mode,"observer")) for (;;) pause();
    if(!bootstrap_wait(32000'''))
    edit(dest/"early_wdt.inc",
         ('    acm_note("wdt-armed-ms",now_ms());', '''    vm_counts("armed");
    if(!strcmp(vm_mode,"between")) for (;;) pause();
    acm_note("wdt-armed-ms",now_ms());'''),
         ("        life->handover=RELEASED;", '''        vm_fds("released",0);
        life->handover=RELEASED;'''),
         ("    int fd=receive_watchdog(take_socket,previous);", '''    if(!strcmp(vm_mode,"miss")) for (;;) pause();
    int fd=receive_watchdog(take_socket,previous);
    vm_fds("coordinator",getpid());'''))
    edit(dest/"board_live.inc", ("            life->handover=TAKEN;", """            life->handover=TAKEN;
            vm_counts("taken");"""))
    # Follow the real Download path to its last syscall, intercept only there.
    edit(dest/"board_guard.inc", ("""    reboot(RB_POWER_OFF);
    _exit(74);
#else
#include "download.inc"
#endif""", """    if (strcmp(vm_mode,"before")) vm_counts("end");
#endif
#include "download.inc" """.rstrip()))
    edit(dest/"download.inc", ('syscall(SYS_reboot,', 'vm_reboot(SYS_reboot,'))
    if armed_finish:
        from armed_finish import faults
        faults(dest, edit)


def build(dest, seconds=300):
    require(seconds==300 or (ARMED_FINISH and seconds==60), "VM service duration")
    info, ram = prepare(dest, virtual=True)
    modules(dest)
    instrument(dest, ARMED_FINISH)
    cmd = compile_init(dest, seconds, ["-DSTATION_VM","-DBACKUP_VM","-DCANARY_H0_VM"])
    for name, file in (("init","init"), ("reg.ko","g0q_wdt_lifecycle.ko"), ("driver.ko","gunyah_wdt.ko")):
        ram[name]=((dest/file).read_bytes(), *ram[name][1:])
    shutil.copytree(DONORS[True][0]/"keys",dest/"keys")
    (dest/"init.cpio.gz").write_bytes(sk.archive(ram))
    shutil.copyfile(KERNEL/"arch/arm64/boot/Image",dest/"Image")
    require(sha(dest/"Image")==IMAGE, "kernel mismatch")
    harness = BOARD/"qualification/real02/station_lab.py"
    require(sha(harness)=="fcc7dc70f7ea5628da368c12f00b83ede935b49c70f6e3c95c6de06b00c20949",
            "different station harness")
    shutil.copyfile(harness,dest/"station_lab.py")
    publish(dest/"build-sk02.json", dict(vm=True, credentials="PUBLIC_VM", duration=seconds, armed_finish=ARMED_FINISH,
            donor=DONORS[True][1], kernel=IMAGE, archive=sha(dest/"init.cpio.gz"), command=cmd,
            sources=[pin(p) for p in (HERE/"early_build.py", HERE/"early_wdt.inc", HERE/"fixture.py",
                        HERE/"observe.inc", DRIVER, WDT/"g0q_wdt_lifecycle.c", WDT/"g0q_gunyah_wdt_reg.c",
                        WDT/"model_smc.h", HERE/"armed_finish.py", harness)], authority=False, device_actions=0))


if __name__=="__main__":
    os.umask(0o077)
    build(OUT/sys.argv[1], int(sys.argv[2]) if len(sys.argv)==3 else 300)
