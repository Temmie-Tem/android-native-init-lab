// SPDX-License-Identifier: GPL-2.0-only
/* QEMU only. Perturb the owned response after real completion, never the
 * wire request, never the QEMU backend. The retry and item-skip cases change
 * the number of doorbells on purpose. Delay cases wait after the doorbell. */
static unsigned int m_reads, m_caps, m_turs, m_delays;

static void m_sense(u8 *r, u8 code, u8 key, u8 asc, u8 ascq)
{
    u8 *s = r+34;

    put_unaligned_be16(20,r+10);
    put_unaligned_be16(18,r+32);
    memset(s,0,18);
    s[0] = code;
    s[2] = key;
    s[7] = 10;
    s[12] = asc;
    s[13] = ascq;
}

/* CHECK CONDITION, nothing transferred. */
static void m_check(u8 *r, unsigned int bytes, u8 key, u8 asc, u8 ascq)
{
    m_sense(r,0x70,key,asc,ascq);
    r[6] = 1;
    r[7] = 2;
    r[1] = bytes ? 0x20 : 0;
    put_unaligned_be32(bytes,r+12);
}

static void m_hpb(u8 *r, u8 active, u8 inactive)
{
    u8 *s = r+34;

    m_sense(r,0x80,0,0,0);
    s[1] = 0x10;
    s[2] = 1;
    s[4] = active;
    s[5] = inactive;
    s[6] = 0x12;
    s[7] = 0x34;
}

/* Descriptors as an HPB Samsung UFS 3.0 part reports them (checked against
 * the vendor driver's offsets): unit descriptor 45 bytes with bLUEnable 2 on
 * the HPB unit, region fields at 0x23, a 32-byte vendor health area. The
 * identity bytes (index, block size, block count) stay what the model has. */
static void m_resize(u8 *r, unsigned int n)
{
    u8 *p = r+32;
    unsigned int old = p[0];

    if (old < n) memset(p+old,0,n-old);
    p[0] = n;
    put_unaligned_be16(n,r+10);
    put_unaligned_be16(n,r+18);
}

static void m_desc(u8 *r, const u8 *u)
{
    u8 idn = u[13], lu = u[14], *p = r+32;
    bool real = inject("real");

    if (idn == 2 && (real || inject("depth-zero"))) {
        m_resize(r,45);
        p[3] = lu ? 1 : 2;
        p[6] = 0;
        p[8] = 0;
        p[9] = 3;
        put_unaligned_be16(1200,p+0x23);
        put_unaligned_be16(0,p+0x25);
        put_unaligned_be16(lu ? 0 : 64,p+0x27);
    }
    if (idn == 0 && (real || inject("depth-zero"))) {
        m_resize(r,89);
        p[6] = real ? 6 : 4;
        p[33] = real ? 32 : 0;
        p[10] = 1;
        p[12] = 1;
    }
    if (idn == 9 && real) {
        m_resize(r,45);
        p[2] = 1;
        p[3] = 2;
        p[4] = 1;
        for (int i = 5; i < 37; i++) p[i] = 0x40+i;
    }
    if (idn == 2 && lu == 3 && inject("unit-off")) {
        p[3] = 0;
        memset(p+11,0,8);
    }
    if (idn == 2 && lu == 1 && inject("unit-bs")) p[10] = 9;
    if (idn == 2 && lu == 2 && inject("unit-short")) m_resize(r,17), p[0] = 17;
    if (idn == 9 && inject("desc-refused")) r[6] = 0xf6;
}

static void model_reply(u8 *r, const u8 *u, unsigned int bytes, u8 *data)
{
    unsigned int rd = 0, cp = 0, tu = 0;
    u8 *s = r+34;

    /* An event alert rides on any response, including NOP and Query. */
    if ((u[0] == 0 || u[0] == 0x16) && inject("event-alert")) r[9] = 1;
    if (u[0] == 0x16 && u[12] == 1) m_desc(r,u);
    if (u[0] != 1) return;
    if (u[16] == 0x28) rd = ++m_reads;
    else if (u[16] == 0x9e) cp = ++m_caps;
    else if (u[16] == 0x00) tu = ++m_turs;
    if (r[7]) return;
    (void)tu;
    if (inject("sense-none") && rd == 1) m_sense(r,0x70,0,0,0);
    else if (inject("recovered") && rd == 2) m_sense(r,0xf0,1,0x17,1);
    else if (inject("hpb-note") && rd == 3) m_hpb(r,1,0);
    else if (inject("event-alert")) {
        if (cp == 1 || rd == 1) r[9] = 1;
        if (rd == 1) m_sense(r,0x70,1,0x0b,1);
    } else if (inject("devinfo-bits")) {
        if (cp == 1) r[9] = 0x80;
        if (rd == 1) r[9] = 0xfe;
    } else if (inject("desc-sense")) {
        if (cp == 1) {
            put_unaligned_be16(10,r+10);
            put_unaligned_be16(8,r+32);
            memset(s,0,8);
            s[0] = 0x72;
            s[1] = 1;
            s[2] = 0x5d;
        } else if (cp == 2) {
            /* With one sense-key-specific descriptor, six bytes of data. */
            put_unaligned_be16(18,r+10);
            put_unaligned_be16(16,r+32);
            memset(s,0,16);
            s[0] = 0x72;
            s[7] = 8;
            s[8] = 2;
            s[9] = 6;
        }
    } else if (inject("ua-cap") && cp == 1) m_check(r,32,6,0x29,0);
    else if (inject("ua-read") && rd == 1) m_check(r,4096,6,0x2a,1);
#ifdef Y8_PROBE
    else if (inject("ua-live") && rd == 33) m_check(r,4096,6,0x29,0);
    else if (inject("hpb-bad") && rd == 34) m_hpb(r,3,0);
#else
    else if (inject("ua-live") && rd == 2) m_check(r,4096,6,0x29,0);
    else if (inject("hpb-bad") && rd == 3) m_hpb(r,3,0);
#endif
    else if (inject("ua-exhaust") && rd >= 1 && rd <= 3) m_check(r,4096,6,0x29,0);
    else if (inject("malformed") && rd == 1) { m_sense(r,0x70,0,0,0); s[7] = 11; }
    else if (inject("trunc-sense") && rd == 1) {
        m_sense(r,0x70,0,0,0);
        put_unaligned_be16(16,r+32);
    }
    else if (inject("cc-nosense") && rd == 1) {
        put_unaligned_be16(0,r+10);
        r[6] = 1;
        r[7] = 2;
    } else if (inject("medium") && rd == 1) m_sense(r,0x70,3,0x11,0);
    else if (inject("medium-cc") && rd == 1) m_check(r,4096,3,0x11,0);
    else if (inject("status-busy") && rd == 1) {
        put_unaligned_be16(0,r+10);
        r[7] = 8;
        r[1] = 0x20;
        put_unaligned_be32(bytes,r+12);
    } else if (inject("deferred") && rd == 1) m_sense(r,0x71,3,0x11,0);
    else if (inject("recov-bad-data") && rd == 1) {
        m_sense(r,0xf0,1,0x17,1);
        data[100] ^= 1;
    }
}

static void model_delay(const u8 *u)
{
    if (u[0] == 1 && u[16] == 0x28 && ++m_delays == 1) {
        if (inject("slow")) msleep(300);
        if (inject("late")) msleep(1100);
    }
}
