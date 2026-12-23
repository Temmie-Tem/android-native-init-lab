# S22+ base v2 USB ACM console · H0 · 19 December 2026

**Status: VM-qualified, inert. Nothing here is admitted to the handset.**
Branch `base-v2-acm`, based on main `df7bec633f` (revision 167).

No handset, adb, Odin, USB host device, terminal gateway or contract
file was touched. The live BV2-12H run kept going while this work ran.
Builds and VMs ran under `nice -n 19 ionice -c3`, one VM at a time,
with 2 vCPUs.

## Who did what

Codex (gpt-6.3-astra, xhigh) did steps 1 to 3 below.

1. Fast-forwarded the branch to main.
2. Diagnosed the earlier VM resets.
3. Built the revision 167 board and carrier.

The OpenAI content filter then flagged the run that was about to start
the stream trial. Following the lab rule, Claude ran the trials, fixed
the test and wrote this report without rephrasing the request to Codex.

## What is built

| Part | Change |
| --- | --- |
| Kernel config | `CONFIG_U_SERIAL_CONSOLE=y`. The command line adds `console=ttyGS0,115200` ahead of `console=tty0` (`acm/console.config`). |
| Gadget | Adds an `acm.console` function, with `console=1`, to the existing composite. NCM stays the first function (`acm/board.py`). |
| PID1 notes | A best-effort `/dev/kmsg` writer, `acm_note()` in `acm/boot.inc`. It writes only fixed stage names and integers. It uses `O_NONBLOCK`, never opens ttyGS0, never reads host input and never fails PID1. |
| Note points | `acm-unavailable`, `exec-errno` before helper `_exit(82)`, `guardian`, `usb-peer`, `service`, and the final `status` (`acm/board.py:31–43`). |

`/dev/console` still points to tty0. Ordinary PID1 stderr therefore
does not reach ACM. Only kernel messages and `acm_note` lines do,
through the printk console.

Artifacts are in `workspace/private/outputs/acm/` of this worktree.

| Artifact | SHA-256 |
| --- | --- |
| Kernel Image | `ac4f605ad97d25cfc7c8358c77dd1e7c53ef184aae87f91b3e9267d138db4591` |
| Board archive, revision 167 | `3a2b76140923e8005f9fa32d6f69f585356395cdb4a0b1235b0f3b2e2cd79a3f` |
| Inert BOOT (`carrier-r167`) | `5a00401cf3e422695a8117a10f9ec7ab542cced64b7b3c1607bb597a198a5ff4` |
| Inert AP (`carrier-r167`) | `95d5198a4644613563d05d91c242b88e9e63a0088693a75673c36c3be3014bb7` |

The board passed the ELF layout check that was added after the 02:24
failure. The check covered 109 members, 63 ELF files and 50 resolved
dependencies, across the station, wpa, early and service views. The
root loader now resolves before `/run/net` exists.

## The earlier VM resets were harness faults, not ACM faults

There were two separate causes, both confirmed by Codex with shell
tracing and an independent panic observer.

- **trial-direct-2.** `ls /dev/virtio-ports` failed under `set -e`. PID1
  exited with status 1, and the kernel panicked before the ACM open.
- **trial-direct-1.** `stty` waited for echoed output to drain. Setting
  raw mode right away let 8,331 bytes through, including an explicit loss
  marker.

The current VM drives the virtual PC over PL011. A virtio pipe carries
only the tty reads (`acm/vm.py`). USB is dummy_hcd → CDC ACM inside
the guest. This is a substitute for the PC, not physical USB.

## VM results

| Trial | Result |
| --- | --- |
| `stream02` | One boot with no reset. Open → close → reopen worked. Kernel bytes (`Linux version 7.2.11-g0q-ram-h0`) and PID1 notes arrived in order. Loss markers `[missed 8434 bytes]` and `[missed 28736 bytes]` appeared where the reader was away. 17,193 bytes were received and the guest powered off cleanly. `result.json` `50a18d44…` |
| `absent01` | No gadget host. The boot completed on schedule, and progress to completion took ≥ 5.5 s. No reset, and nothing was read. `cf1d3a53…` |
| `unread01` | The host was attached but never opened the tty. The boot was not blocked, with no reset. `0ac33c40…` |

`python3 -m unittest tests.test_s22plus_base_v2_acm` ran 5 tests, all OK.

There was one fix. `board.py` prepends directories that hold another
`vm.py` (`mainline/s22plus_wdt_h0/session/vm.py`), so `import vm` in the
test loaded the wrong module. The test now loads `acm/vm.py` from its
own path.

## Ordering: what the handset would actually show

Source facts:

- **Buffer.** The console keeps an 8 KiB kfifo (`u_serial.c:85,1098`).
  Bytes that do not fit are counted in `missed`
  (`u_serial.c:1010`). They are reported as `[missed N bytes]` once
  the host reads (`u_serial.c:971–977`). The printk replay into a newly
  registered console therefore preserves at most about 8 KiB before
  the gap.
- **Gadget timing.** The console exists only after PID1 creates the
  gadget. On the handset, the PC sees nothing until the UDC is bound
  **and** the single MAX77705 COM_USB write routes D+/D−.
- **BV2 order.** BV2 binds the UDC only after WLAN permission and the
  second readiness check. The COM_USB write follows the bind, inside the
  120 s peer window. See the BV2 report table "BV2 stage after successful
  filter exec", `docs/reports/S22PLUS_BV2_12H_ACTIVATION_H0_2026-12-18.md`.

Consequences:

1. **The earliest ACM output on the handset** comes at the same moment
   NCM enumerates. In run 2 that was within about 45 s of install. From
   then on, kernel and PID1 notes stream live. Up to 8 KiB of earlier
   printk is replayed first, then a loss marker.
2. **The 02:24 `/l1-filter` ENOENT would still have been invisible.** The
   observer died before WLAN, so no UDC bind and no COM_USB write ever
   happened. ACM fixes visibility only for failures after USB is up.
3. **Making early failures visible needs an ordering change.** The
   smallest one would move a console-only gadget bind, and the existing
   single COM_USB write, to just after guardian establishment, ahead of
   the WLAN-gated stages. This keeps the write count at one, but it moves
   the write's place in the sequence. That contradicts the current
   "WLAN permission before USB" rule. **It needs an operator contract
   decision and is not implemented here.**
4. **The other way is to keep the order and persist the failure for
   Android to read after return.** pstore is disabled in the N kernel, and
   the retained-log channels are contract-blocked. This is not pursued.

## What a handset trial needs

- An admitted image. The inert carrier above is not sealed or registered.
- A contract registration, as BV2-12H had: owner, seal, one attended
  operation, independent diagnostic path (Wi-Fi), and reviews.
- If item 3 is wanted, the ordering change goes into the same contract
  revision.
- PC side: read `/dev/ttyACM*` raw (`stty raw -echo`) with a reader that
  never writes to the gadget.

## Open questions

- Should the ACM console ship in the next base image as is, with
  visibility only after USB is up? Or should it wait for an ordering
  decision on item 3?
- Physical USB behaviour, such as the composite on the real DWC3 and the
  host driver binding cdc_acm next to cdc_ncm, is unproven. dummy_hcd
  does not prove it.
