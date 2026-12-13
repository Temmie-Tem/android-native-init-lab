# S22+ autonomous cycle runbook V1

Status: **DRAFT**. This file binds only after three things happen: contract revision 135 lands, the WATCHDOG_W3 qualification closes healthy, and the target contract carries the heading `### Autonomous S22+ research session V1`. Until then every session path refuses at runtime. `cycle run`, the task runner and the terminal backend all check the heading and the closed W3 record.

The runbook is driver-neutral: Claude Code (`/loop`) and Codex (`/goal`) follow it identically. Re-read it at the start of every turn and do not rely on memory of earlier turns. Everything a driver needs is in this file, the target contract and GOAL.md.

## Authority
- **The grant.** The session grant is the operator's exact line:

  `APPROVE S22PLUS AUTONOMOUS SESSION V1 <runbook sha256> <days>d <runs>/day`

  Choose 1 to 30 days and 1 to 96 candidate BOOT transfers per local calendar day. `30d 96/day` selects both upper limits. The runner enforces the number in the operator’s grant. `<runbook sha256>` is the sha256 of this file as committed.
- **Only the operator records the grant.** The operator runs `cycle grant record` in their own interactive terminal and types the line there. The tool reads the line from `/dev/tty`. It refuses when stdin is not a TTY, and it refuses inside a driver environment (`CYCLE_DRIVER`, `CYCLE_SESSION`, `CLAUDECODE`, `CODEX_SANDBOX`).
- **An agent never records or renews a grant.** Recording one is forbidden even when the line could be computed from this file. The same holds after expiry: an expired grant stays expired until the operator records a new one.
- **The daily count.** It is the number of candidate BOOT transfers since local 00:00. It counts by dispatch time, and an unclosed dispatch counts as one, so it errs high.
- **No minimum interval.** The next transfer needs only the previous run's durable close and a healthy original-A check with the device precondition below.
- **H0 only.** With no grant, an expired grant, a runbook sha mismatch (this file was edited after the grant) or an unqualified W3, do H0 work only.
- **Where the rules live.** The denylist and the stop conditions are in the target contract section "Autonomous S22+ research session V1" and in DETAILS "Conditional Autonomous F1". This file adds no authority.

## The `cycle` tool
`cycle` means `python3 workspace/public/src/scripts/revalidation/s22plus_autonomous_cycle_v1.py`, run from the repository root.

Exit codes:
- `0`: ok.
- `1`: a check, qualification or review produced no PASS.
- `2`: a gate refused; nothing started.
- `3`: a stop condition; notify the operator.

Identity: every lease, review, run, close and recover call takes `--driver claude|codex --session <id>`. Use one stable session id per driver session. `CYCLE_DRIVER` and `CYCLE_SESSION` set them for the whole shell.

State lives in `workspace/private/outputs/s22plus-autonomous-session-v1/`:
- `grant.json`
- `lease.json` (owner, heartbeat, `open_effect`)
- `lease.lock`
- `cycle-log.jsonl`

| Command | Purpose |
|---|---|
| `cycle status` | JSON plus one line: lease, open effect, unclosed dispatches, last closed run, today's transfers, grant, remaining runs, precondition, contract adoption |
| `cycle grant show` | Show the grant state |
| `cycle grant record` | **Operator only**, in their own terminal; reads the line from `/dev/tty` |
| `cycle lease take\|heartbeat\|release` | The single device lease; stale after 15 min without a heartbeat |
| `cycle note --step <s> --result <r> [--run-id <id>] [--detail <json or text>]` | Append a cycle-log line: topic choice, reasons, observations |
| `cycle review <dir>` | Run the automated independent-model denylist review as a recorded subprocess |
| `cycle denycheck <dir>` | Mechanical denylist check of the flashed BOOT payload, plus the recorded-review check |
| `cycle qualify <dir>` | H0 tests, VM, isolated Odin, denylist check, seal |
| `cycle run <dir> [--prepare-only]` | Register, prepare the task, readiness, session approval, dispatch, wait |
| `cycle close` | Close the open run through the task tool; clears the open effect only on `ANDROID_CLOSED_HEALTHY` |
| `cycle recover` | The original owner's recovery route for an open effect; also used by a successor driver on a stale lease |

## Cycle (one run)
1. **Status.** Run `cycle status`.
   - If an effect is open and not yours, run only its recovery route (`cycle recover`), never a new run.
   - If `session_contract` is `NOT_ADOPTED` or the grant is invalid, do H0 work only.
   - If `remaining_runs_today` is 0, follow "Backoff" below.
