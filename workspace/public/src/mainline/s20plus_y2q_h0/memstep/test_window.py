"""Execute the release admission, loss and timer logic with a deterministic clock."""
from pathlib import Path
import subprocess
import tempfile

here = Path(__file__).resolve().parent
code = r"""
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <errno.h>
#include <assert.h>
#include <string.h>
#include <sys/types.h>
typedef uint32_t u32;
struct work_struct {};
struct kobject {};
struct kobj_attribute {};
static unsigned long jiffies = 100;
static int cooling, bw_result, uid = 1000, queued;
static bool good = true, paths_seen, y2q_top_l3;
static bool fresh(void){return good;}
#define HZ 100
#define READ_ONCE(x) (x)
#define WRITE_ONCE(x,y) ((x)=(y))
#define DEFINE_SPINLOCK(x) int x
#define DECLARE_DELAYED_WORK(x,y) int x
#define spin_lock(x) ((void)(x))
#define spin_unlock(x) ((void)(x))
#define smp_load_acquire(x) (*(x))
#define mod_delayed_work(a,b,c) ((void)(b),assert((c)==3000))
#define schedule_work(x) (queued++)
#define ktime_get_seconds() (jiffies/HZ)
#define time_after_eq(x,y) ((long)((x)-(y))>=0)
#define time_before(x,y) ((long)((x)-(y))<0)
#define pr_info printf
#define current_euid() uid
#define KUIDT_INIT(x) x
#define uid_eq(x,y) ((x)==(y))
"""
code += (here/"window.h").read_text().replace("#include <linux/cred.h>", "")
text = (here/"step.h").read_text()
code += text[text.index("static void cancel_step"):text.index("static struct kobj_attribute step_attr")]
code += r"""
#define ask(s) step_store(NULL,NULL,s,sizeof(s)-1)
int main(void){
    watch_step(40000,true);
    assert(ask("cpu\n")==-EAGAIN);
    paths_seen=true;
    assert(ask("l3\n")==-ERANGE);
    y2q_top_l3=true;
    assert(ask("cpu\n")==-ENODEV);
    caps_ok=true;
    assert(ask("opp\n")==-ENODATA);
    uid=0;
    assert(ask("cpu\n")==-EPERM);
    uid=1000;
    assert(ask("cpu\nmore")==-EINVAL && ask("cpu")==-EINVAL);
    assert(ask("cpu\n")==4);
    unlocked=true;
    assert(cpu_live() && ask("cpu\n")==-EBUSY && ask("ddr\n")==-EBUSY);
    good=false;
    assert(!cpu_live());
    good=true;
    watch_step(40000,false);
    assert(!cpu_live() && !wanted && queued==1);
    watch_step(57999,true);
    assert(ask("cpu\n")==4);
    unlocked=true;
    watch_step(58000,true);
    assert(!cpu_live() && !wanted && queued==2);
    cooling=1;
    watch_step(53000,true);
    assert(ask("cpu\n")==-EAGAIN);
    cooling=0;
    watch_step(53000,true);
    assert(ask("cpu\n")==4);
    unlocked=true;
    jiffies=until-1;
    expire_step(NULL);
    assert(cpu_live());
    jiffies++;
    assert(!cpu_live());
    expire_step(NULL);
    assert(!wanted && queued==3);
    bw_result=-EIO;
    assert(ask("ddr\n")==-EAGAIN);
    bw_result=0;
    jiffies=510*HZ;
    assert(ask("cpu\n")==-EAGAIN && ask("off\n")==4);
    puts("admission, expiry, stale, invalid, cooling and shutdown boundary passed");
}
"""
with tempfile.TemporaryDirectory() as temp:
    target = Path(temp)/"lease"
    subprocess.run(["cc","-std=c11","-Wall","-Werror","-x","c","-","-o",target],input=code,text=True,check=True)
    subprocess.run([target],check=True,timeout=5)
