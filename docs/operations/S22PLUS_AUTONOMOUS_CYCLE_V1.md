# S22+ autonomous cycle runbook V1

Status: **DRAFT**. It becomes binding only when contract revision 135 lands, W3 qualifies, and the target contract carries the heading `### Autonomous S22+ research session V1`. Until then every session path refuses at runtime: `cycle run`, the task runner and the terminal backend all check that heading. Driver-neutral: Claude Code (`/loop`) and Codex (`/goal`) follow this file identically. Re-read it at the start of every turn and do not rely on memory of earlier turns. Everything a driver needs is in this file, the target contract and GOAL.md.

## Authority
- The session grant is the operator's exact line `APPROVE S22PLUS AUTONOMOUS SESSION V1 <runbook sha256> <days>d <runs>/day`, with at most 30 days and 24 runs per day (expected `30d 24/day`). `<runbook sha256>` is the sha256 of this file as committed. Record it only when the operator typed it in their own message: `cycle grant record "<line>"`. The tool cannot verify where the line came from; the driver is responsible.
- The daily count is the number of candidate BOOT transfers since local 00:00. It counts by dispatch time, and an unclosed dispatch counts as one, so it errs high. At the limit, keep doing H0 work and wait for the next day. There is no minimum interval: the next transfer requires only the previous run's durable close and a healthy original-A check with the device precondition below.
- No grant, an expired grant, or a runbook sha mismatch (this file was edited after the grant): H0 only.
- The denylist and stop conditions are in the target contract "Autonomous S22+ research session V1" and DETAILS "Conditional Autonomous F1". This file adds no authority.

## The `cycle` tool
`cycle` means `python3 workspace/public/src/scripts/revalidation/s22plus_autonomous_cycle_v1.py`, run from the repository root.
- Exit codes: `0` ok, `1` check/qualification failed, `2` refused by a gate (nothing started), `3` stop condition (notify the operator).
- Identity: every lease, run, close and recover call takes `--driver claude|codex --session <id>`. Use one stable session id per driver session; `CYCLE_DRIVER` and `CYCLE_SESSION` set them for the whole shell.
- State: everything lives in `workspace/private/outputs/s22plus-autonomous-session-v1/`:
  - `grant.json`
  - `lease.json` (owner, heartbeat, `open_effect`)
  - `lease.lock`
  - `cycle-log.jsonl`

| Command | Purpose |
|---|---|
| `cycle status` | JSON plus one line: lease, open effect, unclosed dispatches, last closed run, today's transfers, grant, remaining runs, precondition, contract adoption |
| `cycle grant record "<line>"` / `cycle grant show` | record (only when valid and no active grant) / show the grant state |
| `cycle lease take\|heartbeat\|release` | single device lease; stale after 15 min without heartbeat |
| `cycle note --step <s> --result <r> [--run-id <id>] [--detail <json or text>]` | append a cycle-log line (topic choice, reasons, observations) |
| `cycle denycheck <dir>` | mechanical denylist check plus recorded review check |
| `cycle qualify <dir>` | H0 tests, VM, isolated Odin, denylist check, seal |
| `cycle run <dir> [--prepare-only]` | register, prepare task, readiness, session approval, dispatch, wait |
| `cycle close` | close the open run through the task tool; clears the open effect only on `ANDROID_CLOSED_HEALTHY` |
| `cycle recover` | original-owner recovery route of an open effect (also for a successor driver on a stale lease) |

