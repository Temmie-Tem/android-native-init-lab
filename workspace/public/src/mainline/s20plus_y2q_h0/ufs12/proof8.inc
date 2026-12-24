// SPDX-License-Identifier: GPL-2.0-only
/* All media requests here go through the same composed-image gate as sd.
 * Never hand a digest or data page from a failed transfer to the next step. */
#include "uic8.inc"

static int y8_read(u32 lba, u32 bytes)
{
    u8 cdb[10] = {0x28};
    int rc;
    put_unaligned_be32(lba,cdb+2);
    put_unaligned_be16(bytes/4096,cdb+7);
    if (active || published) return y8_fail("proof_owner",active | published,0,0,-EBUSY);
    if (y8_pass) memset(slots[0].data,y8_pass == 1 ? 0x55 : 0xaa,bytes);
    rc = y7_ring(0,(struct y7_io){Y_READ,0,lba,bytes},cdb,sizeof(cdb));
    if (rc) return y8_fail("proof_submit",rc,0,0,rc);
    while ((rc = y7_finish(0)) == -EINPROGRESS) usleep_range(25,50);
    if (rc) return y8_fail("proof_reply",rc,0,0,rc);
    return 0;
}

static int y8_gpt(bool fast)
{
    u8 digest[32];
    int rc;
    if (fast) {
        rc = y8_stage("hs-identity");
        if (rc) return rc;
        rc = y7_once(Y_CAP,0);
        if (rc) return y8_fail("hs_capacity",rc,0,0,rc);
    }
    rc = y8_stage(fast ? "hs-gpt" : "slow-gpt");
    if (rc) return rc;
    /* U7 identity checked the slow primary header. Read it again at HS.
     * pins[] also covers both full array blocks and the protective MBR. */
    for (int i = fast ? 0 : 1; i < 4; i++) {
        rc = y8_read(lbas[i],4096);
        if (rc) return rc;
        sha256(slots[0].data,4096,digest);
        if ((!fast && inject("slow-gpt")) || (fast && inject("hs-gpt"))) digest[0] ^= 1;
#ifdef Y9
        if (y9_second && fast && inject("recover-gpt")) digest[0] ^= 1;
#endif
        if (memcmp(digest,pins[i],32))
            return y8_fail(fast ? "hs_gpt_match" : "slow_gpt_match",0,1,1,-ESTALE);
    }
    y2q_ufs_note("gpt=%s primary=match\n",fast ? "hs" : "slow");
    return 0;
}

static int y8_hash(unsigned int pass)
{
    static const char *const names[] = {"slow-hash","hs-hash1","hs-hash2"};
    static u8 reference[32];
    struct sha256_ctx ctx;
    ktime_t start;
    u8 digest[32];
    int rc = y8_stage(names[pass]);
    if (rc) return rc;
    y8_pass = pass;
    start = ktime_get();
    sha256_init(&ctx);
    for (u32 i = 0; i < 8; i++) {
        rc = y8_read(64+32*i,Y7_CHUNK);
        if (rc) return rc;
        if (i == 7 && ((pass == 1 && inject("hash1")) || (pass == 2 && inject("hash2"))))
            slots[0].data[4095] ^= 1;
        sha256_update(&ctx,slots[0].data,Y7_CHUNK);
    }
    sha256_final(&ctx,digest);
    if (!pass) memcpy(reference,digest,32);
    rc = memcmp(reference,digest,32);
    y2q_ufs_note("hash=%s bytes=%u us=%lld match=%d\n",names[pass],8*Y7_CHUNK,
                 ktime_us_delta(ktime_get(),start),!rc);
    pr_info("U8 hash=%s sha256=%*phN match=%d\n",names[pass],32,digest,!rc);
    return rc ? y8_fail(names[pass],0,1,1,-EILSEQ) : 0;
}

static int y8_qualify(void)
{
    int rc = y7_init_link();
    if (!rc) rc = y8_gpt(false);
    if (!rc) rc = y8_hash(0);
    if (!rc) rc = y8_counts("before");
    if (!rc) rc = y8_transition();
    if (!rc) rc = y8_counts("changed");
    if (!rc) rc = y8_gpt(true);
    if (!rc) rc = y8_hash(1);
    if (!rc) rc = y8_hash(2);
    if (rc) {
        bool stopped = false;
        y8_errors("stop");
        /* A fault never triggers HCE reset, further UIC, or DMA release.
         * Stop only an unambiguously owned idle transfer list. */
        if (!active && swap_base(&x,x.slot.list_dma) && readl(x.base+0x34) == 1 &&
            readl(x.base+0x60) == 1 && !readl(x.base+0x58) &&
            !readl(x.base+0x78) && !readl(x.base+0x80) && !readl(x.base+0x24)) {
            writel(0,x.base+0x60);
            stopped = !readl(x.base+0x60) && !readl(x.base+0x58) && !readl(x.base+0x78);
        }
        y2q_ufs_note("pm_sent=%u stopped=%u failure=%d\n",pm_sent,stopped,rc);
        pr_info("U8 pm_sent=%u stopped=%u failure=%d active=%x\n",pm_sent,stopped,rc,active);
    }
    return rc;
}

/* Post-job GETs belong to the sole completion owner too. */
static DECLARE_COMPLETION(y8_sampled);
static bool y8_requested;
static int y8_sample_rc;

static int y8_after_jobs(void)
{
    int rc = y8_stage("counters");
    if (rc) return rc;
    WRITE_ONCE(y8_requested,true);
    wake_up(&queued);
    if (!wait_for_completion_timeout(&y8_sampled,msecs_to_jiffies(3000)))
        return y8_fail("counter_wait_ms",3000,0,2999,-ETIMEDOUT);
    return y8_sample_rc;
}
