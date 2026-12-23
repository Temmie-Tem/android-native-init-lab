// SPDX-License-Identifier: GPL-2.0-only
/* Included in arm-smmu.c. Report only route class, match count and bank.
 * No queue addresses, page table contents or stream changes. */
static char y2q_early[256] = "unobserved";
static struct arm_smmu_device *y2q_apps;
static bool y2q_routes(struct arm_smmu_device *s, char *out, bool late)
{
	u32 cr = arm_smmu_gr0_read(s, ARM_SMMU_GR0_sCR0);
	u32 id = arm_smmu_gr0_read(s, ARM_SMMU_GR0_ID0);
	bool ex = cr & ARM_SMMU_sCR0_EXIDENABLE;
	bool ok = !(cr & ARM_SMMU_sCR0_CLIENTPD);
	unsigned n = scnprintf(out, 256, "pd=%d usfcfg=%d", !ok,
				!!(cr & ARM_SMMU_sCR0_USFCFG));
	int sid;

	if (!(id & ARM_SMMU_ID0_SMS) || id == ~0U || cr == ~0U)
		return false;
	for (sid = 0xe0; sid <= 0x4e0; sid += 0x400) {
		int i, count = 0, type = -1, bank = -1, enabled = -1;
		for (i = 0; i < (id & ARM_SMMU_ID0_NUMSMRG); i++) {
			u32 mr = arm_smmu_gr0_read(s, ARM_SMMU_GR0_SMR(i));
			u32 mask = (mr >> 16) & (ex ? 0xffff : 0x7fff);
			u32 map;

			if ((mr ^ sid) & ~mask & (ex ? 0xffff : 0x7fff))
				continue;
			map = arm_smmu_gr0_read(s, ARM_SMMU_GR0_S2CR(i));
			if (!(ex ? map & ARM_SMMU_S2CR_EXIDVALID : mr & ARM_SMMU_SMR_VALID))
				continue;
			count++;
			type = FIELD_GET(ARM_SMMU_S2CR_TYPE, map);
			bank = FIELD_GET(ARM_SMMU_S2CR_CBNDX, map);
		}
		if (late && count == 1 && type == S2CR_TYPE_TRANS &&
		    bank >= 0 && bank < s->num_context_banks)
			enabled = !!(arm_smmu_cb_read(s, bank, ARM_SMMU_CB_SCTLR) & ARM_SMMU_SCTLR_M);
		n += scnprintf(out + n, 256 - n, " sid=%x matches=%d type=%d cb=%d m=%d",
			       sid, count, type, bank, enabled);
		ok &= count == 1 && type == S2CR_TYPE_TRANS && enabled == 1;
	}
	return ok;
}

bool y2q_stream_report(char *out);
bool y2q_stream_report(char *out)
{
	struct arm_smmu_device *s = smp_load_acquire(&y2q_apps);
	char late[256] = "unavailable";
	bool ok = false;

	if (s && (!pm_runtime_enabled(s->dev) || pm_runtime_resume_and_get(s->dev) >= 0)) {
		mutex_lock(&s->stream_map_mutex);
		ok = y2q_routes(s, late, true);
		mutex_unlock(&s->stream_map_mutex);
		if (pm_runtime_enabled(s->dev))
			pm_runtime_put(s->dev);
	}
	scnprintf(out, 550, "early %s\nlive %s\n", y2q_early, late);
	return ok;
}