## Cycle (one run)
1. `cycle status`. If an effect is open and not yours, run only its recovery route (`cycle recover`), never a new run. If `session_contract` is `NOT_ADOPTED` or the grant is invalid, do H0 work only.
2. `cycle lease take`. It refuses while another driver's heartbeat is live. A stale lease is taken only when no effect is open; otherwise it refuses and points to `cycle recover`.
3. Pick the topic: the first unmet item in GOAL.md "Autonomous frontier". A healthy negative selects a changed comparison. After 3 equal failures of one approach, change the approach or the topic. Record the choice and its reason before building: `cycle note --step topic --result CHOSEN --detail '{"topic": "...", "reason": "..."}'`.
4. Design and build the candidate in its own directory under `workspace/private/outputs/`. Every candidate is a watchdog-family board: the watchdog-armed kernel, the early one-shot permit, the guardian and the standard return route, with a delivery whose `variant` is `W12` or `W3`. Cross-compile with `aarch64-linux-gnu-gcc` and verify with `file`. Delegate per the orchestration rules, with a rebuttal review only when shared runner or guard code changes.
5. Write `cycle-candidate.json` (format below), then run `cycle denycheck <dir>`. Have an automated independent model, not the building agent, review the candidate's source diff against the denylist. Store its verdict as `denylist-review.json` (format below) in the candidate directory.
6. `cycle qualify <dir>` runs the manifest steps in order: H0 tests, VM (needs tap `aptlan0`; if it is missing the result is `INCOMPLETE` and nothing is sealed), isolated Odin (bwrap), the denylist check, then seal. On failure, fix and repeat. Qualification never causes a device effect.
7. `cycle run <dir>`. The gates are: lease held, no open effect, valid grant, under the daily cap, no unclosed dispatch, no failing recorded precondition, the contract heading present, a latest qualification of `PASS` with unchanged manifest and AP sha, and a denylist check of `PASS`. Then it:
   - registers the session release beside the sealed delivery (`session-release.json`, once per candidate: no replay);
   - prepares the task in a new owner `workspace/private/outputs/s22plus-autonomous-run-h0-YYYYMMDD-N/` (task-1, recovery mode `automatic`);
   - runs the readiness D0, which also records `session-properties.json`;
   - checks the device precondition;
   - writes `session-approval.json`;
   - records the open effect and the `dispatch STARTED` log line;
   - starts the reviewed terminal dispatch and waits for its result.
8. `cycle close` closes the task through the task tool. Then commit, as the driver: the run report under `docs/reports/` and the GOAL.md update. Panel and visual facts are unobserved unless the operator reports them.
9. Run `cycle lease heartbeat` at least every 10 minutes. Run `cycle lease release` at the end of a turn that will not continue; it refuses while an effect is open.

## Device precondition
Checked mechanically in every session readiness. The runner refuses the grant otherwise, and `cycle run` refuses before any effect:
- `ro.boot.debug_level` is `0x4f4c` (LOW). At LOW, a panic or watchdog reset reboots instead of stopping at the RDX upload screen.
- Battery temperature is between 0 and 45 °C (`/sys/class/power_supply/battery/temp` 0..450).

The operator confirmed Upload Mode Disabled in SysDump on 2026-12-08; it is not read by the tool. Any other value: no candidate transfer. Record it with `cycle note`, continue H0 work and report it to the operator.

## Denylist check
`cycle denycheck` checks three classes mechanically:
- **BOOT-only payload:** the AP tar holds exactly one `boot.img`/`boot.img.lz4` with the manifest sha.
- **Block-device and partition references:** a string scan of `init` and every initramfs file. A file is exempt only by sha, as the reviewed UFS admission or under `reviewed_files`. Reads and writes are not told apart.
- **Modules:** modinfo names, including modules embedded in `init`, compared with the known list `s22plus_autonomous_module_allowlist_v1.json`.

The known list is not a gate. A module outside it, and every `NEEDS_REVIEW` class, needs a PASS in the recorded review. The `NEEDS_REVIEW` classes are: secure-world/hypervisor/modem memory, PMIC/charger/battery/thermal and rails, panel MTP/OTP and DCS, clocks and PLLs, sustained static image, Android configuration, and the watchdog permit, guardian and return route. A missing or non-matching review gives `BLOCKED_REVIEW_REQUIRED` and the transfer is blocked. No human review is needed per run.