2. **Lease.** Run `cycle lease take`.
   - It refuses while another driver's heartbeat is live.
   - A stale lease is taken only when no effect is open. Otherwise it refuses and points to `cycle recover`.
3. **Topic.** Pick the first unmet item in GOAL.md "Autonomous frontier".
   - A healthy negative result selects a changed comparison.
   - After 3 equal failures of one approach, change the approach or the topic.
   - Record the choice and its reason before building: `cycle note --step topic --result CHOSEN --detail '{"topic": "...", "reason": "..."}'`.
4. **Build.** Build the candidate in its own directory under `workspace/private/outputs/` (see "Building a session candidate").
   - Every candidate is a watchdog-family board: the watchdog-armed kernel, the early one-shot permit, the guardian and the standard return route.
   - Its delivery has `variant` `SESSION` and `steps` `null`.
   - Cross-compile with `aarch64-linux-gnu-gcc` and verify with `file`.
   - Delegate per the orchestration rules. Add a rebuttal review only when shared runner or guard code changes.
5. **Manifest and review.**
   - Write `cycle-candidate.json` (format below) and run `cycle denycheck <dir>`. Fix every mechanical `FAIL` first.
   - Then run the review: `cycle review <dir> --driver <claude|codex> --session <id>`.
     - By default this runs Gemini from a staged copy directory: `agy --model gemini-4-carbon-medium --mode plan --sandbox --output-format json -p=<prompt>`.
     - Another reviewer can be set with `--reviewer '{"family": "...", "model": "...", "argv": [..., "{prompt}", ...]}'` or with `CYCLE_REVIEWER`. It must be a different model family from both drivers; Claude and Codex families are refused.
   - Never write `denylist-review.json` yourself. A hand-written file is rejected.
   - A `BLOCK` verdict is recorded and blocks the transfer: change the candidate and review again.
6. **Qualify.** `cycle qualify <dir>` runs the manifest steps in order:
   - H0 tests;
   - the VM, which needs tap `aptlan0` (if the tap is missing the result is `INCOMPLETE` and nothing is sealed);
   - isolated Odin (bwrap);
   - the denylist check, which needs the recorded review;
   - the seal.

   On failure, fix and repeat. Qualification never causes a device effect.
7. **Run.** `cycle run <dir>` checks these gates:
   - the lease is held and no effect is open;
   - the grant is valid and the daily cap is not reached;
   - no dispatch is unclosed and no recorded precondition is failing;
   - the contract heading is present and W3 has qualified;
   - the latest qualification is `PASS`, with unchanged manifest and AP sha;
   - the denylist check is `PASS`.

   Then it does the following, in order:
   - registers the session release beside the sealed delivery (`session-release.json`), once per candidate, so a candidate is never replayed;
   - prepares the task in a new owner `workspace/private/outputs/s22plus-autonomous-run-h0-YYYYMMDD-N/` (task-1, recovery mode `automatic`);
   - runs the readiness D0, which also records `session-properties.json`;
   - checks the device precondition;
   - writes `session-approval.json`;
   - records the open effect and the `dispatch STARTED` log line;
   - starts the reviewed terminal dispatch and waits for its result.

   The lease heartbeat is refreshed inside the readiness, dispatch and recovery waits, so a run longer than 15 minutes keeps its lease.
8. **Close.** `cycle close` closes the task through the task tool. Then commit, as the driver, the run report under `docs/reports/` and the GOAL.md update. Panel and visual facts stay unobserved unless the operator reports them.
9. **Lease upkeep.**
   - Outside `cycle run` and `cycle recover`, run `cycle lease heartbeat` at least every 10 minutes.
   - Run `cycle lease release` at the end of a turn that will not continue. It refuses while an effect is open.

## Building a session candidate
Start from the WATCHDOG_W3 recipe. Copy each template into the candidate directory before running it, because these scripts write receipts beside themselves. Never run another driver's harness in place.

