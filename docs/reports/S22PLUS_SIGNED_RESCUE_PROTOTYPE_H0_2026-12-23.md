# FYG8 signed rescue prototype · 23 December 2026

**H0 only. Keep stock RECOVERY and Android in service.** The host model
checks signed files and makes update and rollback decisions. It creates no
bootable payload and has no device, transfer, network or reboot path.
[Base v2 L4](../operations/S22PLUS_BASE_V2_CAPABILITY.md#l4--resident-mainline-with-recovery-fallback)
is inactive. It supersedes the [December 16 alternatives](S22PLUS_INDEPENDENT_RESCUE_DESIGN_H0_2026-12-16.md)
for this design. Use separate RECOVERY, two uncleared launches and a controlled
fallback. Do not rely on a pre-armed latch, kexec or a second BOOT partition.

## Which image can run

**Measured here.** Read-only checks of the retained FYG8 raw AP files for
SM-S906N / g0q / S906NKSS7FYG8 reproduced all four [stock hashes](S22PLUS_FYG8_ABL_DT_HANDLING_H0_2026-10-27.md#inputs).
BOOT is 100,663,296 bytes with header v4. RECOVERY is 104,857,600 bytes
with header v2, 4,096-byte pages and SHA-256
`93fac06ca79bf4b365b25a8d49902bc41aba112ea253c30880c90e314d7895d4`.
Its 7,777,237-byte recovery overlay at offset 85,094,400 equals the DTBO
image prefix. Its 1,721,428-byte DTB equals the vendor_boot DTB section.
These are stock layout measurements, not capacity tests of a new build.

**Retained observations.** [FYG8 was unlocked and orange](S22PLUS_FYG8_DISABLED_VBMETA_LIVE_2026-07-06.md).
[Stock recovery ran](S22PLUS_FYG8_P319_USB_EXTERNAL_CORPUS_AND_RECOVERY_CONTROL_H0_2026-08-23.md).
A [non-stock v2 recovery ran with disabled vbmeta](S22PLUS_TWRP_RECOVERY_INFRA_LIVE_2026-07-06.md).
That configuration also [looped back to recovery](S22PLUS_STOCK_VBMETA_BOOT_RECOVERY_LOOP_FIX_2026-07-06.md).
This is historical evidence only. No TWRP binary is a build input, verifier
or recovery dependency.

**Inferred.** The [FYG8 ABL analysis](S22PLUS_FYG8_ABL_DT_HANDLING_H0_2026-10-27.md#recovery-entry)
supports a self-contained v2 RECOVERY carrier with its own kernel, ramdisk,
ABL-facing DTB and recovery overlay. ABL skips vendor_boot on that path.
Build the loader and mainline g0q payload from reviewed sources. Keep the
loader's Linux DTB distinct from ABL's inputs. Leave BOOT for mainline.

**Unknown.** No evidence shows ABL will launch this particular carrier with
verification settings unchanged, preserve it through Android boots, or
authenticate our Ed25519 key. An unlocked BOOT success cannot settle that.
Keep vbmeta unchanged. The offline signature lets a trusted PC check the
frozen rescue before installation and lets trusted rescue check a repair.
A replaced rescue could replace its own verifier. No hardware root of trust
or whole-media rollback resistance is claimed.

## Measured host behavior

[Model](../../workspace/public/src/platform/base_v2/signed_rescue_h0.py) ·
[Tests](../../tests/test_s22plus_signed_rescue_h0.py)

* The caller supplies the pinned Ed25519 public key and expected destination.
  The signature covers one compact, sorted ASCII JSON manifest. Reconstruction
  from fixed names and actual bytes binds format, state schema, target, role,
  logical slot, generation, rollback manifest digest, lengths and SHA-256.
  The signed set includes the whole image, kernel, Linux DTB, modules and
  initramfs, plus either the paired root or both ABL-facing recovery inputs.
  RECOVERY uses `ram`. Slots `a` and `b` denote roots on native_data only.
  For RECOVERY the PC must supply a positive minimum generation from
  independent policy. Equality passes. No default floor or new key is inferred.
* `stage_root` checks the inactive slot, a generation above the high-water
  mark, a signed pointer to the recorded good pair and a matching readback.
  It saves the signed pending manifest in the trusted operation directory.
  The model assumes acceptance advances the floor to this generation.
* `check_repair` checks that manifest again against the pending identity,
  generation, slot and rollback pointer. Only `rescue-pending` with two spent
  attempts can select the exact signed predecessor below the floor. Success
  preserves the floor and failed attempts. `pair-verified` grants no reset.

### Independent review follow-up

**Measured.** Eight new regression tests failed on the original implementation,
including ten re-signed carrier subcases. Two callers both succeeded. A
process exit before readback let the parent reuse its stale snapshot. A
further test caught a source file moved into the destination during the fix.

| Review | Result and limit |
| --- | --- |
| 1, 2 · restart and race | Confirmed. Every caller uses the same pre-existing private operation directory. Exclusive creation of `repair-spent` gives one winner. File sync and directory sync precede simulated repair readback. Even an empty intent blocks reuse. A forced child exit, a two-caller race and an injected directory sync error now pass. |
| 3 · destination and durability | Confirmed for arbitrary file copies. Readback must match the open directory for the operation's `slot-a` or `slot-b`. A torn copy cannot publish pending state. Tests supply those files. There is no BOOT or root writer, media flush or evidence that an active root survives a real write. |
| 4 · carrier contents | Confirmed. Parse Android v4 BOOT or v2 RECOVERY header and section bounds. Require one non-overlapping occurrence each of kernel, Linux DTB and initramfs inside the loader extent, following the [existing packaging check](../../workspace/public/src/platform/base_v2/package_l0.py). Compare v2 ABL DTB and overlay bytes at their parsed offsets. A decoy outside the loader fails. This checks inclusion only. Loader execution, module extraction and compatibility remain unproved. |
| 5 · pending provenance | Confirmed for substituted identity. The saved signed manifest must match the snapshot before consumption. Actual first rescue entry, two launches and freshness of the trusted state are still caller assumptions. |
| 6 · old rescue | Confirmed. Missing, invalid and too-high minimum generations reject the signed fixture. A deployment still needs an independently pinned exact build. |
| 7 · mutable paths | Confirmed. Open every member relative to a pinned directory before reading. Keep all source descriptors through readback, reject links and check membership, inode and change time before success. No data is reopened by bundle pathname. |
| 8 · independent Download | Valid deployment blocker. Host tests cannot exercise the handset failure paths below. |

**Limits.** The operation directory must remain trusted, stable and shared
across restarts. Deleting or rolling back that directory defeats local
consumption. The crash test covers process loss on the host. Power-cut
persistence on UFS, independent boot history and the L4 alternating records
remain untested. Synthetic header fixtures contain no executable loader or
real device tree. Each component is capped at the image size for H0.

**Validation.** Both Python files passed `py_compile`. All 30 host tests
passed using temporary files and per-test in-memory throwaway keys.
No VM or handset run.

```sh
python3 -B -m unittest discover -s tests -p 'test_s22plus_signed_rescue_h0.py'
```

## Download coverage and the first irreversible step

**Inferred plan, conditional on working Download, storage and verified restore
bytes.** [Normal BOOT returns](S22PLUS_SESSION_IDLE_2026-12-14.md) have
physical evidence. Independent automatic return after changing RECOVERY
remains unknown. Until retirement the [original PC owner](../operations/S22PLUS_BASE_V2_CAPABILITY.md#independent-android-restoration-before-retirement)
must reach or retain bound Download without guest or operator help, with
writers quiescent, selector safe and budget left. Restore stock RECOVERY
first, then original-A BOOT, each separately reserved and single-use. Omit
only a proved untouched exact partition when the binding allows. Never
replay an uncertain effect or substitute a full firmware package.

| Failure point | What remains recoverable and where it stops |
| --- | --- |
| Invalid input or torn inactive root | No BOOT repair. Keep the good root. Download can restore changed boot partitions only. Shared filesystem damage needs an independent data backup. |
| RECOVERY install interrupted, rejected or unbootable | Spend the install. No rescue entry. With independent Download and stopped transfer, use the reserved stock RECOVERY restore. Original BOOT alone cannot restore stock health. |
| Early loader, DT or kernel hang before counting, bad selector, dead rescue or lost network | Stop launches. Physical Download may still reach the stock sequence. No automatic route is proved for the early hang. |
| BOOT repair cut or uncertain | Spend repair. Prove writer shutdown before independent Download and the stock sequence. Do not boot partial BOOT. |
| Failed normal exit, rollback launch, health or soak | No second exit or launch. The PC still owes the stock sequence even after a successful trial. |
| Stock RECOVERY restore uncertain | Spent. Only already permitted observation can prove stock bytes and safe Download continuity. Otherwise stop before BOOT. |
| Stock RECOVERY proved, original BOOT outstanding or interrupted | Use only an unused BOOT restore. If spent, only allowed observation can prove both images. No repeat of either. |
| Both stock images proved, return or health incomplete | Only remaining return and seven fresh Android health checks. A spent return cannot repeat. Missing closure leaves the operation open. |
| Download unavailable, identity lost, or UFS fails | No assured software recovery. Stop and preserve evidence. Physical access alone gives no transfer authority. |

**Irreversibility.** Nothing here changes the handset. A future selector
trial could already cause implicit ABL PARAM writes. The first deliberate
partition replacement would overwrite stock RECOVERY and immediately break
today's BOOT-only health closure. Its intent is irrevocably spent even if
interrupted. Its bytes are conditionally restorable through Download. Neither
installation nor retirement requires erasing Android. The first truly
irreversible data loss would be overwriting the last recoverable copy of
unique data, for example during an unbacked migration. No such step is
proposed. Restoring boot images cannot undo that loss or guarantee reversal
of implicit firmware effects.

## Staged plan and operator decisions

1. **Offline.** Bind actual v2 layout, extracted payloads, exact extents and
   release catalog. Keep the private signer offline and separate from login
   keys. Prove durable alternating records, intent cuts and stale-state refusal
   before integrating a writer. Qualify storage-absent startup and fault cases
   separately. No production keys or flashable image were made here.
2. **Independent RAM service.** Minimal PID 1 starts panel shutdown, local
   watchdog and power supervision, firewall, USB diagnostic ring and private
   Wi-Fi before bounded `ro,noload` inspection. Keep host identity, restricted
   network material, operator public key, release pin and rollback catalog
   independent of Debian. Use pinned key-only non-root SSH from the management
   PC for named operations. No shell writer, forwarding, password, public
   service, automatic repair or fsck. Qualify a controlled Download exit via
   the [existing restart mechanism](../../workspace/public/src/mainline/s22plus_canary_h0/download-return.h)
   (0x15) from rescue. Guest cooperation cannot cover a dead rescue.
3. **Before replacement.** Resolve the [selector and PARAM effects](S22PLUS_BASE_V2_DESIGN_H0_2026-12-18.md#why-a-pon-request-still-has-storage-effects)
   for stock entry (0x01) and normal exit (candidate 0x14, absent from the
   present DTB). Exclude misc/BCB writes. Prove independent automatic stock
   restoration through every row above, including intermediate resets.
   Early hangs and ambiguous stock restores still block this step.
4. **Only after separate adoption and qualification.** Prove attended stock
   selection and exit, one RECOVERY-only trial and stock restoration before
   retaining rescue. Then test forced failures, one attended BOOT-only repair
   from immutable RAM through a confined writer, and verified readback.
   Commit `return-pending` before the sole normal exit, `return-spent` before
   the immediate successor's single rollback launch, and require 300 s of
   same-boot health before promotion. Preserve failed history and floor.
5. **Operator decisions.** L2 storage and L4 exceptions require separate
   operator adoption after review and coverage. Keep Android until fault
   qualification, separately protected 72 continuous hours on L0–L4 and
   healthy automatic Android closure. Retirement is a further explicit
   decision for that release. Afterwards use bounded RAM diagnostics on
   failure if reachable and physical Download as last resort. Retain the
   stock artifacts and off-device data backup. No erase or resize follows.