`cycle-candidate.json`:
```json
{"schema": "s22plus-cycle-candidate-v1", "candidate_id": "<name>",
 "ap": "<path>/AP.tar.md5", "ap_sha256": "<sha>", "init": "<path>/init", "initramfs": "<path>/initramfs.cpio.gz",
 "odin_result": "<path>/odin/result.json", "seal_result": "<path>/delivery.json",
 "ufs_admission": {"module": "g0q_ml030", "sha256": "<reviewed module sha>"},
 "reviewed_files": {"<initramfs member>": {"sha256": "<sha>", "reason": "<why its block reference is benign>"}},
 "steps": [{"name": "tests", "class": "h0", "argv": ["..."], "cwd": "<dir>", "timeout": 3600},
           {"name": "vm", "class": "vm", "argv": ["..."]},
           {"name": "odin", "class": "odin", "argv": ["..."]},
           {"name": "seal", "class": "seal", "argv": ["..."]}]}
```
Paths are absolute or relative to the candidate directory. A step that names `adb`, `fastboot`, `odin4` or `heimdall` is refused unless it is an Odin step inside `bwrap --unshare-all --tmpfs /dev`. The Odin result must be `ODIN_ACCEPTED_AP_NO_DEVICE` with 0 device actions for this AP. The seal delivery must name this AP.

`denylist-review.json`:
```json
{"schema": "s22plus-autonomous-denylist-review-v1", "candidate_ap_sha256": "<ap sha>",
 "reviewer": "<model id>", "independent": true, "verdict": "PASS",
 "classes": {"secure_world_memory": {"verdict": "PASS", "note": "..."}, "pmic_power": {...}, "panel": {...},
             "clocks": {...}, "static_image": {...}, "android_config": {...}, "watchdog_permit": {...}},
 "unknown_modules": {"<module>": {"verdict": "PASS", "note": "..."}}}
```

## Stop (notify the operator, mark the Codex goal `blocked`, end the Claude loop)
Stop only for these:
- automatic recovery is exhausted without exact healthy Android: `cycle close`/`cycle recover` exit 3, or a run result is waiting for a physical Download;
- evidence of a denylisted effect;
- grant expiry or operator stop.

Everything else (a refused, skipped or failed experiment, build, test or qualification) is recorded and the cycle continues. Physical recovery is never automated: a needed key, cable or power action is a stop.

## Recovery and successors
A driver that finds a stale lease with an open effect runs `cycle recover`. It takes the lease for recovery, keeps the open effect, and then:
- if the original owner already closed, closes the run;
- if the original owner is still running, refuses;
- otherwise dispatches the original owner's own route: health-only if an original-A transfer intent exists, else the stopped owner's original-A recovery;
- then closes.

It never repeats or resumes another driver's experiment.

## Carried lessons (kept in the repo so any driver has them)
- S22+ BOOT is a single partition (no A/B): a reset re-boots the same candidate; the early permit makes that safe.
- DSI0: ABL leaves INTF1 autorefresh 0x80000002 on; drain = clear TE bit20 then AR bit31, poll write line; CTL_STATUS bit0 = idle.
- Splash buffer: 0xb8000000, 1080x2340 a8r8g8b8 stride 4320, no-map.
- Host isolation: Odin via bwrap (userns via its AppArmor profile); VM needs tap aptlan0 (operator-created, lost on host reboot).
- Codex harnesses write receipts beside themselves: copy before running.
- Cross-compile with aarch64-linux-gnu-gcc and verify with `file`.

## Cycle log
`workspace/private/outputs/s22plus-autonomous-session-v1/cycle-log.jsonl`: one fsync'd line per step (time, driver, run id, step, result, detail). The tool writes lease, grant, qualify, run, readiness, dispatch and close lines itself; the driver adds topic choices and observations with `cycle note`.

## Driver prompts
- Claude: `/loop Run one S22+ autonomous cycle per docs/operations/S22PLUS_AUTONOMOUS_CYCLE_V1.md`
- Codex: `/goal Advance the S22+ GOAL.md autonomous frontier by running cycles strictly per docs/operations/S22PLUS_AUTONOMOUS_CYCLE_V1.md (re-read it every turn), verified by each run's closed record and committed report, while preserving the revision-135 denylist and the device lease. Mark blocked only on the runbook's stop conditions; mark complete only at grant expiry or when the frontier list is done.`
