// SPDX-License-Identifier: GPL-2.0-only
/* Publish the next stage while still outside it. No lock spans an ACK,
 * an MMIO operation, a sleep, or a call into the guardian.
 * Two receipts release a stage: the SSH reader (UID 1000) and the ACM
 * witness (root, after its non-blocking write was fully accepted). A missing
 * receipt times out, stops all later stages and never blocks the return. */
static DECLARE_COMPLETION(start);
static atomic_t armed = ATOMIC_INIT(0);
static DECLARE_WAIT_QUEUE_HEAD(receipts);
static DEFINE_MUTEX(line_lock);
static unsigned int serial, received, acm_seen;
static char progress[80];
static bool abandoned;
extern int y5_isolate(void);

static ssize_t step_show(struct kobject *k, struct kobj_attribute *a, char *buf)
{
    int n;
    mutex_lock(&line_lock);
    n=sysfs_emit(buf,"%s",progress);
    mutex_unlock(&line_lock);
    return n;
}

static ssize_t step_store(struct kobject *k, struct kobj_attribute *a,
                          const char *buf, size_t n)
{
    char want[12];
    int len, rc=-EPERM;
    if (!uid_eq(current_euid(),KUIDT_INIT(1000))) return -EPERM;
    mutex_lock(&line_lock);
    len=scnprintf(want,sizeof(want),"%u",serial);
    if (!abandoned && serial && received+1==serial && n==len && !memcmp(buf,want,n)) {
        WRITE_ONCE(received,serial);
        rc=n;
    }
    mutex_unlock(&line_lock);
    if (rc>0) wake_up(&receipts);
    return rc;
}

static ssize_t acm_store(struct kobject *k, struct kobj_attribute *a,
                         const char *buf, size_t n)
{
    char want[12];
    int len, rc=-EPERM;
    if (!uid_eq(current_euid(),GLOBAL_ROOT_UID) || inject("no-acm")) return -EPERM;
    mutex_lock(&line_lock);
    len=scnprintf(want,sizeof(want),"%u",serial);
    if (!abandoned && serial && acm_seen+1==serial && n==len && !memcmp(buf,want,n)) {
        WRITE_ONCE(acm_seen,serial);
        rc=n;
    }
    mutex_unlock(&line_lock);
    if (rc>0) wake_up(&receipts);
    return rc;
}

static struct kobj_attribute acm_attr = __ATTR(y2q_acm,0200,NULL,acm_store);
static struct kobj_attribute step_attr = __ATTR(y2q_step,0644,step_show,step_store);
int y5_stage(const char *name);
int y5_stage(const char *name)
{
    unsigned int id;
    bool done=!strcmp(name,"done");
    bool manual=!FIXTURE || inject("manual") || inject("no-ack") || inject("no-acm");

    mutex_lock(&line_lock);
    if (abandoned || received!=serial || acm_seen!=serial || serial>=64) {
        mutex_unlock(&line_lock);
        return -ECANCELED;
    }
    id=++serial;
    scnprintf(progress,sizeof(progress),"U5 %u %s\n",id,name);
    if (!manual) {
        WRITE_ONCE(received,id);
        WRITE_ONCE(acm_seen,id);
    }
    mutex_unlock(&line_lock);
    pr_info("Y5_NEXT %u %s\n",id,name);
    if (!wait_event_timeout(receipts, READ_ONCE(received)==id && READ_ONCE(acm_seen)==id, msecs_to_jiffies(4500))) {
        mutex_lock(&line_lock);
        abandoned=true;
        mutex_unlock(&line_lock);
        y2q_ufs_note("unconfirmed=%s\n",name);
        return -ETIMEDOUT;
    }
    if (done) return 0;
    msleep(100);
    if (!y2q_permit()) return -ETIME;
    return id==1 ? 0 : y5_isolate();
}

static ssize_t request_store(struct kobject *k,struct kobj_attribute *attr,
                             const char *buf,size_t n)
{
    int rc;
    if (!uid_eq(current_euid(),KUIDT_INIT(1000)) || n!=4 || memcmp(buf,"arm5",4) ||
        !y2q_permit() || atomic_cmpxchg(&armed,0,1))
        return -EPERM;
    rc=y5_stage("armed");
    if (rc) return rc;
    complete(&start);
    return n;
}
static struct kobj_attribute request = __ATTR(y2q_read_once,0200,NULL,request_store);

static int __init request_init(void)
{
    int rc;
    if (!of_machine_is_compatible("samsung,y2q")) return -EINVAL;
    rc=sysfs_create_file(kernel_kobj,&step_attr.attr);
    if (rc) return rc;
    rc=sysfs_file_change_owner(kernel_kobj,"y2q_step",KUIDT_INIT(1000),KGIDT_INIT(1000));
    if (rc) return rc;
    rc=sysfs_create_file(kernel_kobj,&acm_attr.attr);
    if (rc) return rc;
    rc=sysfs_create_file(kernel_kobj,&request.attr);
    if (rc) return rc;
    return sysfs_file_change_owner(kernel_kobj,"y2q_read_once",KUIDT_INIT(1000),KGIDT_INIT(1000));
}
late_initcall(request_init);