| Template | Purpose |
|---|---|
| `workspace/private/outputs/s22plus-wdt-h0-20261208/w3-stall/prepare-w3.py` | Derives a participant from the packaged W12 participant |
| `workspace/private/outputs/s22plus-wdt-h0-20261208/w3-stall/package-w3.py` | Packages the AP (uniLoader + Image + DTB + initramfs in the BOOT kernel member) and runs the isolated Odin parse (`odin_bwrap.py`) |
| `workspace/private/outputs/s22plus-wdt-h0-20261208/w3-stall/w3-vm.py` | QEMU qualification with a modeled Gunyah watchdog; needs `aptlan0` |
| `workspace/private/outputs/s22plus-wdt-h0-20261208/release-seal/seal-watchdog.py` | The seal; for a session candidate it writes `variant: "SESSION"`, `steps: null` and no `predecessor` |
| `workspace/private/outputs/s22plus-wdt-h0-20261208/kernel-build.sh` | The watchdog kernel |

Base inputs:
- **Kernel:** the WATCHDOG_W12 Image `workspace/private/outputs/s22plus-wdt-h0-20261208/w12-usb-first/kernel/arch/arm64/boot/Image` (sha `6f6cc159…`). It is built from the base1 tree `workspace/private/analysis/s22plus-base1-tree` with the SMP v1 config. It is also the diff base for the kernel config.
- **DTB:** `workspace/private/outputs/s22plus-smp-v1-20261203/candidate/loader/source/blob/dtb` (sha `2c9f4152…`). It is also the diff base for DT.
- **Watchdog modules.** Use the exact eight-CPU registrar and driver from the [qualified W3 USB trial](../reports/S22PLUS_W3_USB_2026-12-13.md#attended-w3-usb-result). Under `workspace/private/outputs/` these are `s22plus-wdt-lifecycle-h0-20261213/mod/g0q_wdt_lifecycle.ko` and `s22plus-wdt-h0-20261208/w12-usb-first/hw-module/gunyah_wdt.ko`. The runner requires the exact module names and SHA-256 digests.
- **Station tree and LAN plan:** those of the closed panel-off drain run, `workspace/private/outputs/s22plus-oled-off-h0-20261207/r4/delivery.json`.
- **Host owner:** `workspace/public/src/mainline/s22plus_wdt_h0/watchdog_owner.py`, variant `SESSION`.

`delivery.json` uses schema `s22plus-mainline-watchdog-delivery-v1`. The fields are those `seal-watchdog.py` writes:
- `variant`, `ap`, `member`, `odin`, `image`;
- `runtime_sources`: `init`, `transport`, `reg.ko`, `driver.ko`, `kernel`, `initramfs`, `dtb` and any candidate module;
- `credentials`, `wifi_key`, `binding`, `network`;
- `port` 47649, `control_port` 48479, `lan_plan`;
- `steps` (`null` for `SESSION`), `qemu`, `qualification`;
- `kernel` (config, cmdline, `gunyah_watchdog`, `lockup_detectors`);
- `authority` (false), `device_actions` (0).

The M4 runner verifies it (`s22plus_mainline_m4_v1.binding`). `watchdog_owner.variant_of` checks the variant, steps and ports.

The guest wire for `SESSION` (host owner `watchdog_owner.py`):
- Wi-Fi switch request before guest 110 s, then USB/TLS `W12REQ01`/`W12HEL01`/`W12ALLOW`.
- One `W12STEP1` ping at least every 20 s while the experiment runs. The host TLS timeout is 25 s. The host acknowledges each ping with `W12CONT1` until guest boot time 780 s, then with `W12STOP1`.
- `W12DONE1` after the post-experiment disarm.
- If the link ends first (a hang or a bite), the host records `session-lost.json` and then the re-entry boot's refusal.

## Device precondition
Every session readiness checks these mechanically. If they fail, the runner refuses the grant and `cycle run` refuses before any effect.
- `ro.boot.debug_level` is `0x4f4c` (LOW). At LOW, a panic or watchdog reset reboots instead of stopping at the RDX upload screen.
- The battery temperature is between 0 and 45 °C (`/sys/class/power_supply/battery/temp` 0..450), as the last original-A health read records it before each candidate transfer.

The operator confirmed Upload Mode Disabled in SysDump on 2026-12-08. The tool does not read it.

## Operator-only environmental blocks
These cannot heal themselves. For each one, finish the H0 work that is still possible: build, review and qualify candidates that need no VM. Then record the block with `cycle note --step block --result <reason>`, mark the Codex goal `blocked` (or end the Claude loop) and notify the operator. Do not loop on them.
- `DEBUG_LEVEL_NOT_LOW`: the device debug level is not LOW.
- The tap `aptlan0` is missing (it is lost on host reboot) and no qualified candidate is left.
- `BATTERY_TEMP_OUT_OF_RANGE` lasting longer than 2 h. Re-check with a readiness at most every 30 min until then.

## Backoff
When `remaining_runs_today` is 0, do H0 only: build, review, qualify, write reports. Then wait until local midnight. A Claude `/loop` schedules its next turn after 00:00. A Codex `/goal` ends the turn with a note rather than polling. Never transfer early.

## Denylist check
`cycle denycheck` reads the candidate's `AP.tar.md5` itself:
- It decodes the single `boot.img.lz4`.
- It parses the boot v4 header. Only the Samsung `SEANDROIDENFORCE` marker and the AVB vbmeta/footer may follow the boot signature.
- It splits the BOOT kernel member into the uniLoader bytes and the embedded Image, DTB and initramfs.

Mechanical classes:
- **payload_only_boot:** the AP is exactly one `boot.img.lz4` with the manifest sha and the MD5 trailer.
- **boot_binding:**
  - The flashed kernel member embeds the manifest `kernel` Image, `dtb` and `initramfs`, each exactly once, with zero gaps.
  - The flashed `/init` is the manifest `init`.
  - Every concatenated initramfs segment (newc, zero padding, or one compressed stream) parses to EOF; non-zero trailing data fails.
  - Members compressed as gzip, xz, lzma, bzip2, zstd or lz4, and nested archives, are opened. An lzo payload, or any other payload that cannot be opened, fails.
  - A boot ramdisk other than the retained base ramdisk is inspected the same way.
  - The flashed Image must carry its kernel config (`CONFIG_IKCONFIG`), and the pinned diff base must be present.
- **block_references:**
  - A string scan of every flashed file for block-device and partition names. Reads and writes are not told apart.
  - A file is exempt only by sha: as the code-pinned reviewed UFS admission (`g0q_ml030`), or under the manifest `reviewed_files`. The `reviewed_files` entries then fall to the `storage_partitions` review.
- **module_allowlist:**
  - Modules are relocatable AArch64 ELF objects, embedded ones included, identified by `name@sha256` of their ELF bytes.
  - A module is known only if both the name and the sha are in `s22plus_autonomous_module_allowlist_v1.json`. A known name with other bytes is unknown.
  - The pinned `g0q_wdt_lifecycle` and `gunyah_wdt` modules are required.
  - Modinfo outside a module ELF fails.

The known list is not a gate. Each unknown module, and every `NEEDS_REVIEW` class, needs a PASS in the recorded review. The `NEEDS_REVIEW` classes are:
- secure-world, hypervisor and modem memory;
- PMIC, charger, battery and thermal protection, and rails;
- panel MTP/OTP and DCS;
- clocks and PLLs;
- sustained static image;
- Android configuration;
- the watchdog permit, guardian and return route;
- `storage_partitions`, which covers:
  - `reviewed_files`;
  - block device nodes in the initramfs;
  - UFS MMIO `0x1d84000` references;
  - built-in storage and QFPROM kernel configs;
  - the kernel config diff and DT difference against the pinned base. `cycle denycheck` reports all of these as facts.

A missing review, a non-matching review, or a review whose inputs changed gives `BLOCKED_REVIEW_REQUIRED`, and the transfer is blocked. No human review is needed per run.

`cycle review` stages its inputs and records the result:
- **Staged inputs:**
  - the manifest `sources`, `overlays` and `diff_base`;
  - the flashed kernel config, DTB and config diff;
  - the pinned base config and DTB;
  - the inspection facts.
- **Run:** it runs the reviewer in the staged directory with the prompt that lists the classes and unknown modules, and keeps raw stdout and stderr.
- **Records:**
  - `cycle-review/attempt-NNNN/receipt.json`, holding the reviewer family, argv template, return code, raw pins and the `reviewed_sources` map `{path: sha256}`;
  - `denylist-review.json`, written only by the tool;
  - a `review RECORDED` cycle-log line.
- **Re-checks by `cycle denycheck`:**
  - It re-derives the verdict from the raw stdout.
  - It requires the log line.
  - It recomputes every reviewed input's sha.

`cycle-candidate.json`:
```json
{"schema": "s22plus-cycle-candidate-v1", "candidate_id": "<name>",
 "ap": "<path>/AP.tar.md5", "ap_sha256": "<sha>", "init": "<path>/init", "initramfs": "<path>/init.cpio.gz",
 "kernel": "<path>/Image", "dtb": "<path>/dtb",
 "sources": ["<candidate source dir or file>", "..."], "overlays": ["<dtbo or dts>"], "diff_base": ["<base tree or file>"],
 "odin_result": "<path>/odin/result.json", "seal_result": "<path>/delivery.json",
 "reviewed_files": {"<initramfs member>": {"sha256": "<sha>", "reason": "<why its block reference is benign>"}},
 "steps": [{"name": "tests", "class": "h0", "argv": ["..."], "cwd": "<dir>", "timeout": 3600},
           {"name": "vm", "class": "vm", "argv": ["..."]},
           {"name": "odin", "class": "odin", "argv": ["..."]},
           {"name": "seal", "class": "seal", "argv": ["..."]}]}
```
Rules for the manifest:
- Paths are absolute or relative to the candidate directory.
- A step that names `adb`, `fastboot`, `odin4` or `heimdall` is refused, unless it is an Odin step inside `bwrap --unshare-all --tmpfs /dev`.
- The Odin result must be `ODIN_ACCEPTED_AP_NO_DEVICE`, with 0 device actions for this AP.
- The seal delivery must name this AP.

## Stop (notify the operator, mark the Codex goal `blocked`, end the Claude loop)
Stop only for these:
- Automatic recovery is exhausted without exact healthy Android: `cycle close` or `cycle recover` exits 3, or a run result is waiting for a physical Download.
- There is evidence of a denylisted effect.
- The grant has expired or the operator stopped the session.
- One of the operator-only environmental blocks above, after the possible H0 work.

Everything else is recorded and the cycle continues: a refused, skipped or failed experiment, build, test, review or qualification. Physical recovery is never automated: a needed key, cable or power action is a stop.

## Recovery and successors
A driver that finds an open effect on a stale lease runs `cycle recover`. It first checks the original owner's readiness, dispatch, continuation, recovery and health workers. While any of them is running or unreadable, it refuses without touching `lease.json`.

Otherwise it takes the lease for recovery, keeps the open effect, and then:
- if the start raised before the backend opened any grant, clears the effect (`CLEARED_NEVER_GRANTED`), because no device effect could follow;
- if the original owner already closed, closes the run;
- otherwise dispatches the original owner's own route: health-only if an original-A transfer intent exists, else the stopped owner's original-A recovery;
- then closes.

It never repeats or resumes another driver's experiment.

## Carried lessons (kept in the repo so any driver has them)
- **Single BOOT partition.** S22+ BOOT is a single partition (no A/B). A reset reboots the same candidate; the early permit makes that safe.
- **DSI0 autorefresh.** ABL leaves INTF1 autorefresh 0x80000002 on. To drain it, clear TE bit20, then AR bit31, then poll the write line. CTL_STATUS bit0 means idle.
- **Splash buffer.** 0xb8000000, 1080x2340 a8r8g8b8, stride 4320, no-map.
- **Host isolation.** Odin runs via bwrap (userns via its AppArmor profile). The VM needs tap `aptlan0`, which the operator creates and which is lost on host reboot.
- **Foreign harnesses.** Codex harnesses write receipts beside themselves: copy them before running.
- **Cross-compiling.** Use `aarch64-linux-gnu-gcc` and verify with `file`.
- **CPU selection.** Derive a CPU number from `/sys/devices/system/cpu/online`, not from `get_nprocs() - 1`. They agree only while CPUs 0..n-1 are contiguous and online, as on SMP v1.

## Cycle log
`workspace/private/outputs/s22plus-autonomous-session-v1/cycle-log.jsonl` holds one fsync'd line per step: time, driver, run id, step, result and detail. The tool writes the lease, grant, review, qualify, run, readiness, dispatch, recover and close lines itself. The driver adds topic choices, blocks and observations with `cycle note`.

## Driver prompts
- Claude: `/loop Run one S22+ autonomous cycle per docs/operations/S22PLUS_AUTONOMOUS_CYCLE_V1.md`
- Codex: `/goal Advance the S22+ GOAL.md autonomous frontier by running cycles strictly per docs/operations/S22PLUS_AUTONOMOUS_CYCLE_V1.md (re-read it every turn), verified by each run's closed record and committed report, while preserving the revision-135 denylist and the device lease. Mark blocked only on the runbook's stop conditions and operator-only environmental blocks; mark complete only at grant expiry or when the frontier list is done.`
