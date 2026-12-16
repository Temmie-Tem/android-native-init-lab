# Common device-action contract details

Status: **BINDING — incorporated into AGENTS.md at common-contract precedence.**

These sections retain the device boundaries, tier definitions,
and delegations. They are not an archive, a lower-priority runbook, or an
activation. Root AGENTS.md binds this file by SHA-256. Changes require updating
that pin and the existing independent review; a stale root pin grants no changed
authority. Interpret paths below relative to the repository root, as in the
original contract. Cross-references such as "boundary 1", "below", and "this
revision" preserve their original scope; no consumed action is renewed.

Read the applicable tier/delegation and any invoked exception before a device
action. A summary in root AGENTS.md does not replace these exact conditions.
Keep target-contract activation and current runner binding separate from the
permission to perform host-only work.

## Permanent Device Safety Boundaries

1. Work only on an explicitly identified operator-owned device. Device effects
   require attendance except the exact A90 resident D1 lane, an exact S20+
   bounded autonomous-research lane, the S22+ pre-F1 autonomous lane, or the
   conditional boot-only F1 lane below, or the single S20+ PMSG ordinary-reboot
   transaction expressly delegated below, or a reviewed bounded machine-controlled
   D1 lane defined below, or the exact S22+ deferred-physical native-baseline
   or proportional-research scope
   exception below, each separately activated by its
   binding target contract. F1 remains attended outside that exact activated
   lane, and authority never transfers between targets.
2. The only partition payload permitted by the ordinary process is **boot**.
   Never send a partition image, raw block write, or flashing operation to
   recovery, vendor_boot, DTBO, vbmeta, vbmeta_system, BL, CP, CSC, super,
   userdata, persist, EFS, sec_efs, RPMB, keymaster, modem, bootloader, or any
   other partition. An exact reviewed D1 action performed through normal
   Android Package Manager or shared-user-storage APIs is an OS-mediated data
   write, not a partition payload; it is permitted only within the closed
   package/file staging rules or the exact S22+ Android-minimal cleanup profile
   below, and never authorizes block or filesystem
   access to a partition mount outside that normal API.
   One narrow S20+ recovery-canary T0 exception is activated only by the exact
   S20+ target contract under the `F2` tier below. It is limited to one
   SHA-pinned candidate and one SHA-pinned exact-stock rollback, each an Odin
   AP with exactly one regular `recovery.img.lz4` member. It transfers no
   authority to TWRP T1, a caller artifact/path/partition, another target, or
   another partition.
   Its first candidate intent permanently consumes that candidate. This
   delegation grants nothing while any common, risk-tier, target-contract,
   runner, hostile-test, independent-review, mechanical-activation, fresh
   preparation, approval, attendance, or physical-recovery gate is absent.
   A second exact S20+ TWRP T1 exception is activated only by the exact S20+
   target contract under `F2-T1`. It is limited to candidate AP SHA-256
   `3ed8498243ff09399ffd93fa3b0e90044a3cfe1709b7204dac53fe190647260f`
   and the same exact-stock rollback AP SHA-256
   `ac9745b642c7fbd950d988671f707e47d58f8e2092464b27a37bede2267d7157`,
   each with exactly one `recovery.img.lz4`. It gains no authority until its
   separate profile, connected owner, hostile tests, target section, risk-tier
   section, independent review, and mechanical activation all close together.
   Preparation must mechanically revalidate the exact completed T0 terminal,
   its source closure, both proved transfers, final stock digest, and current
   serial continuity; documentation of those facts is not a substitute.
   A third exact S20+ TWRP T2 exception is activated only by the exact S20+
   target contract under `F2-T2`. It is limited to candidate AP SHA-256
   `6d10b3154f2e899ee64305f3f3279d7d5243eb917f1fedb413b8f88d22ec88cb`
   and the same exact-stock rollback AP SHA-256
   `ac9745b642c7fbd950d988671f707e47d58f8e2092464b27a37bede2267d7157`,
   each with exactly one `recovery.img.lz4`. Preparation must rederive the
   completed T1 `NO_PROOF` terminal, both T1 transfers, final stock digest,
   exact private T1 observer receipt and bytes, its sole `mtp,adb` distinction,
   and current serial continuity. T1 remains `NO_PROOF`; its evidence grants
   no T2 command before separate review and mechanical activation.
   The separate exact S22+ G2 exception below permits only its native GPT
   metadata replacement and the declared ordinary stock-recovery reset effects.
   It permits no partition-image transfer except the existing boot-only N/A
   roles and grants no generic userdata, EFS, param or misc access.
   The separate exact S22+ native ext4 exception below permits one filesystem
   initialization and fixed witness only within the retained native_data extent;
   all image transfers remain boot only and Android32 userdata is preserved.
   The separate exact S22+ Debian first-boot exception below permits one
   installation into that existing native_data filesystem and its declared
   Debian lifetime. It permits no format, repair, GPT change or Android stage.
   The separate S22+ mainline UFS storage envelope below permits one fixed
   FUA WRITE(10) of one fixed 4096-byte pattern to LBA 62,305,152 of LU 0,
   which no partition covers, only over zeros. It permits no other block,
   LUN, pattern, opcode, partition or repeated write.
   The separate S22+ mainline UFS upstream handover below permits the generic
   UFS driver stack read-only behind a compiled write gate. It permits no
   media, configuration or descriptor write and no mount.
   The separate exact S22+ installed-Debian exception below permits one fresh
   boot of that already completed root, its declared filesystem lifetime and
   one reviewed P399 boot-only normal restoration. It grants no installation,
   format, repair, GPT change, Android stage or replay of prior P401/P399
   effect intents.
   The separate [native-first Debian handoff exception](S22PLUS_DEBIAN_HANDOFF_V1.md)
   below permits one protected admission followed by an installed-Debian
   native_data writable lifetime, basic access and fixed shutdown, with
   physical original-A return. It adds no install, repair, GPT mutation,
   other-partition access or replay of any consumed predecessor.
   The separate [Debian-owned integrated boot exception](S22PLUS_DEBIAN_INTEGRATED_V1.md)
   permits its measured Debian initial PID1, fixed platform/USB/UFS preparation,
   complete protected root admission and one native_data writable installed-init
   lifetime with bounded service evidence, same-boot SSH and fixed shutdown.
   All transfers remain boot only, with physical original-A return and no repair,
   installation, GPT change, other-partition write or consumed-action replay.
   The separate [automatic Debian boot exception](S22PLUS_DEBIAN_AUTOBOOT_V1.md)
   permits its fixed automatic preparation, one bounded early-file lifetime and
   one installed-root lifetime, each after complete protected admission, with
   distinct bounded records and one first-gadget NCM attempt. One fresh N owns
   the startup; physical original-A return, no repair and no replay remain.
   Its separately reviewed [bounded reboot specialization](S22PLUS_DEBIAN_REBOOT_V1.md)
   permits two admitted boots and four exact writable lifetimes, sealed count M,
   one ordinary reboot and final shutdown under the same attended finite owner.
   Each boot retains both complete admissions; no further startup is admitted.
   The separate [bounded cron specialization](S22PLUS_DEBIAN_CRON_V1.md)
   adds only fixed packaged cron lifecycle, one boot-1 integrity report and
   exact boot-2 retention checks inside those same four writable lifetimes.
   Its schedule and bounded temporary-file storage are RAM only.
   The separate [persistent cron configuration specialization](S22PLUS_DEBIAN_CRON_CONFIG_V1.md)
   permits one exact boot-1 cron.d file, one boot-2 integrity report and one
   successful-path unlink of that same configuration inside those four
   lifetimes. Failure cleanup remains RAM only; no installation or repair.
   The separate [Debian Download return specialization](S22PLUS_DEBIAN_DOWNLOAD_RETURN_V1.md)
   retains those four lifetimes and replaces only final power-off with its
   fixed late stock-module preparation and one Download restart after checked
   root read-only cleanup. Exact Download arrival permits one original-A
   transfer within the original final-control deadline; attended physical
   recovery remains required on uncertainty. It adds no partition payload.
   The separate [one offline package specialization](S22PLUS_DEBIAN_PACKAGE_V1.md)
   permits only its sealed hello installation, package-manager transaction
   files and exact post-state verification within those same native_data
   lifetimes. It retains the installed package, never repairs or retries a
   failed transaction, and adds no other-partition writer.
   The separate [USB HTTPS APT specialization](S22PLUS_DEBIAN_APT_V1.md)
   adds only its signed tree acquisition, one fixed APT transaction, sealed
   cumulative hello/tree state and per-boot RAM-only clock handoff within
   those same lifetimes; no package retry, repair or other-partition write.
   The separate [fixed native_data journal recovery exception](S22PLUS_NATIVE_JOURNAL_RECOVERY_V1.md)
   permits only one sealed internal JBD2 replay and exact journal/primary
   superblock finalization on entry 41. It adds no ordinary fsck repair,
   reinstall, formatting, GPT mutation or other-partition payload.
   The separate [Debian logger-only stage probe](S22PLUS_DEBIAN_STAGE_PROBE_V1.md)
   narrows stock retained-RAM observation to one logger module and measured
   early parent/stage records, with no USB/platform/UFS/storage work, direct
   RAM mapping or block-backed data write; original-A return remains attended and physical.
   The separate [native log calibration](S22PLUS_NATIVE_LOG_CALIBRATION_V1.md)
   adds one fixed root-child stock logger and bounded current/returned retained
   evidence on the retained native carrier, with only RAM node/marker writes,
   no partition command or filesystem data write, and physical original-A return.
   The separate [Debian early file pilot](S22PLUS_DEBIAN_FILE_PILOT_V1.md)
   permits only its fixed bounded native_data directory/file writes and ordinary
   ext4 metadata after fresh clean protected admission, with no installed code,
   replay, repair, format, GPT change or other-partition write.
   The separate [storage-first file sibling](S22PLUS_DEBIAN_FILE_FIRST_V1.md)
   retains that exact file/write surface, with storage before the last six
   platform clients and checked records before their fixed insertion calls.
