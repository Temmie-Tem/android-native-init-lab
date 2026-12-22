/* SPDX-License-Identifier: GPL-2.0-only
 * Additional restrictions for the data path, after fixed discovery.
 * Include the existing g0q_ufs_gate.h policy first. Caller serializes
 * admission through submission, owner loss and close with one lock.
 */
struct l2_gate {
    unsigned long long until;
    unsigned int blocks, flushes;
    int spent;
};
enum l2_direction { L2_NONE, L2_IN, L2_OUT };

static int l2_open(struct l2_gate *g, unsigned long long now, unsigned long long until)
{
    if (g->spent) return 0;
    g->spent = 1;
    /* Require a fresh budget for RW mount, nonce and teardown. */
    if (until <= now || until-now < 45000000000ULL || until-now > 60000000000ULL ||
        g->blocks || g->flushes) return 0;
    g->until = until;
    return 1;
}

/* Under the submission lock, before file creation. Keep the full hard
 * limits available for commit, checkpoint and release even on refusal. */
static int l2_nonce_room(const struct l2_gate *g, unsigned long long now)
{
    return now < g->until && g->until-now >= 30000000000ULL &&
           g->blocks <= 8192 && g->flushes <= 8192;
}

static int l2_admit(struct l2_gate *g, unsigned long long now, int owner,
                    unsigned long long lun, const unsigned char *cmd, unsigned int len,
                    enum l2_direction dir, unsigned long long bytes)
{
    if (lun || !cmd || (len != 10 && len != 16)) return 0;
    int live = owner && now < g->until;
    if (cmd[0] == (len == 10 ? 0x35 : 0x91)) {
        if (!live || dir != L2_NONE || bytes || g->flushes >= 16384) return 0;
        for (unsigned i = 1; i < len; i++) if (cmd[i]) return 0;
        g->flushes++;
        return 1;
    }
    int write = cmd[0] == (len == 10 ? 0x2a : 0x8a);
    if ((write ? dir != L2_OUT : dir != L2_IN || cmd[0] != (len == 10 ? 0x28 : 0x88)) ||
        (cmd[1] & ~8) || cmd[len-1] || cmd[len == 10 ? 6 : 14]) return 0;

    /* Apply the original, overflow-safe ML069 extent check to reads too. */
    unsigned char range[16];
    memcpy(range, cmd, len);
    range[0] = len == 10 ? 0x2a : 0x8a;
    unsigned long long count = g0q_gate_write_blocks(range);
    if (bytes != count*4096 || !g0q_gate_native_write(range, len, 0)) return 0;
    if (write) {
        if (!live || g->blocks >= 16384U || count > 16384U-g->blocks) return 0;
        g->blocks += count;
    }
    return 1;
}
