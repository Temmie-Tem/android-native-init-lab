# S22+ mainline SMP v1: first uncapped CPU boot

Status: **REVIEW_GATED_CAPABILITY**

The qualified SMP AP is
`2e76657f19bcaeca1275f75c27b06740d305823eea1925348a4503c10e3a9c87`.
Device admission requires independent review of the exact execution closure,
adapter enrollment, and the finite attended parent grant. The base-v1 grant
gives this child no slot.

Precondition: a validated, healthy handset pass of
[base v1](S22PLUS_MAINLINE_BASE_V1.md), closed through Download, verified
original A and fresh rooted health. That pass is recorded as
`PASS_INSTALLED_BASE_V1`, closure
`29a9e89abf5c01ba14412cd531b343ad6982736180e8cc8b4b8f7636e369d3fe`
([report](../reports/S22PLUS_MAINLINE_BASE_V1_2026-12-03.md)). After
it, the [attended server goal](S22PLUS_MAINLINE_SERVER_GOAL_V1.md) may admit
one attended, 1,800-second FYG8 Android-origin boot-only operation on the
reviewed SMP AP. Working physical Download recovery must be verified before
launch. The original FYG8 Android A is
`d2373bf88dda342709440dc3db468f11d80a4593856768a4d8ae402bef215a56`.

## Composition

The candidate is base v1 with one kernel change and one observation change.

1. **One-token Image variation.** The successor Image is built from the
   station source tree and the station seed configuration, with only the
   `maxcpus=1` token removed from the forced `CONFIG_CMDLINE`. `rdinit`,
   `console`, `panic=0`, `cpuidle.off=1`, `clk_ignore_unused`,
   `pd_ignore_unused` and every other token and config symbol are unchanged.
   The config diff against the station seed is exactly that one line. The
   station boot DTB (`2c9f4152421d…`) and the late UFS overlay
   (`33f29234c545…`) are byte-identical to base v1. The module set is rebuilt
   against the successor Image. Its export tables (`Module.symvers`,
   `vmlinux.symvers`) are byte-identical to the station build.
2. **Two authenticated CPU witnesses.** The base proof and the late re-proof
   each read `/sys/devices/system/cpu/online` and `_SC_NPROCESSORS_ONLN`. An
   observation is valid only when CPU0 is present, the IDs are unique and in
   `0..7`, and the popcount equals the reported count in `1..8`. Any other read
   fails that proof, which leaves CPU bring-up unverified. The base frame
   (`G0QXRS1`, 356-byte body) carries the first mask at offset 352 under the
   existing response HMAC. A new late record (`G0QCPU01`, HMAC kind 23) carries
   the late witness's binding fields, the SHA-256 of the full base frame, the
   late count and mask, and the diagnostics. The predecessor's frames keep
   their sizes and meanings, and every legacy profile still requires
   `cpus == 1`.
3. **Read-only cpufreq/TSENS diagnostic.** The late record carries, for each
   frequency domain (CPU 0; the first online CPU of 4–6; CPU 7), the
   `related_cpus` membership, the `scaling_driver` name and the
   `scaling_cur_freq` kHz, each with its own errno. It carries 17 named CPU
   thermal zones in millidegrees, resolved by `type` and not by enumeration
   order, each with its own errno or absence. The observer writes no governor,
   frequency, trip point or affinity. CPU, frequency and thermal outcomes are
   reported separately. A frequency reading shows availability at that
   instant. A thermal reading does not show thermal control.

## Exchange

The base exchange is unchanged until the late witness. After it, the guest
sends the 500-byte late record. If either mask is not `0xff`, the guest
sends no further frame and the UFS permit is never sought. The already-armed
child's 555-second fallback is then the only return. With two `0xff` masks the
base-v1 exchange continues unchanged. The return digest additionally chains
the base-frame hash and the late-record hash after the base-v1 digest, so an
early return proves the same two samples the host decoded.

The host decodes both witnesses only from sealed raw captures, through
`smp_wire.rederive`. On the handset it uses the unchanged physical entry
`verify.verify_capture`. The retained VM uses `verify.verify_vm_capture`, the
same decoder over the same sealed-capture handle. The same sealed bytes
rederive the same verdict.

## Outcome

- **CPU result.** `STABLE_EIGHT` (both masks `0xff`) discharges the CPU part
  of the milestone. `PARTIAL_MASK` (a consistent smaller mask) is a valid
  scientific negative with its exact IDs. `CHANGED_MASK` reports both values
  and no stable-eight claim. A missing or invalid witness is `NO_PROOF`.
- **Full pass.** `STABLE_EIGHT`, then on the same boot the base-v1 installed
  PID 1, USB SSH, LAN SSH, write-free final gate sample, verified early
  digest-bound return, original-A restoration and fresh rooted Android health.
- **Recovery.** A stall before the reset child forks (guest BOOTTIME 120 s)
  has no automatic return. Attended physical Download is that path and must
  stay usable throughout. The 555-second fallback, the single reset owner,
  continuous attendance, the fresh exact grant and final Android health
  apply unchanged. No effect, intent or transfer replays.

## Host qualification scope

The retained QEMU `virt,gic-version=3` runs exercise generic PSCI/SMP, the
wire format, timing logic and userspace concurrency at 1, 4 and 8 vCPUs.
They cannot qualify FYG8 `CPU_ON`, g0q interrupt affinity, EPSS, TSENS,
physical UFS shutdown or Samsung Download.
