/* SPDX-License-Identifier: GPL-2.0-only
 * UNSEALED. Called by an immutable RAM owner only after external authorization
 * and durable consumption. Neither this object nor the window is in S1.
 * Caller supplies the hba handoff fds, immutable private GPT, UUID, map
 * commitment, directory inode, and nonce. No new pin is inferred from disk.
 */
#define _GNU_SOURCE
#include "../l2/mount.inc"
#include <linux/openat2.h>
#include <sys/syscall.h>
#include "../../../native-init/s22plus_fyg8_max77705_result_parser.inc.c"
struct ro_result { uint64_t lib; };
#include "census.inc"

struct s2_receipt {
    uint8_t map[32];
    uint64_t lib;
};

/* The cold boot must use the clean post-release map supplied independently
 * by the owner. Its module must have no write path. */
int s2_stage(enum l2_mode mode, int disk, int part, struct l2_plan *plan,
             const struct s2_receipt *prior, struct s2_receipt *post)
{
    uint8_t digest[32];
    if (!prior || !post || !plan || !prior->lib ||
        (mode!=L2_CREATE && mode!=L2_VERIFY) ||
        (mode==L2_CREATE)!=!!plan->window ||
        !memcmp(plan->nonce,(uint8_t[64]){0},64) ||
        !l2_identity(disk,part,plan)) return ESTALE;
    if (census_map(part,plan,digest) || memcmp(prior->map,digest,32)) return EUCLEAN;
    plan->lib_ino=prior->lib;
    int rc=l2_run(mode,disk,part,plan);
    if (rc) return rc;
    if (!l2_identity(disk,part,plan) || census_map(part,plan,digest) ||
        (mode==L2_VERIFY && memcmp(prior->map,digest,32))) return EUCLEAN;
    memcpy(post->map,digest,32);
    post->lib=prior->lib;
    return 0;
}
