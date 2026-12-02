/* SPDX-License-Identifier: GPL-2.0-only */
/*
 * S22+ roadmap step 4: deny-by-default write gate for the upstream ufshcd core.
 *
 * The policy half is pure (no kernel dependency) so a host fixture checks every
 * opcode. The kernel half is compiled only into the rendered ufshcd.c, which
 * calls it at the two submission choke points:
 *   - ufshcd_queuecommand(): every SCSI command, including ufshcd's own
 *     REQUEST SENSE / START STOP UNIT and SCSI error-handler commands;
 *   - ufshcd_issue_dev_cmd(): every device-management UPIU (NOP, query, raw
 *     BSG/RPMB UPIU), inspected after composition, just before execution.
 * Phase 4b/4c policy: SCSI reads and status only, START STOP UNIT only to the
 * UFS device W-LU, SYNCHRONIZE CACHE; NOP OUT; query reads and set fDeviceInit.
 * Phase 4d (G0Q_NATIVE_WRITE, report V20) adds one exception: WRITE(10)/WRITE(16)
 * to LU 0, entirely inside native_data (GPT entry 41), only while the stage holds
 * the write window open. Every other refusal is unchanged.
 */
#ifndef G0Q_UFS_GATE_H
#define G0Q_UFS_GATE_H

#define G0Q_GATE_DEVICE_WLUN	0xd0	/* UFS_UPIU_UFS_DEVICE_WLUN */
#define G0Q_GATE_UPIU_NOP_OUT	0x00
#define G0Q_GATE_UPIU_QUERY_REQ	0x16
#define G0Q_GATE_QUERY_OPCODE	12	/* struct utp_upiu_query after the 12-byte header */
#define G0Q_GATE_QUERY_IDN	13

/* Existing report ABI. The final sample prepends a separate write counter. */
#define G0Q_GATE_SNAPSHOT_WORDS 25
#define G0Q_GATE_FINAL_PREFIX "g0q-final-gate-v1"
#define G0Q_GATE_FINAL_BYTES (sizeof(G0Q_GATE_FINAL_PREFIX) - 1 + 9 * (1 + G0Q_GATE_SNAPSHOT_WORDS) + 1)

static inline unsigned int g0q_gate_final_line(char buf[G0Q_GATE_FINAL_BYTES + 1],
					      const unsigned int words[G0Q_GATE_SNAPSHOT_WORDS],
					      unsigned int scsi_write_ok)
{
	static const char prefix[] = G0Q_GATE_FINAL_PREFIX;
	static const char hex[] = "0123456789abcdef";
	char *p = buf;

	for (unsigned int i = 0; i < sizeof(prefix) - 1; i++)
		*p++ = prefix[i];
	for (unsigned int i = 0; i <= G0Q_GATE_SNAPSHOT_WORDS; i++) {
		unsigned int value = i ? words[i - 1] : scsi_write_ok;

		*p++ = ' ';
		for (int shift = 28; shift >= 0; shift -= 4)
			*p++ = hex[(value >> shift) & 15];
	}
	*p++ = '\n';
	*p = '\0';
	return p - buf;
}

/* cdb_len >= 1 is guaranteed by the SCSI midlayer; 0x9e also needs byte 1. */
static inline int g0q_gate_scsi_allowed(const unsigned char *cdb, unsigned int cdb_len,
					unsigned char upiu_lun)
{
	switch (cdb[0]) {
	case 0x00:	/* TEST UNIT READY */
	case 0x03:	/* REQUEST SENSE */
	case 0x12:	/* INQUIRY */
	case 0xa0:	/* REPORT LUNS */
	case 0x25:	/* READ CAPACITY(10) */
	case 0x1a:	/* MODE SENSE(6) */
	case 0x5a:	/* MODE SENSE(10) */
	case 0x08:	/* READ(6) */
	case 0x28:	/* READ(10) */
	case 0x88:	/* READ(16) */
	case 0x35:	/* SYNCHRONIZE CACHE(10) */
	case 0x91:	/* SYNCHRONIZE CACHE(16) */
		return 1;
	case 0x9e:	/* SERVICE ACTION IN(16): READ CAPACITY(16) only */
		return cdb_len >= 2 && (cdb[1] & 0x1f) == 0x10;
	case 0x1b:	/* START STOP UNIT: the stock power path, device W-LU only */
		return upiu_lun == G0Q_GATE_DEVICE_WLUN;
	default:
		return 0;
	}
}

