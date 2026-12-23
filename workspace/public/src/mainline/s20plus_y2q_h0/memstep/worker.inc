	/* Keep boot votes through probe. All three consumers are now bound. */
	y2q_finite_floors();
	smp_store_release(&paths_seen, true);
	while (!READ_ONCE(stopped)) {
		u32 req[PATH_COUNT] = {};
		unsigned int mode, seq;

		if (READ_ONCE(wanted) && (!fresh() || !READ_ONCE(armed_step) ||
		    time_after_eq(jiffies, READ_ONCE(until))))
			cancel_step("guard");
		spin_lock(&step_lock);
		mode = wanted;
		seq = sequence;
		spin_unlock(&step_lock);
		rc = step_targets(mode, req);
		if (rc)
			goto failed;
		for (i = 0; i < PATH_COUNT; i++) {
			if (req[i] == previous[i])
				continue;
			if (seq != READ_ONCE(sequence) || READ_ONCE(stopped))
				break;
			rc = icc_set_bw(links[i], 0, req[i]);
			if (!rc && y2q_bcm_failed())
				rc = -EIO;
			record_vote(i, req[i], rc, false);
			if (rc)
				goto failed;
			previous[i] = req[i];
		}
		if (i != PATH_COUNT)
			continue;
		if (first) {
			pr_info("Y2Q_BW ready ddr=%u llcc=%u l3=%u\n", req[0], req[1], req[2]);
			WRITE_ONCE(bw_result, 0);
			first = false;
		}
		publish_step(mode, seq);
		msleep(100);
	}
	return 0;
failed:
	WRITE_ONCE(bw_result, rc);
	cancel_step("bw-failure");
	/* A failed provider must not receive a speculative replay. Withdraw
	 * independent healthy paths once if they had already been elevated. */
	if (!first) {
		u32 normal[PATH_COUNT] = {};
		int j;

		for (j = 0; j < DOMAINS; j++)
			requirements(j, min(READ_ONCE(domains[j].request_khz), caps_khz[j]), normal);
		for (j = 0; j < PATH_COUNT; j++) {
			int err;

			if (j == i || previous[j] <= normal[j] ||
			    (j != L3 && y2q_bcm_failed()))
				continue;
			err = icc_set_bw(links[j], 0, normal[j]);
			record_vote(j, normal[j], err, false);
		}
	}
	pr_warn("Y2Q_BW disabled rc=%d\n", rc);
	return 0;
}
