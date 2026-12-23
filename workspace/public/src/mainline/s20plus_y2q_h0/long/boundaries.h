// SPDX-License-Identifier: GPL-2.0
/* No board linkage. Exercise the same admission, parser and conversion code. */
static bool exercise_limits(struct snapshot good)
{
	struct snapshot s;
	int i;

	for (i = 0; i < 256; i++) {
		s = good;
		s.mode = i;
		s.detail = i & 1 ? 0x32 : 0x38;
		if (acceptable(&s) != (i == 4 || i == 5 || i == 20 || i == 21))
			return false;
		s = good;
		s.protect = i;
		if (acceptable(&s) != ((i & 12) == 12))
			return false;
		s = good;
		s.detail = i;
		if (acceptable(&s) != (i >= 0x31 && i <= 0x34))
			return false;
		s.mode = 4;
		if (acceptable(&s) != (i == 0x38))
			return false;
	}
#define BLOCKED(field, val) do { s = good; s.field = val; if (acceptable(&s)) return false; } while (0)
	BLOCKED(id, 5);
	BLOCKED(rev, 3);
	BLOCKED(bc, 0);
	BLOCKED(cc, 0);
	BLOCKED(fault, 2);
	BLOCKED(ok, 0);
	BLOCKED(input, 0);
	BLOCKED(source, 2);
	BLOCKED(path, 0);
	BLOCKED(cv, 0);
	BLOCKED(limit, 0);
#undef BLOCKED
	for (i = 0; i < 6; i++) {
		reset_rig(0x15);
		rig.fail_at = i;
		if (convert() >= 0 || rig.shots)
			return false;
	}
	reset_rig(0x15);
	rig.corrupt = 1;
	if (convert() >= 0 || rig.shots)
		return false;
	reset_rig(0x15);
	rig.pending = 1;
	if (convert() >= 0 || rig.shots)
		return false;
	reset_rig(0x15);
	if (to_mc(615065) != 40000 || to_mc(615000) <= 40000 ||
	    to_mc(138198) != INT_MIN || to_mc(1699532) != INT_MIN ||
	    decide(0, 1, 1, 80*256, 4100000, 40000) ||
	    !decide(0, 1, 1, 80*256-1, 4149999, 40000) ||
	    decide(0, 1, 1, 60*256, 4150000, 25000) ||
	    !decide(0, 1, 0, 60*256, 4050000, 25000) ||
	    decide(0, 1, 0, 60*256+1, 4050000, 25000) ||
	    decide(0, 1, 1, 0, 4050000, 25000) ||
	    decide(0, 1, 1, 25601, 4050000, 25000) ||
	    decide(RESTORE, 1, 0, 60*256, 4050000, 40001) ||
	    decide(RESTORE, 1, 0, 60*256, 4050000, INT_MIN) ||
	    decide(SAFE_OFF, 1, 1, 60*256, 4050000, 25000) ||
	    decide(0, 1, 1, 60*256, 4050000, 9999))
		return false;
	pr_info("Y2Q_SIM boundaries passed\n");
	return true;
}
