"""Only the 72 h STATION_VM exercise. Advance to events, keep the signed wire."""
import inspect
import time
import json

# The original short timer, initial health, thermal paths and promotion
# run on real BOOTTIME. After promotion each 200 ms poll still runs. The
# clock pauses for scheduled PC input and never issues its own contact.
CLOCK = r"""
#ifndef STATION_VM
#error virtual time cannot be used on a handset
#endif
static int model_gauge;
static uint64_t virtual_ms(void)
{
    uint64_t base=life->epoch;
    return base ? base+life->elapsed : now_ms();
}
static int virtual_sleep(clockid_t id, int flags, const struct timespec *ts, struct timespec *rem)
{
    uint64_t t=ts->tv_sec*1000+ts->tv_nsec/1000000;
    while (model_gauge && !life->epoch && t>now_ms()+1000) usleep(5000);
    uint64_t base=life->epoch;
    if (!base || t<base) return clock_nanosleep(id,flags,ts,rem);
    if (model_gauge) {
        while (virtual_ms()<t && !life->returning) usleep(250);
        return 0;
    }
    static uint64_t next=5000;
    if (t<virtual_ms()) return EINVAL;
    life->elapsed=t-base;
    if (t-base>=next && next<=SOAK_DURATION*1000ULL+5000) {
        unsigned due=(next-5000)/1000;
        dprintf(2,"VM_SLOT %u\n",due);
        uint64_t until=now_ms()+12000;
        while (life->lan<base+next || (!(due%300) && life->usb<base+next)) {
            if (now_ms()>=until || life->returning || life->failed || life->stopped)
                return ETIMEDOUT;
            usleep(1000);
        }
        next+=60000;
    }
    if (t-base>=SOAK_DURATION*1000ULL+5000) usleep(10000);
    return 0;
}
#define now_ms virtual_ms
#define clock_nanosleep virtual_sleep
"""


def model(root):
    from images import edit
    edit(root, "route.inc", ("static void shutdown_note(", "static uint64_t virtual_ms(void);\nstatic void shutdown_note("),
         ("apt_w64(packet+64,now_ms());", "apt_w64(packet+64,virtual_ms());"))
    edit(root, "board_guard.inc", ("struct life {", "struct life {\n    _Atomic uint64_t elapsed;"),
         ("static struct life *life;", "static struct life *life;\n"+CLOCK))
    edit(root, "board_live.inc", ("helper(parent); gauge();", "helper(parent); model_gauge=1; gauge();"),
         ("    if (generation!=previous) {", """    /* Same VM address tuple. Model one renewal per logical hour. */
    if (life->epoch) {
        unsigned renew=life->elapsed/3600000;
        issued+=renew*3600;
        seconds=7200;
        generation=1+renew;
    } else seconds=7200;
    if (generation!=previous) {"""),
         ("|| issued>t/1000 ||\n        t/1000>=issued+seconds ||", "|| issued>t/1000 ||"),
         ("    if (generation!=previous) {", """    if (t/1000>=issued+seconds) return 0;
    if (generation!=previous) {"""),
         ("snapshot(&m,now,&row);", """snapshot(&m,now,&row);
            row.boot_ms=now;
            row.uptime_s=now/1000;"""))


def observe(io, seconds, console):
    """Keep actual trace timestamps. Replay on a separate, explicit model timeline."""
    import probe
    io.wait_until(0,b"VM_USB_READY")
    probe.check(io.exchange("A",0), "VM start")
    io.wait_until(0,b"VM_STATION_READY")
    epoch = probe.clock()
    io.log(epoch=epoch)
    misses = dict(H=0,S=0,U=0)
    with console.open("rb") as log:
        for due in range(0, seconds+1, 60):
            until = time.monotonic()+30
            buf = b""
            while f"VM_SLOT {due}\n".encode() not in buf:
                io.watch()
                probe.check(time.monotonic() < until, "model clock stalled")
                buf += log.read().replace(b"\r",b"")
                if b"VM_SLOT" not in buf:
                    time.sleep(.005)
            *_, transient, stop = probe.observe_slot(io,due)
            if any(transient.values()):
                io.log(due=due,transient=transient)
                for key,count in transient.items():
                    misses[key]+=count
            probe.check(not stop, "model station loss")
    io.log(finished=seconds,transient=misses)
    return dict(samples=len(io.ring.rows))


def timeline(trace):
    events = [json.loads(line) for line in trace.read_bytes().splitlines()]
    epoch = offset = 0
    last = None
    for e in events:
        if "epoch" in e:
            epoch = e["epoch"]
        if e.get("start")=="H" and e["due"] != last:
            last = e["due"]
            offset = epoch+(last+5)*10**9-e["ns"]
        e["wall_ns"] = e["ns"]
        e["ns"] += offset
    return events


def shutdown(sta, value, folder, bound, station):
    """Apply lean's duration-specific bounds to a virtual boot as well.

    Its original virtual branch is fixed to 12 h and 8700 kicks. Preserve
    virtual identity, MAC and permit checks, and retain the original file.
    """
    from images import only
    code = only(inspect.getsource(sta.verify_shutdown), "    if virtual:",
                "    if virtual and window is None:")
    env = dict(vars(sta))
    exec(compile(code, "<VM duration bounds>", "exec"), env)
    return env["verify_shutdown"](value,folder,bound,station,virtual=True,window=value)