#define G0Q_GATE_NATIVE_FIRST	12115456ULL	/* native_data, 4096-byte LU 0 LBAs, inclusive */
#define G0Q_GATE_NATIVE_LAST	62305023ULL

/* Step 4d: WRITE(10)/WRITE(16) to LU 0 whose whole extent lies inside native_data. Pure (fixture-checked). */
static inline int g0q_gate_native_write(const unsigned char *cdb, unsigned int cdb_len, unsigned char upiu_lun)
{
	unsigned long long lba, len;

	if (upiu_lun != 0)
		return 0;
	if (cdb[0] == 0x2a && cdb_len >= 10) {		/* WRITE(10) */
		lba = ((unsigned long long)cdb[2] << 24) | ((unsigned long long)cdb[3] << 16) |
		      ((unsigned long long)cdb[4] << 8) | cdb[5];
		len = ((unsigned long long)cdb[7] << 8) | cdb[8];
	} else if (cdb[0] == 0x8a && cdb_len >= 16) {	/* WRITE(16) */
		lba = 0;
		for (int i = 2; i < 10; i++)
			lba = (lba << 8) | cdb[i];
		len = ((unsigned long long)cdb[10] << 24) | ((unsigned long long)cdb[11] << 16) |
		      ((unsigned long long)cdb[12] << 8) | cdb[13];
	} else {
		return 0;
	}
	return len > 0 && lba >= G0Q_GATE_NATIVE_FIRST && lba <= G0Q_GATE_NATIVE_LAST &&
	       len <= G0Q_GATE_NATIVE_LAST - lba + 1;
}

static inline unsigned long long g0q_gate_write_blocks(const unsigned char *cdb)
{
	return cdb[0] == 0x2a ? (((unsigned long long)cdb[7] << 8) | cdb[8]) :
	       (((unsigned long long)cdb[10] << 24) | ((unsigned long long)cdb[11] << 16) |
		((unsigned long long)cdb[12] << 8) | cdb[13]);
}

static inline int g0q_gate_devman_allowed(const unsigned char *upiu)
{
	if (upiu[0] == G0Q_GATE_UPIU_NOP_OUT)
		return 1;
	if (upiu[0] != G0Q_GATE_UPIU_QUERY_REQ)
		return 0;
	switch (upiu[G0Q_GATE_QUERY_OPCODE]) {
	case 0x01:	/* READ DESCRIPTOR */
	case 0x03:	/* READ ATTRIBUTE */
	case 0x05:	/* READ FLAG */
		return 1;
	case 0x06:	/* SET FLAG: fDeviceInit only */
		return upiu[G0Q_GATE_QUERY_IDN] == 0x01;
	default:
		return 0;
	}
}

#ifdef __KERNEL__
#include <linux/atomic.h>
#include <linux/bitops.h>
#include <linux/moduleparam.h>
#include <linux/spinlock.h>
#ifdef G0Q_NATIVE_WRITE
#include <linux/timekeeping.h>
#endif

#define G0Q_GATE_QUERY_LOG 8

/* lock: each refusal's count, bitmap and log change together, and the snapshot sees them together. */
static struct {
	spinlock_t lock;
	atomic_t scsi_allowed, scsi_refused, devman_allowed, devman_refused, query_logged;
	unsigned long refused_ops[BITS_TO_LONGS(256)];
	u16 refused_query[G0Q_GATE_QUERY_LOG];	/* query: opcode<<8 | idn; other UPIU: 0xff00 | type */
	u32 caps_before, caps_after, ahit_disabled, wlun_rpm_kept;
#ifdef G0Q_NATIVE_WRITE
	atomic64_t write_until;		/* BOOTTIME ns the window closes at; 0 = closed */
	u32 writes_allowed;		/* with blocks_written, under lock */
	u64 blocks_written;
#endif
} g0q_gate = { .lock = __SPIN_LOCK_UNLOCKED(g0q_gate.lock) };

