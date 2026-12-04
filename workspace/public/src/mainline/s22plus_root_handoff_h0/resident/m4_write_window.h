/* SPDX-License-Identifier: GPL-2.0-only */
/* Called with the UFS gate lock held. BOOTTIME is sampled under that lock. */
#ifndef S22PLUS_M4_WRITE_WINDOW_H
#define S22PLUS_M4_WRITE_WINDOW_H

struct m4_write_window {
	bool spent;
	u64 until_ns;
	u32 writes;
	u64 blocks;
};

static bool m4_open_once(struct m4_write_window *w, u64 now_ns, u64 until_ns)
{
	if (w->spent)
		return false;
	w->spent = true;
	if (until_ns <= now_ns || until_ns - now_ns > 60000000000ULL)
		return false;
	w->until_ns = until_ns;
	return true;
}

static void m4_close_window(struct m4_write_window *w)
{
	w->spent = true;
	w->until_ns = 0;
}

static bool m4_count_write(struct m4_write_window *w, u64 now_ns,
			   const unsigned char *cdb, unsigned int len, unsigned char lun)
{
	if (now_ns >= w->until_ns || !len || !g0q_gate_native_write(cdb, len, lun))
		return false;
	w->writes++;
	w->blocks += g0q_gate_write_blocks(cdb);
	return true;
}
#endif
