/* Build on the host against the exact same pure policy compiled into ufshcd. */
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include "g0q_ufs_gate.h"
typedef uint64_t u64;
typedef uint32_t u32;
#include "m4_write_window.h"

int main(void)
{
	const u64 edge = 60000000001ULL;
	struct m4_write_window w = {0}, invalid = {0}, cancelled = {0};
	unsigned char write10[10] = {0x2a};
	unsigned char write16[16] = {0x8a};
	const u64 last = G0Q_GATE_NATIVE_LAST;

	for (int i = 0; i < 4; i++)
		write10[2 + i] = G0Q_GATE_NATIVE_FIRST >> ((3 - i) * 8) & 255;
	for (int i = 0; i < 8; i++)
		write16[2 + i] = last >> ((7 - i) * 8) & 255;
	write10[8] = write16[13] = 1;
	assert(!m4_count_write(&w, 1, write10, sizeof(write10), 0));
	assert(m4_open_once(&w, 1, edge));
	assert(!m4_open_once(&w, 2, edge + 1));
	assert(!m4_count_write(&w, 2, write10, 9, 0));
	assert(!m4_count_write(&w, 2, write16, 16, 1));
	assert(m4_count_write(&w, 2, write10, 10, 0));
	write16[13] = 2;
	assert(!m4_count_write(&w, 3, write16, 16, 0));
	write16[13] = 1;
	assert(m4_count_write(&w, edge - 1, write16, 16, 0));
	assert(!m4_count_write(&w, edge, write10, 10, 0));
	assert(w.writes == 2 && w.blocks == 2);
	m4_close_window(&w);
	assert(!m4_open_once(&w, edge, edge + 1));
	assert(!m4_open_once(&invalid, 1, edge + 1));
	assert(!m4_open_once(&invalid, 2, 3));
	m4_close_window(&cancelled);
	assert(!m4_open_once(&cancelled, 3, 4));
	struct m4_write_window early = {0};
	assert(m4_open_once(&early, 3, 12));
	m4_close_window(&early);
	assert(!m4_count_write(&early, 4, write10, 10, 0));
	assert(!early.writes && !early.blocks);
	return 0;
}
