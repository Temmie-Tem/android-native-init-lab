#include "keys.inc"
static int s7_keys(int p)
{
    fresh_pair=0;
    return read_operators(p,0);
}
static int s7_enroll(int p)
{
    if (!s7_admit() || vacant(p,S6_KEYS)) return problem("seed_allowed",0,1);
    fresh_pair=1;
    int rc=read_operators(p,0);
    fresh_pair=0;
    return rc?rc:save_operators(p);
}
