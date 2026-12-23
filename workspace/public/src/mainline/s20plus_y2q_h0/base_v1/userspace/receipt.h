/* SPDX-License-Identifier: GPL-2.0-or-later */
enum receipt_stage { PID1 = 1, UDC_WAIT, ROUTE, ADAPTER, CHIP, BEFORE, WRITE_REPLY, FINISHED };
enum route_result { IN_PROGRESS, NO_ADAPTER, NO_ID, UNKNOWN_ID, SKIP, NO_CC,
	CHANGED, NO_MAILBOX, ALREADY_USB, NOT_OPEN, WRITE_UNCERTAIN, VERIFIED, UNPROVED };
enum mailbox_write { IDLE, STAGE_ATTEMPT, STAGED, TRIGGER_ATTEMPT, TRIGGERED, REPLIED };

struct route_receipt {
	unsigned char stage, result, have_before, before, tx, reply, have_after, after;
};
