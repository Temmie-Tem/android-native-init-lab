// SPDX-License-Identifier: GPL-2.0-only
/* Test the guest's classifier, including legal non-selected PM_MAX,
 * aggregation held high by another consumer and zero successful wakes. */
#define main guest_main
#include "../study.c"
#undef main
#include <assert.h>

int main(void)
{
    struct row left={.bw=100,.rssi=95,.ag_ddr=2188000,.ag_llcc=7455375};
    left.a.pm=left.b.pm=2;
    left.a.xo=left.b.xo=1;
    left.b.polls=950;
    struct row right=left, test=left;
    test.a.active=test.b.active=WIFI;
    test.a.pm=test.b.pm=0;
    assert(confirmed(WIFI,&test,&left,&right));
    test.b.pm=2;
    assert(!confirmed(WIFI,&test,&left,&right));
    test.b.pm=0;
    right.drops=1;
    assert(!confirmed(WIFI,&test,&left,&right));
    right.drops=0;
    right.a.pm=right.b.pm=left.a.pm=left.b.pm=0;
    test.a.pm=test.b.pm=2;
    assert(confirmed(WIFI,&test,&left,&right));
    right.a.pm=right.b.pm=left.a.pm=left.b.pm=1;
    assert(!confirmed(WIFI,&test,&left,&right));

    test.a.active=test.b.active=FABRIC;
    test.a.trim=test.b.trim=1;
    test.b.hits=850;
    test.ag_ddr=1804000;
    test.ag_llcc=2399141;
    assert(confirmed(FABRIC,&test,&left,&right));
    test.ag_llcc=right.ag_llcc;
    assert(!confirmed(FABRIC,&test,&left,&right));
    test.ag_llcc=2399141;
    test.b.hits=0;
    assert(!confirmed(FABRIC,&test,&left,&right));
    test.b.hits=850;
    right.b.bcm=1;
    assert(!confirmed(FABRIC,&test,&left,&right));

    test=right=left;
    test.a.active=test.b.active=XO;
    test.a.xo=test.b.xo=0;
    assert(confirmed(XO,&test,&left,&right));
    test.b.xo=1;
    assert(!confirmed(XO,&test,&left,&right));
    test.b.xo=0;
    right.b.xo=-EIO;
    assert(!confirmed(XO,&test,&left,&right));

    test=right=left;
    test.a.active=test.b.active=CPU1;
    test.a.cpu=test.b.cpu=1;
    test.b.entries=1;
    test.b.usec=20000;
    assert(!confirmed(CPU1,&test,&left,&right));
    right.wake=true;
    assert(confirmed(CPU1,&test,&left,&right));
    test.b.entries=0;
    assert(!confirmed(CPU1,&test,&left,&right));
    test.b.entries=1;
    right.b.entries=1;
    assert(!confirmed(CPU1,&test,&left,&right));
    puts("Four readbacks, both Wi-Fi directions and eleven inconclusive controls passed");
}
