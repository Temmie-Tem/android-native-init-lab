// SPDX-License-Identifier: GPL-2.0-only
/* Bounded reply record, one writer at a time (the probe, then in U7 the
 * bound queue thread). The kernel never prints sense, status or disk bytes
 * per reply on the benchmark console. Only the first sense bytes (no region
 * numbers) are kept; an unrecognized shape keeps all of its sense bytes. */
#include <linux/sizes.h>
#include <linux/sysfs.h>
#include <linux/vmalloc.h>
#include <linux/kobject.h>
#include "reply.inc"

static char *replies;
static unsigned int reply_used, reply_count;

static ssize_t y2q_replies_read(struct file *file, struct kobject *k,
        const struct bin_attribute *a, char *buf, loff_t off, size_t count)
{
    unsigned int end = smp_load_acquire(&reply_used);
    if (off < 0) return -EINVAL;
    if (off >= end) return 0;
    count = min_t(size_t,count,end-off);
    memcpy(buf,replies+off,count);
    return count;
}
static const BIN_ATTR_RO(y2q_replies,0);

static int reply_log_init(void)
{
    if (replies) return 0;
    replies = vzalloc(SZ_512K);
    if (!replies) return -ENOMEM;
    return sysfs_create_bin_file(kernel_kobj,&bin_attr_y2q_replies);
}

/* kind: step or operation number. All 512 response bytes are poisoned 0xff
 * before issue, so unset fields read as ff. */
static void reply_log(const u8 *r, const struct reply_info *a, u8 ocs,
                      unsigned int kind, int rc, s64 us)
{
    char line[256];
    const u8 *s = r+34;
    unsigned int n = get_unaligned_be16(r+10), used = reply_used;
    bool plain = a->code == 0xff && !r[9] && !rc && !r[6] && !r[7] && !ocs;
    int len;

    reply_count++;
    /* Keep the first 256, and every reply that is not plain GOOD, in full. */
    if (reply_count > 256 && plain) return;
    len = scnprintf(line,sizeof(line),
        "reply=%u kind=%u lu=%u tag=%u ocs=%x rsp=%02x status=%02x n=%u code=%02x key=%02x asc=%02x ascq=%02x d9=%02x ee=%u hpb=%u rc=%d us=%lld",
        reply_count,kind,r[2],r[3],ocs,r[6],r[7],n,a->code,a->key,a->asc,a->ascq,
        r[9],r[9]&1,a->hpb,rc,us);
    if (n > 2 && n <= 20 && a->code != 0xff) {
        unsigned int m = rc == -EPROTO && !a->hpb ? min(n-2,18U) : min(n-2,6U);
        len += scnprintf(line+len,sizeof(line)-len," raw=");
        for (unsigned int i = 0; i < m; i++)
            len += scnprintf(line+len,sizeof(line)-len,"%02x",s[i]);
    }
    len += scnprintf(line+len,sizeof(line)-len,"\n");
    if (len <= SZ_512K-used) {
        memcpy(replies+used,line,len);
        smp_store_release(&reply_used,used+len);
    } else {
        pr_info("reply buffer full\n");
    }
#if FIXTURE
    if (reply_count <= 80 || !plain)
        pr_info("model %s",line);
#endif
}

#if FIXTURE
#include "reply_model.inc"
#endif