#ifdef G0Q_NATIVE_WRITE
/*
 * The stage opens the window (until = its budget end) only around its read-write mount and closes it
 * (0) after the proved release. The gate refuses window writes at or after `until` on its own.
 */
void g0q_gate_write_window(u64 until);
void g0q_gate_write_window(u64 until)
{
	atomic64_set(&g0q_gate.write_until, until);
}

/* Window writes allowed and the 4096-byte blocks they carried, read together. */
void g0q_gate_write_snapshot(u32 out[2]);
void g0q_gate_write_snapshot(u32 out[2])
{
	unsigned long flags;

	spin_lock_irqsave(&g0q_gate.lock, flags);
	out[0] = g0q_gate.writes_allowed;
	out[1] = g0q_gate.blocks_written > U32_MAX ? U32_MAX : (u32)g0q_gate.blocks_written;
	spin_unlock_irqrestore(&g0q_gate.lock, flags);
}
#endif

static bool g0q_gate_scsi(struct ufs_hba *hba, struct scsi_cmnd *cmd)
{
	u8 lun = ufshcd_scsi_to_upiu_lun(cmd->device->lun);
	unsigned long flags;

	if (g0q_gate_scsi_allowed(cmd->cmnd, cmd->cmd_len, lun)) {
		atomic_inc(&g0q_gate.scsi_allowed);
		return true;
	}
#ifdef G0Q_NATIVE_WRITE
	{
		u64 until = atomic64_read(&g0q_gate.write_until);

		if (until && ktime_get_boottime_ns() < until &&
		    g0q_gate_native_write(cmd->cmnd, cmd->cmd_len, lun)) {
			atomic_inc(&g0q_gate.scsi_allowed);
			spin_lock_irqsave(&g0q_gate.lock, flags);
			g0q_gate.writes_allowed++;
			g0q_gate.blocks_written += g0q_gate_write_blocks(cmd->cmnd);
			spin_unlock_irqrestore(&g0q_gate.lock, flags);
			return true;
		}
	}
#endif
	spin_lock_irqsave(&g0q_gate.lock, flags);
	atomic_inc(&g0q_gate.scsi_refused);
	set_bit(cmd->cmnd[0], g0q_gate.refused_ops);
	spin_unlock_irqrestore(&g0q_gate.lock, flags);
	return false;
}

static bool g0q_gate_devman(const u8 *upiu)
{
	unsigned long flags;
	int slot;

	if (g0q_gate_devman_allowed(upiu)) {
		atomic_inc(&g0q_gate.devman_allowed);
		return true;
	}
	spin_lock_irqsave(&g0q_gate.lock, flags);
	atomic_inc(&g0q_gate.devman_refused);
	slot = atomic_inc_return(&g0q_gate.query_logged) - 1;
	if (slot < G0Q_GATE_QUERY_LOG)
		g0q_gate.refused_query[slot] = upiu[0] == G0Q_GATE_UPIU_QUERY_REQ ?
			(upiu[G0Q_GATE_QUERY_OPCODE] << 8) | upiu[G0Q_GATE_QUERY_IDN] :
			0xff00 | upiu[0];
	spin_unlock_irqrestore(&g0q_gate.lock, flags);
	return false;
}

#define G0Q_GATE_CAPS_CLEARED (UFSHCD_CAP_CLK_GATING | UFSHCD_CAP_HIBERN8_WITH_CLK_GATING | \
	UFSHCD_CAP_CLK_SCALING | UFSHCD_CAP_WB_WITH_CLK_SCALING | UFSHCD_CAP_AUTO_BKOPS_SUSPEND | \
	UFSHCD_CAP_WB_EN | UFSHCD_CAP_AGGR_POWER_COLLAPSE | UFSHCD_CAP_RPM_AUTOSUSPEND | \
	UFSHCD_CAP_CRYPTO | UFSHCD_CAP_TX_EQUALIZATION)

static void g0q_gate_caps(struct ufs_hba *hba)
{
	g0q_gate.caps_before = hba->caps;
	hba->caps &= ~G0Q_GATE_CAPS_CLEARED;
	g0q_gate.caps_after = hba->caps;
}

