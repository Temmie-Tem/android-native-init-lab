/* Same pure policy as the mock LU. Exercise malformed CDBs not issued by ext4. */
#include <assert.h>
#include <stdint.h>
#include <string.h>
#include "../../../mainline/s22plus_ufs_upstream_h0/g0q_ufs_gate.h"
#include "gate.h"
#ifdef L2_GATE_VM
#include <fcntl.h>
#include <sys/reboot.h>
#include <unistd.h>
#endif

static void check(unsigned len)
{
    unsigned char c[16] = {0};
    unsigned char write = len == 10 ? 0x2a : 0x8a;
    unsigned char sync = len == 10 ? 0x35 : 0x91;
    struct l2_gate g = {0};
    const uint64_t end = 60000000001ULL;
    assert(l2_open(&g, 1, end));
    assert(!l2_open(&g, 1, end));
    struct l2_gate edge = g;
    edge.blocks = edge.flushes = 8192;
    assert(l2_nonce_room(&edge, end-30000000000ULL));
    assert(!l2_nonce_room(&edge, end-29999999999ULL));
    assert(!l2_nonce_room(&edge, end+1));
    edge.blocks++;
    assert(!l2_nonce_room(&edge, 1));
    edge.blocks--;
    edge.flushes++;
    assert(!l2_nonce_room(&edge, 1));
    for (unsigned i = 0; i < 4; i++)
        c[(len == 10 ? 5 : 9)-i] = G0Q_GATE_NATIVE_LAST >> (8*i);
    unsigned count = len == 10 ? 8 : 13;
    c[count] = 1;
    for (unsigned op = 0; op < 256; op++) {
        c[0] = op;
        assert(l2_admit(&g, 2, 1, 0, c, len, L2_OUT, 4096) == (op == write));
        assert(l2_admit(&g, 2, 1, 0, c, len, L2_IN, 4096) == (op == write-2U));
    }
    c[0] = write;
    /* Both serializations of close versus an already prepared request. */
    struct l2_gate closed = g;
    closed.until = 0;
    assert(!l2_admit(&closed, 2, 1, 0, c, len, L2_OUT, 4096));
    assert(!l2_open(&closed, 2, end));
    for (unsigned n = 0; n <= 17; n++)
        if (n != len) assert(!l2_admit(&g, 2, 1, 0, c, n, L2_OUT, 4096));
    assert(!l2_admit(&g, 2, 1, 256, c, len, L2_OUT, 4096));
    assert(!l2_admit(&g, 2, 0, 0, c, len, L2_OUT, 4096));
    assert(!l2_admit(&g, 2, 1, 0, c, len, L2_OUT, 4095));
    assert(!l2_admit(&g, end, 1, 0, c, len, L2_OUT, 4096));
    c[count] = 0;
    assert(!l2_admit(&g, 2, 1, 0, c, len, L2_OUT, 0));
    c[count] = 2;
    assert(!l2_admit(&g, 2, 1, 0, c, len, L2_OUT, 8192));
    c[0] -= 2;
    assert(!l2_admit(&g, 2, 1, 0, c, len, L2_IN, 8192));
    c[0] = write;
    memset(c+2, 255, len == 10 ? 4 : 8);
    assert(!l2_admit(&g, 2, 1, 0, c, len, L2_OUT, 8192));
    assert(g.blocks == 1);
    memset(c, 0, sizeof(c));
    c[0] = sync;
    assert(!l2_admit(&g, 2, 1, 0, c, len, L2_NONE, 1));
    assert(!l2_admit(&g, 2, 1, 1, c, len, L2_NONE, 0));
    assert(l2_admit(&g, end-1, 1, 0, c, len, L2_NONE, 0));
    assert(!l2_admit(&g, end, 1, 0, c, len, L2_NONE, 0));
    c[0] = write;
    for (unsigned i = 0; i < 4; i++)
        c[(len == 10 ? 5 : 9)-i] = G0Q_GATE_NATIVE_FIRST >> (8*i);
    c[count] = 1;
    g.blocks = 16383;
    assert(l2_admit(&g, end-1, 1, 0, c, len, L2_OUT, 4096));
    assert(!l2_admit(&g, end-1, 1, 0, c, len, L2_OUT, 4096));
    g.blocks = 16385; /* injected debit must never wrap remaining capacity */
    assert(!l2_admit(&g, end-1, 1, 0, c, len, L2_OUT, 4096));
    g.until = 0;
    assert(!l2_open(&g, 3, end));
}

int main(void)
{
    struct l2_gate invalid = {0};
    assert(!l2_open(&invalid, 1, 60000000002ULL));
    assert(!l2_open(&invalid, 2, 3));
    struct l2_gate short_window = {0};
    assert(!l2_open(&short_window, 1, 44000000001ULL));
    check(10);
    check(16);
#ifdef L2_GATE_VM
    assert(getpid() == 1);
    int tty = open("/dev/ttyAMA0", O_WRONLY);
    assert(tty >= 0 && write(tty, "L2 POLICY\n", 10) == 10);
    reboot(RB_POWER_OFF);
#endif
}