3. Never use raw host `dd`, fastboot outside the exact S20+ census and
   boot-support exceptions below, partition-table actions, qdl/Sahara/Firehose, RAM dump, EUD/UART
   writes, fuse/QFPROM actions, format operations, or an unreviewed panic/RDX
   path. Only the exact S22+ G2 exception below specializes GPT mutation and
   ordinary stock-recovery formatting for that one target/layout transaction.
   The separate exact S22+ native ext4 exception below specializes formatting,
   filesystem reads/mounts and fixed witness writes only on its sealed entry 41.
   The separate exact S22+ Debian first-boot exception specializes only the
   declared read-only GPT binding, native_data mounts and rootfs writes; it
   authorizes no formatting, repair or partition-table mutation.
   The separate installed-Debian exception specializes only protected checks,
   native_data mount and declared Debian rootfs writes after completed-root
   validation; it adds no formatter, repair, partition-data writer or host
   storage-control command.
   The separate [native root inspection V1](S22PLUS_NATIVE_ROOT_INSPECT_V1.md)
   permits only exact native_data metadata/file reads and a protected read-only
   mount. Its sole block control is partition-only `BLKROSET=1`, retained until
   reboot; it grants no block-data write, flag clear, repair or installed-code
   execution. All image transfers remain boot only.
   The separate [mountless root evidence V1](S22PLUS_NATIVE_ROOT_EVIDENCE_V1.md)
   adds only its fixed bounded private historical-file reads under the same
   exact partition RO protection, including a dirty home-block view without
   mount or journal replay; it permits no filesystem data write or execution.
   The separately reviewed [bootstrap preflight V1](S22PLUS_NATIVE_PREFLIGHT_V1.md)
   permits its fixed automatic read-only preparation, partition RAM RO,
   unprivileged loader checks and sealed-result native observer only. It adds
   no filesystem data write, repair, installation or Debian PID 1 handoff.
   The separately reviewed [streamed preparation V1](S22PLUS_NATIVE_STAGED_PREFLIGHT_V1.md)
   permits one fixed protected checker/loader command after native health,
   with partition RAM RO and bounded stage evidence. Partial evidence grants
   no completion, recovery or replay. No filesystem write or handoff is added.
   The separately reviewed [readonly root-transition witness V1](S22PLUS_SWITCH_ROOT_WITNESS_V1.md)
   permits one fixed actual-PID-1 switch_root to a pinned RAM executable under
   the readonly native_data root. Partition-only RAM RO remains set; it adds
   no filesystem data write, installed init execution or writable lifetime.
   The separately reviewed [native-first Debian handoff V1](S22PLUS_DEBIAN_HANDOFF_V1.md)
   permits one exact-root protected admission followed by partition-only RAM
   RO clear, a fresh normal native_data RW mount and installed Debian init,
   basic SSH and fixed shutdown. Ordinary writes are confined to entry 41;
   no formatter, repair, extraction, raw block-data writer or other-partition
   write is added. Attended physical original-A recovery remains required.
   The separately reviewed [handoff V2 successor](S22PLUS_DEBIAN_HANDOFF_V2.md)
   admits only its finite declared post-P410 mutable data under otherwise exact
   clean-root checks, then Debian-owned service observation and reconfiguration
   of the same first USB gadget. It adds no repair, reinstall, journal replay,
   other-partition access or renewed consumed effect.
   The separately reviewed [Debian-owned integrated boot V1](S22PLUS_DEBIAN_INTEGRATED_V1.md)
   specializes only the exact fixed preparation, protected current-root checks,
   one partition RAM RO clear/RW mount, installed PID1/service lifetime and
   bounded local records on native_data. Its authenticated compound start,
   fixed continuations and same-g1 access cannot replay after uncertainty.
   The separately reviewed [automatic Debian boot V1](S22PLUS_DEBIAN_AUTOBOOT_V1.md)
   adds only its two sequential admitted native_data lifetimes, exact sealed
   historical-file input, checked same-boot early-file admission and automatic
   installed services/first-gadget attempt. N-transfer intent consumes startup;
   the declared absolute deadline and one-shot recovery owner remain binding.
   The [bounded reboot specialization](S22PLUS_DEBIAN_REBOOT_V1.md) expressly
   replaces only that single-boot lifetime limit with two admitted boots/four
   fixed lifetimes and one ordinary reboot, retaining per-boot absolute device
   deadlines, fixed host windows and the same physical original-A recovery.
   Its separately named pre-build D0 permits only the existing native_data
   node's first 4096-byte read after exact GPT and health admission; no write,
   mount, RO ioctl, node creation or staged helper is added by that read.
   The [bounded cron specialization](S22PLUS_DEBIAN_CRON_V1.md) adds one
   exclusive authenticated native_data report from a fixed packaged-cron job,
   fixed RAM schedule transitions and a bounded RAM `/tmp` mount. It retains
   the same two boots, admissions, original deadlines and physical A recovery;
   it adds no package installation, persistent configuration or repair.
   The [persistent cron configuration specialization](S22PLUS_DEBIAN_CRON_CONFIG_V1.md)
   separately permits only its exact configuration creation, second-boot
   consumption and successful-path retirement. It retains both admissions,
   all original deadlines, no replay and the same physical original-A return.
   The [Debian Download return specialization](S22PLUS_DEBIAN_DOWNLOAD_RETURN_V1.md)
   separately permits its exact five stock modules and literal Download
   restart from the final RAM SysV hook after verified root-superblock RO.
   It includes the declared stock NODUMP/disable_sdi, FULLDUMP and
   SEC_DEBUG_MODE initialization effects. It authorizes no dump acquisition,
   panic, EDL, arbitrary NVMEM write, alternate control or automatic recovery.
   The [one offline package specialization](S22PLUS_DEBIAN_PACKAGE_V1.md)
   separately permits its single fixed dpkg transaction and read-only
   second-boot function/retention checks. Exact sealed files, no replay,
   original deadlines and attended original-A recovery remain mandatory.
   The [USB HTTPS APT specialization](S22PLUS_DEBIAN_APT_V1.md) separately
   permits fixed RAM networking/resolver/clock setup and the exact temporary
   host NetworkManager share, signed acquisition and one tree transaction.
   It retains the same original deadlines, no replay and attended A recovery.
   The separately reviewed [fixed journal recovery V1](S22PLUS_NATIVE_JOURNAL_RECOVERY_V1.md)
   permits one partition-only RO clear, one pinned pathless strict JBD2 writer
   and RO restoration after conclusive child settlement, followed by the fixed
   read-only checker and exact root comparison. Partial writes stay consumed;
   boot-only original-A return is not a filesystem rollback. Generic block
   writers, ordinary repair, orphan cleanup, external journals and installed
   execution remain forbidden.
   The reviewed `S22PLUS_NATIVE_STORAGE_CENSUS_V1` profile below is a D0
   metadata-read exception to partition-table actions for only the exact
   S22+ V3 owner. It may read LU0's primary six and final five 4096-byte blocks
   after exact UFS-controller/LU0 ancestry, block-device identity, capacity and
   logical-block-size checks, bracketed by matching live userdata/parent
   geometry. It permits no write ioctl, output block operand, other-LU read,
   userdata filesystem contents, key retrieval, partition mutation or format.
   Because this native runtime has tmpfs `/dev`, the profile may create one
   mode-0400 block-node alias `/dev/.s22-gpt-$$` in the existing `/dev` tmpfs,
   with its unique shell-PID name and exact LU0 device number. Creation must
   refuse an existing path; only that newly created alias may be removed.
   Successful census closure includes its removal. A failed command preserves
   an unproved cleanup result and never sends another cleanup command; this
   RAM-only alias changes neither storage nor access privilege.
   Complete primary/backup headers and entry arrays must fit those captures
   and agree with their CRCs and the live geometry before metadata qualifies.
   The separately adopted `S22PLUS_ANDROID_STORAGE_CENSUS_V1` uses an exact
   controller/LU0 six-initial/nine-final-block metadata read on already healthy
   original-A Android through explicit `lu0-tail9-v2`. The observed backup
   array begins nine blocks from the end, beyond userdata; the userdata end
   is checked against that boundary before reading. Existing block-node device
   numbers are verified before reading; it creates no alias or device state.
   Historical Android tail5 and native reads keep their original bounds and
   meanings; this change does not replay or relabel a consumed read.
   Its fixed foreground D0 transcript, source review, closed Android-return
   provenance, fresh before/after health, bounds and failure behavior are in
   [Android storage census V1](S22PLUS_ANDROID_STORAGE_CENSUS_V1.md).
   It grants no mode change, module load, other-LU read, storage write or
   format, and does not reuse or renew a closed V3 transition grant.
   The S20+ cable-attached Download trial on SM-G986N/y2q/G986NKSS8IYC2
   admits only boot AP `8d2b4572c9a48fb85da511907d88929b876f58a72951bfb535dbac8abe018bf4`
   and original Magisk boot AP `1b33d098ea34b0396330cedf2e40c508704f1ba035b1f81e80a8526a637f1be2`.
   Its selected target section and reviewed owner require a fresh 900-second
   attended grant, proved physical Download recovery and healthy original.
   The RAM candidate may enable only the qualified GENI I2C bus for the
   fixed MAX77705 observations and one gated CONTROL1_W(COM_USB) attempt per
   candidate boot. Runtime identity, supported revision, FIFO mode, USB sink
   with SDP/CDP and VBUS, stable detached UDC and fresh OPEN are required.
   A staged or uncertain mailbox operation is never retried. The host may
   send one USB2 readiness query and one command bound to this run, AP, tty
   generation and fresh host/guest challenges. Only PID 1 on the exact primary
   PM8150 may request one masked update of the Gen2 reboot-reason field in
   SOFT_RB_SPARE to 0x15, preserving bit 0. Successful exact readback is
   required for one RESTART2 download. UFS, media, PD role, charging,
   firmware updates, emergency Download and timed candidate reset are excluded.
   The exact original alone may be returned from verified fresh same-connector
   SuperSpeed Samsung Download or by the bounded attended fallback. No cable
   replug is requested. Prior tickets and candidates stay consumed.

   The single S20+ cable-attached USB route diagnostic successor on
   SM-G986N/y2q/G986NKSS8IYC2 admits only boot AP
   `2cbc0ce4df32dccd78e305e3e4925a5f38611527dbabfaf3493f9ef0fc7617aa`
   with the preceding cable-attached trial's exact original, hardware gates,
   per-boot route budget, one-shot USB command, usable physical recovery,
   attendance, 900-second grant and no-replay rules. Its exact PID 1 may
   publish up to eight fixed eight-byte route samples in the same two initial
   thread slots in the existing reserved Samsung log window. Initial kernel
   checkpoints use at most 24 of that lane's 32 slot writes. Worker and total
   store limits remain 32 slots and 3,160 byte stores. One bounded baseline
   and one first original-return scan may reduce this build's authenticated
   records on-device to 256 output bytes each. Each slot stands alone. The
   observation cannot authorize control, transfer, repeat or recovery.

   The S20+ three-phase cable comparison on SM-G986N/y2q/G986NKSS8IYC2
   admits one attended boot AP a89ef3f1c2786a8cb5b40e43c3011da541a87c7c835168a7711a30afd52d34d0
   and original Magisk AP 1b33d098ea34b0396330cedf2e40c508704f1ba035b1f81e80a8526a637f1be2.
   From the verified original, bind the exact released December 3 incident,
   same Android boot, physical recovery and a fresh 900-second grant. Its
   RAM PID 1 may enable only the qualified GENI FIFO I2C adapter for one
   MAX77705 identity read, up to 480 BC/CC sample pairs at 250 ms intervals
   and four bracketing pairs during 120 seconds. Only a supported chip may
   stage CONTROL1_R opcode 5 and its read strobe at most four times, with
   at most 100 completion polls per command. A mailbox error retires it.
   No switch programming, charging or PD control, PMIC reset, UFS or media
   access. Permit one cued phone-end replug on the bound connector, then one
   nonce query to its verified returned USB2 ACM generation. The unchanged
   bounded boot-stage observation and first-return reader may be used. The
   attended physical Download path may return the exact original once.
   Every transfer and the query remain one-shot, including on uncertainty.

   The S20+ SE0 probe observation on SM-G986N/y2q/G986NKSS8IYC2 admits
   candidate boot AP 27a4a5c57a63b0c20f8a2de8e05a1a66f29de0eb2ca702c38efc9ea323eb8107
   and original Magisk AP 1b33d098ea34b0396330cedf2e40c508704f1ba035b1f81e80a8526a637f1be2.
   Retain the cable comparison's qualified board and FIFO-only driver
   path. Record two boot-local RAM words from the original QUP0/SE0 probe
   calls, including their original return status and already-read protocol
   or FIFO decision. If the existing second FIFO read changes to disabled,
   stop SE0 before GPI selection with the separate fifo_changed stage and
   ENODEV. No additional MMIO or bus transfer for the observation.
   PID 1 samples the two read-only module parameters twice within 120 seconds.
   Only after a recorded successful adapter registration may each sample
   validate the exact OF link and open the exact character device read-only
   for fd identity, then close it without an ioctl or data transfer.
   No switch command, PMIC reset, UFS, media or persistent diagnostic write.
   Require the previous cable trial's completed original transfer and healthy
   returned boot, fresh same-boot and port binding, demonstrated physical
   Download, a separate 900-second attended grant and an independent review.
   Retain the cable owner's one cued phone-end replug, confirmed new-generation
   USB2 query, bounded stage scans and one original-only physical recovery.
   An uncertain transfer or query remains consumed.

   The S20+ SE0 platform binding observation on SM-G986N/y2q/G986NKSS8IYC2
   admits only candidate boot AP 1d86e7a2851f6607c31421af48492668d5d51f37861b1e1b0c9403c8c04f9733
   and original Magisk AP 1b33d098ea34b0396330cedf2e40c508704f1ba035b1f81e80a8526a637f1be2.
   Keep the preceding SE0 trial's board, kernel configuration and FIFO-only
   behavior, including the stop on a changed second FIFO read. The fixed
   kernel may additionally observe the exact OF child under QUP0 in RAM:
   its OF creation and first memory resource class, match with geni_i2c,
   original pre-probe stages, bounded supplier class and callback result.
   Preserve the original kernel operations, return values, and retries.
   Two guest samples may read the three fixed read-only parameters through
   the existing 120-second RAM observer. No I2C node open, transaction,
   added MMIO, switch write, PMIC reset, UFS or media access. Require the
   previous SE0 owner's completed original transfer and first-return
   boot-matched final health, fresh recovery and target binding, independent
   review and one fresh 900-second attended grant. Retain its original-port
   replug cue and confirmation, one new-generation USB query, stage scans,
   one physical Download recovery, exact original-only return and no replay.

   The S20+ RSC and RPMhPD observation on SM-G986N/y2q/G986NKSS8IYC2
   admits boot AP a7dcac9d6a58f2d9592a62748478d99fe82ea8b98b987d0efbc3fcdacbe3962f
   and original Magisk AP 1b33d098ea34b0396330cedf2e40c508704f1ba035b1f81e80a8526a637f1be2
   only. Retain the preceding SE0 binding candidate's board, configuration,
   ordinary driver operations and stops. In each of its two ordered samples,
   additionally read three fixed RAM parameters for the exact board RSC,
   direct RPMhPD child registration, and its driver/provider result. No
   added hardware input, power vote, I2C open, PMIC, switch, UFS or media
   command. Keep the same confirmed phone-end replug and single fresh ACM
   query with a bounded G3 response. Require the last binding run's two
   completed transfers and same-first-return rooted health, independent
   review, fresh exact target and recovery binding, one 900-second attended
   grant, physical Download and original-only rollback. No replay.

   The S20+ G3 confirmation follow-up on SM-G986N/y2q/G986NKSS8IYC2
   permits candidate boot AP 652757419fa06d338654852465837af2d19c9c7dd0f2ad1ed493e9f64cfc46c3
   and original Magisk AP 1b33d098ea34b0396330cedf2e40c508704f1ba035b1f81e80a8526a637f1be2
   once each under the preceding G3 limits. Bind the closed no-query G3
   run, its completed transfers and healthy first original return. Keep
   the same board, OPP setting, guest functions and USB query. Only this
   follow-up extends the visible replug completion dialog to 55 seconds.
   Require actual completion in that window before the verified new
   generation is admitted. Keep the original cue, bind/recheck, query
   and outer limits, attended physical Download and original-only recovery.
   Require independent review and one fresh 900-second attended grant.
   Both the earlier payload and grant remain consumed.

   The OPP-enabled S20+ SE0 observation on SM-G986N/y2q/G986NKSS8IYC2
   permits boot AP e693d80634621f11343a08f8d7ff6127de33fd989724daef2544a18f2b4ae1dc
   and original Magisk AP 1b33d098ea34b0396330cedf2e40c508704f1ba035b1f81e80a8526a637f1be2
   once each following the confirmed G3 closure. Only this new candidate
   enables PM_OPP on the retained board. Admit normal built-in genpd/OPP
   registration, consumer attach, performance, runtime power and sync-state
   processing including RPMhPD active, wake and sleep votes for its SM8250
   domains and the existing clock/interconnect/GENI FIFO driver activity.
   Its PID 1 reads seven fixed RAM words in each of two ordered samples.
   Only in the single build-bound host query, after late-word registration,
   matching and provider gates, may it open the bound SE0 adapter once,
   identify the supported MAX77705 once, and request CONTROL1_R opcode 5
   once, with the fixed register, completion, identity and deadline limits
   in the target clause. No switch programming, arbitrary I2C, direct
   userspace power requests, PMIC reset commands, UFS or media I/O. Retain
   the confirmed 55-second original-port replug, finite 900-second attended
   grant, physical Download return, exact original and first-return health.
   Require independent review and fresh target/rollback/recovery binding.
   All previous candidates and transfers stay consumed.

   The S20+ USB-independent OPP boot-stage observation permits only boot AP
   8d49a4645b43883d43fa549459a89ba60b2d39dbe8d40e73259dace245292091
   and original Magisk boot AP
   1b33d098ea34b0396330cedf2e40c508704f1ba035b1f81e80a8526a637f1be2
   once each under the matching attended S20+ target clause. Require the
   proved G4 original-only closure and a fresh exact root, target, rollback
   and demonstrated physical recovery binding. Retain ordinary G4 built-in
   OPP, RPMhPD votes, clocks, interconnect, GENI and USB driver activity on
   the same board and kernel configuration. Permit only the checked bounded
   Samsung reserved-RAM boot checkpoints and fixed first-original-return
   scan described by the target clause. The host issues no candidate commands.
   Candidate PID 1 uses the RAM gadget and fixed UDC state observations.
   No MAX77705 mailbox or route operation, direct PMIC command, UFS action,
   storage I/O or spontaneous recovery is admitted. Require exact independent
   review, activation, and a fresh finite attended grant. G4 stays consumed.

   The S20+ early handoff plus OPP boot checkpoint observation admits only
   boot AP 3e0fe51344b70f5730588bc87869bad101c74168e9d587852f078c0c4619b55a
   and original Magisk boot AP 1b33d098ea34b0396330cedf2e40c508704f1ba035b1f81e80a8526a637f1be2
   once each under the matching attended S20+ target clause. Require the
   proved closure of the preceding USB-independent OPP checkpoint run,
   fresh exact rooted identity and boot-only archive binding, and a usable
   attended physical Download return. The unchanged board and kernel config
   retain ordinary G4 OPP, RPMhPD, GENI, clocks, interconnect and USB activity.
   Two fixed pre-MMU handoff frames and the later checkpoints may use only
   the target clause's single bounded Samsung RAM window and first-return
   scan. The host sends zero candidate commands. No switch or PMIC command,
   storage I/O, UFS action or automatic recovery. Require independent exact
   review, activation and fresh finite attended authorization. The past
   candidates, grants, recovery outcomes and journals remain consumed.

   The S20+ OPP handoff one-replug comparison admits only boot AP
   7437ccf1b5b645c398d32437ea7ffc883126ea49facd7ef6e10e4a839a2e19e1
   and original Magisk boot AP 1b33d098ea34b0396330cedf2e40c508704f1ba035b1f81e80a8526a637f1be2
   once each in the matching attended target clause. Require the closed
   cable-attached OPP handoff predecessor and fresh exact recovery and
   original root proof. Reuse the predecessor's functional DT and kernel
   configuration, ordinary G4 driver power behavior and exact bounded
   early and late RAM observations with fresh build identity. During the
   180-second window admit at most one confirmed phone-side cable replug
   on the same PC port, under the target clause. The host sends zero
   candidate commands. No MAX77705 command, PMIC control, UFS or media
   effect. Require separate exact review, activation and finite attended
   approval. The predecessor and historical transfers remain consumed.

   The S20+ attended PM8150 key-configuration observation is separate. For
   SM-G986N/y2q/G986NKSS8IYC2 its single boot-only candidate is
   `70928e8797db0ac0f54196968f4125ec3927e8840e95568caa39dccb31a17641`;
   the original Magisk boot-only AP is
   `1b33d098ea34b0396330cedf2e40c508704f1ba035b1f81e80a8526a637f1be2`.
   One build- and nonce-bound ACM request from the exact connector may ask RAM
   PID 1 to observe primary PM8150 SID 0 peripheral 8 once. With no active
   SPMI driver, identify the specified SM8250 v5 arbiter and EE 0, scan at
   most 512 mapping entries and their candidate owners, require one matching
   AP-owned entry, and reserve its observer window. Only the fixed observer
   EXT_READL command is permitted, at most 13 times. Read revision/subtype,
   offsets 0x40–0x4b twice and 0xc0, 0xc2, 0xc5, 0xc7, 0xca once. Require
   Gen2 primary subtype 4, exact DONE status, at most 1000 polls per command
   and consistent key samples. No PMIC write or IRQ acknowledgement, UFS
   controller or DMA setup, UIC, NOP, media access, S3 trial or additional
   candidate reboot is permitted. Restore the exact original even on silence,
   warm-mode indication or unavailable sample through the ordinary attended
   physical Download path. One reviewed finite 900-second ticket covers at
   most one candidate and one original. A scope-matched approval, usable
   recovery, same-return rooted health binding, source/target/connector and
   journal checks are required. Measurement grants no later NOP or key test.

   For SM-G986N/y2q/G986NKSS8IYC2 only, the operator may adopt one
   attended retained-state UFS local attribute trial with boot-only candidate AP
   `476e18529640651066ac7265c5cd7e84189b996d3546affc3e1c0cdce351e70f`
   and original Magisk boot-only AP
   `1b33d098ea34b0396330cedf2e40c508704f1ba035b1f81e80a8526a637f1be2`.
   This successor follows the verified 03:34 KST December 2 original return.
   All earlier candidates and grants, including the f09ca9b1 run, stay consumed.
   The cue and selector lock
   the same published ACM observation receipt within the outer ticket owner.
   Require the matching target section, independent review, mechanical
   activation, fresh 900-second grant, proved current original boot and
   usable attended SuperSpeed Download return. After one candidate transfer,
   build-bound USB2 ACM readiness on the same physical connector is required.
   The operator leaves the cable untouched until cued. Accept either an exact
   automatic selection before any replug claim or one operator-confirmed
   phone-end replug after the vacant-port cue at 30 to under 35 seconds.
   Serialize selection and cue claim on that ticket. Under either admission,
   the fixed owner may send one fresh Y2Q7 L nonce within its grant and
   12-second tty budget in the original 180-second observation. The matching
   RAM PID 1 may consume that one fixed request once with its fixed start write
   and result read at /sys/kernel/y2q_link. The target-specific
   platform probe includes ordinary OF/DMA-domain attachment, runtime power,
   three host-regulator enable votes and eight fixed host clock enables,
   retained until reboot. Only for this AP and its single admitted request,
   allow up to seven local DME_GET (opcode 0x01) commands, once in order,
   selector index 0: TX0 FSM (0x0041), PA_PWRMODE (0x1571), TX/RX gear
   (0x1568, 0x1583), active TX/RX lanes (0x1560, 0x1580), TX0 FSM again.
   Require the qualified range/version, HCE=1, IE=0, both doorbells=0,
   UTRLRSR=1, UTMRLRSR=0, HCS=0x10f and AHIT=0. Only the isolated
   re-read completion bit (IS=0x400) may be acknowledged, at most once per
   command setup. Require IS=0 after baseline handling and immediately before
   issuing. The only other writes are the three fixed mailbox arguments
   (selector, zero, zero; at most seven sets) and the local GET opcode.
   Poll at most eleven IS samples per command with at most ten short waits;
   require an isolated fresh completion, result low byte zero, matching
   guards and a final isolated completion before accepting each value.
   Stop on failure, never retry. No RUN change, link startup, Hibern8
   transition command, peer access, DME_SET, or media access. The GET itself
   can perturb TX state; values are query-time observations only.
   Kernel power/clock operations may outlast the host observation.
   No HCE write, device reset, PHY reprogramming, ICE, SCSI, NOP, QUERY,
   LU discovery, media read/write, partition or media-backed filesystem access is
   delegated by the link request. Original and candidate boot transfers
   retain their distinct existing budgets. A partial or uncertain host
   write, late response or missing result never authorizes another request,
   transfer or physical cue. Use the inherited attended original-only
   recovery and rooted Android health closure regardless of research outcome.
   No other candidate, target, unattended scope or previous grant is admitted.
   Separately, the reviewed [S22+ native UFS V1](S22PLUS_NATIVE_UFS_V1.md)
   F1 profile may initialize its eight fixed FYG8 stock drivers. This permits
   their ordinary controller/PHY/ICE setup, UFS device attribute/feature
   initialization, supported HPB buffer management and SCSI LU discovery, including kernel partition-metadata
   probing of the enumerated LUs. This is not D0 or a zero-device-write claim.
   It permits no added host partition-data write, table update, discard,
   format, filesystem mount, caller SCSI command, RPMB data transaction or
   key request. Only its exact target/V3 adoption, reviewed source closure and
   actual finite F1 grant activate it. Later explicit metadata capture retains
   its separately declared bounds. The UFS profile alone does not qualify or
   authorize GPT mutation/restoration; the separate exact G2 exception is required.
   Separately, the [S22+ mainline UFS link V1](S22PLUS_MAINLINE_UFS_LINK_V1.md)
   delegates the following closed ML030 scope, adopted by the operator on
   2026-11-06. Its named target adoption and reviewed implementation must
   satisfy every condition below.
   The S22+ target may adopt one distinct attended F1 mainline link experiment.
   One boot-only N may boot the qualified four-package Debian RAM root and its
   fixed witness. The host must first authenticate its original response within
   120 seconds of N launch. On the same connection it may issue one fresh
   challenge at least 300 seconds after sealing that response. The second
   authenticated witness must report the same boot, kernel, DT, PID 1, observer
   and zero block devices with at least 300 seconds of additional guest uptime.
   Only a separately authenticated one-shot permit after verification of that
   witness may dispatch the fixed module. The late host window is bounded by
   540 seconds from the original launch and by the existing finite grant. The
   guest enforces its own absolute boot-time ceiling of 540 seconds.

   The module may use the held active g0q USB path solely to confirm existing
   SH1/CN0 fabric votes. It may acquire the fixed UFS GDSC, clocks, host reset,
   shared L5 reference and separate PM8350 L6, L7, L9 and S12 votes. It may
   pulse only the already-output UFS device reset on GPIO 210, program the
   qualified v4 Waipio PHY and symbol clocks, enable HCE and issue the six
   fixed local UniPro commands and at most one DME_LINK_STARTUP. The 15-second
   absolute kernel budget covers new resource submission and command issue.
   A late completion can settle a previously triggered request. An uncertain
   slot retains its request storage and cannot be replayed or reused. The
   generic UFS, PHY, ICE and SCSI drivers stay disabled, except under the
   upstream handover below. Media commands,
   fDeviceInit, LU discovery, partition access, media-backed filesystem activity and key
   operations are excluded. No use of another target or another UFS profile
   is delegated.
   For this clause, disabled means no generic UFS host/PHY/ICE binding or
   SCSI discovery/command path to the UFS device. The retained common SCSI
   library may remain compiled; the fixed late module registers no SCSI
   host or logical unit.

   Activation requires a reviewed target adoption, the exact qualified image,
   a source-bound owner with durable pre-dispatch intentions, a fresh finite
   single-operation approval, attendance, available Download recovery and an
   exact original-A rollback. Evidence distinguishes a verified five-minute
   witness, one issued link command, and a fresh successful completion with the
   device-present transition. A received request or an absent USB endpoint
   cannot establish a physical link. Loss of the observer, ambiguous slot or
   transfer, or an unresolved module outcome stops new commands. The original
   owner may recover using physical Download and original A at most once in
   its existing recovery state. On a fully verified normal path ML030 may use
   one separately adopted late Download transaction on the original connection.
   It binds the authenticated final link result, settled power commands, released
   USB reference, candidate and boot before its single fixed restart2("download").
   Host control and guest EOF/restart must fit both original 540-second ceilings
   and the unextended grant. The same fixed reboot-mode binding, Download ticket
   and arrival window then admit original A. Normal and physical paths share
   one original-A consumption history. Closure requires
   final rooted Android health and settlement of the task-owned network profile.
   The distinct [ML031 mainline UFS link followup](S22PLUS_MAINLINE_UFS_LINK_FOLLOWUP_V1.md),
   adopted by the operator on 2026-11-07, delegates one new exact ML031
   candidate on the same S22+ FYG8 target. It inherits the complete preceding
   ML030 hardware, observation, dispatch, normal-return and physical-recovery
   conditions, substituting only its separately qualified candidate and own
   source-bound task/grant. The 120-second first response, at least 300-second
   same-boot interval, original 540-second host/guest ceilings, 15-second module
   budget, six local UniPro commands and at most one link attempt are unchanged.
   Its finite attended approval permits one operation in 1800 seconds, one N
   and one original A total across normal and recovery paths. Its exact policy
   and target adoption, fresh health and rollback evidence, reviewed owner and
   separately returned approval are mandatory before any effect. No SCSI/media,
   partition, filesystem or ICE/key action is added. The existing bounded
   physical attach condition may be used through its prepared fixed caller;
   it never extends a deadline or authorizes a reconnect/request/control replay.
   ML030's original policy, artifact pins, approvals, consumption and journals
   retain their identities. This separate followup cannot renew or replay ML030,
   and another successor requires its own scope.
   The distinct [ML032 refreshed-census followup](S22PLUS_MAINLINE_UFS_LINK_CUE_REFRESH_V1.md),
   adopted by the operator on 2026-11-09, delegates one new exact ML032
   candidate on the same S22+ FYG8 target. It inherits the complete preceding
   ML030 hardware, observation, dispatch, normal-return and physical-recovery
   conditions with its separately qualified artifact and own source-bound
   task/grant. The 120/300/540/15-second bounds, six fixed local UniPro
   commands, one link attempt, one N and one original A total are unchanged.
   Its separately returned attended approval permits one operation in 1800
   seconds. Exact common/target adoption, reviewed source/artifact admission,
   fresh health/rollback and usable physical Download recovery remain required.
   The corrected caller selects the latest sealed census after owner guards,
   while retaining final latest/raw/state/deadline checks and the original
   physical attach interlock. It adds no device command, window extension,
   SCSI/media, partition, filesystem or ICE/key effect. Consumed ML030/ML031
   artifacts, approvals, journals and source bindings retain their identities;
   neither may replay, and a further successor requires its own scope.
   The distinct [ML033 timely-attach followup](S22PLUS_MAINLINE_UFS_LINK_TIMED_ATTACH_V1.md),
   adopted by the operator on 2026-11-10, delegates one new exact ML033
   candidate on this same S22+ FYG8 target. It inherits the complete preceding
   ML030 hardware, observation, dispatch, normal-return and physical-recovery
   conditions with its separately qualified artifact and own source-bound
   task/grant. The 120/300/540/15-second bounds, six fixed local UniPro
   commands, one link attempt, one N and one original A total remain unchanged.
   Its separately returned attended approval permits one operation in 1800
   seconds. Exact common/target adoption, reviewed source/artifact admission,
   fresh health/rollback and usable physical Download recovery remain required.
   It uses the unchanged reviewed cue caller and original physical interlock;
   approximate invocation/completion targets are operational planning, never
   readiness proof, new admission gates or permission to bypass current checks.
   No device command, window extension, SCSI/media, partition, filesystem or
   ICE/key effect is added. Consumed ML028 and ML030–ML032 retain all original
   artifacts, approvals, source bindings and journals and cannot replay.
   Another successor requires its own scope.
   The distinct [ML034 USB-admission followup](S22PLUS_MAINLINE_UFS_LINK_USB_ADMISSION_V1.md),
   adopted for the operator's 2026-11-10 correction/next-experiment request,
   delegates one new exact ML034 candidate on the same S22+ FYG8 target.
   It inherits the complete preceding ML030 hardware, observation, dispatch,
   normal-return and physical-recovery conditions with its separately reviewed
   new Image/module and own qualified artifact, source-bound task and grant.
   All existing USB/PM/ICC/BCM guard predicates remain mandatory. Before any
   overlay/rail/probe effect, at most 25 whole coverage attempts within a
   250-millisecond admission interval and the original 15-second deadline may
   retry only unsuccessful USB-device, ICC-bandwidth, global-BCM-voter or
   selected-voter trylocks. Failed attempts fully release locks/references;
   all other failures stop immediately. Late success releases its references
   without admitting hardware. No resume, vote, hardware retry or second begin
   is added. Two fixed scalar diagnostic words use the existing bounded
   authenticated payload and are selected only by ML034's exact qualification.
   The original 120/300/540/15-second bounds, six local UniPro commands,
   one link attempt, one N and one original A total remain unchanged. A fresh
   separately returned finite attended approval permits one operation in
   1800 seconds. Exact common/target adoption, independent source/artifact
   review, fresh health/rollback and usable physical Download recovery remain
   required. The retained cue caller/interlock and no-replay rules remain.
   No SCSI/media, partition, filesystem, ICE/key or unattended effect is added.
   Consumed ML028 and ML030–ML033 retain their original artifact, approval,
   source and journal identities. A further successor requires its own scope.
   The distinct [ML035 BCM-alias followup](S22PLUS_MAINLINE_UFS_LINK_BCM_ALIAS_V1.md),
   adopted for the operator's 2026-11-10 correction/next-experiment request,
   delegates one new exact ML035 candidate on this same S22+ FYG8 target.
   Its independently reviewed Image removes only the six unused display BCM
   objects/registrations from the fixed SM8450 GEM, MC and MMSS providers;
   nodes, binding indices and normal BCMs remain unchanged. The exact reduced
   DT has no enabled DISP consumer or normal-to-DISP graph path. Ordinary
   boot-time ICC votes therefore omit those duplicate producers, retaining
   normal request/keepalive commands without an explicit refresh vote or
   observer relaxation. ML035's own exact qualification selects the unchanged
   21-field version-2 report. The complete ML034 USB admission conditions
   and ML030 late hardware, observation, dispatch, return and recovery scope
   apply unchanged: 120/300/540/15-second bounds, six local UniPro commands,
   one link attempt, one N and one original A total. Its own reviewed exact
   artifact/task binding, fresh health/rollback, usable Download recovery and
   separately returned one-operation 1800-second attended approval remain
   mandatory. No SCSI/media, partition, filesystem, ICE/key, display-client,
   general-command or unattended effect is added. The unchanged cue caller,
   physical interlock and no-replay rules remain binding. Consumed ML028 and
   ML030–ML034 retain their original artifact, approval, source and journal
   identities. A further successor requires its own scope.
   The separately reviewed [reusable late-UFS capability V2](S22PLUS_MAINLINE_UFS_CAPABILITY_V2.md),
   selected by the operator on 2026-11-10, delegates the same closed late
   hardware scope to fresh key-only candidates on this exact S22+ FYG8 target.
   The target must adopt the shared scope and each candidate must bind the
   same independently reviewed immutable capability: its fixed ML035 Image,
   reduced no-display DT/configuration, one fixed reviewed module of a report
   version in the shared policy's version table,
   four-package RAM userspace, protocol, network and producer/toolchain inputs.
   Only a new authentication key, deterministic derived identity and their
   unchanged-producer artifacts may vary without a new capability review or
   per-candidate policy. Other changes and new hazards require scoped review.
   The fixed artifact hashes and retained source provenance are declared in
   the shared policy and machine-bound capability. This is a reusable scope,
   not a standing grant: every operation needs a fresh qualified unconsumed
   candidate, exact returned one-operation 1800-second approval, current
   attendance, exact target/host/health/rollback, usable physical Download and
   validated prior healthy closure with no unresolved owner.
   All ML030 late-hardware and ML034 USB-admission predicates, subject only to
   the explicit V6–V12 specializations below and versions adopted under the
   version envelope below, and original
   120/300/540/15-second bounds, six fixed local UniPro commands, at most one
   DME_LINK_STARTUP, one N and one original A total remain mandatory. Stage-two
   diagnostics retain the original short-circuit predicate evaluation and errno;
   an unevaluated predicate remains unobserved. V4 retains its original reads.
   The separately reviewed V5 diagnostic preserves the original HCE read value
   and, only after valid version checks with HCE exactly 1/2/3, permits at most
   one read each of HCS, transfer doorbell, task doorbell, interrupt enable and
   interrupt status in that order. Every added read requires time remaining in
   the original absolute module budget. It records a separate raw captured
   prefix and still rejects the nonzero HCE with EBUSY; HCE==0 retains the
   existing link flow. No extra reset-pin, run/stop, auto-hibernate, list-pointer,
   PHY or UIC-error read is admitted. No added HCE write, status clear, reset reordering,
   relaxed admission, slot replay, display client, SCSI/media, fDeviceInit,
   LU/partition/filesystem access, ICE/key or unattended effect is admitted.
   The separately reviewed V6 handoff scope permits, only at initial stage two
   after the existing USB/access/version admission, one whole-word HCE-zero
   write for an HCE word exactly `1`. HCE `0` uses the unchanged cold path;
   other/crypto-enabled words refuse. The fixed pre-reads require HCS UIC-ready
   with no host/device error, zero transfer/task doorbells and IE, IS exactly
   `0` or `0x400`, and the existing reset-pin output/high conditions, followed
   by a final exact HCE-`1` read and effect-time budget check. No pre-stop
   RUN/AHIT, UIC-error, pointer or PHY read is added. The two pin pre-reads are
   part of this new access scope. A static one-shot latch precedes the sole
   write; HCE-only polling with 10–20 microsecond sleeps must observe full-word
   zero before both the original module deadline and a one-ms local ceiling.
   Known expiry forbids further reads; late zero is recorded but cannot admit
   continuation. Unexpected state or timeout stops without retry or re-enable.
   Only timely completion enters the original short-circuit quiescent and
   fresh reset-pin checks, with their original masks/order and all later
   hardware limits unchanged. Residual state stops without clearing. Stage six
   cannot perform handoff. V6 adds no status/RUN/AHIT/IE write, reset reordering,
   SCSI/media/ICE/key operation. Its separately
   tagged bounded report keeps pre-admission, one stop and actual post-check
   history distinct; poll/time diagnostics do not drive authority. The fixed
   module hash, full transition/encoding conditions, scope-review trigger and
   exact independent capability/owner review are in the shared policy. V4/V5
   do not inherit this exception and their consumed provenance stays intact.
   The separately reviewed V7 successor inherits V6's complete one-stop HCE
   transaction and automatic return/recovery below, replacing only four
   reset-pin CTL direction predicates with whole-word `CTL == 0x0000000b`.
   They are the HCE precheck, stage-two post-handoff/cold check and both
   stage-three checks before/after GCC reset. IO output-latch bit 0 must still
   be set; upper IO bits remain unspecified and preserved by the existing
   pulse RMW. This admits the existing pulse with CTL bit 31 clear. It binds
   the ML040-observed configuration, not direction, pad voltage, firmware
   origin or pulse efficacy. Any CTL drift refuses. Each site's read order,
   short-circuiting, deadlines and the original pulse/release sequence remain.
   No CTL write, TLMM enabling, extra access, pulse, retry, status clear or
   reset reordering is added. V7's distinct 30-field/256-byte tag names slots
   10/11 RESET_CONFIG/RESET_LATCH_HIGH; older meanings and consumed evidence
   stay intact. The complete semantics, unchanged fixed kernel/DT/overlay,
   exact module hash and coherent common/target/producer/consumer/owner review
   are required by the shared policy. This is not key-only reuse of V6 or
   an unattended activation; fresh qualification and exact attended authority
   remain required. Consumed ML040 and ML041 cannot replay.
   The separately reviewed V8 successor, selected by the operator's
   2026-11-11 continuation request, retains V7's complete scope except for
   UIC_COMMAND_READY in the existing disabled-state HCS predicates. Initial
   cold/post-handoff and later pre-link quiescence use mask 0x31 instead of
   0x39; the separate final pre-enable HCS check uses 0x1 instead of 0x9.
   Full HCE zero, all other predicates, their read order, budgets and later
   enabled-state readiness requirements remain. No read, poll, delay, HCS or
   status write, reset/retry or effect slot is added. This applies to either
   cold or timely stopped entry, and after the existing GCC reset. The initial
   existing HCS read retains its raw 0x39-masked sample in the existing report
   slot, separately from the 0x31 failure mask. V8's distinct unsigned tag and
   complete producer/consumer meaning are defined in the shared policy.
   A passed disabled-state check no longer proves UCRDY clear, and the unchanged
   later enable poll cannot establish a UCRDY 0-to-1 transition. Its fixed HCE
   recheck, one-ms delay, 50-ms poll, enabled command conditions and exact local
   result checks remain. The cause and persistence of ML042's sampled 0x8 are
   unproved. New functional reach retains exact finite attended admission,
   original-A recovery and the shared automatic-attempt limits, with no
   unattended activation. Independent coherent review and fresh qualification
   are required; ML042 and all earlier consumed records remain unchanged.
   The separately reviewed V9 successor selected by the operator's
   2026-11-11 ML043 followup adds only a bounded initial completion-status
   acknowledgement to V8. At initial stage two, only after the one timely HCE
   stop with pre-stop IS exactly 0x400, the existing IS read may admit exactly
   0x400 as PENDING. Initial IS zero uses the original path without added
   access. Cold-entry 0x400, pre-stop-zero/post-stop-0x400 or any other nonzero
   word still refuses. AHIT and both reset-pin predicates must then pass,
   completing all eleven guards before any new status write or rail request.
   Within the original absolute module deadline, read full HCE exactly zero,
   then full IS exactly 0x400; check time before each read and again before
   one constant 32-bit writel(0x400, REG_INTERRUPT_STATUS). A module-lifetime
   one-shot latch and ISSUED flag precede that store. No RMW, fault-bit/all-bit
   write, poll, delay, second store or changed IRQ/list setup is permitted.
   If time remains, one full IS readback must be zero and timely before
   continuation. Known expiry forbids the read; late readback is preserved
   but refuses. Drift, nonzero readback or timeout never retries. Fresh reads
   are not atomicity, event-origin or W1C-efficacy proof. The shared V9 tag,
   prefix/site/refusal encoding and exact module hash are mandatory. Stage six
   with no diagnostic record and each enabled command retain strict IS zero;
   neither can perform this initial acknowledgement. Existing own-local-UIC
   completion acknowledgement and terminal link-status retention are unchanged.
   All other V8 effects, research/recovery limits, exact finite attendance,
   original-A and physical fallback conditions remain. This is a separately
   reviewed boundary-3 exception, not D0 or key-only reuse of V8. Coherent
   source/artifact/owner review and fresh qualification precede any new grant.
   ML043 and every consumed artifact, approval and journal remain untouched.
   The separately reviewed V10 successor selected by the operator's
   2026-11-11 ML044 followup inherits V9's complete closed effects and guards.
   It records only the two already-performed first HCI_CFG1 reads and whether
   the original bit-0 or short-circuited budget branch failed, or both passed.
   The same pre-read, one OR-bit-0 write, post-read, conditional clock check,
   errno and later HCE-one ordering remain. No MMIO/clock access, write, wait,
   barrier, retry, predicate or budget is added or relaxed. Its unsigned tag,
   33-field/256-byte report, branch contradictions and pre-effect zero fields
   follow the shared V10 policy and exact fixed module. Diagnostics do not
   prove cause, old-run branch, HCE enable or timing identity. Existing V9
   automatic-return and attended physical fallback conditions remain, with
   coherent source/artifact/owner review and fresh exact qualification before
   any new grant. ML044 and all earlier consumed records remain untouched.
   The separately reviewed V11 successor selected by the operator's
   2026-11-11 ML045 followup replaces only the first stage-six CFG1 bit-0
   readback assertion. The existing two reads and one pre-OR-bit-0 write stay
   at the same position; post-read bit 0 is evidence, not an admission gate.
   Always check the original absolute module budget after the post-read and
   before HCE one. Expiry returns EIO without HCE/UIC; timely bit-clear or
   bit-set samples may reach the original later path. The clock is newly
   evaluated once on the previously refused bit-clear path. Every other
   HCI/PCS/clock, enabled-command, TX-state, timer and bit-31 predicate remains,
   as do the closed effects and limits. No added MMIO, write, delay, barrier,
   retry or ordering relocation is permitted. The shared V11 tag/outcome
   table and exact fixed artifact bind this functional correction. Selected
   driver/upstream source justifies removing this extra software assertion,
   not bit causality or guaranteed hardware recovery. This is not key-only
   V10 reuse: coherent review and fresh qualification precede any new finite
   attended grant. V10 retains its exact old meaning. Original-A, physical
   fallback and automatic-attempt limits remain; ML045 stays consumed.
   The separately reviewed report-v12 module inherits the V11 scope and records
   the first link-poll IRQ_STATUS sample rejected by the existing mask. Only
   after the one DME_LINK_STARTUP issue, store that already-read full u32 in
   the interrupt report field before the existing EIO return. The V12 tag and
   typed host decoder distinguish this sample from a completion or an unfilled
   field. No additional register access, poll, clear, retry or effect is
   admitted. The shared policy fixes the module hash, single-operation grant,
   original deadlines and original-A recovery. Exact independent review and
   fresh candidate qualification precede the returned attended grant.
   ML046 and all previous consumption and evidence remain bound as recorded.
   Version envelope: a later module report version may be adopted for this
   shared scope by a row in the shared policy's version table, its own
   section there, exact fixed module/observer/decoder artifacts and one
   coherent independent review, without amending this file, the root or the
   target contract, only when every difference from its stated parent stays
   inside this closed late-hardware scope: (a) adding predicates that only
   refuse, or changing or removing a predicate on a read the scope already
   performs where the change only decides how a result is classified or
   whether observation of an already-issued command continues; no predicate
   change may admit any write, command or other effect in a hardware state
   in which the parent version would not have issued it; (b) adding bounded
   reads inside the fixed HCI, PHY or reset-pin windows, including
   read-to-clear status or error-code registers, each within the original
   absolute module budget; (c) moving an existing fixed write, together with
   the existing reads that sample its register immediately before and after
   it, to another position in the existing stage order that the selected
   reference driver uses, without changing the write's value rule, the read
   or write count, or any budget check that follows it. At the new position
   every check that immediately preceded the write at its old position is
   re-evaluated first, so the write is issued only in a hardware state the
   parent admitted for it. The only difference this clause admits is the
   class of paths that issue the write and then stop, by refusal, failure or
   deadline, anywhere after it and before or at the old position's own
   checks; the shared policy enumerates those paths for each version; and (d) a new report
   tag and field layout within the 256-byte envelope whose guest and host
   decoders reject impossible histories. Such a version may not add a write
   target or value rule, an interrupt-status or other clear, a retry or
   second link command, a longer wait bound or deadline, a power, clock,
   regulator or reset effect, SCSI/media/ICE access, or any change to return,
   recovery, authority, attendance, health or evidence-acceptance semantics;
   those still require amendment and the common independent review.
   Continuing to observe an already-issued command until its unchanged
   existing completion bound, where the parent ended observation earlier, is
   not a longer wait when nothing but (b) reads follows from it. The shared
   policy records each version's parent, its differences under (a)–(d), its
   fixed artifacts and its adoption state.
   Reports v4 and every later adopted version additionally permit the existing authenticated normal Download
   transaction after a certified USB-coverage refusal before overlay dispatch,
   with no outstanding USB reference, stage-two work, fixed RPMh request/error,
   and with actual RPMh arena teardown complete. The fixed module certifies
   that path; both guest and host independently validate the exact bounded
   report; v5 and later versions require every field beyond the 23-field v4
   report to be zero on that path.
   A zero stage/count or a failed call alone is insufficient. Overlay
   attempts, stage two or later, partial/unknown work, malformed or unauthenticated
   evidence and expired windows are excluded from this certified normal-return
   class. V4/V5 retain physical recovery; V6 and every later adopted version separately use the fixed automatic
   attempt below without turning those unknown results into functional proof.
   The complete-result digest, original socket/nonce/boot, one durable control
   intent, EOF and final deadline check, fixed reboot-mode/SCM NODUMP/PSCI path,
   exact Download ticket and original-A health/cleanup conditions remain.
   This normal return preserves UFS NO_PROOF for refusal and grants no
   automatic-failure-recovery claim. Normal and physical return share the
   same original-A consumption; uncertain control or transfer never repeats.
   Existing physical-attach cue/interlock and original-owner health-only
   continuation remain unchanged. The fixed foreground preapproval D0 may
   validate a prepared V2 task under the current research request; it grants
   no control or transfer. Consumed ML028 and ML030–ML039 retain all original
   artifacts, approvals, source provenance and journals and cannot replay.
   V6 and every later adopted version adopt the operator's 2026-11-10 automatic-return/recovery
   selection. One independently reviewed child is forked before USB setup,
   after the exact reboot-mode driver and fixed OF cell/magic binding, and
   solely owns one ordinary `RESTART2(download)`. A complete authenticated
   result, including a negative/load/read result, may select early commit only
   after the fresh child/late witness, result-bound control, ACK and EOF. Missing,
   malformed or lost results do not cancel the already armed fallback: the child
   attempts that same slot at guest BOOTTIME 555 seconds, with no invocation at
   or after 570 seconds. The research ceiling remains 540 seconds, with no new
   UFS effect after expiry. Parent death/EOF does not disarm or respawn it;
   returned or uncertain reset never retries. No emergency restart, panic/RDX,
   hardware watchdog or separate PMIC write is admitted. Failed ordinary
   restart may still require physical Download; blocked probe/notifier/driver,
   PID1 or whole-kernel failure is not claimed recovered merely by this design.
   The original host owner may observe exact Download independently of link,
   ACK or arm proof within one fixed N-intent-launch-plus-660-second window,
   retaining the original host epoch. Only the separately qualified and adopted
   ten-minute Wi-Fi child in the section below may use its exact successor
   deadlines for research, reset and post-N host arrival. With an intended N it must observe a
   different USB generation from that N's Download launch. Pre-N recovery uses
   only the original Android Download arrival window. It then invokes the
   existing original-A transfer/health machinery once, with the same fixed
   automatic cap checked at dispatch. No A intent means only observation has
   occurred; timeout permits the existing separately attended physical path.
   An existing A intent permits only raw reconstruction and health, never
   redispatch. The finite preauthorized recovery survives research-grant expiry
   without renewing that grant. Unknown work remains NO_PROOF, raw evidence
   precedes interpretation, and RAM-only evidence may be lost on reset. Current
   attendance, physical fallback, the cue/control interlock and exact finite
   approval remain; conditional unattended F1 is not activated. The shared
   policy supplies the complete reviewed child/host and proof conditions.
   The separately selected [ML050 timed UDC return](S22PLUS_MAINLINE_RAM_V1.md#ml050-timed-udc-return)
   permits one reviewed ordinary Download attempt in the exact boot-only
   RAM UDC observer, with physical attendance and the original one-operation
   grant. It has no UFS module or authenticated reset command. Before USB
   setup, after its fixed reboot-driver/DT metadata checks and before guest
   BOOTTIME 120 seconds, the observer may arm one child. The parent closes
   its local channel after the arming handshake. Only that child may attempt
   one ordinary RESTART2(download) from BOOTTIME 555 seconds to strictly
   before 570 seconds, regardless of USB outcome. No early commit, timer
   renewal, retry, alternate reset or independent PMIC access is admitted.
   After durable N launch, the original owner may observe and revalidate
   exact new-generation Download in the original N-launch-plus-660-second
   window and dispatch original A once with the same cap at the transfer.
   The existing attended physical fallback and health-only continuation
   apply. A missing/uncertain N never replays, and an existing A intent
   permits only raw reconstruction and health. Before N, the ordinary
   physical recovery rules apply. This admits neither unattended operation
   nor a claim of recovery from a hung kernel.
   The separately selected [MAX77705 route-timer run](S22PLUS_MAINLINE_MAX77705_ROUTE_TIMER_V1.md)
   permits the same one reviewed ordinary Download attempt and original-owner
   return in the exact qualified boot-only RAM route-timer observer. That
   observer's other device effects are exactly those of the adopted Stage 2
   route observer: MAX77705 reads and at most one gated `CONTROL1_W(COM_USB)`.
   The arming, the channel closure, the 555-to-570-second slot, the absence
   of early commit, renewal, retry, alternate reset or PMIC access, the
   N-launch-plus-660-second window, the single original A, the physical
   fallback, the health-only continuation and the no-replay rules are those
   of ML050. It has no attach cue and no authenticated reset command. Physical
   attendance and the original one-operation grant remain. This admits
   neither unattended operation nor a claim of recovery from a hung kernel.
   The [single attended S22+ Wi-Fi enumeration](S22PLUS_MAINLINE_WIFI_ENUMERATION_V1.md)
   admits only its exact boot AP and the PCIe, GPIO, power, USB routing, sealed
   SSH evidence and timer effects enumerated in that policy. Its original
   mainline owner's one N and one original A, new-generation Download window,
   attended physical fallback, no replay and rooted final health remain binding.
   The first enumeration AP remains consumed after verified closure. Only the
   named key-rotated successor with same-Odin preflight can receive a new grant.
   No radio firmware, association, media write or unattended action is admitted.
   The separate [bounded attended Wi-Fi station](S22PLUS_MAINLINE_WIFI_STATION_V1.md)
   admits only its named boot APs, exact firmware and private network trial,
   receipt-bound early Download request, original timer and original-A return
   under that policy. After the healthy diagnostic closure, the bounded attended
   session delegation admits only the two named station MAC-control images
   in order, with conditional continuation, two durable one-operation claims,
   unchanged original A and a two-hour maximum. Both steps have closed. After
   the second healthy closure, one new finite attended series may admit only
   the station policy's exact control-ring observation AP and four bounded
   peer-index samples, with one 1,800 s reservation, the same two-hour maximum
   and the same original-owner recovery. After its healthy closure, the station
   policy's finite attended Wi-Fi research cycle admits up to three successive
   independently qualified and reviewed station candidates under one returned
   approval. Its two-hour maximum, 1,800 s per reservation, exact preceding
   closure, module-change restrictions, fixed device effects and original-owner
   recovery apply. All consumed APs stay consumed.
   The separate [one Wi-Fi Internet trial](S22PLUS_MAINLINE_WIFI_INTERNET_V1.md)
   adds only its fixed WLAN-bound public DNS and authenticated HTTPS probes
   to the named station AP under a fresh one-operation attended series,
   after the gateway trial's healthy closure. The original station recovery,
   time limits and no-replay conditions apply.
   The separately selected [UFS V13 route composition](S22PLUS_MAINLINE_UFS_ROUTE_V1.md)
   is a successor of the late-UFS capability V2 above for this exact target.
   It differs from the adopted report-v13 capability in only three inputs:
   - the ML035 Image, rebuilt from the same patched source and configuration
     with only `CONFIG_I2C_QCOM_GENI=y`;
   - the reduced no-display DT, with only QUP0 and its SE5 I2C enabled and
     the SE5 pinctrl removed, as in the adopted MAX77705 observation;
   - the V13 observer, composed with the adopted Stage 2 route observer's
     MAX77705 reads and at most one gated `CONTROL1_W(COM_USB)` after the
     gadget is bound, never retried. Its payload and its mailbox start
     strobe are each submitted only after an observer clock read that falls
     before the end of the original 120-second first-connection window.
     Kernel and bus latency after submission is not bounded.
   The fixed V13 module is unchanged. Its rebuild against that Image is
   byte-identical. Its late-hardware predicates, single link attempt, report envelope,
   120/300/540/15-second limits, timer child, automatic Download attempt,
   N-launch-plus-660-second original-owner return, single original A,
   physical fallback, health-only continuation and no-replay rules are those
   of V13. It has no attach cue. Without an authenticated first response in
   the original window, no module permit is issued and the timer child
   attempts Download.
   It grants no other `CONTROL1_W` value or second write; no PMIC, charger,
   PD or FSA4480 write; no added UFS, storage or general effect; and no
   unattended, retry or replay capability. Exact capability and candidate
   qualification, independent review, current attendance with no requested
   action, the original one-operation grant, usable physical Download and
   final Android health remain. This admits neither unattended operation nor
   a claim of recovery from a hung kernel.
   The operator adopted on 2026-11-27 one witness-floor variant of that UFS V13
   route composition. Only an exact capability whose fixed inputs add
   `witness_floor_ms = 60000` to the route composition may use it. Its candidate
   embeds the reviewed rendering of the fixed V13 dwell, which differs only in
   its two 300-second comparisons. In this variant the second challenge is
   issued no earlier than the host gap of 60 seconds minus the first
   response's guest BOOTTIME, plus 2 seconds, and never less than 1 second.
   The first response must report a BOOTTIME below 120 seconds. Both the guest
   and the host require that the second authenticated witness report a
   BOOTTIME of at least 60 seconds and later than the first. All other
   same-boot identity checks of the ML030 witness remain. The first-response
   window is 120 seconds, the ceilings remain 540 seconds and the module budget
   remains 15 seconds. There is one link attempt, and the timer child,
   original-owner return, single original A, recovery and no-replay rules are
   unchanged. The fixed V13 module and the transport kernel's RPMh authority
   each refuse to start below 300 seconds of boot time. After ML055 showed the
   module refusal, the operator adopted, also on 2026-11-27, a kernel and
   module for this variant only. The kernel is a rebuild of the route
   composition's kernel from the same source and configuration, except that
   the reviewed rendering of the transport authority refuses below 60
   seconds instead of 300. The module is the V13 module rebuilt against that
   kernel from the reviewed rendering of its source, which likewise differs
   only in refusing below 60 seconds. Their 540-second refusals, 15-second
   budgets, late-hardware predicates, single link attempt and report are
   those of V13. The module record must carry `boot_floor_ms = 60000` and
   both rendered source digests. A floor capability admits only that module,
   and a capability without the floor admits only a module without it.
   Evidence from this variant records a same-boot witness at the
   60-second floor, never a five-minute witness. Capabilities and images
   without the field keep the 300-second witness, kernel and V13 module byte
   for byte. It grants no added hardware, storage or general effect and no
   unattended, retry or replay capability.
   The operator adopted on 2026-11-27 one storage stage for that
   witness-floor variant (phase 2a), and on 2026-11-28 its one-block write
   (phase 2b), a read of that block by rooted Android (phase 2c) and this
   fixed envelope. Only an exact floor capability with module report version
   14 to 17 may use the stage. Its module is the floor module with the
   reviewed storage source added. Its late overlay also gives the link node
   the controller's own SMMU stream and coherency, so Linux attaches one DMA
   domain for that stream at probe. The stage runs only after this boot's
   one completed link with Device Present. It runs in the same module and
   its 15-second budget. It programs one transfer request slot and starts
   that list, with polled completion, no interrupt and crypto disabled.
   Every command has fixed fields, and nothing comes from the host, observer
   or report. Every report version sends exactly these commands, in this
   fixed order and only to LU 0, and stops at the first step that fails;
   versions before 17 end after the block read:
   - NOP OUT;
   - query set flag and read flag of `fDeviceInit`;
   - TEST UNIT READY, repeated at most once, and only after a UNIT ATTENTION
     or a CHECK CONDITION whose sense could not be located;
   - READ CAPACITY(16);
   - READ(10) of LBAs 1–3 (the primary GPT);
   - READ(10) of the one LBA 62,305,152 in LU0's unallocated tail;
   - from report version 17: one WRITE(10) with FUA of exactly that one
     block, carrying the fixed 4096-byte pattern compiled into the module
     (SHA-256 `1155097a861b1bdf671fc262e660197e2974599d89831fd1d32b20304e820d18`:
     256 records of the ASCII bytes `S22UFS2B`, the LBA and the record index,
     each a little-endian 32-bit value), then one READ(10) of the same block.

   A capacity or GPT mismatch stops the stage before the block read. So does
   a GPT entry that covers that LBA. The write is sent only after the block
   read completed with GOOD and returned 4096 zero bytes, and only if the
   full budget for the write and its readback remains when checked last
   before its doorbell; a write that then completes late is late or
   uncertain like any other command. A block that already holds
   the pattern is not written again. Any other content stops the stage before
   the write. Nothing restores the block; the pattern stays. A late or
   uncertain write establishes neither state: the block may hold zeros or
   the pattern, and only a later block read decides. A readback other than
   the pattern, or any later content other than zeros or the pattern, stops
   this lane for review and is never repaired: it ends any series at once,
   no version 17 grant opens after any such closure or phase 2c read, and a
   further write run needs a reviewed change and a new single-run approval.

   The stage needs the device's own SMMU mapping before any DMA, and it ends
   2 seconds before the module budget. A slot that does not complete in time
   is uncertain: it is never cleared, reused or retried, and the stage stops.
   At restart, before the SMMU shuts down, the link driver's shutdown stops
   the transfer list. If a slot is still outstanding, it clears HCE and waits
   up to 1 second for HCE to read 0. If HCE does not read 0, it asserts the
   controller's own block reset and parks the restart, so the SMMU never
   stops translating under a possibly live slot. The attended physical
   Download is then the recovery.

   Within these bounds, how a report version reads responses, which fields
   it reports and how the host decodes them belong to the reviewed code and
   the [route policy](S22PLUS_MAINLINE_UFS_ROUTE_V1.md). A new report version
   inside this envelope needs one independent code review and its own
   capability, owner review and run approval, but no contract change. Any
   command, field, block, LUN, pattern or rule outside it needs a contract
   change.

   No other write, block, LUN or pattern is delegated. No other opcode is
   delegated, including WRITE(16), WRITE SAME, UNMAP, FORMAT UNIT, WRITE
   BUFFER and SYNCHRONIZE CACHE. Nor is any other query write, attribute or
   descriptor write, power-mode change, ICE or key operation, or generic
   UFS, SCSI or block driver other than the upstream handover below. The
   authenticated report adds the stage's
   outcome and digests. That outcome never changes the link result's return
   conditions, the Download and original-A path, recovery or no-replay rules.

   Phase 2c: after a version 17 run returns to healthy original Android, one
   fixed read-only D0 may read that block once by root, attended, on the
   same host boot, started within the step time after that run's closure
   (decided once, when the read is claimed), and only on
   the Android boot its final health proved. The reader is bound by the
   run's capability. It checks the existing LU0 node's sysfs
   ancestry, device number, 4096-byte blocks and exact size, and that every
   Android partition ends before the block. It then reads exactly those 4096
   bytes and records their SHA-256, between two rooted health brackets on
   the same boot. It accepts no caller path, offset or length, opens nothing
   writable, creates no node or mount, loads no module, changes no boot mode
   and is never retried.

   Series approval: one exact returned approval may cover a fixed series of
   at most four of these steps (version 17 runs and phase 2c reads),
   named with their exact images before approval; each run names a distinct
   qualified candidate and AP. Each step keeps its own
   prepared task or read, fresh readiness, attendance, recovery and
   final-health rules. A step starts only after every earlier step closed
   healthy, by its own claimed task or read, with an admitted outcome. It is
   claimed once, before its grant opens, and never replayed; a series
   approval opens a grant only through that claim.
   The series ends at its expiry (at most 24 hours), at a host reboot, or at
   the first step that is not admitted. Expiry is decided once per step: a
   step's claim records when it was made, and only a claim made before
   expiry on the series' host boot opens its grant; a claimed step then runs
   and recovers under the single-step rules.

   Upstream handover (step 4b): the operator adopted on 2026-11-28 a
   read-only handover of the controller to the upstream Linux UFS driver
   stack for that witness-floor variant. Only an exact floor capability with
   module report version 18 may use it. The floor kernel Image, symbols and
   transport are unchanged. Its module, loaded once by the authenticated
   observer after the 60-second witness and permit, holds the upstream
   `ufshcd` core with the reviewed write gate compiled in, `ufshcd-pltfrm`,
   `ufs-qcom`, the QMP UFS PHY driver with the board's three tuned PHY table
   values, and a fixed stage. It contains no fixed UTP stage and never opens
   the private RPMh arena. The stage is admitted only at 60 seconds of
   BOOTTIME or later and only when its 150-second budget ends before 525
   seconds. It then registers the three drivers and applies one fixed late
   overlay. The overlay adds one ordinary RPMh regulator device holding only
   S12B (1.256 V), L6B (1.2 V), L7B (2.504 V) and L9B (1.2 V), each with
   minimum equal to maximum, and sets the UFS host and PHY nodes `okay` with
   those supplies and the existing L5B. Within the budget it waits for the
   bound host and an openable LU 0 disk, then reads LBAs 1–3 and LBA
   62,305,152 of LU 0 with direct I/O through the block layer, opened
   read-only. It starts no step after the budget ends, and at that point the
   report is fixed, whatever the stage reached; the module stays resident
   until the return.

   For the [base-v1 child](S22PLUS_MAINLINE_BASE_V1.md), its
   [SMP successor](S22PLUS_MAINLINE_SMP_V1.md) and the later read-only
   server-goal children admitted under the
   [cross-topic goal](#s22-cross-topic-attended-mainline-goal) only, the overlay is
   built for the exact station DTB `2c9f4152421d…`. It reuses that DT's
   existing PMIC `b` S12B and L6B nodes: the PHY's `vdda-pll-supply` is the
   station L6B, and the late bank's L6/L9/L10 parent is the station S12B. The
   late bank holds only L7B (2.504 V) and L9B (1.2 V), minimum equal to
   maximum, with no Linux parent for L7B. After application no RPMh resource
   (regulator, BCM, clock or power domain) has two providers. The four-rail
   bank above keeps its meaning for the route-profile candidates.

   Delegated: upstream link startup, the HS gear change, LU discovery, SCSI
   disks and block devices created after the permit, and ordinary regulator,
   interconnect and clock votes for these fixed resources from any context
   until the return. No rail voltage changes; L5B keeps its existing value.
   The write gate sits at the core's two submission points. A SCSI command
   other than TEST UNIT READY, REQUEST SENSE, INQUIRY, REPORT LUNS, READ
   CAPACITY(10/16), MODE SENSE(6/10), READ(6/10/16) and SYNCHRONIZE
   CACHE(10/16), or START STOP UNIT to the device W-LU only, completes as
   CHECK CONDITION, ILLEGAL REQUEST without reaching the device. A device
   management request other than NOP OUT, query read descriptor, attribute
   or flag and set flag `fDeviceInit` is refused before it is sent. The gate
   clears clock gating, clock scaling, WriteBooster, auto-BKOPS, aggressive
   power collapse, runtime autosuspend, crypto and TX equalization, disables
   auto-hibernate and keeps runtime PM forbidden on the W-LU. UIC DME link
   attributes are not gated. The report carries the gate's counters and its
   map of refused opcodes and queries.

   In the base-v1 child, its SMP successor and those later children, the
   module also exposes one
   read-only parameter,
   `handoff_final_gate`. It carries the unchanged 25-word snapshot and a
   separate count of admitted write-class SCSI commands, which is zero by
   construction in the read-only build. The parameter has no early-refusal
   or device-number precondition. The RAM observer reads it once, after the
   child's enumerated SSH attempts resolve and before the return request, and signs either the
   words or the read errno on the original control stream, together with each
   SSH listener child's raw wait status, decoded strictly (exit: only bits
   8–15; signal: 1–64, core flag only with a signal). A verified attempt counts
   as cleanly closed only when its child exited with code 0 or 255. Base v1
   and SMP end unverified listeners after finish validation. A later child
   admitted under the cross-topic goal ends them within its bounded slot
   after the host attempt expires or completes, before the next slot. Both
   paths use SIGTERM, then SIGKILL after a fixed bound, and report the
   well-formed wait status, including a listener that failed after fork. The counters cover
   SCSI and device-management submissions at the gate. Task-management
   requests and UIC DME commands are outside them. The interval after the
   sample is covered by the deny-by-default allowlist and the shutdown path
   above, not by measurement.

   At restart `sd` may send SYNCHRONIZE CACHE to its disks, and the W-LU
   shutdown sends START STOP UNIT to the W-LU and turns the link off. Before
   the host clocks can stop, and again in the host's own shutdown for a host
   whose W-LU never existed (after a runtime resume), the controller's
   request lists are stopped and HCE is cleared; if HCE does not read 0
   within 1 second, or the resume fails, the controller's block reset is
   asserted and the restart parks, as for the storage stage.
   A probe, LU scan or shutdown that stalls can also hold the timer child's
   restart, which waits for driver probing; the attended physical Download
   is then the recovery. The run completes only with the pinned GPT and the
   retained pattern at LBA 62,305,152.
   Not delegated: any media write, any other query, attribute or descriptor
   write, BSG, RPMB, ICE or key operation, TLMM or a reset GPIO, a mount,
   userspace access to a block device, or series approval for version 18.
   The stage's outcome never changes the link result's return conditions,
   the Download and original-A path, recovery or no-replay rules. A new
   report version inside these bounds needs one independent code review and
   its own capability, owner review and run approval, but no contract change.
   Read-only mount (step 4c): the operator adopted on 2026-11-29 one
   read-only mount of the retained native_data filesystem on that same
   stack. Only an exact floor capability with module report version 19 may
   use it. Version 19 is the version-18 module under all of its bounds,
   with these steps appended to the same worker and budget. After a
   successful block read, the stage requires the pinned LU 0 GPT, opens GPT
   entry 41 (4096-byte LBAs 12,115,456–62,305,023) by device number with
   exactly that geometry, and reads its first block with direct I/O. Unless
   that block equals the pinned retained superblock block, nothing is
   mounted. It then marks the LU 0 disk read-only and mounts the partition as
   ext4 inside the kernel, attached to no mount namespace, read-only with
   `noload` and `errors=remount-ro`: the journal is neither replayed nor
   read, and the filesystem's journal-recovery flag stays set. ext4
   resolves the partition's device name once more when it mounts; the name
   is re-checked just before the mount and the mounted device after it. A
   different device in that window, which needs a process renaming `/dev`
   that the RAM root does not run, is a residual: it is read under the same
   gate, its mount is dropped and released, and the run is not completed.
   The mount carries nodev, nosuid and noexec. It reads six fixed files of
   the original Debian root, each resolved beneath the mount without
   crossing a symlink or mount and required to be a regular file before it
   is opened (at most 4 MiB each), reports their list digest, drops the
   mount, proves the release by an exclusive claim of the mounted device,
   and re-reads the first block, which must be unchanged. The write gate is unchanged and refuses any write that
   is issued anyway; a refused SCSI command makes the run incomplete. A
   mount or file read already started when the budget ends may finish after
   the report is fixed; the worker still drops the mount. The restart does
   not wait for the worker: a read still in flight at shutdown fails, and
   nothing is written. The
   run completes only with the version-18 conditions, the pinned file
   digests, the proved release and the unchanged first block.
   Not delegated: journal replay, orphan cleanup, fsck or any repair, a
   read-write or userspace-visible mount, a mount of any other partition or
   LU, execution of any file from the filesystem, a caller-selected path,
   or series approval for version 19. The version-18 recovery, stall,
   return and no-replay rules apply unchanged.
   Writable mount (step 4d): the operator approved on 2026-11-29 a
   read-write mount of native_data on that same stack, with the journal
   replayed ("Approve as proposed", "Replay the journal"). Only an exact
   floor capability with module report version 20 may use it. Version 20 is
   the version-19 module under all of its bounds, except that the first
   block is admitted by structure instead of one pinned block: magic, UUID,
   features, block count, no orphans, a valid error-free state, the internal
   journal (inode 8, no journal device or UUID), the retained default mount
   options and no stored mount-option string; journal recovery may be needed
   or not. The six original-root files must match their pinned digest and
   size before anything is written, and the read-only phase also reads the
   previous marker. After the proved read-only release, the stage opens the
   gate's write window and clears the disk's read-only flag. The window is
   defined at the gate's admission point and carries its own expiry, one
   second before the budget ends, which the gate enforces itself. A write
   it admitted may still reach the device after the expiry or the budget
   (for example when the submitting thread is preempted); it is still a
   write inside native_data that the window admitted. Inside the window the gate also allows WRITE(10)
   and WRITE(16) to LU 0 whose whole extent lies inside native_data (LBAs
   12,115,456–62,305,023); every other refusal is unchanged, including
   UNMAP, WRITE SAME and every write outside that range. ext4 is then
   mounted read-write in the kernel (nodiscard, noinit_itable,
   errors=remount-ro, nodev, nosuid, noexec, attached to no namespace); a
   filesystem that needs recovery has its journal replayed by that mount,
   including ext4's own processing of any orphan list the replay restores.
   The marker entry `var/lib/g0q-mainline-4d` may be absent, empty (a
   create that was interrupted), or a 64-byte regular file with a single
   link and a sequence of at most 0xfffffffd; after the replay it must
   still be what the read-only phase saw.
   The stage writes its 64 bytes (magic, sequence one above the previous
   marker's, 16 random bytes and the previous marker's digest) in place,
   or into an exclusively created file, without truncation, and fsyncs it.
   It then drops the mount, proves the release, and only then closes the
   window and marks the disk read-only again. The first block must then
   show a clean filesystem with no recovery needed. A fresh read-only mount must read back the bytes
   written. An unreadable or foreign marker, a non-regular entry, or a
   failed step stops the write phase. The run completes only with the
   version-19 conditions (any admitted first block), the clean first block,
   the read-back, the proved releases, at least one window write and no
   refused SCSI command.
   Not delegated: any write outside native_data or outside the window,
   fsck or repair beyond ext4's own journal replay and mount, any other
   file write, a userspace-visible mount, execution of any file from the
   filesystem, or series approval for version 20. The version-18 recovery,
   stall, return and no-replay rules apply unchanged; a restart that
   interrupts the read-write mount leaves recovery to ext4's journal on
   the next mount. If the release cannot be proved before the budget
   ends, the window is closed anyway: a later write from that mount is
   refused, and the journal recovers the filesystem on the next mount.
   Installed Debian census (step 5a, V21): one attended boot of the exact
   floor AP `377b50641bf5bcda2ca56579fdc047be5c83ebebfeddc9056f755f222acd5f7a`
   may perform the V19 read-only steps with ML069's clean first-block digest
   `ef8b80bf245e5e224b5583e3326df7866cb8b19336e420d945ab7ea25e7e347b`.
   The same kernel worker may compare the 9,007 fixed installation rows in
   the sealed reference table and count names in matching directories, the
   root and the one implicit parent. Read symlink text without following it.
   Read regular files only through the checked mount, at most 8 MiB per file
   and 512 MiB total; stop enumeration at the 20,000-name budget. Only
   aggregate counts and the census result code are added to the authenticated
   report. The V18 SCSI deny-write gate, fixed floor, 150-second budget, V19
   private read-only noexec mount, release and unchanged first block apply.
   The timer and original-A return, physical fallback, healthy predecessor,
   exact review, finite single-operation attendance and no-replay conditions
   apply on every result. This scope grants no write, journal replay, installed
   code execution, namespace-visible mount, Wi-Fi, SSH, or series step.
   V22 may repeat that read-only census once on the exact boot-only AP
   `794a81bac97a2936c00ea03d61e7c42c6cd22432678fc26800feb1b7ada94446`.
   Within the same directory iteration and fixed table comparisons it may
   report the first eight differing row IDs with missing flags and the first
   80 unlisted entries as parent IDs and the first 64 bits of SHA-256 over
   the relative pathname. All identifiers are diagnostic. The V21 storage
   access restrictions, clean first-block pin, budgets, timer, return,
   Android health and no-replay rules apply. The completed V21 owner remains
   consumed. V22 requires independent review, its own qualified owner and a
   fresh finite attended grant. It grants no installation or root transition.
   Separately, boundaries 2 and 3 admit one attended 1,800-second boot of
   AP `dc6587a27d1bde89feccf4ce9d020b54c471321732a14f52acad5fcc240c7b60`
   under the complete [read-only installed PID 1 profile](S22PLUS_MAINLINE_RO_PID1_V1.md).
   Only its fixed kernel-selected native_data partition, namespace-visible
   read-only noload mount, bounded tree admission, five installed executable
   file binds, RAM startup and installed SysVinit PID 1 handoff are added to
   the reviewed V22 route. Require the two-record authenticated return,
   original-A recovery, health, independent review and fresh attended grant.
   No persistent modification, series or replay is admitted.
   One narrow S20+ classic-fastboot census exception may be activated only by
   the exact S20+ target contract. It permits the SHA-pinned official Google
   `fastboot` tool to send exactly four fixed read-only requests, in this order:
   `getvar product`, `getvar is-userspace`, `getvar version-bootloader`, and
   `getvar max-download-size`. The endpoint must be the sole `18d1:d00d`
   `ff/42/03` interface on the freshly prepared S20+ physical topology, with
   exact serial continuity from healthy Android and an attended operator-entered
   bootloader. An unsupported variable is evidence and is never replaced by a
   wider query. The exception forbids `getvar all`, every caller-selected
   variable/tool/serial/path, every download or payload phase, and every `boot`,
   `flash`, `erase`, `reboot`, `oem`, `flashing`, `set_active`, `fetch`, lock, or
   unlock command. Return is only the physical on-screen `START` selection
   followed by fresh exact Android health. It grants no evidence or authority
   for temporary boot support, another fastboot endpoint, or another target.
   It grants no later invocation except one separately reviewed replacement
   ordinal explicitly activated by the exact S20+ target contract. That
   replacement must mechanically bind a pinned predecessor terminal proving
   zero fastboot entry observation, zero query intent, fresh healthy Android
   return, and an absent shared guard; it retains the identical four requests
   and permits no third ordinal.
   One narrow S20+ retained-T2 volatile-fastbootd census exception may be
   activated only by the exact S20+ target contract. It starts in the already
   proved retained T2 recovery and permits one fixed no-input root-ADB control
   script to create only one volatile `ffs.fastboot` function, then mount
   exactly one volatile FunctionFS instance named `fastboot` on the existing
   direct `/dev/usb-ffs/fastboot` directory with fixed options, start the existing
   `fastbootd` service, and rebind only that recovery boot's
   configfs/FunctionFS gadget from ADB to exact
   `18d1:4ee0` fastboot. The script may touch only volatile service, configfs,
   FunctionFS, and `/tmp` state; it sends no partition payload, opens no block
   device, and changes no persistent file, persistent property, package,
   module, or recovery image. The fixed `ctl.start fastbootd` write is a
   volatile service control. Its intent is one-shot and uncertainty never
   replays it.
   One distinct S20+ Q2 successor may be activated only after it mechanically
   rederives the consumed Q1 preparation `PASS` and healthy return. Q2 receives
   one new intent and retains the exact target, physical topology, corrected
   create-before-mount order, volatile service/configfs/FunctionFS surface,
   `18d1:4ee0` endpoint, four fixed read-only requests, physical return, and all
   prohibitions of this exception. The census, first preparation probe, and Q1
   remain consumed; they grant no replay or second Q2 invocation.
   After exact serial/topology continuity, the SHA-pinned official Google
   `fastboot` tool may send exactly four fixed read-only requests in this order:
   `getvar is-userspace`, `getvar product`, `getvar version-bootloader`, and
   `getvar max-download-size`. The first must return `yes` before any later
   request. The exception forbids `getvar all`, `download`, `boot`, `flash`,
   `erase`, `set_active`, `reboot`, `continue`, `fetch`, OEM, logical-partition,
   lock/unlock, every caller-selected command/artifact/path, and every other
   fastboot request. Return is only through attended TWRP UI or physical keys,
   followed by fresh exact healthy Android. It grants no PID1 claim, partition
   authority, recovery-image change, or later fastboot invocation.
   One narrow S20+ fastboot-boot support exception may be activated only by
   the exact S20+ target contract. It permits one SHA-pinned official Google
   `fastboot` invocation shaped exactly as `fastboot -s <bound-serial> boot
   <bound-resident-boot.img>`. The sole 67,108,864-byte image has SHA-256
   `d67d0af219d40d29f9e4d34da873e7aa33577d56fab68e2beccfe707418f7efc`
   and is the previously proved healthy resident-Magisk rollback boot. A fresh
   exact prepare and returned approval must bind the healthy Android boot,
   same-topology classic-fastboot endpoint, image, tool, one-use intent,
   private raw output, physical power/`START` recovery, and final Android
   health. It permits a RAM download/boot attempt but no partition write and
   no `flash`, `erase`, `reboot`, `getvar`, `oem`, `flashing`, `set_active`,
   `fetch`, lock, unlock, other artifact, or second attempt. Accepted command
   output proves only boot-command support; PID1 requires a later fresh
   candidate and direct witness. Uncertainty never replays.
   One narrow A90 boot-control exception may be activated by the A90 target
   contract: after an exact reviewed `boot` write and readback, the fixed TWRP
   System-reboot hook may clear exactly the first 256 bytes of `misc` BCB and
   nothing else before reboot. The hook path, complete bytes, size, SHA-256,
   TWRP version, recovery identity, ordering, and one-shot behavior must be
   fixed by reviewed code. It accepts no caller path, offset, count, command,
   or payload; drift or a second invocation stops. This exception grants no
   other `misc` access and never transfers to another target or process.
   The S20+ T0/T1 exceptions and any later activated exact T2 exception use
   only the pinned `/usr/bin/odin4` recovery-only AP transfer. None permits `dd`,
   direct block writes, fastboot, PIT/partition-table actions, or a caller-
   selected Odin option.
4. Never flash unless the exact rollback artifact is present, readable,
   hash-verified, and usable through a demonstrated recovery path.
   For an exact S20+ recovery-only exception, this means the demonstrated
   exact-target physical Download path, a host-validated exact-stock rollback
   AP, a fresh pre-write on-device stock recovery digest, and an attended
   direct-to-Recovery key path. T0 did not presume that the first recovery
   transfer worked; T1/T2 must rederive their named predecessor evidence.
   Stock rollback remains mandatory after absent proof, and any rollback
   uncertainty parks without replay.
5. Never flash a new experiment over an unhealthy or unverified device.
   Recover first, verify health, and stop that experiment.
6. A target ambiguity, unexpected archive member, forbidden partition signal,
   changed artifact, missing rollback, journal inconsistency, or lost physical
   recovery path is an immediate stop.
7. After an unexplained failure once a device or transfer session starts, stop
   actions whose execution, repetition or required starting health is uncertain.
   Never replay an uncertain write, transfer, reboot or CONTROL. Exact
   preauthorized recovery resumes only from durable journal state. A reviewed
   target observation profile may explicitly permit fresh bounded read-only
   reobservation after a failed read, preserving its raw failure and checking
   the actual target, transport and session state. Such a read does not repeat
   the failed state-changing effect, retire its owner or prove recovery.
   Prospective repeat experiments require the separately activated scope below,
   complete prior closure and current health; historical consumed records stay
   consumed. Other continuation must be represented by the selected target
   contract and satisfy its proof conditions. More restrictive legacy modes
   retain their existing stops until explicitly specialized by a new mode.

## Proportional Device Actions

Classify every action using
`docs/operations/DEVICE_ACTION_RISK_TIERS.md` and the selected target contract:

- **H0:** host-only work. No device approval.
- **D0:** connected read-only work. Exact target and bounded reads. A binding
  target may adopt a reviewed reusable observation profile under its current
  foreground research task, including bounded reobservation after failure.
  Routine use needs no per-read approval or independent review while its
  hazard-relevant inputs are unchanged. A failed observation remains NO_PROOF;
  repeatable observation does not imply repeatable state-changing execution.
  A binding
  target contract may additionally activate one independently reviewed,
  filename-grammar-bounded retrieval of an operator-created derived artifact
  from normal shared user storage into `workspace/private/`; it must enumerate
  only that closed artifact class, require exactly one match, publish host-side
  no-clobber, and compare device and host hashes.
- **D1:** attended non-partition control or an exact reviewed routine setup
  action. A current direct operator request authorizes one target-contract
  allowlisted invocation. A target may explicitly activate a reviewed foreground-
  goal lane for named attended D1 actions: one direct operator goal request may
  authorize repeated invocations inside that declared action set while the same
  foreground goal remains open. Each effect still requires actual attendance,
  current target/health binding, durable one-shot intent and bounded result
  observation. Goal closure/cancellation, scope drift or unexplained failure
  ends that grant; neither a goal string nor a CLI attendance flag creates
  authority. This exception waives only repeated consent prompts, not attendance,
  recovery, no-replay, or any permanent boundary. It grants no unattended D1 or
  F1 action. Routine setup is limited to one pinned
  non-privileged Package Manager APK install or one pinned inert file staged
  no-clobber to shared user storage under
  `docs/operations/ROUTINE_CONNECTED_ACTIONS.md`. It never authorizes launch,
  patch, permission grants, arbitrary files/packages, partition payloads, or
  security/configuration changes. A target contract may also define reviewed
  cleanup or `docs/operations/targets/S22PLUS_FYG8_PREF1_AUTONOMOUS_RESEARCH_POLICY_V1.md` as `DEFINED_NOT_ACTIVE`; that pre-F1 catalog never grants F1 or persistent mutation. The separate conditional F1 delegation below may cover only its own bound entry, observation and rollback controls.
  The exact S22+ target may additionally adopt
  [Android-minimal V1](S22PLUS_ANDROID_MINIMAL_V1.md) after its independent
  source-bound review. This is a closed foreground D0/D1 Package Manager
  cleanup exception following a proved, closed Android32 G2 result. A current
  direct operator request to remove unused optional apps supplies scope; fresh
  machine-derived inventory selects only the fixed optional declaration and
  excludes required/shared-UID/system-service packages. Effects are attended,
  primary-user-only uninstalls, each with one durable intent and no replay,
  plus one final ordinary reboot. No raw APK/partition deletion, remount,
  permission change, generic package operation or F1/GPT action is delegated.
  Inventory and cleanup share 900 same-host-boot seconds; an error permits only
  one 300-second close-only read reconciliation, never renewed cleanup or a
  repeated reboot. The incorporated policy's four known inventory preparation
  cases may instead use H0 no-effect retirement and one child preparation per
  retired parent, each with a fresh 900-second window under the original explicit
  foreground request. The unique immutable claim chain must preserve every
  original claim/source and rederive same-boot rooted health and existing empty
  journals for every ancestor. Raw reads must succeed except the acquisition
  case's exact final host-enforced metadata stdout-limit termination. It needs
  its explicit exceeded flag, full retained limit, host SIGTERM, empty stderr,
  no timeout/producer fault and successful prior reads; truncated metadata
  remains unproved. The capture-label case requires a complete successful
  metadata prefix and the first invalid label rejected before any command or
  stream creation. Any execution start,
  effect intent, other failed/uncertain raw command, missing journal, duplicate open,
  second child or unsupported parser source blocks this exception. The chain
  reaches only one effectful cleanup and renews no consumed effect or G2 authority.
  Source review, current target/health, no pending F1 owner,
  raw-first evidence and separate cleanup/final-health outcomes are required.
  A new direct additional-cleanup request may use the incorporated policy's
  separately reviewed `additional-known` mode, limited to its exact historical
  extra declaration with every existing runtime exclusion. One immutable child
  of a closed original-mode cleanup binds the complete prior effect sequence,
  exact healthy changed-boot GPT/root/package state and a fresh finite window.
  The policy's qualified same-boot read-only transport stop may be resolved for
  this prospective scope under boundary 7; no uncertain effect qualifies and
  no old verdict changes. This is separate from inventory retirement. Prior
  journals remain effectful and immutable, a second additional child is
  forbidden, and all new effects remain attended and one-shot. The policy's
  separately reviewed `user-apps` successor may follow one closed additional
  run under the new explicit consumer-UI request. It has one immutable claim,
  the fixed 31-name declaration minus all prior attempted names, and the same
  finite limits. Only Play Store is excepted from historical KEEP, and ordinary
  enabled states 0/1 are allowed only in this mode. All provider/service and
  runtime exclusions remain. Both effectful ancestors and their journal
  lengths/tails must rederive; the qualified retained partial additional closure
  preserves its incomplete verdict. No uncertain effect qualifies, no previous
  effect is renewed. Complete retained final
  health may close its persistence stop as incomplete in H0 without another read.
  The policy's separately reviewed `checkpoint-complement` mode may follow that
  closed user-apps run once under the new full-checkpoint request. Its declaration
  is the complete current user-0 APK list minus effective KEEP/default components
  and all prior attempted names. This mode adopts the historical checkpoint's
  APK removals across ordinary system/shared UIDs, persistent flags, APKs inside
  APEX paths and non-system apps; true APEX modules remain excluded. Hidden or
  suspended states remain excluded; enabled states 0 through 4 are eligible.
  Require the policy's complete protected set and exact root/health. The qualified
  prior readiness read failure and its existing healthy reconciliation must
  rederive; neither uncertain effects nor old verdict promotion are allowed.
  One immutable claim binds all three effectful ancestors, 3600 seconds, a
  preflight-sized 2052-row maximum journal and one ordinary reboot, followed if
  needed by the existing single 300-second close-only observation. Explicit
  complete Package Manager refusals or retained identities may continue the
  original batch only as the policy defines; unknown failures still stop.
  Every attempt remains consumed. There is no retry, checkpoint descendant,
  disable fallback, global uninstall or partition/permission operation.
  The exact S20+ target contract may additionally activate one attended
  read-only classic-fastboot census ordinal delegated by permanent boundary 3. Its
  operator-entered mode transition makes the complete census D1 even though
  the four host requests are read-only. It grants no payload or partition
  action and no fastboot command beyond the fixed `getvar` list.
  The exact S20+ target contract may additionally activate
  `S20PLUS_PMSG_WARM_REBOOT_D1_DELEGATION_V1`: one operator-authorized transaction writes
  one internally generated, fixed-grammar marker through the verified PMSG
  character-device API into reserved RAM, requests one ordinary Android reboot,
  and compares only that marker in one bounded first-observed-return record.
  It requires independent review of the common/target delegation, fixed runner,
  generated scripts, strict journal and hostile tests before activation.
  Fresh exact target/topology/current-boot and healthy rooted Android binding,
  a shared action interlock, and durable intent before each effect are required.
  No caller bytes, paths, shell fragments or device numbers are accepted.
  It grants no raw-memory/block access, partition payload, persistent file or
  system-configuration change, log-body export, pstore deletion, module/package
  action, recovery transition or autonomous session. An uncertain intent is
  consumed; continuation is bounded read-only health/marker observation only.
  After activation, a current direct operator request for this single
  transaction permits execution without physical attendance or visual screen
  confirmation. This is the sole PMSG attendance exception to boundary 1;
  it grants neither standing authority nor a reusable autonomous session.
  Reboot evidence requires a changed boot ID plus exact serial/topology/build,
  completed Android boot, enforcing SELinux and the fixed root/Magisk/PID1
  health checks; boot ID alone is insufficient. These checks establish observed
  return, not automatic recovery capability. Nonreturn or failed health retains
  HEALTH_PENDING and the shared guard: stop new effects and use only the fixed
  read-only resume. Physical recovery, if needed, waits for separately
  authorized attended handling; no automatic reboot or flashing is permitted.
  Success proves only ordinary-reboot marker retention, never native PID1 or
  Download/recovery/power-loss retention. No second trial is delegated.
- **R1:** an attended exact privileged root-data transaction activated by one
  target contract outside D1/F1. It uses fixed no-input root commands for one
  pinned data-only payload in a finite surface, durable one-shot journal, and
  reviewed recovery owner. It grants no caller-supplied `su`, arbitrary module/
  path/configuration mutation, or partition payload; root grants no R1.
- **F1:** a boot-only transfer process defined by the selected target contract.
  Attendance is the default; conditional autonomous F1 requires the separate
  target activation below.
  The exact S20+ contract may activate the one-use non-persistent fastboot-boot
  support probe delegated by permanent boundary 3; it grants no partition
  write or later PID1 candidate.
- **F2:** the single-target S20+ recovery-canary T0 exception only. It permits
  one exact recovery candidate attempt and one exact-stock recovery rollback
  attempt under the separately activated target process; it never generalizes
  to TWRP T1, another recovery image, another target, or ordinary F1.
- **F2-T1:** the separately reviewed exact-target S20+ TWRP retained-recovery
  exception. Its sole candidate is consumed; the active owner now permits only
  journal validation and terminal re-emission, never another candidate run.
- **F2-T2:** a separately reviewed exact-target S20+ TWRP retained-recovery
  exception. Its sole candidate is consumed and TWRP is retained; the active
  owner permits journal validation/terminal re-emission only, not another run.
- **X:** forbidden by the permanent boundaries.

Do not split a higher-risk action into lower-tier commands. A device-connected
action is not H0 merely because it sends no partition payload.

## Bounded Machine-Controlled D1

A selected target contract may activate a reusable, independently reviewed D1
lane without physical attendance when the allowed device states can safely
remain stopped after failure or have an already authorized, demonstrated
machine recovery route. Safe stopping must describe the device state and any
time-sensitive hazard; killing the host process alone is not such evidence.
Use existing runners and journals where practical, not a new framework merely
to express this delegation. Activation requires the exact target/action list,
reachable implementation, fixed observations, failure/stop or recovery evidence,
and focused failure-path validation to close together under independent review.

One explicit operator grant binds a finite scope with positive time and action
limits. Within that unchanged, activated scope, the agent may select named
allowlisted actions, refresh target/boot/health bindings, observe results and
perform the bound recovery without another request at each step. The agent
cannot expand or renew the grant. Reserve required recovery capacity before an
effect; expiry blocks new experiments but not already authorized recovery.

This delegation covers only non-partition D1 actions expressly allowed by the
common boundaries. It permits no new persistent privileged-data write, generic
shell/root command, configuration/security change, or partition payload. A
separately delegated exact data operation such as PMSG keeps its own single-use
limits. R1/F1/F2, fastboot exceptions and other existing physical-return lanes
receive no waiver from this section. Unattended F1 requires its actual
failure-specific automatic-recovery evidence under Conditional Autonomous F1,
except the separately incorporated S22+ deferred-physical native-baseline mode
and the deferred option of its proportional-research scope below.

Source/scope/target drift, a new hazard, exhausted limits, unhealthy starting
state, lost recovery or unresolved session failure blocks the next effect.
Intent-before-effect, no replay, shared guards, bounded observation, final
health and target isolation remain mandatory. An allowed stable failure state
may park without new effects; any required physical intervention is requested
then, unless the reviewed failure model requires attendance before starting.
Defining this reusable delegation activates no target or current session.

## S20+ Bounded Autonomous Research Delegation
The S20+ target contract may activate one independently reviewed autonomous
research session without per-invocation attendance. It grants no authority
until the target section, exact runner, hostile tests, and execution-critical
identities receive independent `PASS_GO` and are mechanically activated.
The lane is exact `SM-G986N/y2q/y2qksx/G986NKSS8IYC2` only. Each session starts
with bounded public ADB inventory, requires one healthy match, binds hashed
serial/topology/current boot, and expires on disconnect, unowned reboot,
identity/build/source drift, unhealthy Android, foreign guard, or endpoint
ambiguity. Other rows receive zero commands.
Only reviewed named actions are selectable: bounded public D0 collection;
fixed no-input root-read-only profiles with complete commands, paths, node
types, bounds, and parsers; `reboot-system`; and a separately reviewed atomic
`download-roundtrip` choreography with its own guard/finalizer.
Callers supply no path, shell, property, service, executable, mount, credential,
or destination.
Root profiles may report only fixed bounded metadata, digests, and explicitly
parsed proc/sys text into `workspace/private/`; they extract no file bytes.
The lane forbids Odin payload/archive/partition transfer, F1 dispatch, root or Magisk/configuration
mutation, packages, shared-storage writes, mounts, deletion, permission,
property/service/security changes, and generic `su`.
Intent precedes each effect; uncertainty never replays. Entry/return intent is
one atomic no-replace node containing both child/campaign counter snapshots;
debit-only or partial-scope state grants nothing. Recovery requires a canonical
campaign/session/ordinal/source/endpoint/predecessor chain. Only the fixed
`/usr/bin/odin4 --reboot -d <bound-endpoint>` payload-free return may leave
Download. One attended opening creates a finite monotonic campaign. A reserved
return survives expiry only for bound arrival/return/final health and grants no
new baseline, entry, transaction, or capacity. Pre-F1 readiness stops before
F1 intent/entry/approval/transfer; F1/R1 remain freshly attended.

## Common R1 Invariants

R1 exists only for a target-contract-named persistent privileged-data experiment outside D1/F1. Its runner, schema, artifact closure, fixed commands, cleanup, recovery, and hostile tests require review before activation; capability PASS prepares no run or live authority.

One fresh attended approval binds the exact target/current boot, payload bytes, finite state/staging/module surface and inventory, root commands/reboots, cleanup, and recovery. The shared guard and intent-before-effect journal make each effect one-shot and retain the guard after uncertainty or malformed state. Strict typed JSON rejects duplicate keys, bool/integer substitution, indirect nodes, and raw-receipt mismatch. A post-intent write/fsync cut is `uncertain-consumed`: never replay it, but keep exact preauthorized recovery reachable. Callers select only named actions, never a path, shell fragment, ID, property, service, mount, credential, or executable.

An R1 journal final name exposes only complete file-fsynced bytes via atomic no-replace publication and directory fsync: before publication it is absent; afterward it is complete and parseable. Direct final-name writes are not durable R1 receipts.

Staging and installation are separate; staging intent is not a root-data attempt. Before install intent, exact prepared-only decline or same-target recovery may remove owned staged bytes and close with zero installs; install intent consumes the attempt without a result. Recovery revalidates only branch inputs and remains reachable without candidate build inputs. Before Magisk BusyBox use or disable-marker change it re-reads prepared Magisk and exact helper bytes. Stock AP remains required through transfer, but an exact completed-transfer health finalizer must not reopen it.

A privileged R1 sink must not reopen a payload from normal shared user storage. Stage it only in one fixed, exclusively claimed non-shared directory inaccessible to untrusted app UIDs; bind the direct non-symlink directory by owner, mode, and exact child set, and bind each direct regular payload by owner, mode, link count, exact size, and SHA-256 immediately before the sink. Directory link counts are filesystem-dependent and are not authority receipts. Concurrent independently authorized writers with the same staging UID are outside the lane and constitute an immediate stop. Ordinary, stock/root-absent, and abrupt-cut cleanup must remain available to that non-root staging owner and remove only bounded regular remnants at the fixed names without replaying installation.

Normal terminal requires bounded observation, one-shot replay proof, disablement, healthy exact-target return, and owned-stage cleanup. Each reboot rebinds its exact current source boot immediately before intent, and no returned observation may reuse the prepared or any earlier durable boot ID. Recovery never waits after an effect; Android-root recovery touches only the named disable marker. If exact rooted Android is unavailable, only separately reviewed stock recovery may consume a durable handoff and one prebound boot-only stock artifact; another F1 grants no authority. Physical Magisk Safe Mode is outside ordinary R1 because it can mutate Magisk database/configuration state in addition to module markers; a future target may authorize it only after separately binding and reviewing every such persistent side effect. Install, reboot, disable, cleanup, and stock transfer never replay after their durable intents.

Stock Download attribution requires an empty baseline, durable attended physical-action intent, and one exact bound arrival. The initial wait is finite. After an intent-only cut, a later invocation may observe the current sole exact endpoint once and publish arrival, but cannot repeat baseline or physical action. Legacy baseline-only, malformed arm/arrival, or a different endpoint grants no transfer. After rollback intent, missing/partial transfer results permit observation and recovery only, never Odin replay. Later exact root-absent health may close while retaining an unproved outcome; it cannot relabel completion or stock provenance.

Device one-shot evidence uses only the reviewed writer/parser's exact canonical bytes; semantic JSON equivalence, escaped fixed tokens, and out-of-range numbers are invalid. Cleanup may remove a bounded partial regular file only at its fixed owned staged name after staging intent; symlink, hardlink, special/oversized file, or extra namespace entry remains a stop.

Every host-reporting cut resumes without repeating a device effect. Durable branch terminal input, including stock health and transfer state, precedes cleanup. A finalizer may derive it from a complete journal, accept consumed partial cleanup only after read-only stage absence, publish a missing terminal, release a post-terminal guard, or re-emit an exact terminal after that guard was already released and only stdout was lost. A present foreign guard still rejects. Except for those terminal-only cuts, it repeats fresh target/root/branch reads; older health is not a standing lease.

R1 never weakens forbidden partitions, permits raw block access, or makes root general maintenance authority. Target/build, Magisk, payload, namespace, command/schema, recovery artifact/transport, or health-model drift expires it.

## Common F1 Invariants

The reusable ordinary F1 design is
`docs/operations/DEVICE_ACTION_PROCESS_V2.md`. Before approval, its runner must
prove the exact target/profile, regular candidate and rollback artifacts at
stable absolute paths, exact size and SHA256, permitted archive membership,
known healthy starting state, demonstrated physical recovery, a new durable
journal, and bounded observation/final-health requirements.

Ordinary attended F1 requires one fresh approval binding one candidate and
recovery. An activated bounded attended F1 session or conditional autonomous
F1 session below may replace that human approval with a fresh machine-validated
binding for each candidate within its explicit grant. The separately activated
S22+ proportional-research scope below also permits spontaneous in-scope
candidate selection under one original task approval.
The retired trial grants no approval waiver. Once candidate execution begins,
rollback never waits, except under the exact S22+ deferred-physical modes below.
Uncertain candidate execution never replays. New prospective repeat operations
are permitted only by the explicit closed-health exception below.

The separately reviewed [S22+ native roundtrip first qualification V1](S22PLUS_NATIVE_ROUNDTRIP_FIRST_QUALIFICATION_V1.md)
is incorporated at common-contract precedence, SHA256
`a6017cc22041c99814e5900a65c20945d3bf3eecb750aecc387dfd895fd4e087`.
Its exact one-transaction S22+ FYG8 specialization permits only a second
transfer of the same native N after proved first native health and exact
Download arrival. It retains the original permanent consumed claim, a separate
one-shot restoration intent and one A cleanup/fallback, with no native retry
after a research stop. This definition is dormant until its complete owner is
independently reviewed/qualified and its exact finite attended grant is current.
Ordinary F1, historical candidates and every other target retain their existing
no-replay and recovery rules. This is an explicit permanent-boundary exception,
not a role-label bypass or a standing native-baseline lease.

The separately reviewed [S22+ P384 native roundtrip followup V2](S22PLUS_NATIVE_ROUNDTRIP_FOLLOWUP_V2.md)
is a distinct common-boundary exception, incorporated at common-contract
precedence with the SHA256 declared below. Only its exact unconsumed P384
AP/member and fixed manifest/run selection may use one N installation, one
same-N restoration after proved first health/timely Download, and one exact
A cleanup/fallback. It uses a separate immutable V2 claim and original finite
deadlines. V1's policy digest, closed budget, claims and records stay unchanged.
No record is renamed or released; ordinary F1 and all other targets retain the
content-keyed no-repeat boundary. V2 likewise requires independent completed
owner qualification and a fresh finite attended approval before any effect.
V2 policy SHA256: `6f62dbe4d53be7839e9a5f06dfcb922bc1af39545f30734d499dfe73caccff4e`.

The [S22+ bounded attended native baseline V1](S22PLUS_NATIVE_BASELINE_V1.md)
is a separate permanent-boundary exception, incorporated at common-contract
precedence with the policy SHA256 below. Only its reviewed exact owner may end
a qualified operation in healthy `NATIVE_CLOSED`, and only a complete live
bootstrap qualification may admit its exact native image/physical target for
subsequent normal baseline installation/restoration. This explicitly specializes
ordinary content-keyed no-repeat and mandatory Android cleanup for that role.
The original native installation claim and every role intent remain consumed;
ordinary candidates and the closed P383/P384 exceptions are unchanged.
At most three operation reservations/600 suspend-aware seconds are bound by one
separately returned attended grant. Bootstrap alone has two declared native
roles; each reservation has one shared exact Android exit/fallback role. An
unexplained failure never authorizes another native role. Before current review,
source-qualified preparation, attendance and a finite grant, the definition is
H0 only. Normal reuse also requires the retained live admission proof. Boot-only
membership, exact A recovery, source/target identity and all other-target limits
remain permanent.
Native baseline V1 policy SHA256: `7fa75b712fbdaa8a84dd3920f2dd56eb3bc9337205ea07058d21992b482400e7`.

The [S22+ attended resident native baseline V2](S22PLUS_NATIVE_BASELINE_V2.md)
is a distinct permanent-boundary exception, incorporated at this same precedence
with the policy SHA256 below. Its exact reviewed owner may use an admitted
resident N, one distinct globally one-shot E and the prebound admitted N normal
restoration, with one shared exact Android A exit/fallback per operation. Live
bootstrap qualification alone admits N; its original content claim stays
consumed. E never inherits that exception. Normal E-to-N return requires proved
E health/workload and exact timely Download. Uncertainty stops every further
native role and retains only the original one-shot A recovery. At most three
reservations/600 suspend-aware seconds and actual attendance are bound by a
separately returned grant. The resident service has no normal lifetime ceiling;
its signed 64-bit admission counter and finite host/session bounds remain
separate. Current independent review, artifact qualification, exact authority
and live N admission remain required; the definition alone is H0. V1's bytes,
pin and consumed claims, ordinary F1 and every other target remain unchanged.
Native baseline V2 policy SHA256: `653aba9bdd29ddf0f26487755c3a0c9ca3c1fae50bbeff8b73ebffacb4c2c8fd`.

The [S22+ native baseline with deferred physical recovery V1](S22PLUS_NATIVE_BASELINE_DEFERRED_RECOVERY_V1.md)
is a separate permanent-boundary exception at this same precedence. Only its
explicit fresh `deferred-physical-v1` request may waive attendance for one
native-origin V2 experiment, at most one reservation/600 BOOTTIME seconds.
Its normal N -> E -> N proof, admitted N and globally one-shot E rules remain
unchanged. Failure stops research, retains ownership and defers physical A
recovery with unknown powered device activity until actual attendance. This
expressly specializes boundary 1, immediate rollback and V2's attendance rule;
it does not claim Conditional Autonomous F1's automatic-recovery qualification.
All other boundaries, original one-shot A, no replay, exact health, current
source-bound review and returned finite approval remain required. This policy
definition creates no grant or device action.
Deferred physical V1 policy SHA256: `6f67b4db753f5e91c226337ea3ba291affab750a3832a022a1c3c19d3f3ece16`.

Keep host rejection, local parser failure, device-session start, transfer
start/completion, observation, rollback, and final health distinct. A dry run
or pre-session host failure is not a candidate transfer, but any changed
execution-critical closure requires a new exact binding before live use.

Use ordinary absolute artifact paths. Do not pass `/proc/self/fd/*`, sealed
memfd paths, or runtime path-rebinding adapters to a transfer tool. Revalidate
the opened regular file after the tool returns.

F1 PASS requires both the intended bounded observation and the target-specific
healthy terminal state. Candidate boot or transfer success alone is not PASS.

## Task-scoped proportional S22+ research

The [S22+ proportional research V1](S22PLUS_PROPORTIONAL_RESEARCH_V1.md)
policy is incorporated at common-contract precedence, with its bytes bound by
the capability review, parent authority and child recovery closures. Its new
mode permits one finite operator-approved task to select later in-scope E
candidates and its named D1/F1 transitions without per-candidate human approval.
Every child still binds actual verified artifacts, current reviewed machinery,
exact target/health and its original one-shot recovery before effects.

Its independently reviewed fixed D0 observer may reobserve after a pure read
failure under the current foreground task. A successful new observation is
separate evidence; it does not rewrite the old failure or close an unresolved
state-changing owner. A new-mode E may become repeat-eligible only after its
original global claim and complete healthy operation are proved. Each later
repeat is a fresh intended operation, never a release or replay of an old
claim. Historical consumed E images remain ineligible.

The explicit deferred option accepts later attended physical A recovery
without claiming automatic failure recovery or device quiescence. Task budgets
replace the old one-E/600-second limit only in this new mode; protocol and
individual effect bounds remain. Boundaries 2–6, target isolation, private
evidence, intent-before-effect and no uncertain state-changing replay remain.
Other targets, old approvals and absent-mode runners receive no waiver.

## S22+ native session V3

The [S22+ native session V3](S22PLUS_NATIVE_SESSION_V3.md) is a separate
common-incorporated, review-gated specialization of the proportional S22+
research scope. Its clean owner may bootstrap one fresh N from healthy A with
actual attendance, then select fresh in-scope E candidates and restore its
V3-admitted N. Bootstrap requires two N installations and four authenticated
health/close sessions; normal N/E/N requires starting-N health/CONTROL, the
selected E health/CONTROL and one final N health/DETACH with actual descriptor
close. Its fixed task budget is one to three operations and 60–7200 original
BOOTTIME seconds. A new runtime scope requires scoped independent review.

`S22PLUS_NATIVE_STORAGE_CENSUS_V1` adds one fixed D0 operation on an already
admitted N: authenticated health, the bounded LU0 metadata census above and
DETACH with actual descriptor close. It consumes one operation when its unique
native attempt begins, including a completed negative census. Pure host
preflight failure remains unconsumed. Normal census execution sends no CONTROL
or AP payload. Complete negative metadata is `NO_PROOF` independently of
proved native health. Protocol uncertainty retains only the task's original
attended one-shot A recovery, since the census has changed no partition.
Neither census success nor that existing boot recovery qualifies GPT-write
recovery. Partition writes and formatting remain forbidden outside the separate
exact G2 and native ext4 exceptions below.

Only an explicitly granted deferred V3 task waives attendance for native-origin
operations; it retains unknown powered device activity and later attended
physical A recovery after uncertainty. This specializes boundary 1 and the
immediate-recovery rule without claiming automatic recovery. Physical USB
reconnect trials and bootstrap remain attended. Every normal transition retains
timely measured departure/Download, target and artifact binding, global F1
exclusion, original one-shot A and no uncertain replay. Historical claims,
admissions and grants confer no V3 authority. Current independent review of
the reachable owner, host installation and native source scope plus an actual
returned finite grant are required; definition alone grants no device effect.

## S22+ native root inspection

The [native root inspection V1](S22PLUS_NATIVE_ROOT_INSPECT_V1.md) is adopted
only through V3's separate `root-inspect` operation. One returned attended
grant allows one operation and at most 1800 original BOOTTIME seconds:
healthy original A, one fresh inspector N transfer, authenticated health and
one fixed inspection, same-boot health/CONTROL, one original-A return and exact
Android32 final health. The one-shot image earns no N admission and cannot
enter bootstrap, experiment, storage census or another native role.

Only entry 41 of the unchanged retained Android32 GPT may be inspected.
Exact device/GPT binding precedes the RAM-only partition `BLKROSET=1` control;
the authenticated control intent is durable before EXEC. Block RO readback,
the existing clean-superblock gate, and `ro,noload,nodiscard,nodev,noexec,nosuid`
precede bounded file-tree/marker comparisons. Dirty or recovery-needed state
is reported without mounting. No filesystem data write, repair, extraction,
chroot, flag clear, GPT mutation or userdata file access is authorized.

The retained target-kernel error/orphan paths make block protection a permanent
inspector invariant, including for initially clean filesystems. Failed or
uncertain execution never retries. All previous format, install and candidate
claims remain consumed; no negative observation releases them. V3's existing
global exclusion, same-host-boot, attended physical Download, one-shot A and
health-only recovery rules remain binding. Source-bound independent review,
actual artifact qualification and the returned grant are separate prerequisites.
The named foreground preparation D0 is read-only Android health/GPT/statfs,
not native_data mount or file access, and grants no experimental transfer.

## S22+ fixed mountless native_data evidence

The separately reviewed [root evidence V1](S22PLUS_NATIVE_ROOT_EVIDENCE_V1.md)
is adopted only as V3's `root-evidence` operation. One returned attended grant
permits one Android-origin reader N and one original-A return within 1800
original BOOTTIME seconds, with the existing exact health, endpoint, exclusion,
one-shot intent, no-replay and physical recovery requirements. It earns no N
admission and permits no other operation, E, reconnect or HUD.

Exact entry-41/GPT binding and partition-only RAM RO protection precede a
mountless unprivileged static reader. This separate path may read its fixed
bounded historical files from validly identified clean or dirty native_data;
it never mounts, replays JBD2, clears RO, writes data or executes installed code.
The older inspector's clean-only mount and digest-only observation stay intact.
Only the policy's sealed file list, sizes and private raw suffixes are allowed;
no caller-selected path or arbitrary file access is introduced. A dirty home-
block view can miss committed journal updates, so absence is never proof of
non-execution. Acquisition, Debian runtime proof and filesystem health remain
separate. Raw bytes remain private. Independent review, actual qualification
and a returned finite grant are distinct prerequisites. Offline preparation
proves no current health and grants no effect.

## S22+ fixed installed-Debian userspace probe

The separately reviewed [userspace probe V1](S22PLUS_NATIVE_USERSPACE_PROBE_V1.md)
is adopted only through V3's `userspace-probe` operation. One returned attended
grant permits one operation/1800 original BOOTTIME seconds: healthy A, one fresh
probe N, fixed authenticated probe/DETACH, same-boot health/CONTROL and one
original-A return with full rooted Android32 health. It grants no N admission,
other operation, E, reentry option, reconnect or HUD.

The fixed inspector's exact GPT/partition binding, permanent RAM block-RO
protection, clean-only readonly mount and complete root comparison precede
execution. Only this new profile may enable execution in a child's private
mount namespace through a per-mount bind remount, chroot and run its fixed
verified shell/libc/fork/exit workload with all UIDs/GIDs 65534, no capabilities,
no_new_privs, no inherited extra descriptors and finite process/output bounds.
The parent retains noexec and its existing ACM process-group recovery owner.
There is no filesystem data write, repair, extraction, format, block-RO clear,
GPT change, userdata file access, service, network operation or PID 1 handoff.

Actual child output/exec/wait, complete reaping, normal unmount and unchanged
superblock/GPT proof are independent from Android recovery. Uncertainty stops
research and retains only V3's unchanged original one-shot A recovery. All
prior consumed claims and grants remain consumed. Its separate source-bound
review, actual qualification and finite grant are required; its named fixed
foreground Android preparation D0 grants no mode change or experimental image.

## S22+ installed-bootstrap preflight

The separately reviewed [preflight V1](S22PLUS_NATIVE_PREFLIGHT_V1.md) is adopted
only as V3's `preflight`: one returned attended grant, one operation and at most
1800 original BOOTTIME seconds. One fresh N transfer from healthy original A
owns and consumes the automatic fixed preparation before its first boot. One
sealed current-boot result read, normal native health/CONTROL, one original-A
return and full rooted Android32 health close it. There is no N admission,
other operation, E, prior tail, optional reentry, reconnect or HUD.

P405's exact 81-module preparation and protected root/checker/loader checks
stop before writable mount or root handoff. Partition-only RAM block RO,
clean admission, both mount protection readbacks, fixed unprivileged loader
children, finite child/output accounting, ordinary unmount, complete FD and
mount release and unchanged superblock/GPT are mandatory. The existing native
observer may restart only from the same-run/current-boot sealed result and
adopt the exact already-loaded module set; old temporal insertion witnesses
do not apply. Incomplete modules, timeout, output overflow, unsettled children
or cleanup uncertainty park for the unchanged attended original-A recovery.
No filesystem write, repair, extraction, flag clear, GPT change, installed init,
service/network startup or Debian PID 1 handoff is authorized. Earlier claims
remain consumed. Source review, actual qualification and returned finite grant
are separate; the named fixed Android preparation D0 changes no mode or image.

## S22+ Debian-owned early boot

The separately reviewed [Debian-owned early boot V1](S22PLUS_DEBIAN_EARLY_BOOT_V1.md)
specializes initial userspace and observation ownership only for V3's exact
`debian-early` profile. One fresh attended boot-only candidate owns the retained
73+8 module initialization, exact GPT/superblock reads, partition-only RAM RO,
and one fixed ACM gadget. Debian's shell remains PID1; a fixed child exports
only authenticated bounded RAM evidence. There is no native console, CONTROL,
N admission, E, root mount, RO clear, repair, installed init or filesystem data
write. One returned 1800-second/one-operation grant includes mandatory attended
physical Download, one original A and full Android32 health. No uncertainty
permits replay; normal return's explicit physical phase and expired-work
recovery retain the exact owner and original A. The removed native thermal
service is not inherited as a health/safe-quiescence claim. All other targets,
existing profiles and consumed records are unchanged.

The separately reviewed [Debian USB-first V1](S22PLUS_DEBIAN_USB_FIRST_V1.md)
is an expressly adopted sibling runtime profile under the same `debian-early`
owner. It replaces 73+8/storage preparation with the retained 73 platform
modules and one fixed USB evidence channel. A build-declared `ram-only` subset
uses mandatory checked RAM preparation records and authenticated USB retrieval;
it adds no logger module, printk dependency or post-return `last_kmsg` capture.
The `retained` variant adds the stock `sec_log_buf` retention owner before the
same module sequence. Only bounded authenticated stage lines through ordinary
printk into that existing RAM backend are added, with bounded checked ring
readback and a fixed post-closure Android `last_kmsg` D0 read. It adds no UFS,
block access, direct memory writer, DT/sysctl change, filesystem data write or
native-return experiment. The same fresh finite attended grant, physical
original-A recovery, exact health, global consumption and no-replay rules
apply. Ring acceptance, post-return retention and PID1/USB proof stay separate.

## S22+ Debian logger-only early stages

The separately reviewed [stage probe V1](S22PLUS_DEBIAN_STAGE_PROBE_V1.md)
is adopted only as `debian-stage-probe-v1` under V3's `debian-early` owner.
One returned attended 1800-second/one-operation grant consumes one fresh N,
one stock logger insertion, bounded measured-parent/printk stages and one
physical original-A return with full Android32 health. The fixed 90-second
host window proves no execution. No platform/USB/UFS or block-backed filesystem work,
new reserved-memory writer, panic, installed init or recovery retry is added.
The stock logger uses its existing region/hooks. After healthy closure, only
the fixed same-returned-Android-boot bounded `last_kmsg` D0 reader is adopted.
Complete/partial/rejected/absent record meanings and current-ring/retention/
Android health stay distinct. Independent review and actual qualification
precede a concrete grant; offline preparation remains H0 only.

## S22+ native retained-log calibration

The separately reviewed [native calibration V1](S22PLUS_NATIVE_LOG_CALIBRATION_V1.md)
is adopted only as `thermal-v3-reconnect-ufs-drain-log-calibration-v1` under V3's
`log-calibrate` operation. One returned attended 1800-second/one-operation grant
binds one fresh N on the retained native UFS/drain carrier, one authenticated
fixed root child, one absent-before-call stock logger insertion, two bounded
markers and one physical original-A return with full Android32 health. The
child's exclusive checked RAM character alias and stock reserved-RAM markers
are its only additional writes. Current-ring acceptance, current-backend
membership, same-returned-Android-boot bounded `last_kmsg` D0 evidence and
Android recovery stay separate. No storage command, mount, persistent data
write, Debian execution, normal native CONTROL return or replay is adopted.
The original owner preserves failure stops and one-shot physical recovery;
independent review and A/B/ARM64 qualification precede any concrete grant.

## S22+ Debian early file pilot

The separately reviewed [file pilot V1](S22PLUS_DEBIAN_FILE_PILOT_V1.md)
specializes boundaries 2 and 3 only for `debian-file-pilot-v1`, using V3's
existing attended `debian-early` owner. One fresh N transfer consumes its fixed
73+8 module initialization, clean protected checker/root admission, one
native_data-only RO clear/RW mount, conditional fixed `var/lib/lab` directory
and one exclusive run-bound evidence file of at most 16384 bytes, including
ordinary ext4 metadata/journal writes. Checked file/parent synchronization,
one ordinary unmount and post-unmount partition RO/GPT/clean checks retain
separate completion facts. Debian shell stays initial PID1; there is no gadget,
USB request, installed-code execution, replay, repair or other-partition write.
New RO-clear, RW-mount, directory and file effects in the persistent-write
phase require kernel BOOTTIME below 300 seconds. A fixed host
window 360 seconds after the original N completion grants only the declared
physical-return phase, with offline proof pending and device activity unknown.
One returned 1800-second/one-operation attended grant, one original A, full
Android32 health and all existing no-replay/physical-recovery rules remain.
Prior consistency recovery and later mountless-file retrieval are separate
reviewed owners; neither is silently included in this pilot. All other target
and boundary conditions remain unchanged.

## S22+ Debian storage-first file evidence

The separately reviewed [storage-first sibling](S22PLUS_DEBIAN_FILE_FIRST_V1.md)
specializes boundaries 2 and 3 only for `debian-file-first-v1` and its fixed
`debian-failure-observer-v1` variant under the existing attended early-file owner. It retains every file-pilot lifecycle, exact target,
clean full-root admission, 16 KiB exclusive-file, absolute deadline, one-shot
cleanup and physical-return limit. Its sole preparation change is stock logger
plus the retained 67-module prefix, then the existing eight UFS modules, then
protected admission and checked file header/log/READY before the six remaining
fixed module insertions. Version-2 chained BEGIN/result records require checked
write, synchronization and readback before each later effect. Stock retained-RAM
logging and same-returned-boot bounded retrieval reuse the integrated logging
mechanism. No gadget, host challenge, installed code, replay, repair or additional
partition write is authorized. Separate reader and recovery owners remain separate.
The same policy separately adopts `debian-failure-observer-v1`: only its fixed
per-helper supervisor/worker pair, anonymous shared RAM, bounded authenticated
kernel-log outcomes and version-3 supervised file evidence are added. All
storage surfaces, original deadlines, physical recovery, separate-reader and
no-replay limits remain unchanged. Missing/reaped/pending worker records add no
cancellation, descendant-settlement, cleanup or recovery proof.

## S22+ streamed protected preparation

The separately reviewed [staged preflight V1](S22PLUS_NATIVE_STAGED_PREFLIGHT_V1.md)
is adopted only as V3's `staged-preflight`: one returned attended grant, one
operation and at most 1800 original BOOTTIME seconds. Healthy original A,
one fresh N, authenticated native health, one intended fixed EXEC, DETACH,
same-boot CONTROL, one original-A transfer and Android32 final health form
the complete graph. There is no admission, E, reentry, reconnect or extra probe.

The root inspector's exact entry-41/GPT/RO/clean-root guards and owned cleanup
remain. The fixed pinned `e2fsck -fn` executes before mounting; no ambient
checker configuration or external journal is admitted. After full root
closure, only two fixed unprivileged loader checks may use private readonly
exec mounts. Checker/loader children have zero capabilities, no_new_privs,
closed extra fds, fixed resource/output limits and the inherited outer ACM
command group. No filesystem write, repair, module reload, mdev scan,
installed-init execution, service/network startup or PID 1 handoff is added.

Each stage's raw stdout is durably captured through the existing authenticated
transport. H0 prefix rederivation may identify only received stage markers;
it cannot turn a missing EXIT/DETACH/close or unresolved cleanup/group into
completion, native health, recovery or a retry. Existing V3 physical original-A
recovery and health-only continuation retain their no-replay rules. Separate
independent review and image qualification are required before the exact
target may activate a finite grant. Fixed preparation D0 is the unchanged
Android root-health/shell-v2/GPT/statfs profile, with no control or transfer.

## S22+ readonly root-transition witness

The separately reviewed [root-transition witness V1](S22PLUS_SWITCH_ROOT_WITNESS_V1.md)
is adopted only as V3's `switch-root`: one returned attended grant, one
operation and at most 1800 original BOOTTIME seconds. Healthy original A,
one fresh N, authenticated first-boot native health, a fixed parent-PID1
terminal request, readonly root transition, separate post-exec witness and
one fixed Download/original-A return form the complete graph. There is no
admission, E, prior tail, reconnect, reentry or additional operation.

The unique pre-request compound intent consumes both the terminal transition
and its sole fixed witness return. A separately durable continuation receipt
binds that return to the original intent/run/boot/nonce and target departure
snapshot. Neither partial delivery nor later observation renews any effect.

The exact three native worker slots must settle before protected checker/root
admission. Partition-only BLKROSET, clean-superblock and full root/GPT checks
retain their no-write invariants. PID1 owns checker failure settlement itself.
Only the pinned static BusyBox and RAM witness execute; native_data retains
readonly/nodev/nosuid/noexec and block RO until reboot. Explicit mount moves,
ordinary old-run/work-tmpfs unmounts, descriptor closure and sealed same-boot state
precede the irreversible switch_root. The same ACM descriptor and gadget
survive this readonly unit; installed Debian init and NCM are not selected.

Actual post-exec PID1/root/executable/mount/FD and worker proof is distinct
from a pre-exec marker, return acceptance and final health. Authenticated
prefixes may preserve a reached witness but grant no replay or closure.
BusyBox late exec/kernel failure may leave unknown activity; existing
attended physical original-A recovery remains the only authorized fallback,
without an automatic-recovery claim. Exact A transfer and full rooted Android32
health retain their one-shot/health-only continuation semantics. Separate
source review, A/B qualification and returned finite grant remain required.
The fixed foreground Android preparation D0 performs no mode change or image
transfer. No previous candidate, installation or task claim is reopened.

## S22+ fixed native_data journal recovery

The [separate V1 policy](S22PLUS_NATIVE_JOURNAL_RECOVERY_V1.md) is incorporated
only for the exact S22+ FYG8 Android32/native_data layout. Its V3
`journal-recovery` operation starts from fresh healthy original Android,
consumes one fresh N and one pre-EXEC writer intent under a returned attended
one-operation grant of at most 1800 seconds, and returns once to original A.

The strict writer may replay only the validated internal journal and perform
its exact successful finalization within entry 41. No ordinary fsck repair,
format, installation, GPT change, Debian handoff or external journal is added.
Conclusive child settlement, partition-only RO restoration, full read-only
checker/root admission and unchanged surrounding layout are distinct proof
requirements. Timeout, malformed evidence or I/O uncertainty selects attended
physical recovery without repeating an effect. Original A does not undo
native_data writes; partial recovery is possible and never grants a retry.
Independent review must cover this permanent write exception, source/tool
provenance, real ARM64 failure tests and the existing no-replay owner. H0 and
retained bindings open no grant and prove no current device health.

Its separately qualified `post-autoboot-p432-v1` comparison selection adds only
the two exact authenticated closed-run historical files adopted by automatic
boot V1 and canonical boot-count values 1 through 99999. The strict writer is
unchanged. All immutable metadata/content, single-link checks and complete
finite accounting remain required after replay. An unexpected file, including
a previously unseen runtime record, is a comparison failure, never authority
to delete, admit, repair or repeat replay.

## S22+ Debian-owned integrated initial boot and services

The separately reviewed [integrated boot V1](S22PLUS_DEBIAN_INTEGRATED_V1.md)
is incorporated only for `SM-S906N/g0q/S906NKSS7FYG8`, V3 operation
`debian-integrated` and profile `debian-integrated-v1`. It specializes boundaries
2 and 3 for one fresh boot-only N, one returned attended one-operation/3600-second
grant and one physical original-A return. No prior lane or consumed grant
selects this composition.

Debian shell is initial PID1. Fixed sequential children measure its actual
identity and prepare stock logger plus retained platform modules; the exact
pre-client SPMI provider barrier precedes consumer insertion. One temporary
PID1 entry owns the first raw ACM gadget, then one durably journaled and
separately authenticated compound start owns the eight UFS modules, complete
clean protected root admission, child/FD settlement, one native_data RAM RO
clear and fresh RW mount, root transition, installed SysVinit and fixed
rcS/runlevel-2/service continuations. No old native worker or native admission
is inferred. Display modules and native thermal workers are absent; this
composition claims no physical readiness, quiescence or automatic recovery.

The exact V2 immutable-root and individually bounded mutable-data comparison
remains mandatory before RW; no repair, replay, formatter, reinstall, archive
extraction or other-partition access is added. One original 300-second device
deadline includes 13 liveness samples over at least 120 seconds. Revision-4
bounded authenticated records and checked synchronization are adopted exactly
as defined in the integrated policy. Only its classified reporting I/O loss
after durable START may continue the already-authorized fixed service work
with ACM permanently disabled; all other required failures park. That branch
permits no reopen, RELEASE, gadget change or SSH.

Complete live runtime proof permits release of ACM and reconfiguration of the
same first g1 for pinned same-boot NCM/SSH health, then one separately journaled
fixed shutdown. Physical Download and one original A close normal or failed
outcomes, with no transfer replay and health-only continuation after proved A.
Userspace deadlines cannot recover a kernel stall. Initial, installed-PID1,
service, SSH, local record and final Android health proofs remain separate.
Only the already bounded same-returned-Android-boot retained-log D0 retrieval
is available after healthy closure. H0 qualification opens no grant.

## S22+ automatic Debian initial boot and installed services

The separately reviewed [automatic boot V1](S22PLUS_DEBIAN_AUTOBOOT_V1.md)
is incorporated only for exact FYG8/Android32 native_data entry 41, profile
`debian-autoboot-v1` and V3 operation `debian-autoboot`. It specializes boundaries
2 and 3 for one returned attended one-operation/3600-second grant, one fresh
boot-only N and one physical original-A return. Its unique transfer intent
owns the entire automatic startup; no old approval or consumed image selects it.

The policy's fixed logger/prefix68/UFS8/six-client preparation retains measured
Debian initial PID1 and checked child settlement. Complete clean protected root
admission precedes each of exactly two sequential writable lifetimes: one
bounded exclusive early file with checked sync/unmount/RO restoration, followed
by one installed-root lifetime. The second admission requires RO already set,
repeats complete root checks and verifies the exact owned early file against
its authenticated RAM copy. The original one-file and separately qualified
exact two-file `post-autoboot-p432-v1` selections retain their original meaning.
The separately reviewed `post-autoboot-p436-v1` adds only the third exact
historical P432 runtime file authenticated by the closed P436 reader, with
sealed path, root-owned 0600 single-link metadata, exact size and content hash.
Its two existing complete same-boot admissions remain mandatory before their
respective writes; the second additionally admits only the current owned early
file. Existing bounded mutable extras and canonical boot count remain unchanged.
No separate read-only N is required for this new selection; P434's old result
and P435's separate-P434 prerequisite remain unchanged. No wildcard history,
repair, replay, formatter, installation, raw
block-data writer, GPT change or other-partition write is added.

The fixed RAM witness and installed SysVinit use one absolute 300000 ms device
BOOTTIME deadline, bounded revision-5 local records, reaped rcS/rc2 children and
120-second service observation. The first g1 is attempted once directly as NCM;
network failure may leave local service proof without external access. There
is no early ACM or host continuation. Exact same-boot pinned SSH evidence/health
and one fixed journaled shutdown are separate from local completion. The host
has one original N-completion-derived 360-second observation window. Physical
Download/original-A return and complete health close the owner; uncertain
control never replays. A does not roll back native_data. No quiescence, watchdog
or automatic recovery is claimed. Later storage retrieval requires a separate
qualified finite reader. All other permanent boundaries remain unchanged.

The original separately qualified transition observer uses the existing stock logger
from five existing actors only: file worker, its supervisor, automatic entry,
RAM witness and initial installed hook. Independent authenticated bounded
records observe calls, results and explicit stops without adding a process,
storage file or workload prerequisite. Each actor has at most 96 records of
512 bytes and a 2000 ms cumulative userspace logging budget, clipped to the
unchanged device deadline; kernel stalls are not cancellable. Only this
qualified variant may select the fixed post-closure, same-returned-Android-boot
`last_kmsg` D0 read, at most 4 MiB in 30 seconds, with exact closed owner,
reviewed sources, raw-first capture and before/after health. This adds no
pre-closure read or new control. Missing returns/retention never locate a stall,
prove non-execution or authorize replay.

The separately qualified `post-autoboot-p436-v1` rcS variant adds only the
already existing rcS hook invocation and its immediate fork child as two
distinct actors, for seven total under those same per-actor limits. It observes
the existing record-write/sync/readback/close tail, first wait/sleep/heartbeat,
child reaping, rcS completion and child descriptor cleanup/exec attempt.
Source measurement inheritance is limited to the same pre-exec fork, with
separate sequence/budget and parent/fork identity joins. Post-BEGIN deadline
checks precede fork, record write and exec; original cleanup and failure
semantics remain. No new process, persistent output, writable lifetime or
workload prerequisite is added. The same fixed post-closure D0 and proof limits
apply; a pre-exec record alone never proves successful execution.

The separately qualified `post-autoboot-p440-v1` watchdog/idle variant adds
exactly the P437 early/runtime pair authenticated by the closed P440 reader,
for five immutable historical rows. Each row retains sealed path, root-owned
0600 single-link metadata, exact size and hash; both complete same-boot clean
admissions and existing mutable rules remain unchanged. It selects the same
retained kernel/modules with either the unchanged boot command line or exactly
one appended `cpuidle.off=1`, positively checked against the actual AP/boot and
fixed vendor-boot command line. No other header change or kernel modification
is permitted by this selection. Disabling cpuidle can increase idle power; the
existing deadlines and attended physical recovery remain required.

This variant selects the existing bounded watchdog observer in both idle
choices. Actor eight is the existing runlevel parent; the existing rcS parent
and runlevel parent may each make at most five proc observations before
12.5 seconds BOOTTIME, with 250 ms cumulative proc work per owner, 100 ms
discovery and 25 ms cached-read limits, within the same 2000 ms logging budget.
Only bounded comm/stat/wchan reads of one uniquely identified gh-watchdog
kernel thread are selected. No process, persistent file, watchdog/control
write, scheduler setting, workload prerequisite or deadline extension is added.
Read/logging failures end sampling without changing workload behavior; kernel
stalls remain uncancellable. The same fixed post-closure D0 applies. Samples
can perturb timing and prove neither pet success nor cause or recovery.
The variant still needs its own returned attended finite grant and current
qualification/review; consumed P437/P439/P440 actions are never reused.

The separately qualified `post-autoboot-p444-v1` phase variant adds only the
P441 early/runtime pair authenticated by the closed P444 reader, for seven
exact historical rows under the same metadata and two current-root admissions.
It replaces the optional proc samples with twelve fixed module-local entry/
offset kprobes from the sealed phase declaration and a RAM copy of the exact
serial rcS dispatcher. Only the existing rcS/runlevel parents configure and
read their initially absent `s22phase` tracefs group/instance; no extra process,
watchdog write, return probe, memory fetch or scheduler change is selected.
The instance is bounded to eight CPUs and at most 20 KiB per CPU. At most 28
kernel observations and 34 nonblocking dispatcher packets share one 2000 ms
phase budget, with 500 ms reserved for cleanup, and one authenticated RAM
handover. The original per-actor logger limits remain. Event admission and
normal pumping stop at 15 seconds BOOTTIME; this is not a hard kernel stop. Owned
disable/readback is attempted at the first scheduling opportunity, even after
a budget overrun. The remaining cleanup budget may drain and summarize already
owned records, admitting only event timestamps before that cutoff; it grants
no resumed sampling or rearming. Failed or unobserved cleanup leaves activity
unknown until physical original-A return. No rearming or uncertain-write retry
is permitted. Exact lifecycle, descriptor closure, loss semantics, callsites
and physical limits are in the incorporated automatic-boot policy. This
selection requires independent review, fresh qualification and its own
returned attended finite grant; P441 through P444 remain consumed.

The separately qualified `post-autoboot-p447-v1` single-CPU selection adds only
P445's complete early file authenticated by closed P447, for eight exact
historical rows; its runtime file is not admitted. Existing metadata, hash,
full-tree and both same-boot clean admissions remain mandatory. It uses the
P441 proc observer without phase instrumentation and appends exactly
`cpuidle.off=1 maxcpus=1` to the retained kernel command line, rejecting CPU/
idle conflicts in actual boot/vendor-boot input. It adds no CPU hotplug,
watchdog/control write, process, persistent file or writable lifetime.

Fixed CPU-online `0` is required before first admission. Before second
admission and at fifteen existing progress points, bounded CPU/driver-disable/
CPU reads must each return `0`, with revision-6 durable records binding sampled
CPU and software-enabled state. Two same-boot/count pinned SSH health responses
report CPU `0` and device uptimes at least 120000 ms apart inside the unchanged
300000 ms device and 360-second host limits and shared thirty-read budget.
These are sampled-state/access proofs, not continuous CPU/access, pet success,
hardware renewal or recovery proof. Local service proof and fixed shutdown
remain separate. Exact interfaces and read semantics are in the incorporated
policy. Independent review, fresh qualification, a returned attended finite
grant and physical original-A return remain required; no prior action is
reopened, repinned or replayed.

The separately qualified `post-autoboot-p451-v1` successor adds only P448's
complete early/runtime pair authenticated by closed P451, for ten exact history
rows. The closed physical producer and clean read-only source, exact metadata,
sizes and hashes remain bound. Both complete current-root admissions and the
single-CPU/revision-6 checks above remain mandatory. It replaces optional proc
sampling with the shared RAM serial dispatcher/channel only: no tracefs/kprobe,
observer handover, new process, persistent file or writable lifetime. The
existing rcS parent admits up to 34 fixed script packets and eight sparse
progress records in one 120000 ms relative window clipped to the original
300000 ms deadline and existing 2000 ms/96-record actor budget. Observation
admits at most 1500 ms and leaves 500 ms for later original records; kernel
stalls remain uncancellable. Each nonblocking
pump and final reap drain are bounded as specified in the incorporated policy.
Observation failure closes the channel without gating the original workload.
No service/helper inherits its descriptor. Collection time, individual script
status, dispatcher reap and functional service proof remain distinct; missing
records never prove a stall or non-execution. The unchanged host window,
functional proof, fresh qualification/review, returned finite attended grant
and physical original-A return remain required. No consumed predecessor or
historical complete-root rejection is changed.

The separately qualified `post-autoboot-p455-v1` minimal-boot selection adds
only P452's exact early/runtime pair authenticated by the closed clean P455
reader, for twelve historical rows. Both complete current-root admissions,
metadata/content checks and P454's negative comparison remain unchanged. Its
additional sealed required RAM asset checks inherited virtual mounts/devices
and the RAM lock directory, creates only absent RAM random/urandom character
nodes 1:8 and 1:9 with checked root-owned 0666 metadata, then runs hostname, mdev, urandom and
bootmisc before unchanged runlevel-2 services. The existing rcS child always
selects this minimal program, independently of optional channel success.
Required-input or script failure stops the workload. The five-step channel
admits at most twelve packets under the original budgets; it adds no process,
persistent file or writable lifetime. Script/packet completion is distinct
from service, SSH and shutdown proof. All original CPU/idle checks, deadlines,
physical original-A return, no-repair/no-replay rules, current independent
review and actual qualification precede a new attended finite grant. It adds
no recovery guarantee and does not repin consumed predecessors.

The separately reviewed [bounded ordinary-reboot specialization](S22PLUS_DEBIAN_REBOOT_V1.md)
adds only `post-autoboot-p457-reboot-v1`: two admitted boots and four fixed
native_data writable lifetimes sealed to pre-build mount count M, one ordinary
reboot and final shutdown, two original fixed host windows within the same
one-operation/3600-second attended grant, and original physical A recovery.
Both complete protected admissions remain mandatory in each boot. It adds
only its exact current/history files, finite packaged-log rotation rules and
optional producer-derived old shutdown file; no wildcard, repair or replay.
Its named `debian-reboot-baseline-d0-v1` permits the current foreground task's
fixed existing-node 4096-byte native_data read with exact closed-return/GPT/
Android32 binding and same-boot health brackets after current review/adoption.
It requires no physical attendance or per-read request, adds no mount, ioctl,
node, helper, write or control, and is not full-root admission. Synthetic H0
baselines cannot admit physical use. No consumed artifact or grant changes.

The separately reviewed [bounded cron specialization](S22PLUS_DEBIAN_CRON_V1.md)
adds only `post-autoboot-p458-cron-v1`: fixed packaged cron stop/start/restart
before the unchanged stable-service observation, one fixed boot-1 job and one
512-byte exclusive report on native_data, authenticated by both boot-2
admissions and compared exactly with its acknowledged first-boot bytes.
Its exact RAM crontab is armed once and retired before the output attempt;
an exclusive RAM intent prevents retries by already queued invocations.
Only its separately owned one-shot RAM revocation remains allowed on failure
or expiry: revoke the exact READY and mounted schedule inodes, set the schedule
mtime to zero to invalidate cron's cached system table, and record their
outcomes in RAM. It adds no disk write, control retry, renewed workload budget
or quiescence claim; in-flight effects remain uncertain and physical A is required.
Original PAM behavior is retained and temporary output is confined to an
8 MiB/512-inode RAM `/tmp`. It retains the original two-boot/four-lifetime
owner, fixed pre-build D0, no-replay rules and physical original-A return.
The four exact final P458 snapshots are prospective producer-derived input,
not post-Android retention proof. Package installation, persistent-config
changes, wildcard admission, filesystem repair and automatic recovery remain
outside this specialization. Current review, real qualification and a fresh
attended finite grant are still required; no consumed record is repinned.

The separately reviewed [persistent cron configuration specialization](S22PLUS_DEBIAN_CRON_CONFIG_V1.md)
adds only `post-autoboot-p459-cron-config-v1`, namespace `p460`. Boot 1 creates
one sealed root:root 0644 cron.d file after daemon/cron-process settlement;
scheduled first-boot invocations cannot claim an intent or write a report.
Both boot-2 admissions require its exact contents, inode and nanosecond
mtime/ctime joined to authenticated first-boot creation and reboot records.
One real second-boot cron job creates a 512-byte exclusive native_data report.
Checked completion, a final atomic RAM success publication and worker
settlement precede any retirement. Normal retirement requires a fresh
successful RAM gate-revocation claim, one daemon stop, settled current-root
cron/PAM processes, exact held-file verification, one unlink and parent sync,
then one verified daemon start before completion. A prior abort claim or a
readable failed completion/revocation record cannot authorize retirement.
Only fixed one-shot RAM gate revocation remains allowed after failure/expiry;
there is no disk cleanup, control retry or guaranteed configuration removal.
The same two-boot/four-lifetime attended owner, fixed baseline D0 and physical
original-A return remain. Five P459 final producer snapshots are prospective
exact expectations, not post-return retention or present-clean-state proof.
Package installation, general configuration mutation, repair, automatic
recovery and any consumed-operation replay remain outside this specialization.

The separately reviewed [Debian Download return specialization](S22PLUS_DEBIAN_DOWNLOAD_RETURN_V1.md)
adds only `post-autoboot-p460-download-v1`, namespace `p461`. It retains the
same cron configuration workload, two boots, four admitted writable lifetimes
and ordinary first reboot. The final authenticated `download` intent selects
the RAM serial SysV dispatcher and fixed final hook after normal K01–K05
cleanup. Exact native_data root identity and ext4 superblock RO, one exclusive
RAM claim and the original deadline precede preparation/control. The five
declared stock modules are inserted once from pinned RAM descriptors; exact
SDAM providers, registry and writer binding are checked. Their documented
initialization effects and stock error-path hazard remain attended work.
One literal Download restart has no alternate control or replay. A failed or
returned operation parks without disk cleanup; RAM error evidence is bounded
and available only after its unique log has opened.
The host observes exact Download and transfers original A within 90 seconds
of the original final-control intent, clipped to the original grant. Healthy
normal closure joins that ticket and original A; physical fallback cannot
prove automatic return. An uncertain owner uses only its original attended
recovery. This does not activate unattended execution or failure recovery.
Five P460 final producer expectations retain their original source provenance;
they do not prove current clean state or post-Android file retention.


The separately reviewed [one offline package specialization](S22PLUS_DEBIAN_PACKAGE_V1.md)
adds only `post-autoboot-p461-package-v1`, namespace `p462`, to that same owner.
After first-boot services, one pinned dpkg invocation installs the already
embedded exact hello arm64 package. Its fixed payload, database replacements
and documented internal transaction staging/error unwind are the only added
persistent effects. An authenticated intent precedes installation; settled
successful children, empty audit/verify output, the fixed hello function,
exact sealed post-state and checked synchronization precede completion.
Both second-boot protected admissions require the completed first transaction
and ordinary reboot, exactly 52 new entries and two database replacements,
with every other immutable row unchanged and every unknown path rejected.
The second boot verifies and runs hello without installing again. There is no
apt/network work, dependency installation, service-policy change, extra boot,
new writable lifetime or package cleanup. Partial installation may remain;
original A does not revert native_data, and failure never permits retry or
repair. Current physical M=34, full qualification, independent review and a
fresh finite attended grant remain required. The five P461 final producer
expectations retain their provenance and are not post-Android retention proof.

The separately reviewed [USB HTTPS APT specialization](S22PLUS_DEBIAN_APT_V1.md)
adds only `post-autoboot-p462-apt-v1`, namespace `p463`, to the same attended
two-boot/four-lifetime owner with fresh physical M=38. It permits the exact
temporary host NetworkManager USB share and its managed DNS/DHCP/NAT/forwarding,
guest RAM resolver/default route, and one authenticated CLOCK_REALTIME handoff
per boot before cron; no RTC or persistent networking/time change is added.
Unprivileged signed HTTPS acquisition and an exact one-package plan precede
one root APT intent/transaction installing tree. RAM frontend state and disabled
PTY retain child settlement. The sealed cumulative hello/tree state, unchanged
other package paragraphs, fixed tree output and sync qualify completion.
Second-boot admission requires the completed first chain and exact state;
there is no second acquisition/install. Partial changes may remain and original
A cannot undo them; no repair, retry, removal or extra writable lifetime is
authorized. Host sharing cleanup follows A completion or stopped normal work,
never consuming the automatic-return window. Only its final/recovery health
allows one whole-bracket replacement for the exact target disappearance under
the original deadline; no storage/control replay follows. Fresh finite scope,
attendance, full qualification and independent review remain required.

## S22+ native-first installed-Debian handoff

The separate [handoff V1 policy](S22PLUS_DEBIAN_HANDOFF_V1.md) specializes
boundaries 2 and 3 only for exact FYG8/Android32 native_data entry 41. One
returned attended V3 `debian-handoff` grant permits one operation and 3600
original BOOTTIME seconds. It starts from healthy original A, installs one
fresh archive-free N, proves native first-boot health and performs the fixed
protected worker/checker/full-root admission before a single writable lifetime.

The unique compound intent owns ordinary unmount of the protected root, one
partition-only RO clear/readback, a fresh normal RW mount, actual PID1
switch_root/RAM witness, installed init and native ACM retirement. The witness
and first synchronous SysVinit hook use the original run/nonce/boot and
300-second deadline. Fixed continuations require independently retained prior
proof and cannot renew authority. Failed hooks park and cannot release rcS.
Only fixed RAM overlays and device-node preparation are added; the physical
artifact excludes VM substitutions, an installation archive and formatters.

The hook proves actual installed PID1 and native-fd retirement before native
ACM unbind. Exact NCM selection and pinned SSH must join that same kernel boot.
Only health and one separately journaled fixed shutdown are selected. There
is no package workload, ordinary reboot, generic remote command or N admission.
Normal return pauses for attended physical Download under one original bounded
continuation. Existing exact endpoint/Odin revalidation precedes one original
A transfer and full rooted Android32/GPT health. Uncertainty never replays
the handoff, shutdown or A. Completed A permits only remaining health reads.

This permits normal Debian root/service writes only on native_data, with no
repair, reinstall, partition-table change or access to Android data. Forced
return may leave that filesystem dirty; Android health and NCM departure do
not prove clean ext4. Current independent source review and A/B qualification
are prerequisites, never live authority. All older consumed records remain
immutable. The fixed predecessor preparation D0 remains separately bounded.

### Debian progress and same-gadget successor V2

The separate [V2 policy](S22PLUS_DEBIAN_HANDOFF_V2.md) specializes the same
exact FYG8/Android32/entry-41 exception for a fresh one-operation attended
V3 grant. P410 V1 is consumed and closed; its frozen source, review and grant
do not acquire V2 semantics. Only profile
`thermal-v3-reconnect-ufs-drain-debian-handoff-v2` selects the successor.

Protected admission keeps the exact archive except its one declared mutable
wtmp data file, and individually checks only the V2 policy's bounded optional
log/seed/boot-count paths. All other additions and mutations are rejected.
Clean superblock, complete unprivileged checker, exact GPT/markers/witness and
partition RO remain mandatory. Dirty or ambiguous roots stop before RW, with
no repair or journal replay. The prior pristine comparison is not relabelled
as evidence of the current root.

Fixed read-only RAM overlays select sequential Debian wait children: installed
init proof, host-retained START, actual rcS, actual runlevel 2 and thirteen
same-boot/init/cron/sshd samples spanning 120 seconds. Native preparation and
Debian observation retain one 300-second deadline through authenticated release
acceptance. Started services or an uncertain later USB operation may remain
active; failure requires the bound attended recovery. Every executed rc child has
closed ACM/state descriptors; there is no competing native manager or respawn.
The system crontab is temporarily empty; no package workload is selected.

For fresh reviewed revision-4 helpers only, V2 additionally permits one
exclusive bounded per-run evidence file and its fixed parent on native_data
after protected admission. Checked durable START precedes its ACK. A known
reporting I/O loss after START may disable ACM permanently for the remaining
fixed startup/service observation under the same deadline. The authenticated
local chain must record the loss before continuation; subsequent hooks cannot
reopen/send, receive RELEASE, change USB or request shutdown. They finish the
bounded local observation and park for the bound attended physical recovery.
Storage, identity, authentication, close, child/service and deadline faults
remain fatal. Exact paths, 15,616-byte bound, error classes, checked sync and
no-replay limits are in V2. This specializes only reporting failure behavior
inside that already-owned operation; it leaves pre-RW admission unchanged and
grants no persistent-file retrieval action or authority for a later boot.

The existing compound intent owns all phases. Independently retained runtime
proof precedes fixed release, final ACM close and exact UDC unbind. Debian
then reconfigures the same original g1; it must not delete that gadget or
create a second one. Partial transition uncertainty stops without replay.
Same-boot pinned SSH, one fixed shutdown, original physical Download/A recovery
and Android32 health retain their original limits. Independent changed-closure
review and exact A/B qualification are required; H0 opens no grant and does
not establish fresh device health or current filesystem admission.

## S22+ G2 fixed GPT reservation and stock initialization

The [exact G2 policy](S22PLUS_NATIVE_GPT_RESERVATION_V1.md) is incorporated as
a separate review-gated exception to boundaries 2 and 3 for only the
operator-owned `SM-S906N/g0q/S906NKSS7FYG8`. Its first sealed 128 GiB
reservation (P397, consumed and closed) made entry 40 95.4580078125 GiB userdata
and entry 41 128 GiB `native_data`. A separately reviewed exact Android32
successor may reduce entry 40 to 32 GiB and expand entry 41 to
191.4580078125 GiB by moving its start left to LBA 12,115,456; entry 40 ends
at 12,115,455. That successor preserves the existing native GUID, type, name,
attributes and end, and its restoration target is the completed P397 pair,
never the pre-reservation stock pair. Both preserve the other 39 entries and every other byte
outside LU0 GPT LBAs 1, 3, 62,305,272 and 62,305,279. Only the fixed reviewed
native endpoint may write these blocks; raw host writes and arbitrary payloads
remain forbidden. One apply and, if needed, one original-metadata restoration
are separate nonreplayable roles under the same global F1 owner.

The exact stock recovery may perform one ordinary candidate factory reset
after fresh kernel discovery of the reduced layout. This expressly includes
userdata/cache/metadata formatting, two 64-byte MDF writes at param end minus
2048, the traced conditional UCM/post-wipe files in EFS/sec_efs, recovery cache
log maintenance, and the 2048-byte misc BCB clear. Only those stock operations
are permitted, with no host raw access to their destinations. If a candidate
reset was intended and recovery restores original GPT, one distinct restorative
stock reset at original userdata size is permitted; it does not restore erased
user data. The native partition remains unformatted. No recovery image, PIT,
BL/CP/CSC, super, key material, RPMB or other partition payload is permitted.

This exception specializes the V3 A-only recovery rule: after a GPT intent,
exact A is forbidden until full original GPT is restored (plus restorative
reset geometry if required), or the reduced GPT and fresh filesystem geometry
are proved. Recovery may install the already qualified exact N once to restore
original metadata, using the reviewed stock PE serial-write-state model and
attended physical Download. Once A is intended, N cannot overwrite it and A
cannot replay. An uncertain restoration stops further effects; the owner stays
held. Ordinary A remains boot recovery only. The declared model does not claim
recovery from arbitrary media failure or guaranteed hardware durability.

Fresh actual read-only qualification of the new native endpoint is required
before apply. Fixed reads are full six/nine-block GPT capture, matching live
userdata/native-entry geometry, and after reset only 216 exported F2FS geometry
bytes from two fixed 4096-byte reads; UUIDs and filesystem data are not exported.
After exact A and attended setup, bounded full GPT/statfs reads between rooted
health brackets precede and follow one ordinary Android reboot. Normal closure
requires changed Android boot, preserved exact GPT/capacity and numeric root.
Physical reset, reboot and setup remain attended; no deferred mode is adopted.
The Android32 initial-health missing-su result may use only the exact
prospective setup-pending classification in the incorporated policy. It retains
the original grant/owner and failed raw attempt, requires an actual renewed
setup-completion report, and permits only new reads before the still-unconsumed
ordinary reboot. P397's stop, incident completion and consumed effects remain
unchanged. Post-reboot read failure uses the existing health-only recovery.

The exact target adoption, independent review of this exception and reachable
owner/native closure, fresh qualified N/A artifacts, usable physical recovery,
and an actual separately returned finite grant are all required. Its task is
at most two operations (bootstrap and G2) and 7200 original BOOTTIME seconds.
An optional bootstrap origin is an exact healthy previously admitted V3 N whose
closed tail and unchanged ancestor source closure are machine-bound. It still
performs two fresh-N installations and four health sessions before admission.
No prior grant, consumed image or unactivated document grants an effect.

## S22+ native ext4 initialization and witness

The [native ext4 V1 policy](S22PLUS_NATIVE_EXT4_V1.md) is a separate review-gated
exception to boundaries 2 and 3 for only `SM-S906N/g0q/S906NKSS7FYG8`. It uses
the completed P398 Android32 layout without any GPT changes: entry 40 remains
32 GiB userdata; entry 41 native_data spans 4096-byte LBAs 12,115,456 through
62,305,023 (205,576,470,528 bytes). Every other partition remains unchanged.
Only the reviewed fixed native helper may format this exact partition once,
mount it, create/read one fixed 4096-byte witness, synchronize and cleanly
unmount. Its later fresh-boot verification is read-only with `ro,noload` and
`e2fsck -fn`, never repair. The fixed format options exclude discard, offsets,
external journals, population and caller-selected paths/options.

It expressly permits the private RAM-only block nodes, private mount namespace,
whole-LU read-only full GPT comparison and bounded filesystem/checker reads
described by that policy. The whole disk is never writable. The live sysfs
userdata/native maps and sealed GPT must agree before filesystem access.
The ordinary ext4 journal and filesystem metadata writes remain confined to
entry 41. There is no raw host writer, userdata reset, GPT restoration, Debian
staging, key request or additional partition authority.

This capability uses the existing V3 owner and finite attended grant, at most
two operations and 7200 original BOOTTIME seconds: optional fresh reader-N
bootstrap and one fixed N/E/N/A transaction. One target/partition claim and
durable pre-EXEC intent consume initialization even on timeout or uncertainty.
UUID/image changes cannot renew it. Unknown writers permit no further
filesystem commands. Actual attended bootloader Download arrival precedes the
one original-A transfer; the closed P398 Android32 return basis remains bound.
No recovery reformat is permitted. Android return does not undo initialization
or prove a filesystem whose result is incomplete. Final Android root health,
unchanged full GPT and exact capacity are independently required.

The exact target adoption, independent review of this exception and reachable
owner/native closure, actual A/B artifact qualification and an explicit returned
finite task grant are required before any effect. This is a permanent narrow
exception, not a temporary gate or an extension of consumed G2 authority.

## S22+ Debian first installation and full PID 1 handoff

The [Debian first-boot V1 policy](S22PLUS_DEBIAN_FIRST_BOOT_V1.md) is incorporated
at this same common-contract precedence as a separate review-gated exception
to boundaries 2 and 3, only for `SM-S906N/g0q/S906NKSS7FYG8`. One fresh boot-only
image embeds a content-bound archive and fixed installer. It may populate only
the existing exact native_data extent and then exec Debian SysVinit as initial
PID 1. It preserves the complete Android32 GPT, filesystem identity and witness;
it has no formatter, repair, GPT writer, Android staging or other-partition
authority. Private RAM block aliases, full read-only GPT checks and the fixed
filesystem checker have precisely the incorporated policy's scope.

One attended grant binds at most 7200 original BOOTTIME seconds, one candidate
transfer/installation, one fixed service/package workload, one ordinary Debian
reboot, one shutdown request and one original-A restoration. A durable host
installation claim precedes any possible candidate boot. An exclusive synced
device start marker precedes extraction; partial/dirty state never reinstalls.
Debian owns its declared services and local pinned-key NCM/SSH link. The policy
explicitly admits ordinary native_data metadata/journal and declared rootfs
writes; it does not claim a zero-write Linux lifetime.

The shared target lease/F1 owner/content registry remain mandatory. A durable
effect survives host loss; recovery journal epochs preserve earlier intents
without renewing research. Only actual attended exact Download arrival permits
the original-A transfer, and an A intent permits no retransmission. Recovery
does not depend on candidate-only inputs or unexpired research time. Android
root/partition hashes, unchanged GPT and exact Android32 capacity close the
return separately from native filesystem integrity. This permanent narrow
definition needs exact target adoption, independent source review, actual
artifact qualification and an explicit returned finite grant before effects.

## S22+ installed Debian PID 1 and native return

The [installed Debian boot V1 policy](S22PLUS_DEBIAN_INSTALLED_BOOT_V1.md) is
incorporated at this same common-contract precedence as a separate narrow
exception to boundaries 2 and 3 only for `SM-S906N/g0q/S906NKSS7FYG8`. It
reuses the completed P401 root as a sealed input without reinstalling: one
fresh boot-only P405 successor has no root archive or installation path, verifies
the completion markers, full retained root files and exact native_data/GPT
identity before writable handoff to Debian SysVinit as initial PID 1. Ordinary
ext4 metadata/journal and declared Debian root writes remain confined to entry
41. No filesystem repair, reformat, GPT change, userdata mutation, rootfs
replacement or other partition payload is permitted.

P404 remains consumed and closed with proved original-A health. Its result is
not replay authority or proof of current native_data health. The P405 bootstrap
must establish clean exact storage and the retained root before writable
handoff; an interrupted or dirty root is never repaired by this exception.

One finite, physically attended, 3600-second BOOTTIME grant binds one P405
transfer, bounded authenticated Debian health, one orderly shutdown request,
one attended Download arrival and one distinct boot-only P399 `v0.3.1-rc.1`
normal restoration. The consumed P399 admission is evidence for this exact
normal role, not reusable authority from its old grant. A fresh authenticated
native boot, clean read-only filesystem witness, DETACH and descriptor close
may end in a healthy native terminal without transferring A. Failure instead
retains one separately intended, attended original-A transfer and exact final
Android32 rooted/GPT/partition/capacity health. There is no automatic or
deferred physical recovery. An intended transfer/control never replays; proved
raw completion permits only journal/report/health continuation.

The global target lease, F1 owner and content registry remain mandatory.
Candidate-only source drift and grant expiry never cancel an already-owned A
recovery, while current recovery-critical sources and exact A/target binding
remain required. This exception does not renew P401 installation, P399's old
roles, or any other S22+/A90/S20+ capability. It requires exact target adoption,
independent final source/authority `PASS_GO`, actual P405/P399/A qualification,
current health and an operator-returned attended grant before effects.

## Bounded Attended F1 Sessions

This delegation activates no target, runner, or session. A target may adopt it
only after independent review of its contract and reachable execution closure.
Existing runners retain their exact per-candidate approval checks until that
activation; a prepared approval token must never be synthesized as human consent.

- One explicit operator grant binds one exact operator-owned target, a stated
  research scope, reviewed candidate set, runner/transport/observer identities,
  exact rollback artifact and demonstrated physical recovery route. The operator
  remains physically present and able to perform the declared recovery action
  throughout device effects. Attendance must come from the operator's current
  session statement, never an agent-created flag or ordinary ADB responsiveness.
- The initial delegation allows at most three durable attempt reservations and
  two hours from grant creation, with smaller operator limits permitted. The
  agent cannot renew, enlarge or reset the grant. A fresh run still checks the
  exact target/boot, health, candidate and rollback bytes, archive membership,
  execution closure and recovery binding before any device effect.
- Reserve each attempt durably before Download intent; bind its grant identity,
  ordinal and fresh candidate/rollback binding in the existing run journal.
  A crash or partial reservation cannot free an ordinal for replay. Serialize
  reservations through the existing target owner/lease. No next candidate starts
  while a prior reservation lacks a reconciled durable terminal outcome.
- Continue only after a validated closed run with the required healthy terminal,
  no unexplained session failure and recovery still within its demonstrated
  scope. A positively proven pre-effect host abort may consume its reservation
  without stopping the remaining grant; it never reuses that run or its intent.
  An expected unproved observation is not itself a safety fault, but cannot
  stand in for missing health, recovery or terminal evidence.
- Unproved or unavailable recovery for the encountered failure, unexpected
  control/transfer/recovery failure, target ambiguity, or uncertain effect
  occurrence closes the grant to new experiments immediately. Stopping is not
  recovery proof. A later healthy read does not clear an unexplained session
  stop. Follow only already authorized recovery from durable journal state;
  when that route is unavailable or uncertain, park for the required physical
  intervention or separately reviewed recovery authority. Never improvise a
  recovery command or replay the candidate.
- Expiry, exhaustion, withdrawal or loss of attendance blocks new experiments,
  but does not cancel the current run's already authorized rollback and final
  health. Reserve their capacity before candidate intent. Scope, critical
  source or recovery changes require appropriate review and a new explicit
  grant. No grant resets consumed candidates or unresolved device-session stops.

For the exact S22+ Wi-Fi research cycle adopted above, the grant binds the
station policy, independently reviewed capability and selected bridge before
slot one. Only a candidate's permitted module changes, ephemeral SSH keys
and its independently reviewed declarative admission can be bound after the
grant. This specializes the reviewed candidate set and observer identity rules
only for those changes. The three-attempt limit, two-hour maximum, attended
recovery and all other critical source identities remain fixed. Any change in
critical runner, transport, recovery or scope requires a new explicit grant.

This is attended execution. It does not establish automatic recovery or grant
conditional unattended F1. Permanent device/evidence boundaries are unchanged;
A90 and S20+ receive no activation through another target's adoption.

### S22+ cross-topic attended mainline goal

For FYG8 Android-origin mainline only, the [attended server goal](S22PLUS_MAINLINE_SERVER_GOAL_V1.md)
specializes the candidate-set, three-attempt and two-hour defaults for a parent
with explicit finite operation and time budgets and separately enrolled topic
capabilities. A change of topic inside that frozen envelope is ordinary
progress. Topic success advances to an eligible successor after the original
owner's validated healthy closure. Future qualified candidates use the same
parent within its permitted effects and changes. No clock, reservation or
consumed image is reset. Actual device effects require target adoption of the
child capability, its reviewed runner and the returned finite parent grant.
The [single-mount installed PID 1 child](S22PLUS_MAINLINE_SINGLE_MOUNT_V1.md) admits its fixed
read-only kernel media identification, one RAM-owned ext4 mount and installed
init check under the parent, with its exact two-report original-A return.
The [installed network child](S22PLUS_MAINLINE_INSTALLED_NETWORK_V1.md) admits
both network milestones on one boot only under a parent binding both. Its
closed operations include the RAM firmware search path, protected executable
binds, one WLAN association, private DHCP lease, gateway echo and one fixed
key-only LAN proof, followed by the three-report original-A return.
The [base-v1 child](S22PLUS_MAINLINE_BASE_V1.md) admits, after the
installed-network owner closes healthy, the station-baseline shared-rail
overlay, one installed-root key-only SSH attempt on USB NCM independent of
Wi-Fi, the existing LAN attempt, one finish frame and one signed final gate
sample before its original-A return.
The [SMP child](S22PLUS_MAINLINE_SMP_V1.md) admits, after a validated,
healthy base-v1 pass, one Image whose forced command line differs from the
station Image only by the absent `maxcpus=1` token, the resulting secondary
CPU bring-up with its additional CPU power, idle and interrupt activity, two
authenticated CPU-mask witnesses and one read-only cpufreq/TSENS
observation. It retains base v1's station-DTB overlay, installed-root and
SSH steps and `handoff_final_gate` sample unchanged. It admits no governor,
frequency, trip-point or affinity write. A witness pair other than two
`0xff` masks gives no UFS permit; the guest closes the stream before the
permit and the armed 555-second fallback is the only return. Physical
Download recovery is verified working before launch, because a failure
before the reset child forks has no automatic return. The SMP child keeps
the 1,800-second reservation, the guest deadlines (fork before BOOTTIME
120 s, commit before 540 s, fallback at 555 s, no syscall at or after
570 s) and the single reset owner. Its exact finite attended operation
requires verified original A, original-owner rollback, fresh rooted health
and no replay. The base-v1 grant supplies no SMP slot.
A later child of this goal is admitted only when the target contract adopts
its exact policy after an independent review, and only after the preceding
topic's validated healthy closure. For children enrolled under this
paragraph, common adoption is by this goal delegation, and the target
adoption names the exact child policy. Such a child keeps the SMP child's
exact Image, command line, station DTB and overlay, module files, order and
RAM-side loading, both authenticated `0xff` CPU witnesses before the UFS
permit, read-only media and `handoff_final_gate` sample, and the single
reset owner. It keeps the single read-only, `noload` installed-root mount
and the existing protected binds. Writable service state uses only the
existing 256 KiB `/run` tmpfs, with no disk-backed spill or fallback; byte
or inode exhaustion stops service work under the original return rules.
Within that envelope it may change only the following. After the RAM
observer verifies the installed PID 1 root/executable join, one sealed
supervisor started by installed PID 1 may manage only the station, DHCP and
fixed SSH workers; the child pins its required executable and configuration
changes. The supervisor and its descendants drop `CAP_SYS_ADMIN`,
`CAP_SYS_BOOT`, `CAP_SYS_MODULE`, `CAP_SYS_RAWIO`, `CAP_SYS_PTRACE` and
`CAP_MKNOD` before service work and cannot signal, trace or control the
observer or the reset owner. Per boot it may perform at most two
associations to the same approved WLAN, one `wlan0` down/up pair, one
conditional `REASSOCIATE` within that reconnect, two validated lease
generations and three one-shot SSH slots, in the order baseline LAN, USB
NCM during the proved outage, then LAN after the second lease; a child may
select a subset. USB NCM configuration, peer and key checks and the fixed
unprivileged SSH command remain unchanged. Its exchange may add
child-versioned signed phase records on the original stream, host receipt
verification for each fixed slot, bounded per-slot teardown with raw wait
status, one authenticated finish, one final gate sample after cleanup and a
return digest binding that exchange; legacy decoder meanings and host time
caps are preserved, and only the corresponding host observer changes are
permitted. Such a child admits no module load or unload from installed
userspace, no rail, regulator, PCIe or firmware-path change, no writable
`native_data`, sysfs or configfs mount, no gadget reconfiguration and no
second reset path. Each later child requires a separately returned,
single-operation attended parent grant naming that child, after its
required predecessor result and validated healthy closure. It reserves
1,800 seconds and retains verified physical Download before launch, the
sole reset owner, fork before BOOTTIME 120 s, commit before 540 s, fallback
at 555 s, no reset syscall at or after 570 s, original-owner return to
verified A, fresh rooted health and no replay; a child may only tighten
these deadlines.

For the prospective S22+ `installed-service-reconnect-v1` child alone,
after its verified installed PID 1 root/executable join, the sealed supervisor
may create one service owner in new PID and mount namespaces. Only that
owner may make mount propagation private in its own namespace and mount one
procfs over its own `/proc`, before starting any worker. The new procfs must
be read-only, nosuid, nodev and noexec from its creation. The owner must
verify all four flags and that its own process and namespace PID 1 identify
the same procfs entry. No mount, propagation or bind change reaches the
installed PID 1, the RAM observer, the return child, or another namespace.
The inherited protected `/sys` and the single read-only installed root stay
in place. Before releasing the owner, the outer supervisor must irrevocably
drop all capabilities and restrict itself to the original reporting socket,
release pipe, waits, timekeeping, exit, and bounded termination via the
original direct child's pidfd. No process lookup, tracing, new fd
acquisition or signal to the observer or return child is admitted by this
restriction. Failure to establish either confinement stops service startup.
For this M2 child alone, the preceding two-association limit applies to
the initial association and one experiment-directed reconnect to the same
approved WLAN. Only the existing single enabled station profile, one
planned interface down/up pair and at most one conditional REASSOCIATE
within that reconnect are admitted. The station may autonomously associate
again to that same WLAN while enabled in the existing time window. The
supervisor must begin monitoring before it enables the profile and retain
evidence through station shutdown. An observed additional association or
loss of reliable association evidence ends new experiment work at detection:
open no further SSH slot, request no further association or lease, and
proceed to bounded teardown and the original return. The whole trial then
yields NO_PROOF unless a safety failure takes precedence. Keep already
obtained per-link receipts. No additional reconnect, repeat or time budget
is granted. A pass still requires exactly two observed associations and all
three verified SSH receipts in order.

All other conditions of the preceding delegation apply, including the fixed
station, DHCP and SSH workload, RAM-only service state and the one original
return owner. The target must still adopt the exact child after independent
review. This specialization grants no device operation by itself.
Historical single-operation and series grants retain their original rules.

### S22+ attended M3 short read-only service measurement

Only after rederiving the healthy M2 PASS closure
`14673e298362e8b8b2380298d5cf90352ca82b0463fd7bec4d5b218ca0a42e43`,
the target may independently adopt one exact new short measurement child.
Retain the qualified SMP Image, command line, DTB, overlay, module files
and RAM-side load order, both pre-permit eight-CPU witnesses, protected
read-only installed root, final storage gate, original return owner and
the M2 confinement checks. Only the service owner's private PID and mount
namespaces and its private read-only procfs may use the exact M2 exception
above. Retain the M2 final/early return limits of 450/465 seconds, reset
fork before 120, single fallback at 555, no reset at or after 570, and
the original full 1,800-second reservation. No watchdog, cpuidle, thermal,
governor, affinity, clock, power-domain, firmware or storage policy change.

After admission of installed PID 1, permit a single fixed USB-NCM listener
and three one-shot key-pinned unprivileged SSH challenges to the same
peer, one per phase. Leave the WLAN station disabled. Each phase lasts at
most 12 seconds: no deliberate load, bounded CPU work, then cooldown after
worker exit. Start no later than BOOTTIME 180 seconds. Permit one child
process, single-threaded, with a fixed integer workload, no capabilities,
UID/GID 1000, no affinity change or fork, no device access and no network
or filesystem writes. Pace at most one 20 ms work burst per 100 ms with
no catch-up. Limit it to 12 seconds BOOTTIME and at most 3 CPU seconds.
The parent must be able to stop and reap its own worker. Service work
cannot renew the return budget. No other load worker or retry is allowed.

Allow at most 37 one-second observation sets using only the SMP child's
three read-only cpufreq domains and 17 named CPU/cluster TSENS zones.
Use guest BOOTTIME timestamps, require two consecutive fresh valid idle
samples before load, per-domain identity checks and valid named sensors.
Require strictly positive frequencies, every named temperature inside
0 to 100,000 m°C and at most 38,000 m°C in each of the last two valid
idle sets before load. The reference for each zone is the last idle set.
At any phase, a sample at or above 40,000 m°C, or a zone at least 3,000
m°C above its reference once set, latches a terminal thermal stop:
end the worker, admit no further SSH slot or load, withhold PASS,
preserve signed evidence and proceed to bounded teardown and return. Sample intervals or collection gaps
above 1,500 ms, absent readings, monitor loss, peer failure or deadlines
end new work and withhold PASS. A worker may take a burst only within
1,500 ms of the last complete valid measurement even if the collector
stalls. Numeric cutoffs bound this experiment, with no claim of a
hardware safety rating. Preserve raw signed observations including any
negative, reap children and follow the original owner's return. Enforce
load expiry independently of the sample collector. A missing result cannot
authorize a repeated effect. Earlier operations stay consumed.

A positive requires three fresh authenticated sessions in their respective
phase windows, same installed root and USB route, signed timestamped
measurements and actual worker CPU progress bracketing the load challenge,
observed worker exit before cooldown, bounded cleanup, zero admitted writes,
authenticated original-stream return and verified fresh rooted original-A
health. Missing or ambiguous evidence withholds the milestone. Further
effects require exact target adoption, an independently reviewed executable
and decoder, fresh health, verified Download and rollback, and a new
single-operation attended grant. This scope authorizes no longer trial.

### S22+ attended ten-minute installed Wi-Fi service observation

After the healthy M3 PASS closure
`c4d8773c9cf4c59110a8b067012e281a9aab3afa3476607dda4abc01dd43f33b`
is rederived from the original owner's evidence, the S22+ target may adopt
one newly qualified boot-only AP for one attended operation under a separate
parent containing only the installed-wifi-ten-minute-v1 topic. The sole
question is whether the same installed Debian root responds over its lab WLAN
for at least 600 seconds after the first fresh authenticated WLAN reply,
with USB-NCM observed separately. No added computational workload.
Retain the qualified SMP kernel, command line, DTB, byte-identical SHA-256-pinned modules from the qualified handset image and
their fixed RAM-side load order, both pre-permit eight-CPU witnesses,
single read-only installed root with journal replay disabled, final storage
gate, M2 private service namespaces, read-only procfs and supervisor
confinement. Keep the existing fixed network, account, host-key pinning,
direct-route and forced-command restrictions. No power, watchdog, firmware,
charging, storage or RF configuration changes beyond M2's ordinary station
startup. No new partition access, credential persistence or arbitrary shell.

After same-boot authentication of the original control peer and installed PID 1
admission, start the existing M2 USB and station services once. Permit one
station association with the same isolated lab network, one bounded DHCP
client on the station with ordinary same-lease renewals, and its existing
fixed gateway check. No deliberate disconnect or requested reassociation,
scanning tool, public Internet traffic, or alternative transport for a failed
slot. Retain the M2 stop on an additional association or any lost monitor.
Arm continuous station event observation before WLAN enable. The continuity
interval starts with the first valid association and lease and ends only
after sealing both final required receipts. During that interval, loss of
carrier, disconnect, loss of valid address or route, ambiguous event history
or changed lease address ends this comparison. Initial setup before the
first association and the intentional shutdown after the sealed endpoint
have distinct signed phases. Teardown still requires proof of cleanup. An ordinary
same-address renewal is allowed and must be recorded when observed. End new
work on monitor overflow, peer loss, a missed slot or deadline. Record a
bounded local sequence of station/link/address events within the original
RAM budget. A successful poll alone does not establish continuous association.

Require all eleven one-shot WLAN SSH challenges and all three one-shot USB
challenges for a positive. Define T as the guest BOOTTIME of the first WLAN
slot's close after the authenticated command, established independently of
host wall time. Complete that slot by guest BOOTTIME 150 s. For k from 1
through 10, open the WLAN slot in [T+60k, T+60k+2] seconds and finish by
T+60k+8. On the same boot open one USB slot after each WLAN slot 0, 5 and
10, finishing within ten seconds of that WLAN slot's close. Seal the
per-link peer, interface, authenticated boot/root identity, unique challenge,
original-stream disposition and guest open/close times. On a failure retain
only the completed or partial attempts. No retry, connection sharing or
route substitution. The initial USB control stream stays unique. Measure the
three M3 cpufreq domains and 17 named TSENS zones at 1 Hz starting before
WLAN enable; at most 775 complete sets. Before enabling WLAN, require two
fresh valid reference sets with all temperatures at most 38 °C; the second
is the per-zone reference. Retain M3 invalid-sensor, monitor-loss, gap over
1,500 ms, 40 °C absolute and 3 °C per-zone increase stop conditions throughout
service. Stop new SSH and station work on the first stop condition, preserve
signed partial evidence, bounded teardown and return. Positive requires
complete measurement through the final challenge and clean teardown. On
loss of the control stream keep whatever original evidence exists and use the
single original return owner. Never replace missing station events with a host checkpoint. Missing evidence withholds PASS.

All time caps are absolute guest BOOTTIME from boot. Stop service work by
775 s, finish signed cleanup and final gate exchange by 780 s, and dispatch
and accept the original authenticated early return strictly before 795 s.
Retain the independent single RAM reset owner forked before 120 s. Without
a valid early return it may attempt Download once at 825 s; never invoke
reset at or after 840 s. This exact successor alone may substitute those
deadlines for the earlier service/final/return limits and 540/555/570 bounds
in the named guest and host paths. Through the new service/final window
retain only the already admitted M2 read-only installed-root service reads,
M3 observation set and the single final read-only gate snapshot. No new UFS
driver command, module permit, media inspection, partition or write scope. Only this successor may observe exact
Download arrival until the original durable N launch host BOOTTIME +930 s
in the original host epoch. Check that fixed cap again at A dispatch. With
an N intent require a different Download generation from the N launch.
Before N use only the original Android Download arrival window. This replaces +660 s
for this owner only; never restart that window on reconnect or recovery.
The finite original-A recovery survives later research-grant expiry without
renewing or extending research. Existing A intent permits only original raw
completion reconstruction and health. Preserve the physical cue interlock.
Before the departure ensure the full 1,800-second reservation and before
the N effect ensure +930 s plus the existing separately bounded original-A
transfer and final health windows fit its deadline. If time or automatic
arrival is insufficient, preserve the journal and use only the existing
attended original-A recovery conditions.
Keep the original host-to-guest witness clock mapping, finite 1,800-second
full reservation, one candidate and at most one original-A transfer, no
replay, and the original bounded recovery path and final rooted Android
health. Missing authentication, a disconnected host, or missed report must
not renew the return budget. A nonzero admitted-write count remains a
safety failure and stops normal control.

Require a matching express exception in the target's older reset/arrival
limits before activation. The earlier 540/555/570/660 limits remain binding
for all other owners. Before a physical grant, require independent review and exact target
adoption of the guest, host deadline mapping, decoder and actual AP,
meaningful full-path VM positives and negatives including loss of the
original control stream through the prospective host observation window, verified physical Download recovery and rollback,
fresh exact-target health, an empty pre-departure Download census and a new
single-operation attended parent. Return to original Android. This clause
does not extend the consumed M2/M3 scopes or admit resident promotion.

### S22+ attended ten-minute Wi-Fi thermal successor

Only after the exact first ten-minute closure
`c511705f78e54e8c7196981da4943c69b6f039825b06f7077d01a3d482cdf247`
is revalidated as the original healthy Android return following a thermal stop before WLAN service,
the target may adopt one newly qualified boot-only AP and a new one-operation attended parent
for the same ten-minute observation. Preserve the first AP and its consumed grant.
For this successor alone, each of the 17 CPU TSENS zones must read at most 45 °C in both
valid pre-station reference sets. A reading at or above 50 °C ends new work. Record each zone's
rise relative to the second reference set in the signed samples; a 3 °C rise alone does not end
this observation. These temperatures apply only to the named CPU zones. All other conditions
of the preceding ten-minute section apply, including sensor validity, 1 Hz cadence, the
1,500 ms gap stop, authenticated partial evidence, the final read-only storage gate, the
original guest reset owner and host arrival deadline, verified rollback and fresh rooted health.
The earlier result keeps its original thermal criteria. For that exact closed operation alone,
a signed first reference set failing the original entry threshold before service admission,
with zero offers, station events or acknowledgments, a clean storage gate, authenticated
return, exactly one N and one original A and fresh rooted health, suffices to establish
the predecessor. It grants no WLAN milestone or repeated operation.

### S22+ attended Wi-Fi early-return verification

Following only the recovered pre-send stop with closure
`39789684a6848b7d7263e4a6832ecf12e860faf07fa366db8f5c5893cfc646a7`,
the target may adopt one freshly keyed boot-only AP for the same 45/50 °C
ten-minute measurement. Reopen the signed service result, original unsent return
and empty acknowledgment, original-A transfer and fresh rooted Android health.
Keep its NO_PROOF terminal, consumed AP and grant. Its verified closure permits
selection of this successor and leaves the ten-minute milestone open.

Apply every thermal-successor and original ten-minute condition to the new
candidate, including target adoption, independent review, VM qualification,
one new attended parent and the original time, health and recovery bounds.
The host persists the signed slots and station events in their JSON array
representation and rechecks them against the original signed stream before
dispatch. Early-return proof requires one complete command on that stream,
its authenticated same-boot acknowledgment before the cutoff, the new measured
Download generation, one normal original-A transfer and fresh rooted Android
health. Recovery after an incomplete exchange retains its own evidence.

## Conditional Autonomous F1

This revision defines a delegation; it activates no target or session.
All current target F1 processes remain attended until their exact contract and
runner explicitly activate this lane after one independent safety review of
the changed execution closure and its interaction with the common boundaries.
Existing pre-F1, resident-D1, R1, F2 and fastboot exceptions do not inherit it.

- One explicit operator grant opens a finite session for one exact target,
  candidate-change scope, runner/transport/observer, exact rollback and
  automatic recovery route, with positive time and candidate-count limits.
  Existing session records and journals should carry these facts; do not
  introduce a new orchestration framework merely to express the grant.
- Within that scope, the agent may build new candidates and perform Download
  entry, boot-only flash, bounded tests, exact rollback and final health without
  another human approval per step or candidate. Each candidate still requires
  fresh artifact, current target/boot, health and recovery binding before any
  effect. A session grant is not a caller-selected shell or transport API.
- Eligibility requires demonstrated automatic recovery for the failure modes
  of the allowed experiment. Current ADB access or a successful normal reboot
  is insufficient. Recovery must remain reachable if the candidate component
  being tested stops responding; host simulation alone is not device proof.
  Known failures requiring keys or cable intervention remain attended F1.
  Demonstrated physical recovery remains available as a fallback.
- Changed scope, new hazard, target ambiguity, unhealthy starting state, or
  lost/changed recovery prevents the next effect. Expected re-enumeration may
  be observed only through the bound route. Unexpected control loss suspends
  new experiments; follow only the preauthorized journal-bound recovery, and
  park for physical intervention when automatic recovery is unavailable.
- An experiment outcome never stops the session: a refused, skipped, aborted or unexplained experiment result, a failed build, test or qualification, or a candidate that fails to start is recorded and the agent continues with a changed candidate or topic. After three consecutive equal failures of one approach, the next candidate must change approach or topic. Transient recovery steps (re-enumeration delay, Download entry, health read) may be retried within the reserved recovery capacity. A control loss inside a failure class whose automatic recovery the target has demonstrated suspends new experiments only until that recovery completes with exact healthy return and durable close; the session then continues. The session stops for operator attention only when automatic recovery is exhausted without exact healthy return, when evidence shows a forbidden effect may have occurred, or at grant expiry or operator stop. A precondition only the operator can restore (for example the device debug level, the host VM network, or a battery temperature out of range for more than two hours) pauses device work; after the remaining host work is done the agent reports it and waits.
- One session may be driven by more than one agent in turn. A single durable device lease, with owner and heartbeat, admits one driver at a time. A successor takes a stale lease only after the previous driver's open effect is closed by its original owner or recovery route; it never repeats or resumes another driver's effect.
- Reserve the current run's bounded rollback and final-health capacity before
  candidate intent. Expiry, exhausted research budget, or operator stop blocks
  new experiments but not that already-authorized recovery. Limits cannot be
  renewed or reset by the agent. No next candidate starts before durable close
  and exact healthy return; an unexplained transfer/recovery failure retains
  the permanent stop rule even if a later health read succeeds.
- Every effect remains one-shot at its journal boundary. Neither a new session
  nor this revision resets consumed candidates, guards, approvals or history.
  Existing archive, forbidden-action, privacy and rollback rules still apply.

For a fresh registered FYG8 V2 study within the existing Autonomous S22+
research session V1 scope, the session grant and attendance terms may
replace the V2 attended grant and attendance requirements despite the
prohibition on automatic substitution. All other study and session
conditions apply. No existing owner changes mode or regains a use.

Activating a target needs its actual automatic-recovery evidence, exact runner
implementation and focused normal/failure-path validation. Policy approval,
capability PASS_GO, a ready manifest and this revision are not that activation.

### S22+ attended calibrated native_data backup

For the single named FYG8 BOOT candidate, boundaries 2 and 3 admit the
fixed read-only UFS discovery and two bounded native_data allocation passes
under [the calibrated RAM backup policy](S22PLUS_MAINLINE_RAM_BACKUP_V1.md).
The linked policy is incorporated at this precedence, including separate
attended one-operation consent, staging, time limits, physical recovery and
original Android health. It grants no writes to native_data.

For the one routed successor in [the same backup policy](S22PLUS_MAINLINE_RAM_BACKUP_V1.md),
the exact previously qualified MAX77705 observation and one gated USB route
selection may precede USB peer authentication, solely within the named
candidate, deadline and limits. This selects the USB data switch on the FYG8
board. The passive grant is consumed. UFS write denial, one original owner,
calibration, original Android return and a fresh attended grant remain required.

The single [RAM sample progress successor](S22PLUS_MAINLINE_RAM_BACKUP_V1.md#ram-sample-progress-successor)
inherits those same routed-backup limits with its own AP, keys, healthy
predecessor and separate attended one-operation grant. It permits bounded
host-side sample and ACK metadata; previous APs and grants remain consumed.

The [UFS preparation successor](S22PLUS_MAINLINE_RAM_BACKUP_V1.md#ufs-preparation-successor)
admits only its named FYG8 AP and an independently reviewed, fresh attended
grant after the healthy RAM-calibration closure. It adds bounded, signed
progress on the existing peer, one read-only sysfs result snapshot and the
single 315 s host preparation window within all existing recovery ceilings.

### S22+ one installed Debian file backup over USB

For one prospective, separately qualified SM-S906N/g0q/FYG8 BOOT AP only,
after original owner closure ab56d55412accbd3d4a72722f4f3f324d2d9f6ac53a5204b92caa9541d071c70,
boundaries 2 and 3 allow one file-level export of native_data. Before activation,
bind the independent review, AP, original Android BOOT, host receiver, reader,
keys, exact task and closed predecessor in the single-operation runner. Require
fresh attended 1800 s consent, target/port checks, current rooted Android health
and usable Download recovery. No previous AP, grant or changed implementation
inherits this permission.

Use only the reviewed installed-root identification, write-denying UFS stack
and one read-only noload ext4 mount. The installed SysVinit must be PID 1 on
the verified root. A fixed local reader may traverse a read-only,
non-recursive view of that same native_data mount before RAM overlays, once,
without crossing mounts, following symlinks or opening special file contents.
Preserve file data, numeric owners, modes, times, links, ACLs and xattrs.
Only the fixed local privileged reader may read protected files. The handset
SSH account is unprivileged. Its sole forced command can only deliver that
reader's stream over direct USB NCM to the authenticated PC. Pin both keys and physical route. No WLAN, shell,
forwarding, caller-supplied path, raw block export, handset restore or write.
No new permission to load code from the archive on the host.

Before UFS, retain one distinct mutually authenticated pinned USB control
connection, with its fixed same-boot witness at or after boot +60 s, two RAM
rate samples, current peer/boot/challenge binding and explicit host read permit.
For this candidate only, incorporate the fixed FYG8 MAX77705 observation,
single conditional pre-authentication CONTROL1_W(COM_USB), original closed
predicates, 32-command and +120 s caps, no retry and no replug, and the signed
832-byte route record rules from the One routed successor in
[S22+ calibrated backup](S22PLUS_MAINLINE_RAM_BACKUP_V1.md#single-routed-successor).
Verify the route record before the permit. UFS load, root admission and
installed PID 1 follow that permit. Then one additional pinned SSH session
may carry the file archive. Bind final byte count, digest, producer success,
completed SSH exit and final write-gate evidence to that same control session
and owner. A failed stage stops the export and invokes the original return.
Bound the plaintext archive to 8 GiB and one export connection. Bind its byte count,
digest, read result, same boot and final zero-write gate to the host's fresh
challenge before accepting a complete copy. Incomplete output remains
private. Retain the single original Download owner, early return after
capture or failure, 780 s service stop, 805 s host stop from candidate
launch, 825 s fallback, 840 s last reset and 930 s return observation plus
680 s reserved for original BOOT and fresh rooted health. Never replay an
uncertain transfer. Test disconnection and timeout in the VM before enabling
a physical candidate. Reopen and restore the copy only to a disposable fresh
host ext4 in an isolated VM, verify filesystem metadata and content, check
e2fsck and boot restored installed Debian PID 1 read-only before claiming
recoverability. This single permission expires at consumption or grant expiry.


For one fresh file-export successor after the healthy consumed closure
77fdb8fe32dee9e63d1dcf0bc304678d83e65030b36508d344e6771d796b94ab, retain the
entire preceding file-level scope, original owner and all return limits. The
previous AP remains consumed. Bind fresh task-specific keys, USB identity
and a separately qualified BOOT AP. Keep the guest control protocol, 25 s
initial deadline, signed 60 s witness, storage reader, SSH command and
write-denying UFS stack unchanged. On the host record bounded per-sample
byte counts, ACK send start/completion, rate receipt and signed witness stage
on the same connection. Record no sample plaintext. Limit calibration to
30 s after the authenticated route, subject to the earlier owner deadline.
This host limit stops capture and does not shorten the subsequent signed
witness window. Partial data, timeout or missing witness may not admit UFS
or another attempt. After independent qualification the fresh AP requires
one separate exact 1800 s attended approval. This specialization expires on
consumption or expiry. All earlier operations remain consumed.

### S22+ M4 one service file across two boots

For one separately qualified, attended SM-S906N/g0q/FYG8 candidate, boundaries
2 and 3 permit one predeclared service file creation within native_data and
one normal reboot of the same BOOT image for read-only consumption. This
exception expires on consumption or expiry. Require a fresh 1800-second
one-operation approval, one original owner, one candidate BOOT transfer,
the verified original Android BOOT, usable Download, exact live target and
health checks, and the closed predecessor
`90049d90193ed88c70e603469dcd98129c1aaccd56f60b4498efc60c8c8e84b8`.
Reverify the recoverable PC archive and restore qualification before departure.
Data restoration to the handset requires its own separately reviewed scope.

Start every boot with the write-denying UFS gate and RAM-only control and a
bounded Download fallback independent of installed services. Bind kernel, DTB,
modules, root inputs, executable views, AP, device and authenticated USB
control, candidate-specific keys, fresh boot ID and challenge to the exact
owner. Retain the original identity, GPT, LU0 geometry, ext4 feature and
installed-tree checks. Boot A requires the known pre-write first-block hash,
clean ext4 with no journal recovery needed and absence of the designated file.
Prove exclusive access against other writers and release the initial protected
mount before enabling its RW successor. All installed views are read-only
except the one confined nonroot service's necessary state path. Use only an
immutable reviewed helper launched by the installed SysVinit, with no shell,
network or alternate writable paths to persistent media. Put accounting,
runtime and temporary files on RAM.

A fresh authenticated one-shot write permit tied to that admitted boot consumes
the one write opportunity durably at the host before publication. A later boot
can never receive a fresh write permit from the same task. All ordinary media
writes must pass the ML069 kernel condition at each command: nonzero WRITE(10)
or WRITE(16), LU0, full extent within the bound native_data range, no overflow,
under the lock and before a separately expiring window of at most 60 seconds.
Retain the existing fixed non-writing command and cache-flush rules. Admit only
the ext4 and journal updates needed by this clean mount and the one file.
No filesystem replay, discard, lazy inode initialization, unrelated user
data or package change. Create only /home/lab/.s22-service-state-v1 relative
to the verified existing parent, UID/GID 1000, regular, 0600, one link,
exclusive and no-follow. Bind its bounded value to the task, filesystem and
boot A. Sync file and parent, stop and reap the service, ordinary clean
unmount, prove exclusive release on the same device while the expiring window
still admits final ext4 writes, then close the gate, set the disk read-only,
and verify clean media. On release timeout or error the gate must close by
its deadline regardless; report the uncertain state and stop.
Never reopen the write window after timeout, failure or ambiguity.

Only a fresh authenticated device receipt after release may establish the
post-write first-block hash and service digest. Bind them with the partition
identity, gate counters, closed window, clean state and boot A to that owner.
Only after durable receipt and one-shot reboot intent may the owner admit
one normal guest restart; no candidate retransmission. Before B mounts, require
the same pinned identity and clean ext4, an authenticated read-only permit
bound to a different fresh boot ID and the exact full post-write first-block
digest from A. Keep writes denied throughout B, mount ro,noload, require the
original tree admission including immutable contents plus exactly the one
expected file and parent membership change. The installed service must read
the expected digest on the same filesystem. Require zero B media writes and
ordinary release for success. A missing receipt, stale boot, extra child,
wrong bytes or dirty journal cannot authorize repair, replay or another boot.

Reserve time for original Android BOOT and fresh rooted health before any
departure or control. Bind the per-boot Download fallback at no more than
555 seconds, and require at least 680 seconds of actual remaining owner
time at latest possible Download admission, including the second boot,
transition and observation allowance. A, B, timer and host deadlines must
fit that owner before any dependent effect. On missing admission, loss of
USB or uncertain write/control, stop new effects and follow only the original
owner's existing Download and boot-only Android recovery without replay.
USB re-enumeration may use the existing attended Download confirmation.
Returning Android does not establish Debian data health after an uncertain
write. Keep that state unresolved and retain the restorable PC copy.

Activation requires independent review of the exact reachable machinery, VM
success and changed-path refusal/timeout/recovery controls, qualification and
registration of the exact successor. The VM's virtio write controls alone
cannot qualify the physical UFS gate. This scope permits no permanent Debian
boot default, other partition transfer, unattended operation or general RW.

### S22+ cold readback of the M4 service file

The consumed two-boot M4 trial closed healthy with a signed first-boot
release and no authenticated second-boot readback. For one separately
qualified FYG8 cold-boot candidate, allow the installed read-only service
to verify its existing file on native_data. Bind the exact M4 closure
`e3ec226f5ef90b76f3a0a786911bf56641d301dbc22d4afc5287e7850f8ca84c`,
original task, signed release, full post-release superblock digest, partition
identity, expected file and restored PC backup before departure. Enroll a
fresh candidate, distinct USB/TLS credentials, new task and one attended
1800-second grant. Keep one candidate BOOT transfer, original Android BOOT,
exact target, usable Download and fresh health under the original owner.

The RAM supervisor accepts only the fixed readback selection before module
load. Bind the prior signed identity, block and complete expected value in
the candidate, require a distinct guest boot ID and consume the kernel
write gate closed. Keep the M4 partition geometry, clean ext4, ro,noload
mount, immutable installed tree plus the one service file, confined service,
exclusive clean release, zero admitted writes and unchanged first block.
Only the new authenticated owner may request this single read and Download
return. Keep the per-boot 555-second fallback, real Odin and transition
budgets, 680-second original Android reserve, append-only intents and
existing original-owner recovery. Retain physical provenance separately from
the new cold boot. A valid read proves persistence across the intervening
Android return. The historical warm second boot remains unresolved.

This scope expires on consumption or expiry. It grants no data write,
normal reboot, warm-boot replay, archive restore or extra partition access.
Independent review of changed reachable machinery and qualification of the
exact candidate, VM positive and refusal evidence and registration precede
the attended physical grant.

### S22+ local service and direct LAN readback

For the single separately enrolled SM-S906N/g0q/FYG8 successor to the consumed
cold readback, the original attended owner may transfer one exact BOOT that
starts its fixed installed service without host input. Bind the healthy cold
closure `e30a61e55a3539b194383d9c321749b90c6703c02427028fd0fdf15986075e29`,
the original M4 signed write/release, recoverable PC archive, immutable
expected file and post-write first block, new candidate keys and fresh target
and Android health. Require a fresh 1800-second one-operation approval,
one candidate transfer, boot-only original Android rescue, original-owner
journal and usable physical Download. Account for the real Odin timeout and
boot transition before departure; reserve 680 seconds at latest Download
admission. Existing no-replay and attended recovery conditions apply.

Inside this boot only the fixed, write-closed readback phase may load UFS.
Arm the independent RAM return timer and require the recovery platform before
media. Check a different boot ID, exact GPT and LU0 geometry, ext4 identity,
clean filesystem, pinned first block and installed tree including exactly the
previous file. Mount ro,noload and expose only the immutable executable views.
Installed SysVinit starts the confined uid/gid 1000 service with no network;
it reads the one predeclared file and leaves its measured digest in RAM. No
host permit or network event is required for this local read. No general RW,
second boot, automatic write, restore, repair, replug cue or repeat trial.

Only after service exit may the board use the previously qualified ordered
seven WLAN modules and firmware, selected personal station, bounded association,
one private connected DHCP lease and gateway echo. The fixed firmware path,
runtime, supplicant, keys, accounting and notices stay on RAM. The earlier
station inputs and protections, fixed read-only root and independent return
apply. No default route, shell, forwarding or general LAN scan. Allow one
DHCP-address notice to the fixed on-link host and one installed key-only
OpenSSH proof on wlan0 port 2222, using a fresh bound host challenge. Require
a per-candidate authenticated notice, exact receiving host/interface, direct
route, strict host key, client key, source port, boot, installed root/init
inodes, unprivileged identity and the original file digest. The host may
connect only to the authenticated lease. The candidate sends to UDP port
47650 on that host and accepts no network command to acquire or write media.
The listening and station budgets fit the existing 555-second Download fallback.

After the SSH session ends, reap the local service, perform ordinary unmount,
exclusive reopen, verify the kernel-sealed clean read-only media, unchanged
first block and zero written blocks/commands. A single authenticated final LAN
datagram may report those actual measurements from RAM. Bind both notices,
the SSH reply, and fresh original-A health to the same owner. SSH alone
cannot establish the final release. Missing packets or rejected credentials
stop the affected proof. No retry, second candidate or second control.
Only the original owner's Download and Android rescue may follow a stop.
The normal end requests Download once; the independent per-boot deadline
remains effective through failure. This trial confers no standing permission
to leave Debian as the default OS. Require independent review and exact
qualification of the reachable image, runner, positive and negative paths
before activation. The scope expires on consumption or expiry.

### S22+ local LAN readback with a shared supplicant reply directory

The preceding local LAN trial is consumed and closed ANDROID_CLOSED_HEALTHY.
For one separately reviewed SM-S906N/g0q/FYG8 successor only, bind closure
`c9a8c1586d4e930fb507d85932ed70ec8e4a42dab24068fc21ddd980d8065f95`, a fresh
BOOT candidate and fresh candidate credentials. Apply all conditions of
the preceding local service and direct LAN readback, with that closure as
the immediate predecessor. The sole station behavior change selects the
already shared /run/wpa_supplicant directory for the external status client's
reply socket. Require an isolated ARM64 cross-root interface status response
between the successful local file read and the DHCP/SSH proof. This exception
ends on its single consumption or expiry. It requires its own finite attended
approval. The read-only native_data gate, zero-write release, deadlines and
original Android recovery remain mandatory. No persistent progress writes.

## S22+ installed lighttpd from official Debian HTTPS

H0 draft. The current read-only release remains consumed. This trial would admit one fixed transaction on the operator-owned SM-S906N/g0q/FYG8. It requires a separately reviewed carrier and owner and fresh attended approval. Verify the sole predecessor 67b9b926e1f9e404ae1862dd1f4b11b9059a089da6bb8d7325a2114eefd5747a, its authenticated M4 release, the recoverable native_data file copy, exact original Android BOOT, target identity, healthy Android and usable Download path. No other partition, evidence slot, GPT change, reflash between Debian boots, second package, unrestricted shell, or retry.

Reuse the original single-owner BOOT transfer and Android return. Budget at most one normal guest reboot between distinct Linux boot IDs and one original-A return. Bind one operation and 1800 seconds of attended authority. Keep a single independent RAM Download attempt by guest BOOTTIME 555 seconds on each boot. Before departure and before the A reboot acknowledgement, require at least 680 seconds for original Android restoration and fresh health after the latest possible Download admission, including remaining BOOT transfer time, B launch, observation and transition margins. Stop before the effect if those bounds do not fit. Reserve the recovery interval before each effect. No new or repeated action after an uncertain intent, reset, package transaction, disk release or packet. A failed or dirty filesystem gets only the original BOOT recovery; any later data repair or restore requires its own scope.

Boot A starts with the UFS writer closed. Bind the existing post-M4 first-block digest, clean filesystem, native_data LU0 geometry, complete installed tree including the M4 service file and sole media owner. Establish the approved network and time, verify the Debian archive keyring and signed trixie release, pinned arm64 index and package, simulate and acquire only lighttpd 1.4.79-2 with recommendations disabled. Keep fetch and trust failures before permission for persistent writes. Credentials, staging, control and network state stay in RAM. No enabling an untrusted repository or bypassing time, signature, or TLS validation. On A only, fetch the three pinned objects directly from https://deb.debian.org/debian through the qualified personal WLAN. No host mirror, proxy, ADB sharing, forwarding or offline substitution can satisfy acquisition. After the qualified association and gateway echo, admit one bounded IPv4 DNS A query for the absolute deb.debian.org name through the single reviewed public resolver, selecting one globally routable IPv4 answer joined to the question through bounded CNAME resolution. Install only temporary destination-specific WLAN routes for that resolver and selected peer through the admitted gateway. Never add a default route. The unprivileged installed _apt worker uses that exact answer, verifies the Debian hostname against the authenticated clock and original installed CA bundle and verifies archive signatures. Disable redirects, proxies and alternate APT sources. Limit paths to the three immutable signed-index-selected objects and sizes bound at qualification, with a bounded RAM acquisition area. Close/reap acquisition, tear down both external routes, retain and recheck the exact signed objects before any write permit. No public networking on B or public HTTP listener. Bind at most one authenticated host realtime setting on A for time checks; never adjust RTC or BOOTTIME. Require one fresh authenticated host write permit with its durable intent recorded before transmission and precise phase, boot, task, approved start state and transaction value.

Admit legitimate package, database, SysV link, policy-helper and saved application configuration/content writes only on the held Debian native_data. A kernel-locked one-use window checks each LU0 WRITE extent, expiry and the remaining command/block budgets, including during final unmount. Proposed ceilings are 180 seconds, 16,384 commands and 512 MiB. The kernel deadline must also fall by guest BOOTTIME 495 seconds. Stop starting package work when the remaining budget cannot cover the measured apply, worker settlement and final unmount. Budget clean shutdown and original-A return independently. Trusted package and maintainer scripts must not obtain raw devices, writable proc/sys/configfs, mount or reboot control, or start an unbounded service during install. Before opening writes pin the semantic path delta from the inspected Debian payload, maintainer scripts and QEMU evidence, including permitted dpkg state, service link additions and verified existing target priority changes. Check unaffected persistent objects against the original authenticated tree at the clean A boundary and again at B read-only admission. Verify all changed objects against qualified path/type/owner/mode/content rules, allowing only explicit nondeterministic fields. Never learn a partial state to make a later boot pass. Preserve unrelated data, including the M4 file. Verify precise package status and version, clean audit, saved content and configuration, package-provided executable and its enabled SysV runlevel link. Reap surviving workers, ordinary unmount and exclusive reopen, set partition read-only, authenticate kernel-sealed post-state and counters. Consume a single reboot intent before sending its acknowledgement.

Boot B must be the same candidate BOOT with a new kernel boot ID. Bind the authenticated post-state from A before admitting the ro,noload native_data mount. Keep the gate permanently closed on B. Installed Debian must be PID 1 and start the packaged lighttpd through its previously enabled SysV entry, with RAM-only runtime/logs and the verified saved configuration/content. Confirm nonroot serving identity, source interface and port, exact single on-link host, fresh authenticated address and boot evidence. A bounded HTTP GET to the verified DHCP address must return 200 and the exact bytes associated with the single transaction. Confirm the existing M4 file, stop and reap the service, ordinary clean unmount/exclusive release, same post-A first block and zero B writes, authenticated final notice, and fresh original Android health. An HTTP reply alone cannot close the operation. This scope expires on one consumption or grant expiry.

### RAM station interpreter successor

One separately qualified FYG8 successor may repeat the installed lighttpd transaction above after the original APT closure 2330be937338d90c84d4e917a12153b554273e97c2a63ab587edd3bba2829722. Verify its NO_PROOF, absence of a package write permit or persistent write, original Android recovery and final health, and the original authenticated M4 baseline and verified restore. Bind the fresh BOOT b5396034424e389cabfbf71867a11babb3b5abd98be59bfcf04d728c1698888f, its early RAM interpreter link, fresh trial key and renewed TLS clock bounds. All other transaction limits, write predicates, single-owner return and evidence requirements above apply. Require separate exact enrollment, current Android health and a new one-operation attended grant. The original APT operation is spent. This successor expires on its single consumption or grant expiry.

### Read-only APT progress diagnosis

For one separately reviewed and enrolled SM-S906N/g0q/FYG8 BOOT successor to healthy closure eedfb2daf0fa870a5edfeb53f59ea9b9ddbf4cc8d21307b43bee20afe480be86, use its original WLAN and one authenticated first-boot JOIN, then at most ten fixed ordered authenticated stage messages and their matching acknowledgments on that same LAN endpoint. Bind task, boot, fresh challenges and original station address throughout. Each message attests only completed predicates. Retain partial progress on the host; silence cannot prove device failure at the next predicate. Verify the preceding run issued no write permit, the original installed M4 tree, restored backup, target, exact original BOOT, healthy Android and usable return path. Apply the official HTTPS acquisition and trust restrictions above. Use only the held read-only native_data and the original module in its permanently closed B readback mode; state, cache, control and progress stay in RAM. No write permit, persistent change, installation, service boot or ordinary reboot. After completion require ordinary unmount, exclusive sealed unchanged first block and zero writes, then the original Download return. Retain the independent 555-second fallback, original-owner recovery reserve, one operation, 1800 seconds and fresh attended authority. On uncertain transfer, progress or return, never replay. Require a new scoped review if these limits change. This diagnosis expires on its one consumption or grant expiry.

### Staged official APT installation

One separately enrolled FYG8 BOOT successor may perform the two-boot installed lighttpd transaction defined above after healthy read-only stage closure 255f0797788e9621bf79052c7882e31b386ce8826c679a2f9068c483b01026b1. Require its ten authenticated stages, sealed original first block with zero writes, original-A restoration and current target health. Use the original recoverable Debian copy and M4 baseline. On boot A reuse the checked Wi-Fi acquisition, fixed scripts and first nine ordered authenticated diagnostic stage reports. Additionally permit one task-, boot-, challenge- and station-bound acknowledgement exchange after the guest validates the original one-use write permit and before it opens the write window. Recheck the full remaining apply and clean-release reserve at window opening. Progress messages never grant writes, a reboot or recovery. The original APT admission and deadlines, signed HTTPS-only download, offline single lighttpd installation, bounded A writes, semantic post-state and clean release remain required. Boot B uses the same image, a distinct boot identity, the sealed read-only post-state and zero writes; require packaged SysV startup and HTTP 200 with the exact transaction file. Retain the single ordinary reboot, 555-second fallback on both boots, original Android return, no replay, one fresh attended operation and 1800-second grant. This successor expires at single consumption or expiry.

### Terminal failure in the eighth APT stage

One fresh, separately enrolled SM-S906N/g0q/FYG8 successor to the consumed staged APT installation may qualify after closure `6dd3791cbf5414f8f86e11d3bf7bf2e7842e646ae1ba0e6af3395cf2b0f5bb05`. Verify the exact staged predecessor's seven authenticated pre-write milestones through release signature verification, absence of the eighth packet, ADMIT and permit intent, original-A return and rooted Android health. Keep the preceding verified zero-write acquisition and recoverable Debian copy. All conditions of the staged official APT installation apply with this immediate predecessor, a fresh image and a fresh task credential. In the existing eighth boot-A progress slot alone the guest may send one authenticated terminal alternative when the stage-7 receive wait times out or the read-only package worker fails. It reports the actual receive timeout or a bounded operation and the observed process exit code or terminating signal. A timeout has no worker status. Operation markers remain in the existing volatile cache. The terminal form receives no reply, permits no write or reboot, and ends the experiment under the original recovery owner. Loss of that report cannot advance the trial. Preserve the success form, original write permission, budgets, ordinary reboot and HTTP proof on the same image, independent 555-second Download fallback and rooted Android return. Require independent qualification and one fresh 1800-second attended operation. This scope ends on its single consumption or expiry.

### Mountless Android inspection after the APT write permit

After the healthy stage-eight owner closure `ae6db41f32f29689ce8be6d76774e29fe29406558df772d6e3334fb6ec47dc74`, one separately reviewed stock-Android read-only inspection may check the resulting package state on the same SM-S906N/g0q/FYG8 and Android boot identity within its health bracket. Require the exact predecessor and transaction reference, global owner exclusion and ordinary rooted Android identity and original-BOOT health. Keep the device and operator attended. Require a fresh exact returned one-operation approval for the registered task. The host deadline is 300 seconds. Its input transfer is limited to the hash-verified static reader delivered on shell-v2 stdin into a size-bounded private tmpfs, removed with its mount namespace. No persistent Android staging, native or Android partition writes, device controls, loop assignment or BOOT transfer. Bind LU0 and its exact partition 41 by UFS ancestry, device number, label, size, start, block size, filesystem UUID and geometry. Open only that block node read-only and exclusive. The mountless ext2fs reader performs no journal replay, mount, repair or execution from Debian. Limit it to 32 MiB per pass and two matching observations on the same descriptor. A dirty or orphaned filesystem yields superblock information only. On a clean volume inspect only the dpkg lighttpd stanza, numbered pending updates, rc2 startup link and bounded configuration and transaction content digests. The host compares against the sealed reference from the actual preceding JOIN. Missing evidence stays unknown. Preserve the raw observation, original Android health before and after, and stop on failure. One opened owner consumes the scope without retry. The named preapproval check may perform only the existing foreground original-Android D0 health read, without staging or opening native_data. This profile expires on use or expiry and grants no repair or install authority.

### Read-only installed lighttpd service boot

One SM-S906N/g0q/FYG8 mainline BOOT successor may exercise the existing installed lighttpd boot-B path alone. Bind the consumed Stage8 installation closure `ae6db41f32f29689ce8be6d76774e29fe29406558df772d6e3334fb6ec47dc74` and the successful mountless readback result `29a53b2e04dcd08caf1d22ff1917b6e94b59ee482ace061879b7e98376d97783`, their task identities, raw evidence and original Android health. Reuse the exact restored data copy, kernel, DTB, readback gate, personal WLAN station, installed SysVinit runlevel and original-A recovery. Bind the clean first block measured by that readback, the approved post-install tree and exact saved content from the earlier signed JOIN. A fresh BOOT and peer credential may request only phase B and its zero-window read permission. Require the fixed LU0 native_data identity, closed writer, clean ro,noload mount and verified installed tree before handoff. Allow only the direct WLAN control exchange and a single on-link HTTP GET to the authenticated lease. Prove installed PID 1, package rc2 startup and nonroot lighttpd, HTTP 200 and the exact expected 65 bytes, then orderly service stop, ordinary unmount, unchanged first block and zero writes. No APT, public route, write permission, normal Linux reboot, service replay or second boot trial. One fresh 1800-second attended operation with one candidate and one original Android BOOT transfer. Keep the independent 555-second Download bound, original-owner reserves, fresh rooted health and all existing no-replay and stop rules. Qualification and independent review precede activation. This scope expires on single consumption or expiry.

### Four read-only progress reports on the installed service boot

After the healthy closure `c0c422d485a913b53d460e551acc5558486756c491021329560f2fef41e2a648` of the single read-only installed lighttpd trial, one new FYG8 cold service candidate may repeat its phase-B scope under a fresh exact 1800-second attended grant. Bind that predecessor's authenticated HELLO and original JOIN intent, absent ADMIT, original Android restoration and health, and reuse its exact earlier installation and inspection references. In this successor alone, the guest may send four ordered authenticated progress messages and receive their matching one-byte acknowledgements over the same operator WLAN. Send them after validating JOIN, binding the read-only UFS partition, mounting ext4 ro,noload, and verifying the installed tree respectively. Bind each report to this task, boot, file token, stage and a fresh challenge. A stage acknowledges only the completed check. Any missing or invalid acknowledgement stops forward progress. The unchanged zero-write B admission follows all four exchanges. Keep the existing single LAN GET, clean release, independent 555-second Download fallback, original-owner recovery, fresh health, no-replay and finite budgets of the read-only installed service scope. This successor expires on consumption or expiry. Earlier owners remain consumed.

### Terminal tree-verification result on the read-only service boot

Following healthy closure `4225ede8522b9d43985ce0fcf8b070529a328f0da5bd7907209c1b64fe4d2e2f`, one fresh FYG8 candidate may repeat the four read-only service progress reports under a distinct 1800-second attended owner. Revalidate the preceding three authenticated reports and reply intents and the absence of stage four, service permission and HTTP. Preserve the exact earlier installation, inspection and read-only scope. Only the normal fourth progress slot may alternatively carry one 46-byte authenticated terminal payload, within the existing guest window, after a mount ACK receive timeout, scanner or comparator failure, or final digest mismatch. It carries the existing identity and time plus a fixed operation, outcome, child disposition or mismatch class, and optional one-based 16-bit row number from the sorted installed reference. Compare full rows as before. An unknown additional object supplies a zero index. For a known changed object, admit only its fixed metadata field mask. Keep the mismatch record in RAM. No path text, actual file contents, hashes of unexpected objects, general logging or persistent evidence write. The terminal sends once without waiting for a reply, authorizes no service or additional control, and the original guardian retains the 555-second fallback. Silence leaves the failure unproved. The successful path still requires every existing stage and the zero-write permit before SysV handoff, one on-link HTTP GET, clean release and original Android recovery. Keep all original budgets and no-replay conditions. This scope expires at consumption or expiry.

### Mountless retrieval of the installed boot dependency file

Following the healthy original Android closure `f93df2ec980413d2e72af85abedabcd64a994942e6a30c2a214839ba86ed98eb`, one separately approved, attended stock-Android inspection may retrieve only the regular single-link file `/etc/init.d/.depend.boot` on the bound FYG8 native_data. Require the preceding owner's signed comparator content-only mismatch for reference row 114, its task and fresh original-Android health. Reuse the exact stock shell-v2, private RAM staging, physical LU0 partition-41 identity and geometry checks, read-only exclusive descriptor, dropped reader credentials and same-boot Android health bracket of the mountless inspection. Use the fixed dependency-only build. On clean ext4, require two matching bounded samples of the file and primary block on that descriptor. Each pass retains the existing 32 MiB read budget and may obtain at most 1536 file bytes; no other Debian file payload is in scope. Reject symlinks, multiple links and unexpected object types. A dirty/orphaned volume supplies only its state and first-block digest. Send the single file losslessly under the existing 4096-byte stdout limit. Verify its length and digest and save bytes only under the private owner. Compare with the sealed 781-byte PC reference. Unsupported syntax yields an indeterminate graph comparison. Keep ordered memberships and direct prerequisites explicit. This read grants no policy relaxation, data mutation, journal replay, disk mount, boot, reboot or service action. Use one fresh 300-second one-operation approval, with original Android health before and after; the existing foreground preapproval D0 may check only original Android health. The scope expires on use or expiry.

### Cold service boot with the observed dependency file

Following original Android closure `f93df2ec980413d2e72af85abedabcd64a994942e6a30c2a214839ba86ed98eb` and the mountless dependency retrieval result `5bf024d130e428774a281d21218b9b7f757568fbc86ac235f198df3d521f25af`, a single FYG8 successor may repeat the reviewed read-only cold service and terminal tree-verification trial. In its installed-tree reference replace only the Content field of the exact regular file `etc/init.d/.depend.boot` with the observed SHA-256 `b75dde7544dfdd0ad68cace053575ac65564c3beffff9a3271c04e48603a7c14`. Revalidate the signed predecessor diagnostic and the separate raw readback, both Android health brackets and file receipt. Bind the derived full-tree digest, all unchanged metadata, service file token, first block and every other object. Keep the exact comparator, four progress stages, terminal failure bounds, read-only ro,noload UFS check, zero write window, installed SysV service, one direct LAN HTTP GET and checked release. No other dependency file substitutions, sorting or fallback acceptance. The original 555-second Download guardian, recovery owner and original Android health conditions apply. One new exact 1800-second attended operation; no reinstall, write permission, normal Linux reboot or replay. This scope expires on consumption or expiry.

### Mountless paired start and stop dependency readback

Following the FYG8 original Android closure `fb9b8590a5704460f652c81d6103e3141cecf3e2af8582a8a43b1b8263c95520`, one separately approved stock-Android inspection may retrieve only `/etc/init.d/.depend.start` and `/etc/init.d/.depend.stop` together on the bound native_data. Require the preceding signed content-only comparator failure at start row 115, its task, the two original PC reference hashes from that installed-tree comparison, and original Android health. Stop has no preceding observed mismatch. Reuse the boot-dependency inspection's physical identity and geometry, shell-v2, private RAM staging, dropped credentials, exclusive read-only descriptor, original Android health bracket and 32 MiB per-pass read budget. Use the separately reviewed paired reader and require two matching samples of both file results and the primary block on that one descriptor. On clean ext4 retrieve at most 896 bytes per regular single-link file, with fixed start then stop records within the existing 4096-byte output. An absent, unsafe or oversized file supplies only its status. On dirty or orphaned ext4 release only its state and primary-block digest. Verify the full two-file frame, lengths and hashes before saving any retrieved bytes privately. Compare each with its own fixed PC reference, preserving directed prerequisites, ordering and group declaration presence. Unsupported syntax is indeterminate. No mount, replay, repair, reinstall, writes to media, service control or reboot. One exact 300-second attended operation with no replay. The existing foreground preapproval D0 may check only original Android health. This scope expires on use or expiry.

### Cold service boot with the observed start and stop dependency files

Following original Android closure `fb9b8590a5704460f652c81d6103e3141cecf3e2af8582a8a43b1b8263c95520` and paired mountless readback `5f23229e76d84a9463562cea1244e5448d725970c2d9859720d6bf1701d736ea`, one FYG8 successor may repeat the preceding read-only cold service and terminal tree-verification scope. Bind the previous signed content-only mismatch on start row 115, both readback health brackets, both exact file copies and their raw evidence. In that predecessor's installed-tree rules change only the Content values for `etc/init.d/.depend.start` and `etc/init.d/.depend.stop` to the respective observed digests `0ed3f08fe9658c9a0f6ca7c00aa03cd22d0c754d653c71debe9b2de9b24a93be` and `4e8eead4d1c8891dfab6ce5b10bc0227d32bdc25c9e9dbc3dd4fb9d055f5ea4e`. Retain the exact boot dependency reference, all metadata, first block, token, every other row, full scan and strict comparator. Preserve the four progress stages, installed SysVinit, zero write window, one on-link HTTP GET, checked release, independent 555-second Download fallback, original-owner rollback, final rooted Android health and all no-replay conditions. No package installation, normalization, write permission or Linux reboot. One new exact 1800-second attended operation for one BOOT candidate transfer and one original Android BOOT return. This scope expires on use or expiry.

### Local installed service startup across one ordinary reboot

One exact separately qualified SM-S906N/g0q/FYG8 successor to the healthy paired-service closure `9ecf0c9dde946a4d575538c98c481f9a756a98e7501e1f16ec5a582d9ca830d9` may start installed services on two boots of the same measured BOOT. Preserve the original backup, proven original Android return, UFS identity, clean ext4 ro,noload, exact prior first block, installed-tree comparator and all rows, prior application token and saved bytes. Each boot independently arms the existing Download guardian before station or storage. Only read-only B admission is allowed, with the local immutable identity, block and full tree replacing pre-start host JOIN, progress acknowledgements and permit. Any UFS or tree mismatch stops service handoff. No UFS write window, retained boot selector, install, remote root or general command channel. The local guardian retains its 550-second fallback and 555-second bound per boot. In the filtered runlevel allow only the verified installed lighttpd and OpenSSH startup links. RAM-only SSH configuration admits the installed lab public key from the operator host on the authenticated station lease, fixed nonprivileged read of UID, boot ID and saved file, with no shell choice or forwarding. Use the original installed host key. Neither service startup requires a host packet. After startup each boot may authenticate one fixed host observation, one on-link HTTP GET and one direct, host-key-pinned SSH connection. The host rederives the same 65-byte content, distinct boot identities, the exact local tree, ordinary unmount, unchanged block and zero UFS write counters. Only after first-boot successful observation and authenticated clean release may the original owner durably issue a single boot- and challenge-bound ordinary reboot reply. Require a fresh effect-time restart budget including second-boot fallback and all Android reserves. Only the RAM PID 1 may ask the guardian for this reset, after non-replayed confirmation. The second boot receives Download only. Lost, invalid or late control, failed observation, or an unexpected boot cannot authorize another restart or transfer. The original recovery owner retains its fallback and attended physical recovery conditions. One 1800-second attended operation, one candidate transfer and one original-A return. No persistent default installation or unattended use. This successor expires on use or expiry.

Only this successor may give the installed sshd-session PAM open-session callback a temporary private mount view for the original Debian pam_loginuid module. Check the installed sshd-session executable, service sshd, user lab and root caller, and admit only its own real kernel loginuid file for writing. The stock callback must succeed and assign the verified nonprivileged login UID 1000. Retain every other installed PAM directive, account and authentication check. Close the detached mount handles, restore the original protected mount namespace and its read-only procfs before returning to the session, and fail closed on setup or restoration failure. The forced read must return both UID and loginuid 1000. No writable procfs tree may be installed or passed to the session. The RAM-only configuration and module are bound to the exact candidate and expire with the boot.

### PC USB three-minute installed service and battery observation

One separately qualified SM-S906N/g0q/FYG8 successor to the healthy local-reboot closure `25bbe58c573a3b53b11c9c157aee0765b490856bb8d84539251e2eb733a599a7` may use the same attended PC USB port and cable throughout one service boot. Retain the exact recovery BOOT, restored Debian backup, original read-only B admission, complete installed-tree comparison, unchanged first block, ro,noload mounts, zero UFS writes and independent 550-second Download fallback (555-second bound). No ordinary reboot, charging-mode selection, charger programming, alternate supply, USB change, current-limit change or network reconfiguration beyond the retained station startup.

After storage verification, permit only the fixed FYG8 battery channel overlay, guarded ADC7 module and common provider under the separately sealed image. Before applying the overlay and at each sample verify existing PM8350 GPIO3 mode from its four live read-only registers. A mismatch stops observation without configuring the pin. Permit one ADC7 provider probe and up to four single conversions on SID 1 channel 0x4b, with checked fresh conversion completion and the sealed board calibration. Each slot may temporarily claim both existing-bus MAX77705 addresses as kernel dummy clients, excluding an already registered client, for one fixed identity check and reads of reported SOC, VCELL and signed CURRENT only. Release claims on every exit. No gauge or pin settings, device scans or background sampling. Start one conversion per slot at most, with a three-second validity limit and a latest start of 480 seconds since boot. Missing, stale, out-of-range or failed observations cannot qualify. At or below 0°C or at or above 42°C end the measurements and return. Limits are pilot stop conditions.

Observe startup of the original installed lighttpd and SSH services using the existing LAN and station authentication. One HELLO after local service startup, at most four same-boot challenge-bound service exchanges at approximately 0, 60, 120 and 182 seconds (55–65 seconds between slots), and one clean-release exchange. Per slot permit one direct fixed HTTP GET of the existing 65-byte file and one host-key-pinned installed lab SSH read of the existing identity, content and one bounded RAM-only telemetry record. No general command, credentials change or persistent data. Require independently measured intervals of at least 180 seconds on host and guest for a complete result. Failure closes the observation or falls back through the same guardian. A signed release verifies exclusive unchanged first block and zero write counters before Download. The original owner retains its 680-second Android recovery reserve, exact-target reidentification, single original-A return and fresh rooted health. One candidate BOOT transfer, one 1800-second attended operation and no replay. This scope expires on consumption or expiry.

### Ten-minute installed service and battery observation on PC USB

One separately qualified and enrolled SM-S906N/g0q/FYG8 successor to the closed three-minute operation `cf299298e614b89f3501c92bd2a9a1a8903f8649d8cd2b38b7228e452a97eea9` may observe installed services and battery telemetry on the same physical PC USB port and cable. Retain the preceding read-only B admission, complete installed tree, first block, ro,noload mounts, exact stock Android BOOT and known recovery, Debian backup, station startup, local service identity and existing host keys. Require rederived prior physical service and battery records, zero writes and original Android health. No ordinary reboot, persistent storage or data change, charge control, pin programming, extra service, general command or supply change.

Use the preceding fixed sensor pipeline and acquisition rules: four read-only PM8350 pin registers at setup and each sample, a single checked ADC conversion and fixed gauge reads per sample, with transient address claims, three-second freshness, unchanged calibration, identity checks and early termination on unavailable telemetry or battery temperature outside the open interval (0°C, 42°C). Permit at most eleven samples, one per minute, with the last nominal slot at +602 seconds, 55–65 seconds between consecutive slots, a first series start before 140 seconds and a final sample start no later than 750 seconds. Each slot allows one fixed LAN HTTP GET and one pinned lab SSH read on that boot; retain the same authenticated exchanges, UID and verified 65-byte response. Require at least 600 seconds measured on host and guest for the complete result. Evaluate temperature changes and signed battery current from the samples independently of service acceptance.

Extend only B's exclusive clean UFS release checks and corresponding decoder to before 805 seconds since boot. Retain original identity, clean superblock, original block digest, zero write-command and block counters, ordinary unmount and RAM PID 1 restrictions. No widening of a write or initial storage admission. Use Download only, with independent fallback at 820 seconds and latest reset at 825 seconds. One fresh finite attended 2100-second grant permits one candidate transfer and one original Android BOOT return. Before departure and candidate transfer require room for the 240-second transfer, 120-second USB window, 825-second guest bound, 105-second observation allowance and 680-second Android recovery reserve; stop if insufficient. Preserve the original recovery owner, no replay and fresh rooted Android health. The scope expires at single consumption or expiry.

### Thirty-minute installed service and battery observation on PC USB

One separately qualified SM-S906N/g0q/FYG8 successor to healthy closure `7a3339ce248755a67ed24d2862b8c68b1dd8588d2c4111372a79c0e0e9342bbc` may observe installed services on the same continuously attached PC USB port and cable. Verify all eleven authenticated predecessor samples, stored content, zero writes, original BOOT return and current health. Retain the full installed-tree comparator, ro,noload B-only UFS admission, original block and data backup, station identity, installed HTTP service, SSH host and client keys, restricted lab read and all three-second sample, gauge, GPIO, ADC and calibration restrictions of the ten-minute profile. The existing one-shot DHCP callback must receive one bound grant of at least 2025 seconds before setting the station address or publishing the gateway. No lease renewal, route change, writable storage, ordinary reboot, charger or pin programming.

After local startup on the same boot, permit one authenticated HELLO, at most 31 service exchanges at one-minute intervals, then one authenticated clean release. Each slot has one fixed on-link 65-byte HTTP GET and one pinned lab SSH read of identity, content and fresh telemetry. Keep the first series start before 140 seconds, the last nominal slot at +1802 seconds, 55–65 seconds between slots and a latest sample start of 1950 seconds. Terminate observation on missing or invalid telemetry or battery temperature outside the open interval (0°C, 42°C). Complete service evidence requires at least 1800 seconds on both clocks. Assess the full temperature series and sampled current direction independently; a rise or discharge does not erase the service measurements.

Extend only the final B-only exclusive UFS release and matching decoder to before 2005 seconds since boot, retaining normal unmount, exact first block, clean filesystem and zero write requests and blocks. The independent Download guardian acts at 2020 seconds with latest reset at 2025 seconds. Use one fresh, 3300-second attended operation with one candidate transfer and one original Android BOOT return. Recheck before departure and at candidate transfer that 240 seconds for transfer, 120 seconds for USB, 2025 seconds for the guest, 105 seconds of return observation and 680 seconds for Android recovery remain. Retain the original owner, exact target and rollback, no replay and fresh rooted health. This scope expires on its single use or grant expiry.

### One-hour installed service and battery observation on PC USB

One separately enrolled and qualified SM-S906N/g0q/FYG8 successor to closure `641b31fed2acc0ccc6ff78489caf03dcf1eeb655854b210595575fad970a591e` may observe the same locally started installed services and fixed telemetry with the same PC USB attachment. Revalidate the thirty-minute predecessor's 31 authenticated samples, clean release, original Android BOOT return and exact rooted health. Inherit that profile's complete read-only B UFS admission, file and key identities, recoverable Debian copy, ADC calibration, fixed transient gauge claims, GPIO checks, single conversions and three-second freshness. The one initial DHCP bound event must grant at least 3825 seconds before address configuration and gateway publication. No DHCP renewal, retained data mutation, charger or pin programming, cable change, ordinary reboot or generic command.

Permit one authenticated HELLO, up to 61 fixed same-boot HTTP/SSH and battery exchanges, and one authenticated release. Retain the first series start before 140 seconds, 55–65 seconds between slots, final nominal slot at +3602 seconds and latest sample start at 3750 seconds. End measurements upon unavailable, malformed, stale or out-of-range data or a battery temperature at or below 0°C or at or above 42°C. To qualify a physical hour, require all 61 probes and at least 3600 seconds on each actual clock. The observed temperature band and net current signs are separate from that verdict; no synthetic clock or fixture enters the live execution path.

Extend only the final B-only exclusive UFS seal and decoder to before 3805 seconds. Retain unmount, exact first block and clean check, zero write commands and blocks and the D-only guardian. The fallback is 3820 seconds with latest reset at 3825 seconds. One fresh 5100-second attended grant permits one candidate BOOT transfer and one original Android BOOT return. Before departure and at candidate transfer, reserve the full 240-second transfer, 120-second USB window, 3825-second guest bound, 105-second return observation and 680-second Android recovery. Keep the same original owner, exact rollback, final rooted health and no replay. This scope expires on single consumption or grant expiry.

### Short attended safety-sample loss rehearsal

One separately qualified SM-S906N/g0q/FYG8 candidate may run one short B-only boot on the same PC USB attachment after the healthy original-A closure of the consumed one-hour attempt. Reuse the three-minute BOOT's exact clean ro,noload UFS admission, installed tree, saved file and key identities, restored Debian backup, write exclusion, fixed ADC/GPIO and gauge reads and their existing current and temperature conversion. No persistent record, charger setting, DHCP renewal, normal reboot or new remote command is admitted. Retain the three-minute fixed DHCP startup and B-only seal. One fresh attended grant of 1800 seconds binds one candidate transfer and one original Android BOOT return. Retain the three-minute departure and transfer-time reserves, identity, no-replay, fresh endpoint and rooted final health requirements.

Permit one HELLO, at most two signed same-boot safety samples mutually bound to slot, boot, challenge, task, fixed installed service and measurement time, and the usual B-only read-only release if the rehearsal terminates early. Before deliberately stopping sampling require a successful first service exchange, valid same-slot signed battery telemetry, the fixed HTTP file and pinned SSH evidence. The host confirms the first slot for this rehearsal only on successful SSH. Check the second sample after 55–65 seconds. Any sensor error, stale sample, out-of-range voltage, or temperature at or below 0°C or at or above 42°C ends measurement. On a healthy second sample the candidate may send one fixed signed one-way park marker, then park only its service observation process. No control packet un-parks the process. No subsequent sample or storage write is permitted. The original guardian, in its private namespace, checks a read-only atomic completion timestamp independent of the sampling lock, with a one-second poll, startup grace through 165 seconds and a 90-second freshness limit. It may request Download on loss, with its independent hard fallback at 550 seconds and last reset at 555 seconds. The host hands off to existing original-A recovery on the marker, any failure, or expiry of a bounded receive. This rehearsal may intentionally reach Download with B still mounted read-only. Report the absent final seal and counters explicitly.

Qualifying early recovery requires the second signed marker, fresh same-port Download in the predicted early interval, a single original-A transfer, fresh rooted Android health and confirmation that no one touched the phone or cable. A scheduled fallback, failed or ambiguous observation, and any physical assistance remain distinguishable. This scope leaves the target's conditional unattended F1 state inactive and expires on consumption or grant expiry.

### Short attended DISPCC supply observation

One independently qualified SM-S906N/g0q/FYG8 candidate may observe the display clock-controller supply bank while the installed Debian service remains on the same PC USB attachment. The preceding short sensor-loss trial must be durably closed on the original rooted Android BOOT. Retain the three-minute baseline's exact kernel, initial DTB, guardian at 550/555 seconds, original BOOT, protected B-only UFS admission, restored data copy, complete installed tree, read-only filesystem, signed clean-release requirements, fixed FYG8 ADC and gauge calibration, original Wi-Fi lease, pinned SSH identity, and 65-byte HTTP body. The fresh 1800-second attended grant permits one candidate BOOT transfer and one original-A transfer. Keep the existing transfer-time and Android recovery reserves and no replay.

Permit at most two same-boot battery and service observations, separated by the existing nominal one-minute cadence. Only after the first authenticated confirmation of valid thermal and power telemetry, direct HTTP and pinned SSH may the fixed handset coordinator load one immutable observer module from its private RAM copy. Add one temporary root child to the live device tree, with only the sealed compatible, original DISPCC phandle, original MMCX and low-SVS references. Permit one synchronous observer binding, including its PM-domain attachment and release, low-SVS performance request, and temporary runtime PM reference. Under the original unbound platform device lock verify its exact location and bank. Require the exact bound SM8450 GCC provider under its own device lock, then read the six fixed 32-bit DISPCC fields once in order. Record stage, read count, errors and original raw values in RAM. Unregister the observer and remove the overlay; no repeat following failure or uncertainty. Module load alone cannot qualify a reading. No ordinary DISPCC, MDSS or DSI driver bind, scanout, framebuffer write, clock rate change by the observer, controller or panel reset, panel command, DPU/DSI/PHY mapping or change to the original node is authorized. The parent power-domain activation and release are actual effects of the observation. The observer never requests interconnect bandwidth.

Use the original installed SSH forced command with the fixed cached RAM line appended. No second hardware access through SSH. Only the exact two thermal/service observations, completed sample and removal, authenticated clean B release with matching first block and zero write counters, prior Android return route and final rooted health qualify this short trial. Record an unavailable or partial reading with the evidence it actually supplied. Loss of peer or health permits only the original recovery owner. This single-use scope expires at consumption or grant expiry; neither successful supply readings nor a visible change proves OLED shutdown or activates overnight authority.

### Short attended DSI0 panel-off trial

One independently qualified SM-S906N/g0q/FYG8 candidate may attempt one reset-free OLED shutdown on DSI0 while the installed Debian service remains on the same PC USB attachment. The preceding reset-free DSI0 panel-off trial must be durably closed on the original rooted Android BOOT. Retain that trial's exact kernel, initial DTB, guardian at 550/555 seconds, original BOOT, protected B-only UFS admission, restored data copy, complete installed tree, read-only filesystem, signed clean-release requirements, fixed FYG8 ADC and gauge calibration, original Wi-Fi lease, pinned SSH identity, 65-byte HTTP body, coordinator slot, observation cadence, overlay, power and interconnect lease and ownership checks. Only the immutable module, the coordinator's result-line buffer and the host result decoding may differ. A fresh 1800-second attended grant permits one candidate BOOT transfer and one original-A transfer. Keep the existing transfer-time and Android recovery reserves and no replay.

Only after the first authenticated confirmation of valid thermal and power telemetry, direct HTTP and pinned SSH may the coordinator load the one immutable module from its private RAM copy. Permit one added root child in the live device tree carrying only the sealed compatible, the original DISPCC and GCC references, the original MMCX reference with one fixed NOM performance vote, and one fixed active-only MDSS configuration-path interconnect vote. Once the power reference is taken, that child, the vote and the reference stay in place for the rest of the boot, including after a refusal, so that release cannot gate a bootloader-enabled display resource. Before any DPU or DSI access, require no bound or probing MDSS, DPU, DSI, DSI PHY or DISPCC driver, exclusive reservation of the fixed MDSS, DPU, VBIF, DSI0, PHY, lane and PLL ranges, the bound SM8450 GCC provider under its device lock with its display AHB and HF AXI branches on and display block reset deasserted, read only through that provider, and a temporary DISPCC mapping showing the MDSS core reset deasserted, the MDSS GDSC on and every required branch, including the VSYNC branch, enabled. The ownership and reservation checks are made once and held for the attempt; the GCC and DISPCC state checks are repeated after the pre-drain pause immediately before the INTF1 writes, at each drain and quiescence poll, before each packet and before the final restore. Release the DISPCC mapping and the provider locks at the end of the attempt. Any such failure ends the attempt before further MMIO.

Once those checks pass, read the full fixed pre-drain set: DPU route and CTL status, INTF1 status, tear-sync configuration and autorefresh, two samples 50 ms apart of the INTF1 frame count and tear-line count, and DSI0 version, control, clock control, status, lane, FIFO, TPG FIFO, trigger, interrupt, error, PLL-lock and stream-height words. Record every raw word, also on refusal. Refuse before any write unless exactly one CTL routes INTF1 alone, the INTF1 timing engine is off, the autorefresh word has no bits outside its enable and frame-count fields, the DSI0 clock-control bits enabled by the vendor driver are all set and the link, mode, version and hard-error state match the reviewed predicate. Inherited autorefresh, a moving frame or tear-line count, a busy DSI engine or CTL scheduler, and non-empty lane FIFOs do not refuse at this point; they are judged after the drain. If autorefresh is enabled, stop it as vendor sequence 1 does: write the INTF1 tear-sync word with only its external-TE connect bit cleared when that bit is set, then the autorefresh word with only its enable bit cleared, each from the saved word and each confirmed by same-register readback. Then poll every 2 ms, within 200 ms, until the INTF1 write line is zero or at least the panel height. If autorefresh is inherited off, write nothing to INTF1. In either case require a 50 ms window, polled every 2 ms, in which the frame count, the write line, both INTF1 words, the route and the fixed configuration words stay unchanged and the post-drain idle predicates hold. No debug-bus, tear write-count, TE reconnect or autorefresh re-enable write is authorized. After the drain, require the full post-drain set: the routed CTL scheduler reads idle with bit 0 set, as unrouted CTLs do, the DSI engine is not busy, all lane FIFOs read empty with no error bits other than the vendor's sticky overflow latches, and the link, clock and error predicate still holds; the inherited interrupt latches are taken from this set. Any readback mismatch, drain timeout, failed post-drain check or sequencer refusal after an INTF1 write ends the attempt as a drain abort with no panel packet: neither saved word is restored and no further MMIO follows. After any INTF1 or DSI0 write, the fixed MDSS, DPU, VBIF, DSI0, PHY, lane and PLL reservations stay held for the rest of the boot; only the temporary DISPCC mapping is released. Before the first packet, discard any inherited TPG FIFO content with the vendor TPG FIFO-local clear and write-one-clear only the vendor's sticky FIFO overflow bits. Then send exactly the four fixed FYG8 shutdown packets in order, in HS mode on virtual channel 0, through the DSI0 test-pattern DMA FIFO in embedded mode with a software trigger, using the reviewed words, lengths and the 20 ms and 120 ms waits. The vendor's per-packet TPG FIFO-local clear and a write-one-clear of only the owned DMA-done status are part of that transfer. Immediately before each packet, repeat the post-drain checks and both INTF1 words; a failure ends transmission with that packet counted as started and not triggered. Completion is observed by polling raw status with a finite deadline; an error, timeout or changed admission word ends transmission immediately with no further packet, relock or restore. After the last packet, clear only the same sticky overflow bits. No controller, MDSS, DSI, PHY or panel reset, no error-interrupt mask change, no PLL, clock-rate, clock-enable or rail change, no MDP trigger, no INTF1 change other than the two authorized clears, no scanout, no framebuffer write and no change to the original nodes are authorized. Autorefresh and external TE stay as left for the rest of the boot. Restore only the saved DMA control, length and interrupt-enable fields after full success.

Record stage, pre-drain and post-drain words, saved and written INTF1 words, drain polls and time, packets started and completed, and errors in RAM. Use the original installed SSH forced command with the fixed cached RAM line appended. The second scheduled observation then checks HTTP, pinned SSH and battery telemetry on the same boot. The operator records whether the panel visibly went dark and when, and after a drain abort whether the image stayed, froze or blanked. Only the exact two service observations, the recorded attempt result, authenticated clean B release with matching first block and zero write counters, the prior Android return route and final rooted health qualify this trial. A bus fault or hang on this boot is resolved only by the original recovery owner, including attended physical Download recovery. A dark panel during Android return or health is recorded and does not by itself fail rooted health. This single-use scope expires at consumption or grant expiry; it activates no overnight or unattended authority.

### S22+ watchdog auto-recovery qualification

Two independently qualified SM-S906N/g0q/FYG8 mainline RAM candidates, W12 then W3, may each run once under a fresh 2100-second attended grant, to qualify automatic recovery from a hung candidate kernel. Both use the retained base1 kernel source with the SMP v1 configuration plus only `CONFIG_GUNYAH_WATCHDOG=m` (forced command line unchanged, including `panic=0`), the SMP v1 initial DTB, and the native-data backup board's coordinator and guardian (Download request at boot time 825 s, never after 840 s; immediate Download when the session ends earlier). They have no UFS access, no installed tree, no SSH or HTTP service. They load the closed drain run's WLAN station modules and Wi-Fi lease, then two experiment modules: one that, only on the bound image and the FYG8 vendor-hypervisor UID, reads raw Gunyah watchdog status and registers the upstream watchdog device, and the upstream Gunyah watchdog driver. W3 adds one stall module.

Every boot starts with its experiment closed. After joining the Wi-Fi lease and before 110 s, the coordinator sends one authenticated switch-permission request (HMAC, fresh boot ID, image binding, nonce) to the original host owner. The owner durably records every authenticated request and publishes the single switch consumption before replying; every later request, a stop, an expired window or a host reboot is denied. Only the permitted boot performs the adopted single MAX77705 COM_USB route write and starts the USB NCM gadget. Over mutual TLS 1.3 with pinned certificates the owner then durably consumes the single experiment permit, bound to the same boot ID, image binding and challenge, before allowing it. A boot without both permits loads no experiment module and requests its Download return at once. Each host progress acknowledgement is recorded before it is sent. A candidate re-entry after a reset is therefore expected and is not a second operation.

W12, after its permits: verifies disabled status, binds and identifies the device, opens it with a 32-second timeout and magic close, sends 14 keepalives 5 seconds apart, each only after the host acknowledges that step and each followed by an enabled-status check, closes with the magic character, verifies disabled status, waits 33 seconds without pings, verifies disabled status again and requests its normal Download return. W3, after its permits: arms as W12, sends 3 acknowledged keepalives, and after the host has durably recorded the fault-entry marker and acknowledged it, loads the stall module from a child pinned to the highest-numbered CPU. The module disables interrupts in a RAM-only loop on that CPU. The watchdog stays open and no further keepalive is sent. If no reset occurs within 120 seconds, or the stall returns, W3 magic-closes and returns normally. No storage write, other module, panel, other power-rail or clock change is authorized in either candidate.

The runner's automatic original-A return is not gated on a confirmed disarm. A reset request pending from the previous boot could at worst interrupt the original BOOT write. That state is recoverable by physical-key Download and a repeated original transfer, and P437 has already shown a watchdog bite followed by physical-key Download, original BOOT restore and healthy Android. Such a case is recorded as automatic recovery exhausted and recovered by the original attended owner.

W3 qualifies only if, after the stall, the handset returns to fresh rooted original-A Android health with one candidate transfer, one original-A transfer and the operator confirming no key, cable or power action. Without an independent reset witness the result is recorded as a hands-off return after an induced stall, with the reset cause unproved. Landing in an upload/RDX screen, a non-enumerating Download or any needed physical action fails W3 and keeps attended F1. A bus fault or hang on these boots is otherwise resolved by the original recovery owner, including attended physical Download recovery. W3 runs only after W12 has closed, and its delivery is re-sealed with the closed W12 run as predecessor.

#### One attended W12 r2 successor

After the first W12 closed NO_PROOF with one candidate BOOT transfer, one original BOOT transfer and healthy rooted Android (closure SHA-256 `882b88415a342db21e6d62543f30a24d72e937dac66f3129fb72831d221e3754`), one separately prepared and qualified W12 successor may run on this same SM-S906N/g0q/FYG8. Bind the unchanged W12 r2 AP `ad77b466fa02e5a59d15a71355d82ec03cc4b8c5ee1ca7047ecfee826221998d`, this predecessor, a new immutable task and a fresh one-operation 2100-second attended grant to its sole owner `workspace/private/outputs/s22plus-wdt-attended-h0-20261212-1`. Preserve the consumed first W12 and the December 9 readiness-only owner, its approval and its journal. No effect or approval transfers from either owner.

Only on this successor, before receiving the switch permit, the handset may send a fresh authenticated request on a communications error, including a missing or unauthenticated reply. Each attempt uses a new nonce and current guest time, starts before 105 seconds of guest uptime and uses a three-second receive timeout. After an error the handset waits one second before retrying. An authenticated denial ends the exchange. Only an authenticated grant received before guest time 119 seconds admits the existing route operation. The original host owner retains its authentication, time window, same-host checks and single durable switch consumption before reply. A lost grant response cannot authorize another switch permit. The separately consumed same-boot TLS experiment permit, original W12 watchdog sequence, return owner, budgets, health requirements and all other boundaries above continue to apply. This successor expires on consumption or grant expiry. W3 and autonomous sessions gain no additional attempt or retry authority from this paragraph.

#### One attended W12 r3 host-interface successor

After the W12 r2 owner closed NO_PROOF with one candidate BOOT transfer, one original BOOT transfer and verified healthy rooted FYG8 (closure SHA-256 `ee4dfcb043ef387ad8f05c0f718aa14ef6a6a4d51d66050dae64e888bd066815`), one newly qualified W12 r3 candidate may run once on the same SM-S906N/g0q/FYG8. Its only owner is `workspace/private/outputs/s22plus-wdt-lan-r3-attended-h0-20261212-1`. Bind AP `08599b4c4f8ad504d57c49404487f75f6722f8012b300ddb6f2f5a76f92f13bb`, delivery `f46d1c99307b8b6de0297c8eb590ca6e449651dae4f3bc68eb5cde5311e52e91`, the r2 closure and the new immutable task to a fresh explicit 2100-second, one-operation attended grant. Both prior W12 transfers and all prior approvals remain consumed.

The r3 delivery uses the same handset code, kernel, DTB, modules, host LAN address and interface name as r2, with fresh per-candidate credentials and image binding. The independently reviewed host preflight checks that the named interface resolves to the current ifindex sealed in this delivery before departure and before candidate transfer. Keep this check on the candidate path and the collector. Original-A recovery remains available under its existing owner even if the host interface disappears. The same bounded r2 switch-request retries, one durable switch consumption, one same-boot experiment permit, W12 arm/14 keepalives/disarm/33-second observation, return budgets and final original-A health apply. Physical Download recovery and attendance through healthy return are required. The r2 stopped-owner recovery is a usable fallback; it supplies no evidence of automatic recovery. This grant expires at consumption or deadline. This addition gives W3 and autonomous sessions no extra scope.

#### One attended W12 r4 station loader successor

After W12 r3 closed NO_PROOF with one candidate and one original BOOT transfer and healthy rooted FYG8 (closure SHA-256 `bf1fdf2e6b44594db9964b7f378c0cfeb16866e22ccf0f540787aadc12ca4f99`), one newly qualified W12 r4 may run on the same SM-S906N/g0q/FYG8. Only `workspace/private/outputs/s22plus-wdt-station-r4-attended-h0-20261212-1` may own it. Bind AP `6c5db5c149cddfa33050d0768b4f3f3429736e49bd8112438ac781316d36c4a3`, delivery `7275334e497b56e6ec2edc35010ced2b5321e1c15bc37f8c6cf4965efc1b233e`, this predecessor and the immutable new task to one fresh explicit 2100-second, one-operation attended grant. The grant expires on consumption or deadline. All earlier runs and approvals remain consumed.

The r4 RAM root adds only the donor's `/lib` directory and `/lib/ld-linux-aarch64.so.1` link to `/run/net/lib/ld-linux-aarch64.so.1`, alongside fresh credentials and image binding. Retain r3's exact station tree, executables, modules, kernel, DTB, LAN plan, host interface checks, bounded r2 request retries, one durable switch permission, one same-boot experiment permit, W12 arm, 14 keepalives, disarm, 33-second check, all deadlines and original-A recovery through fresh rooted health. The operator must remain present and able to enter physical Download through that return. A received Wi-Fi request alone proves no experiment action. This scope adds no authority for W3 or autonomous operation.

#### One attended W12 r5 status successor

After W12 r4 closed NO_PROOF with one candidate and one original BOOT transfer and healthy rooted FYG8 (closure SHA-256 `84ddfb8848a3dacbabd823875e52a5104bd87b2ffc5fa84be82d26594c6720f3`), one newly qualified W12 r5 may run on the same SM-S906N/g0q/FYG8. Only `workspace/private/outputs/s22plus-wdt-status-lan-attended-h0-20261213-1` may own it. Bind AP `493be8c39557c0a4bc085152210dae412be2fefd0f042ce3752a93a53d0fdebc`, delivery `09e77a5adc21bd315acf73ff93563f70f64d5b4eacc0bfc146040098db3cbcd5`, this predecessor and the immutable new task to one fresh explicit 2100-second, one-operation attended grant. The grant expires on consumption or deadline. All earlier runs and approvals remain consumed.

The December 12 r5 preparation (task SHA-256 dd96f3521519eb833637f0aef429df0e073f05d070d378bbba3c66711321270b) ended at read-only preflight without approval, grant or dispatch. It is superseded and ineligible. Its replacement is the sole r5 preparation for the same untransferred AP. The only LAN change permitted is the measured PC interface index from 2 to 5 on the same MAC-derived interface name and host address with the same prefix. Keep the exact index checks at preflight, departure, transfer and collection.

Retain r4's kernel, DTB, modules, station, remaining LAN plan and interface checks, request bounds, single durable switch and same-boot experiment permits, host acknowledgements, 14 keepalives, magic close, disabled checks before and after the 33-second dwell, deadlines, original-A recovery and fresh rooted health. The operator must remain present and able to enter physical Download through that return. The RAM coordinator and TLS relay carry fixed same-boot W12DIAG1 records with fresh credentials and binding. With the bound 32/32-second driver and verified 32-second timeout only, each successful ping needs STATUS return 0, flags exactly 1 or 0x80000001, age and ping-through-sample time each below 1000 ms and less than 15000 ms from the preceding ping start or initial open start. Disabled samples still require return and flags both zero. A complete ordered transcript and authenticated completion are required for success. These records authorize no effect. W3 and autonomous operation remain excluded.

#### One attended W12 conduit observation

Only after the W12 r5 NO_PROOF closure 788a0f0d6e96b980c6e71110b27a0df97703f5ed2808c843ed0b7a9a0e100f8c with one transfer each of candidate and original BOOT and healthy rooted SM-S906N/g0q/FYG8, the sole owner workspace/private/outputs/s22plus-wdt-conduit-attended-h0-20261213-1 may run AP d618943026952109b193081b291919ce67827c4888090f7c5f27232dc82c4e11, delivery 89bbd67b827449466e11f1359968bb9bd21e6c453b99e35b444cd5b7fd665056, once with a new explicit 2100-second, one-operation attended approval for that exact task. The previous operation and approval stay consumed. The operator remains present and able to enter physical Download until the original Android BOOT is restored and fresh rooted health verified. The single-use scope expires at consumption or deadline.

Use the r5 kernel, DTB, station and LAN plan, interface checks, bounded request retries, one durable switch permission and its single USB route write, one same-boot TLS permit and only the first durable progress acknowledgement with fresh credentials and binding. The RAM coordinator may load only the observation module after those permits, in addition to unchanged station setup. This module reads the cached SMCCC version and conduit and the PSCI device-tree method. It issues no firmware call and never registers or opens a watchdog. No watchdog driver, stall module, media access or additional write is admitted. Retain the r5 guardian, deadlines, normal Download return and original-A recovery. Three bound records and W12PATH1 can establish only AUTHENTICATED_W12_CONDUIT_ONLY. This is a permanent distinction from a watchdog qualification. No returned value permits further action. The diagnostic neither qualifies W12 nor enables W3 or an autonomous session.

#### One attended W12 guest snapshot

After the consumed conduit observation 80e4657aed75b5579563e8422961d00754bdbe6d2cd2126ab7d215011e68083c and healthy original Android return, only workspace/private/outputs/s22plus-wdt-snapshot-attended-h0-20261213-1 may transfer AP c96857304fc3fa7a67d046b8b4e480e8b3dea7444ece9bfa4e9a91771d7a1238, delivery 9d3b1fea51e02bcb213fb2c7dbf098afac2f35b953906b3ec62e7c877344c12a, once on the bound SM-S906N/g0q/FYG8. Require a new explicit 2100-second, one-operation attended approval for the exact task. The operator remains present and able to enter physical Download through restoration and fresh rooted health. Prior approvals remain consumed. The single-use scope expires at consumption or deadline.

Retain the conduit image's kernel, DTB, station, LAN plan and interface checks, bounded retries, guardian, deadlines, normal Download return and original-A recovery. Require fresh credentials and binding, one durable switch permission for the single USB route write, one same-boot TLS permit and step 00. Only then may the RAM coordinator load the fixed snapshot module once. Require exact board and release, enabled PSCI smc, cached SMCCC 1.0 with NONE and exactly CPUs 0 through 7 online. In order on those CPUs, allow one vendor-hypervisor UID query each using the kernel SMC wrapper. Only after eight exact FYG8 UID matches may it read STATUS once on each CPU in the same order. Stop sampling at the first mismatch, error, enabled, expired or unknown flag. No registration, watchdog open, driver load, control, ping, timeout change, stall, media access or further write is admitted by this diagnostic. Eleven bound observations and W12SNAP1 may establish only AUTHENTICATED_W12_DISABLED_SNAPSHOT. This result gives no authority for another action. W12 arm qualification, W3 and unattended sessions remain closed.

#### One attended W12 lifecycle successor

Only after the W12 disabled snapshot closure de7bce5768122f90785e8764bb636b49b7d8f112bcd5c6c25236949f43191e6b with healthy rooted SM-S906N/g0q/FYG8 and exactly one candidate and one original BOOT transfer, the sole owner workspace/private/outputs/s22plus-wdt-lifecycle-attended-h0-20261213-1 may run AP 573268c4ddca75a9e7b476fd4093702240128828f0d54838220015001eb9e818, delivery b165b8afa945716a6f3f9452972b79bbe3570890d6195cebeaac3aded100a511, once. Require a fresh explicit 2100-second, one-operation attended approval for this exact new task. The operator remains present and able to enter physical Download through verified original Android return and fresh rooted health. Previous tasks and approvals stay consumed. The single-use scope expires at consumption or deadline.

Use the preceding snapshot's kernel, DTB, station and LAN plan. Keep its interface checks, bounded retries, one durable switch permission for the single USB route write and same-boot TLS permit with fresh keys and binding. Only after those permits and the first progress acknowledgement may the new registrar load. Require the snapshot board, release, active PSCI smc, cached SMCCC 1.0 with NONE, exactly CPUs 0 through 7 online under the hotplug read lock, one fixed UID query per CPU and all eight exact FYG8 matches before a STATUS query on each CPU. The first mismatch, error or nonzero flags ends admission. Register the platform device only after both passes. Require the complete WREG2 masks and disabled result, then fresh disabled STATUS before loading the pinned r5 driver. Its probe may check status and request stop before device registration. Confirm the device and a fresh disabled state again before open.

Apply the W12 procedure and r5 timing and status rules above. This permits the driver's normal start sequence including its initial stop request and equal 32-second settings, 14 explicit keepalives at the acknowledged steps and the normal keepalive implicit in the magic close write. Attempt magic close and release on every path after a successful open. Success requires all 42 ordered same-boot W12DIAG1 observations, disabled immediately after close and after 33 seconds without pings, and authenticated W12DONE1. Retain the guardian, existing deadlines, immediate normal Download return, original-A recovery even without a confirmed disarm, no replay and final rooted health. A pending reset can interrupt return and require physical Download. No stall, other experiment, media access, W3 or unattended session is authorized.

#### One attended W3 stall and return trial

Only after the consumed W12 lifecycle closure 1ad6931fd9510476ece93f51f2c34d904f558d01e1867b0d3ac175840d015577 and its complete verified arm, ping, disarm and rooted original-A health evidence may workspace/private/outputs/s22plus-wdt-w3-attended-h0-20261213-1 run AP 2d6c11ac02b41fbbfc4589b973659b87d33933a90ec5e84c4f88f0210c0c4643 with delivery 5888b547d197a85165d626649712fcdcadd199bc2f3a29388278fe5ec7bda3fd on the exact SM-S906N/g0q/FYG8. This is the sole enrolled W3 owner. Require one new exact explicit 2100-second, one-operation attended approval. The operator must be able to enter physical Download and remain present through verified original Android return. Expire on consumption or deadline. No replay of earlier tasks, approvals, candidate transfers or uncertain effects.

Retain the lifecycle kernel, DTB, registrar, driver, station, LAN plan, interface checks, authenticated bounded retries, one durable switch permission and its single USB route write, same-boot TLS permit and fresh keys. Apply the W12 lifecycle CPU, registration, probe stop, open, identity, 32-second, timing and fresh status checks to exactly three acknowledged keepalives on CPU 0. Require all 16 ordered observations before the durable fault marker and its ACK. A fresh active reading after ACK must still be within 1000 ms of the final ping. The child drops its watchdog file reference, checks affinity on CPU 7 and reports readiness within the same limit before attempting the single pinned RAM-only stall. The parent retains the descriptor without another ping while the child remains pending. Retain magic close with its implicit keepalive and release on abort, child return or the 120-second fallback. Preserve the guardian, deadlines, normal Download return, original-A recovery and fresh rooted health. A stall or pending reset may require physical Download recovery. No other experiment, installed media access or additional write is admitted.

AUTHENTICATED_W3_PENDING_REENTRY_REFUSED requires 19 context-bound records including fresh post-ACK status, child readiness, a parent pending-child observation and the W3ENTRY1 terminal, followed by denial of a distinct authenticated re-entry boot. This proves neither the reset cause nor a hands-off return by itself. Qualifying W3 further requires automatic Download observation, automatic original-A dispatch, healthy return with one transfer each and the operator's explicit post-run confirmation of no key, cable or power action and no Upload or RDX screen. Record only the actual confirmation against this exact closure in operator-hands-off.json. A missing confirmation or manual recovery cannot qualify unattended work. No session is granted here.

#### One attended W3 USB diagnostic successor

The first attended W3 closed NO_PROOF at USB enumeration without the TLS permit, followed by one verified original BOOT return and healthy rooted Android. Its task, AP, owner and approval are consumed. After that exact closure 87f213c50b02a400c7a98de67ed426907173f88e7c9d7c58d2871a343a974811, only workspace/private/outputs/s22plus-wdt-w3-usb-attended-h0-20261213-1 may run AP 163f816010783f83fe080e8d0eb4d63530fedce4f615a08e188e3ddc8a42c5cd, delivery 18da282b169048a86c467afd1bbb8f2002c30e317c7a1ecd6400fc92e0c9195d, on SM-S906N/g0q/FYG8 once. Bind the same verified W12 lifecycle 1ad6931fd9510476ece93f51f2c34d904f558d01e1867b0d3ac175840d015577 and all 42 observations. Require a fresh exact 2100-second, one-operation attended approval for the new task. The operator stays present and able to enter physical Download through verified original Android return. Expire on consumption or deadline. No replay of prior or uncertain effects.

Keep the entire attended W3 stall and return procedure above including its kernel, DTB, station, LAN plan and interface checks, single authenticated switch permit and at most one route write, same-boot TLS permit, CPU and freshness gates, three pings, one CPU 7 stall attempt, child and re-entry evidence, guardian, deadlines, original-A recovery and final health. Keep the probe stop, magic close abort and 120-second fallback. Only the RAM coordinator and fresh binding and credentials change in the archive. The coordinator may send up to nine distinct, fixed, nonblocking authenticated W3U1 observations per boot to the existing Wi-Fi owner before USB authentication. These report reply disposition, adapter, gadget, cached controller and route state, and peer outcome. No added hardware read, write, retry, response or authorization is permitted. Accept records only for the switch-consumed boot, never use them as a permission or upgrade missing evidence. Retain the post-run operator confirmation requirement. No autonomous session is granted.

### One attended FYG8 V2 pilot

For SM-S906N/g0q/S906NKSS7FYG8 only, admit one new attended mainline RAM
operation under a separate reviewed V2 pilot schema. The only eligible
owner is `s22plus-v2-pilot-attended-h0-20261216-1` with the following
immutable inputs, identified by SHA-256.

- Candidate BOOT-only AP `1651d9e3cdf196ceb5f63466e78531974cadef8f91e001d5414cade3eaa88433`
- Delivery `ee5dea22ebdf6c78824b46ba4bcaa5b2effb263de3de734f092756006c9b66cb`
- Previous healthy closure `e5e5c30cf6a8cef2388a527171bfb854b9428101bf0fa8835960f770f7447f08`

Use the same serial, lane, full original-A BOOT and physical-key Download
recovery as that closure. Require a fresh exact returned 2,100-second
one-operation attended approval and actual attendance through original-A
transfer and seven-read rooted Android health. Require the independent
source and artifact review, current controller registration, foreground
preapproval D0 and fresh preflight. Include the existing fixed same-boot
debug level LOW and 0 through 45 degrees C battery checks at both D0 and
preflight. No session, goal, series or prior approval can start this pilot.

The exact image retains the standard one-use switch and experiment permits,
single adopted USB route, Gunyah watchdog, standard guardian Download,
protected service B-only admission and read-only installed service access
of the preceding sustained candidate. Allow only the existing boot-cycle
screen off, fixed LAN and USB observations, CPU 0 through 3 load for 180 s,
four battery observations and a 170 s central LAN comparison interval.
The existing one-at-a-time 1 MiB HTTP worker ends by the earlier of
its triggering acknowledgement plus 198 s and the service deadline
minus 25 s, capped at 65,536 requests. Preserve W3U1-32 diagnostics and
the 32,000 ms inclusive to 105,000 ms exclusive switch window. The changed guardian
also requires the kernel record of completed measurements, fails closed
on stale or absent progress, and keeps the original absolute timer. No
fault injection, persistent service change, new write, rail change or new
partition scope. Keep the original 780 s service limit and the 680 s
host return reserve. The producer's SESSION wire format confers no grant.

The attended owner keeps the standard bounded return attempt. An incomplete
experiment must not delay the original-A return. Only the existing owner
may continue or recover under the original host, journal, consumption and
recovery rules. An uncertain transfer never repeats. Raw-proved completed
A permits health-only continuation. Preserve the attended physical Download
fallback. Separate missing scientific evidence from restoration and final
health. This scope ends after the single operation and excludes unattended
runs, any longer workload and any new image.

### One attended FYG8 V2 completion loss

For SM-S906N/g0q/S906NKSS7FYG8 only, one fresh 2,100-second attended
mainline RAM operation follows the consumed and healthy V2 pilot.
Its sole owner is `s22plus-v2-loss-attended-h0-20261216-1`.
Bind these exact SHA-256 digests.

- Candidate BOOT-only AP `fa616b3c6b20549f85f330a87c824052445b249748b58c7a74f0a7bcd6650b66`
- Delivery `8cceb6c78d6748abfff33b2e86893dbe39f992f58ad2993c884026c3d12800dd`
- Pilot 01 closure `83352ea68f40d4d6e148fd27a91bd0476b7119c02da7e7e7cc326da87fe528f5`

Carry forward the pilot's exact target, single-use permits, boot-only
scope, B-only read-only service admission and seal, OLED off, W3U1-32,
180 s CPU load, four real battery observations and bounded HTTP and SSH
conditions including the 170 s comparison interval. Retain its independent
review and qualification requirements, new exact one-operation grant,
foreground preapproval health and fresh preflight with LOW and 0 through
45 degrees C, 780 s service cutoff, absolute guardian limits, 680 s
original-A reserve and same-owner attended physical recovery through
seven-read rooted health. Never reuse a session, series, old grant or
consumed candidate. The previous pilot remains closed.

The only injected fault is withholding one fresh completed-measurement
reply from the existing private read-only observer to the guardian.
Use a single-use anonymous shared flag, armed only after complete service,
sealed B release, four samples, 180 health checks, an error-free CPU
trace through the final sample and worker join, and verified watchdog
disarm. The coordinator may wait less than 1,800 ms for the commitment
within the existing limits. Neither the guardian nor its absolute timer
waits on this flag. Retain the 1,000 ms reply deadline, 90,000 ms stale
threshold and existing normal return signal. No live sensor, protection,
watchdog, storage or network failure may be induced. No new switch,
measurement, panel, partition, clock, remote command or persistent effect.

Only the exact authenticated final L1 and DONE on this image can establish
the committed omission with normal evidence checks. Download observation
and original-A transfer plus health are independent. Do not infer the
precise physical return cause, reset latency or hands-off recovery from
these records. Even missing evidence must lead to the original bounded
return attempt. Unknown transfers never repeat. This grants no unattended
operation and no second experiment.

### One FYG8 RAM soak

Only for FYG8 `soak12h-20261217-1`, after healthy LINK_02 closure, specialize
continuous attendance and the review hold rule as follows. Permit one reviewed BOOT
for 46,500 s including original-A recovery. Review blockers for this operation
are confined to denylisted or permanently damaging effects and states where
both automatic return and later physical Download plus original BOOT recovery
are unavailable. Keep the one-shot watchdog, independent guardian and
journal-bound original owner. On stop or completion request Download, restore
original BOOT once and verify all seven Android health captures. If automatic
return fails, park for that owner's physical recovery. Never replay an
uncertain transfer. Absence defers hand recovery.

### One attended FYG8 V2 LINK-02 failure diagnostic

Only the separately registered LINK-02 study `link-20261217-2` on the
operator's SM-S906N/g0q/S906NKSS7FYG8 is eligible. Require the consumed,
healthy LISTENER_01 original-A closure
`a9176c62ca00ecfffb9d194a2b7a9b4b4a82a16297ca5a730e48b63a07fe1e3b`.
[Station release listener](#one-attended-fyg8-v2-station-release-listener)
supplies the predecessor closure only. Its initial inventory-reread
exception (rev-158 lines 3762–3763) grants no inventory-reread authority
to LINK-02.

Inherit the service identity comparison, USB1 service and applicable STA1
route and station conditions except for this predecessor, separate
registration and the express changes below. No preceding grant,
registration, candidate or operation is reusable. Require a separate
reviewed registration and target enrollment before admission.

Override the identical executable and RAM delta limits of the
[service identity comparison](#one-attended-fyg8-v2-service-identity-comparison)
(rev-158 lines 3904–3905) only for the owner changes below. Override
that section's device-behavior restriction (rev-158 line 3922) solely
for the 90 s pre-authentication deadline change and this terminal
diagnostic. All other service-path requirements remain unchanged.
Rebuild LINK_01 exactly first. Renew only the same eleven RAM identity
and credential members. These are identity/binding, wifi.key, identity/client.crt,
identity/server.crt, identity/server.key, and client.crt, server.crt
and server.key under each prefix identity/observe- and identity/cancel-.
Preserve their metadata. Keep the normal service source, transport,
kernel, DTB, modules, firmware, scripts, guardian, watchdog, protected B,
LAN and original-A recovery unchanged.

Only the pre-authentication deadline in w12_session and loop limit in
accept_peer change from 120 to 90 seconds BOOTTIME. Keep the 32 s floor,
under-60 s start, 105 s admission checks, recovery readiness, mx_begin,
gadget, physical gates, one conditional COM_USB attempt, 32-command
limit, no retry and the 1,000 ms tick guard. Require the identical
waiting prefix through 89,000 ms for the same inputs while waiting.
Keep all post-accept 120 s bounds, the signed 832-byte route, mutual
TLS, 28-stage protocol, USB station permission, readiness, workload
permission, 140 s readiness limit and all service limits on that path.

Only after recovery_platform_ready succeeds and mx_begin returns,
and only before the transport socket pair and fork, take the failure
branch on nonzero usb() or exactly −1 from accept_peer("usb0").
Save the error returned by usb() immediately. No rc-only selection.
Timeout and a rejected wrong-peer accept both return −1 before TLS and
authentication. Exclude rc 10, every pre-MX failure and every nonnegative
return from accept_peer, including later pair, close, fork, transport,
station and ACK failures.
Take one RAM snapshot of original rc, USB error or zero, BOOTTIME,
MX start, adapter status, have_last, gate, route-write count, dispatch
time, write status, echo and last UDC state. Zero UDC means unsampled. No further
I2C, route, controller or USB operation.

Only for this terminal branch, override the following conditions.

- [Service identity comparison](#one-attended-fyg8-v2-service-identity-comparison)
  forbids radio before USB permission (rev-158 line 3922). Permit one
  post-failure station attempt solely for this datagram.
- [USB-first service](#one-attended-fyg8-v2-usb-first-service) requires
  prior observation permission, signed phases and readiness exchange
  (rev-158 lines 3952–3956). Omit these only on this terminal path.
- [STA1](#one-attended-fyg8-v2-usb-first-station-diagnosis) forbids
  Wi-Fi fallback before USB (rev-158 line 4003) and requires the prior
  USB proof and station permit (rev-158 lines 4003–4006). Permit this
  one terminal attempt without them. Replace STA1's numeric signed
  stages before acknowledgement (rev-158 line 4009) solely here with
  fixed local fd 7 acknowledgements, in order, without signing or USB.
  Keep every signed-stage and permission requirement on the service path.

No rejoin, authorization, watchdog arm, installed-media access, service,
new workload, reconnection, second station attempt or replay.

Skip station setup at or after BOOTTIME 115,000 ms. In the private
mount tree use the same RAM firmware via /network/fw, never the private
alias for kernel firmware lookup. Load only rfkill, cfg80211, brcmutil,
brcmfmac, brcmfmac-wcc, g0q_wlan_gate and phy-qcom-qmp-pcie, in order.
Keep STA1's authenticated station, supplicant, physical link, AP
association and recheck, one-shot DHCP, minimum 825 s lease, address,
on-link gateway and echo checks. Keep network/station and network/lease
byte-identical. Acknowledge their ordered events locally on private
fd 7, without USB or signing.

Only after all checks pass allow at most one nonblocking, on-link,
183-byte S22APTQ1 verb-5 datagram via wlan0 to the same fixed host on
UDP 48480. Use the existing /wifi.key HMAC-SHA256 over the 91-byte
header and 60-byte body, unique /identity/binding, fresh nonce and
guest boot UUID. Require both unique members bound to the exact task
and sealed image. The body is SHA256("FYG8-LINK02-DIAG-1") and the
28-byte network-order snapshot specified in the LINK_02 H0 report.
Use a 64-bit snapshot time and 32-bit MX start and dispatch times in
BOOTTIME milliseconds. Reject impossible fields before boot attribution.
Require 32,000 ≤ start ≤ snapshot < 135,000 and reject station-ineligible
snapshots at or after 115,000. Use the same floored BOOTTIME milliseconds
for MX and snapshot times. Each eligible tick follows a 200 ms poll
timeout. A sampled UDC requires start + 200 ≤ min(snapshot, 89,000).
Dwell starts no earlier than the first eligible tick. Outcomes requiring
the 3,000 ms dwell need two ticks (start + 400 ≤ 89,000) and a snapshot
at or after start + 3,200. A write requires start + 3,200 ≤ dispatch ≤ snapshot and
dispatch < 90,000. Without a write require zero dispatch. After a
write, any last UDC other than NOT_ATTACHED requires dispatch + 200
≤ min(snapshot, 89,000). The 89,000 limit governs tick entry. Allow
a later dispatch within its own deadline. Impose no tick alignment.
DIAG_WRITE_NO_ACCEPT denotes a write attempt without peer acceptance.
Report last sampled UDC and write disposition separately. Neither proves
continuous nonattachment.
No fd 7 send report, reply, retry, command or readiness effect.

Create the diagnostic child with CLONE_NEWPID as private PID namespace
init and run the station in its own process group.
End polling and sending by 132,500 ms. SIGKILL the group and namespace
init, reap including detached supplicant descendants, and clear wlan0
IFF_UP. Bound station reap to 133,750 ms and interface cleanup including
reap to 134,750 ms. Finish strictly before 135,000 ms. Preserve the
original failure rc on every outcome. Check both kill results, namespace
reap, interface-child creation, exit status, IFF_UP readback, any timeout
kill and reap, and completion time. Retain any failed or unproved cleanup
as a fault flag in the parent and VM qualification. Never wait longer
for proof or send another packet. The datagram cannot certify teardown.

This is a bounded terminal observation that may defer readiness EOF
until strictly before BOOTTIME 135 s. PID 1 requests Download immediately
on the resulting failure. Neither the result nor its availability may
extend the host recovery window, guardian deadlines or Android reserve.

Only this pre-EOF guest interval is excepted from any earlier guest
failure return implied by the following clauses. Preserve their host
obligations in full.

- [Common F1 Invariants](#common-f1-invariants) require rollback without
  waiting (rev-158 lines 1738–1739). No host wait or deferred physical
  recovery is added.
- [Attended pilot](#one-attended-fyg8-v2-pilot) forbids delaying original A
  for an incomplete experiment (rev-158 lines 3688–3689). Keep the
  original owner's standard bounded return attempt.
- [USB-first service](#one-attended-fyg8-v2-usb-first-service) makes
  recovery independent of station, LAN, observer and classification
  (rev-158 lines 3967–3968). Never condition return on a station outcome.
- [Observed service](#one-attended-fyg8-v2-observed-service) forbids
  gating return on diagnostic availability and preserves the independent
  fallback (rev-158 lines 4078–4079). Do not wait for a packet.

Override the [service identity comparison](#one-attended-fyg8-v2-service-identity-comparison)
host observe-only restriction (rev-158 line 3918) only to allow one
separate passive receiver for this datagram.
Bind the approved LAN interface and host address on UDP 48480 outside
the worker. Observe from launch until the earliest of launch +240 s,
grant deadline −680 s and closed.json. Do not modify the worker,
its 120 s USB window, UDP 48479 or immediate automatic recovery.
The M4 recovery observation cap remains grant deadline −680 s.
Preserve at most 64 private raw captures of ≤184 bytes each before parsing.
Set capture_saturated at 64. Limit every distinct-boot conclusion to the
retained valid records. Retain all captured bytes. Validate the
on-link source, window, exact snapshot and frame, purpose, HMAC, task
and sealed image. Require fresh /wifi.key and /identity/binding for
this single operation and a nonzero guest boot UUID. Absent an independent
boot witness, accept the first valid snapshot and record its boot UUID
as guest-asserted. Keep checking all captures. Ignore same-boot duplicates.
Two or more distinct valid boot UUIDs make the result
DIAG_AMBIGUOUS_MULTIBOOT. Keep the first snapshot and all raw evidence.
If an independent boot witness exists, require a matching UUID, label
the accepted boot corroborated and reject mismatches. Invalid records
never create ambiguity. The result is evidence only.
Apply STA1 privacy limits. No public SSID, hardware or network addresses,
nonces, keys or packet contents. Separate local send, receipt,
authenticated USB, recovery and health. Absence proves no stage.
No result may authorize an action or delay recovery.

Require inherited independent review, matching dual builds, entry,
placement, parser, seven-field USB identity and both capture controls,
service and interruption qualification and ARM64 failure and timeout
evidence. Require fresh seven-read D0 within 300 seconds on the same
host boot, LOW, 0 through 45 C, the same USB path without replug,
revalidated LAN and preflight, verified original A and usable physical
Download. Require a fresh exact 2,100-second one-operation attended
approval and attendance through fresh Download identity, the original
owner's single original BOOT restore and seven final Android health
checks. No induced handset fault, substitution, unattended authority or
replay after consumption or uncertainty. The scope ends with this
operation and its recovery obligations.

### One attended FYG8 V2 station release listener

Only the [registered listener comparison](../../workspace/public/src/device-action/bindings/s22plus_v2_listener_catalog.json)
on SM-S906N/g0q/S906NKSS7FYG8 inherits the
[mount comparison](#one-attended-fyg8-v2-station-mount-isolation),
[station inventory conditions](#one-attended-fyg8-v2-station-inventory-reread),
[ready pair](#one-attended-fyg8-v2-ready-socket-pair) and
[STA1 conditions](#one-attended-fyg8-v2-usb-first-station-diagnosis).
Require the consumed, healthy mountns-02 closure
`c97073d093aac3fdbf5a8c439d8b53ed4131169cd6e3a7e8bb68e958e2fc8daa`.
Require a new registered task, AP and review. Only init and the five
renewed credential and binding members may differ in the RAM archive.

After the existing mount isolation and before USB setup the observation
child may add only one AF_UNIX SOCK_SEQPACKET | SOCK_CLOEXEC socket,
bind it at `/control/session-release` and listen with backlog one.
On error exit immediately through the existing parent return path.
Retain the listener in the observer until exit. No client, accept,
listener I/O, release message, unlink, retry or change to the inert
ready pair, PID 1 or the guardian's separate `/control/return`.
Keep the same kernel, DTB, USB identity, transport, timings, single
conditional route, authorization before radio and `/network/fw` source.

Explicitly retain the single matched initial inventory reread under all
previous conditions and the original return deadline. Require the same
fresh Download identity, same-owner fallback, single original BOOT
restoration and seven final checks. Never retry a transfer. Require
current foreground D0 within 300 seconds, LOW, 0–45 C, the same USB
and LAN paths and a new 2,100-second attended approval for one operation
with physical Download available through original Android return and
health. No induced failure, parallel radio, service, replay or unattended
operation.

### One attended FYG8 V2 station mount isolation

Only the [registered mount comparison](../../workspace/public/src/device-action/bindings/s22plus_v2_mountns_catalog.json)
on SM-S906N/g0q/S906NKSS7FYG8 inherits the
[inventory reread conditions](#one-attended-fyg8-v2-station-inventory-reread),
[ready pair conditions](#one-attended-fyg8-v2-ready-socket-pair)
and [STA1 conditions](#one-attended-fyg8-v2-usb-first-station-diagnosis).
The sole predecessor is the healthy, consumed inventory study
`4ceb0712dae0da65c0b49c7859ab6cb20b54710ef4cc9081ace9539298ff5b5e`.
Use a new task, review, registration and AP. Preserve archive layout,
kernel, DTB, transport and USB identity. Renew the five per-run binding
and credential members. Only init may additionally differ. After closing
the opposite ready descriptor, the observation child alone adds
CLONE_NEWNS and MS_REC | MS_PRIVATE on the root at observe entry.
On either error return immediately to the unchanged parent recovery.
Descendants inherit the child's mount namespace. After USB authorization
only, give the kernel firmware loader the original RAM directory
`/network/fw` backing the private `/run/net/fw` bind. This is the sole
pathname adjustment. Preserve the firmware bytes, module paths, private
read-only bind and load order. No change to the initial namespace.
Keep the ready pair inert, the guardian, conditional single USB route,
all absolute time limits and USB authorization before radio unchanged.

This registration explicitly includes only the same single matched
initial inventory reread within the existing automatic return window.
Retain all its evidence and identity conditions, original deadline,
same-owner fallback, one original BOOT restoration and seven final
checks. No retry of a transfer, induced fault, service, parallel radio,
unattended registration or replay. Require fresh foreground D0 within
300 seconds, LOW, 0–45 C, the same USB and LAN paths and one new exact
2,100-second attended approval with physical Download recovery available
through original Android return and health. A successful return alone
does not prove that the exceptional reread ran.

### One attended FYG8 V2 station inventory reread

Only the [registered reread candidate](../../workspace/public/src/device-action/bindings/s22plus_v2_reread_catalog.json)
on SM-S906N/g0q/S906NKSS7FYG8 may use this comparison. Inherit the
[ready pair conditions](#one-attended-fyg8-v2-ready-socket-pair)
and [STA1 conditions](#one-attended-fyg8-v2-usb-first-station-diagnosis).
Exceptions are limited to the new task and registration, the healthy
ready pair predecessor
`2af0241e457da66a465a7b6cbbd3fc78347de4a70d5086a762971ecf345f0d39`
and the one additional inventory read below. Renew only the five binding
and credential members. Require identical guest executables, USB identity,
kernel, DTB and archive layout. No service, parallel startup, induced
fault, reconnect instruction or unattended authority.

Within the original post-launch automatic Download observation only,
before any snapshot, allow at most one fresh census after a measured
usbfs endpoint departure in the initial inventory. Require a complete
authenticated station trace and packet, matching before/TLS captures,
a departed path from the inventory matching those bus and device
numbers, the durable diagnostic, matching evidence and exclusive
one-use marker. Missing or conflicting evidence cannot authorize the
extra read. A path match is neither proof of physical identity nor
a ticket. Preserve the deadline, generation checks, fresh exact
Download identity, Android reserve, original-owner fallback, single
original BOOT restoration and all seven final checks. Never retry a
transfer. A second initial departure stops automatic observation.

Require reviewed bindings, fresh foreground D0 within 300 seconds,
LOW, 0–45 C, the same USB and LAN paths and a new exact attended
2,100-second one-operation approval with physical Download available
through healthy Android return. Even a run without a departure consumes
the operation and cannot establish that the additional read worked.

### One attended FYG8 V2 ready socket pair

Only the [registered ready-pair study](../../workspace/public/src/device-action/bindings/s22plus_v2_readyfd_catalog.json)
on SM-S906N/g0q/S906NKSS7FYG8 may use this comparison. Inherit all
[STA1 conditions](#one-attended-fyg8-v2-usb-first-station-diagnosis)
including physical checks, recovery, deadlines and no replay. The only
exceptions are the new registration and identity, the predecessor and
the exact init change below. Require the healthy, authenticated station
control closure
`2278bbc385706cf840d8adda13274047bf99edcb4344c9e36b59145efedc9077`.
Its recovery needed the original attended owner after host USB inventory
stopped. It gives no automatic return guarantee or approval.

Preserve its kernel, DTB, transport, station scripts, modules, USB identity,
RAM layout and order. Renew all five RAM binding and credential members.
Only the reviewed init may add one inert close-on-exec Unix sequenced
packet pair after recovery setup and immediately before the observer
fork. Close the opposite ends, hold the parent end through the existing
wait loop and close it before return. Creation failure follows the same
return as failed fork. No send, receive, new wait, service, pre-auth radio,
parallel startup, workload, induced hardware fault or unattended action.
Require independent review, reproducible package, placement, VM and
parser checks. Require matching USB and LAN paths, foreground D0 within
300 seconds, LOW, 0–45 C and a new exact 2,100-second one-operation
attended approval. Require usable physical Download recovery and attendance
through original BOOT restoration and all seven final health checks.
Even a negative consumes this candidate.

### One attended FYG8 V2 station control

Only the [registered control](../../workspace/public/src/device-action/bindings/s22plus_v2_control_catalog.json)
on SM-S906N/g0q/S906NKSS7FYG8 may use this comparison. Inherit all
[STA1 conditions](#one-attended-fyg8-v2-usb-first-station-diagnosis)
including the physical checks, recovery and no-replay rules. The only
exceptions are the registration, new task identity and predecessor.
Require the recovered link NO_PROOF closure
`8969cc98307a853b9202077ac540f71007d7c7b8ee6edc559a34579deb9a7f5a`.
The prior successful STA1 closure
`4af9085009ca05487cd961b351b913818aca3bac6c95999e56344bc91fd8ec76`
is an immutable binary and observation reference only. Neither old
operation nor its approval may be replayed.

Require the exact reference kernel, DTB, init, transport, station
scripts, modules, USB identity and RAM layout. Only the five per-candidate
RAM binding and credential members may change and all must be fresh.
Verify the new package, independent review, dual build, placement, VM
and parser checks. No new USB behavior, pre-authentication radio,
parallel startup, service, workload, induced fault or unattended action.
Require fresh foreground D0 within 300 seconds, LOW, 0–45 C and matching
USB and LAN paths. One new exact 2,100-second attended approval covers
one operation with usable physical Download recovery and attendance
through original BOOT restoration and all seven final health checks.
A negative result consumes this control as well.

### One attended FYG8 V2 service identity comparison

Only the [registered link comparison](../../workspace/public/src/device-action/bindings/s22plus_v2_link_catalog.json)
on SM-S906N/g0q/S906NKSS7FYG8 may use this sibling scope. It requires the
healthy USB1 NO_PROOF closure
`efb15add98ba8a2f21ad77ab06e9188bd2141be5039e81fdd41bb4d3740a5c4e`.
That closure certifies original recovery only. This scope inherits all
[USB1 service limits](#one-attended-fyg8-v2-usb-first-service) except
the predecessor and registration. Keep the existing 28-stage protocol,
single conditional USB route, observation and workload permissions,
guardian, watchdog, LAN, protected B, service timing and original A.
Keep identical service executables, kernel, DTB and modules. Only the RAM
identities and credentials change. Use a new exact 2,100-second attended
approval for one operation, fresh D0 within 300 seconds, LOW and 0–45 C,
the same host boot and USB path, physical Download available and attendance
through original BOOT recovery and the seven final health checks.

An exact host USB plan matching the new BOOT's embedded init and the
service pilot is permanent for this comparison. It addresses the serial
mismatch in the consumed USB1 package. Require the full seven-field check
and pinned positive service and negative station capture controls in the
qualification. Do not broaden host identity acceptance. Repeat the existing
independent review, two builds, isolated parser, ARM64 placement, service
and interruption VM checks before admission.

Read-only host diagnostics may observe only the selected port's kernel
state and existing local records. Keep them outside the worker and
independent of every permission, time limit and recovery decision.
USB absence supplies no direct evidence of the guest's UDC state.
No radio before USB permission, change to device behavior, extra controller
access, replug, fault injection, repeated operation or unattended authority.
The scope ends with the one operation and its recovery obligations.

### One attended FYG8 V2 USB-first service

This integration is limited to one new attended operation on the operator's
SM-S906N/g0q/S906NKSS7FYG8. Use the exact healthy STA1 closure
`4af9085009ca05487cd961b351b913818aca3bac6c95999e56344bc91fd8ec76`
with all 27 stages and matching packet as the predecessor. This proves
only early connectivity. The [USB1 registration](../../workspace/public/src/device-action/bindings/s22plus_v2_bridge_catalog.json)
binds a separate service image, private delivery, VM results and review.
Use the [observed service conditions](#one-attended-fyg8-v2-observed-service)
for every other service, apparatus, thermal, time, target, health,
original recovery and no-replay condition. Require fresh seven-read D0
within 300 seconds on this host boot, LOW, 0 through 45 C, the same
USB port and LAN identity, and a fresh exact 2,100-second one-operation
approval with physical Download available and attendance through original
Android health. No V1 session substitution, induced physical fault, second
candidate, write to installed media or unattended dispatch.

Only here, replace the Wi-Fi-first USB permission with the following
sequence. Start the return owner first. Use the [STA1 route conditions](#one-attended-fyg8-v2-usb-first-station-diagnosis)
including the 32 to under 60 second start, hardware gates, single conditional
attempt per boot, command and time limits. Preserve the signed 832-byte
route, physical interface and mutual TLS binding. No retry or reconnect.
For this member only, the signed USB stages replace the earlier optional
W3U1 Wi-Fi diagnostic messages. Retain the W3U1-32 timing marker for the
32-second lower bound. It supplies no proof of message delivery. The new
RAM image also includes the reviewed station and lease script changes.
Before station setup consume one dedicated observation permit on this
host, task, image, boot and TLS exchange. Require the same seven modules,
AP, lease, address and gateway checks, and record each signed phase before
its acknowledgement. Only then send one separately tagged authenticated
Wi-Fi readiness request. Its one durably consumed positive response
authorizes no USB change. Match the signed send digest with the received
packet and require the signed confirmation of the accepted reply on the
same connection before the single existing workload permit. Keep the
330-second host admission deadline and 105-second guest request cutoff.
Never start the installed service before watchdog readiness. Preserve
the 140-second guest readiness check, 32-second watchdog, 780-second
service ceiling, independent guardian and 680-second original-A reserve.

Keep the fixed 180-second observed service, role-separated cancellation
and read-only B seal. Abort admission on station failure or lost proof.
Keep partial records without inferring service completion. Recovery does
not depend on the station, LAN, observer, or result classification.
Require fresh Download identity, the existing owner's single original
BOOT restoration and seven final health checks. This scope expires at
consumption with recovery obligations retained. Review any change in
control, recovery or unattended scope before activation.

### One attended FYG8 V2 USB-first station diagnosis

Only for the operator's SM-S906N/g0q/S906NKSS7FYG8, register the
[STA1 observation](../../workspace/public/src/device-action/bindings/s22plus_v2_early_usb_catalog.json)
as a separate diagnostic after the healthy NO_PROOF closure
`ba8c260ce714f5405284a7144d3eb909ba66b35688236b6a590620c7e417dc96`.
This record does not qualify that predecessor's service or authorize
another service attempt. The Wi-Fi-gated switch, watchdog, service
and unattended profiles retain their requirements.

Use one new exact 2,100-second attended mainline operation with the
same target, lane, original A and original-owner recovery rules as the
[observed operation](#one-attended-fyg8-v2-observed-service). Require
attendance through full original Android recovery, usable physical
Download, connection on the same USB port without replug, fresh seven-read
D0 within 300 seconds on this host boot, LOW, battery 0 through 45 C and
the same preflight conditions. Revalidate the frozen LAN adapter and route.
An approved capability, observation or VM result grants no device
authority. Bind the newly reviewed apparatus, unique keys, AP, delivery,
entry and placement checks, identical dual builds, isolated parser and
station VM evidence. No session, series or automatic substitution.

Use the retained kernel and DTB, RAM-only PID 1 and independent return
owner. Only this separate diagnostic may reuse the pre-authentication
USB-first path of the [routed backup](S22PLUS_MAINLINE_RAM_BACKUP_V1.md#single-routed-successor)
without the storage or export path. After arming recovery, begin NCM
setup between guest seconds 32 and 60. Preserve that exact adapter
identity, physical gates, single conditional COM_USB attempt per boot,
32-command limit, 120-second bound, no retry and signed 832-byte
report. No fallback to Wi-Fi before USB. Require the bound NCM endpoint,
mutual TLS 1.3, fresh challenges, exact certificate pins and accepted
route report before the host durably consumes the one station permit for
this task and boot. Only then may this boot begin station setup. No
repeat permit, reconnect, later boot admission or remote shell.

Record numeric, signed USB stages before acknowledging them. Use only
the existing seven radio modules in order, firmware and authenticated
station, link, association, one-shot DHCP, lease, address and gateway
checks. Keep the minimum 825-second lease. Send at most one new
purpose-bound authenticated datagram to the fixed on-link host over
wlan0. The listener never replies. A local send and matching packet
receipt are separate observations. Preserve incomplete evidence without
inferring later stages. No SSID, hardware addresses, secrets or packet
contents in public reports. No installed media, UFS, hardware watchdog,
panel operations, SSH, HTTP, CPU load or fault injection on the handset.

On exit, error or the 150-second guest limit PID 1 requests Download.
The independent guardian retains its first freshness check from 165 s
and its existing 820-second fallback. Physical recovery can be needed
even before the guardian starts. Stop accepting observation events at 240 s
from the candidate launch and preserve the original 680-second return
reserve. Keep the original single automatic Download observation and
verified original-A recovery path regardless of evidence. Require fresh
Download identity, exactly one original BOOT restore, final seven-read
health and no replay after consumption or uncertainty. This scope ends
with the one operation and its recovery obligations.

### One attended FYG8 V2 observed service

The closed, disarmed LAN180 run with closure digest
`2dcebb12991b91789964d6afb648b4bdb5a0c013611bfa1f7c82d82f42d91020`
is the only predecessor. The [SVO1 registration](../../workspace/public/src/device-action/bindings/s22plus_v2_observed_catalog.json)
binds a separate FYG8 SM-S906N/g0q/S906NKSS7FYG8 attended capability.
Inherit the [registered LAN conditions](#registered-fyg8-v2-attended-lan-diagnostics)
for admission, fresh seven-read D0, LOW, temperature, fixed host route,
protected B service, expiry, ownership, recovery, original-A health and
no replay. Require independent review of this exact new apparatus,
two identical packages, entry and placement checks, isolated parser, VM
service qualification, live binding and a fresh exact 2,100-second
one-operation attended approval. Require physical Download availability
and attendance through original Android health. Never use a session grant.

The following changes apply only to this registered member. Permit the
specified RAM-only init, transport and host observer changes in place of
identical pilot executables. Keep the original service binary, B validation,
deep mode, display-off, CPU 0–3, thermal and battery rules, 5-second
control steps, 32-second watchdog, guardian, 780-second service limit and
680-second return reserve. Keep the 180-second comparison, 1 MiB single
GET schedule, 2-second deadline and five existing SSH checks unless
stopped early. No additional query to the LAN or change on installed B.

Permit two single-use mutually authenticated USB connections on this
owner's exact NCM path. Bind each to separate new credentials, role and
the same admitted boot. One delivers at most 1,200 numeric 224-byte
frames, normally at 1 Hz plus up to four events per ten seconds.
Permit only the fixed service's local TCP counters for the expected
IPv4 peer and UID 33 on port 8080, connection correlation, wlan0 link
and counter observations, copies of existing temperature and battery
measurements, and counts of kernel errors and cursor overruns. Keep
private evidence bounded. No raw kernel text, packet content or keys
in reports. No watchdog permissions, writes or recovery commands from
the observer. Unavailable samples confer no evidence of success.

After a post-send HTTP timeout on the verified workload, stop new requests
and allow at most one authenticated work cancellation on the second
connection. No retry, extra watchdog ping, power action or deadline
extension. The one service coordinator may accept it only from that
channel while the original actor is active, after a valid first battery
read, with no sample pending and before the actor summary. Start no
further battery samples after cancellation is accepted. The actor
stops CPU work and joins workers. Keep the same orderly shutdown,
read-only B seal and checked watchdog disablement. A distinct early
record and HALT acknowledgement prove a partial result only. Silence,
an incomplete or rejected cancellation or a host send alone never prove
shutdown. Diagnostic availability cannot delay or gate the original
return. Preserve the independent fallback. Revisit this scope before
any different apparatus, owner, effect or expansion. This entry ends
with consumption of the single operation and its recovery obligations.

### Registered FYG8 V2 attended LAN diagnostics

Only SM-S906N/g0q/S906NKSS7FYG8 and the fixed 180-second pilot family
are eligible. An entry in the [reviewed catalog](../../workspace/public/src/device-action/bindings/s22plus_v2_attended_catalog.json)
identifies an AP and delivery. It never grants operation authority.
The first predecessor is the closed, disarmed completion-loss study with
SHA-256 `87fb32a4e3790975a3ca0bcdfceac8a223ff9ea7313545732d8410b3d970e624`.
Require a linear sequence of exact previous owners, healthy original Android
closures, disarmed authenticated results and non-reused digests. Refuse
gaps, alternate parents, duplicate entries, unregistered schemas and any
automatic, series or goal substitution. Preserve all earlier receipts.

Only append new entries after the previous owner has closed and all earlier
dispatches and foreground checks have settled. Rebind the full catalog
digest in the fixed owner and worker reviews before activation. Preserve the
original reviewed catalog, code and bindings while a prepared, active,
stopped or uncertain owner needs them. No recovery may depend on private
candidate packages, keys or LAN availability. Keep the public reviewed
registration, task, original A and current recovery evidence available.
A worker restart or new entry cannot change an existing task's identity.

Carry forward the [attended pilot](#one-attended-fyg8-v2-pilot) limits,
source review and original-A recovery requirements. Use the identical
no-omission pilot init, kernel, DTB, modules, service and RAM disk members
except the five freshly generated identity and authentication members.
Require each candidate's own qualification, two identical packages,
member-bound entry and placement tests, isolated parser and TLS checks,
and service VM success including the independent LAN interruption in a
private namespace. Recheck the exact AP, delivery and qualification at
admission. New apparatus, fault injection or wider effects require a new
independent review. A changed comparison outside this scope is not data.

Each owner requires a new, returned exact 2,100-second one-operation
attended grant, physical Download availability and continuous attendance
through full original BOOT return and seven-read rooted Android health.
The foreground check must be fresh within 300 seconds of the same host
boot. Require LOW and battery temperature from 0 through 45 degrees C
at readiness and preflight. Re-measure a re-enumerated host LAN index only
during fresh preparation after matching prior adapter, hardware address,
host prefix and direct local route. Seal that plan and verify it at
readiness and preflight. Never silently retarget a sealed plan.

Retain the single switch and experiment permits, W3U1-32, 32-second
watchdog, independent guardian, normal D, OLED off, B-only read-only
service and seal, CPU 0–3 for 180 seconds, four battery observations,
170-second central LAN interval, 780-second service limit and 680-second
return reserve. Keep the original SSH and single-stream 1 MiB GET schedule,
two-second whole-request bound, existing workload cutoff and request cap.
Permit bounded failure timing and byte counts only. No added probe, retry,
payload retention, post-deadline success, or notification to a watchdog
from these diagnostics. USB control and LAN results are independent.
Missing measurements never delay original-A recovery. No replay or
unattended authority follows.

For new fixed read-only S22+ foreground checks only, use an exclusive
child entry or no-start claim and a separate post-lease settlement receipt.
Require the exact task, slot, host epoch, process and command. A parent
exit record alone cannot settle a v2 check. A prior boot may establish
only historical settlement. A live or ambiguous check blocks launch.
A settled failed read permits only a new authorized read. Preserve legacy
attempts. Never infer health from exit, clear an effect owner or replay a
control. This interlock is scoped to concurrent or uncertain D0 readers.
It retires per attempt on exact settlement or original healthy closure and
requires review on another change of owner or dispatch API.