static int g0q_gate_report(char *buf, const struct kernel_param *kp)
{
	int n = scnprintf(buf, PAGE_SIZE, "g0q-ufs-gate-v1 %d %d %d %d %d %#x %#x %u %u",
			  atomic_read(&g0q_gate.scsi_allowed), atomic_read(&g0q_gate.scsi_refused),
			  atomic_read(&g0q_gate.devman_allowed), atomic_read(&g0q_gate.devman_refused),
			  atomic_read(&g0q_gate.query_logged), g0q_gate.caps_before,
			  g0q_gate.caps_after, g0q_gate.ahit_disabled, g0q_gate.wlun_rpm_kept);

	for (int i = 0; i < 256 / 32; i++)
		n += scnprintf(buf + n, PAGE_SIZE - n, " %08x",
			       (u32)(bitmap_read(g0q_gate.refused_ops, i * 32, 32)));
	for (int i = 0; i < G0Q_GATE_QUERY_LOG; i++)
		n += scnprintf(buf + n, PAGE_SIZE - n, " %04x", g0q_gate.refused_query[i]);
	return n + scnprintf(buf + n, PAGE_SIZE - n, "\n");
}

/* For the composite step-4b module: 5 counters, caps before/after, ahit, W-LU flag,
 * 8 refused-opcode bitmap words, 8 refused-query slots. */
void g0q_gate_snapshot(u32 out[G0Q_GATE_SNAPSHOT_WORDS]);
static void gate_snapshot(u32 out[G0Q_GATE_SNAPSHOT_WORDS], u32 *scsi_write_ok)
{
	unsigned long flags;

	spin_lock_irqsave(&g0q_gate.lock, flags);
	out[0] = atomic_read(&g0q_gate.scsi_allowed);
	out[1] = atomic_read(&g0q_gate.scsi_refused);
	out[2] = atomic_read(&g0q_gate.devman_allowed);
	out[3] = atomic_read(&g0q_gate.devman_refused);
	out[4] = atomic_read(&g0q_gate.query_logged);
	out[5] = g0q_gate.caps_before;
	out[6] = g0q_gate.caps_after;
	out[7] = g0q_gate.ahit_disabled;
	out[8] = g0q_gate.wlun_rpm_kept;
	for (int i = 0; i < 8; i++)
		out[9 + i] = (u32)bitmap_read(g0q_gate.refused_ops, i * 32, 32);
	for (int i = 0; i < G0Q_GATE_QUERY_LOG; i++)
		out[17 + i] = g0q_gate.refused_query[i];
	if (scsi_write_ok) {
#ifdef G0Q_NATIVE_WRITE
		*scsi_write_ok = g0q_gate.writes_allowed;
#else
		/* Only the optional native write branch can admit a write CDB. */
		*scsi_write_ok = 0;
#endif
	}
	spin_unlock_irqrestore(&g0q_gate.lock, flags);
}

void g0q_gate_snapshot(u32 out[G0Q_GATE_SNAPSHOT_WORDS])
{
	gate_snapshot(out, NULL);
}

#ifdef G0Q_BASE_V1
#ifdef G0Q_NATIVE_WRITE
#error "base v1 requires the read-only gate"
#endif
static int handoff_final_gate(char *buf, const struct kernel_param *kp)
{
	u32 words[G0Q_GATE_SNAPSHOT_WORDS], scsi_write_ok;

	gate_snapshot(words, &scsi_write_ok);
	return g0q_gate_final_line(buf, words, scsi_write_ok);
}

static const struct kernel_param_ops handoff_final_gate_ops = { .get = handoff_final_gate };
module_param_cb(handoff_final_gate, &handoff_final_gate_ops, NULL, 0400);
#endif

static const struct kernel_param_ops g0q_gate_ops = { .get = g0q_gate_report };
module_param_cb(g0q_gate, &g0q_gate_ops, NULL, 0444);
MODULE_PARM_DESC(g0q_gate, "S22+ step-4 write gate counters (read-only)");
#endif /* __KERNEL__ */
#endif /* G0Q_UFS_GATE_H */
