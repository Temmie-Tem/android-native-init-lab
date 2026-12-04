# Goal: S22+ mainline Linux and resident Debian home server

On **2026-10-27**, the operator selected **mainline Linux as the final kernel
direction** for the operator-owned Samsung Galaxy S22+
SM-S906N / g0q / S906NKSS7FYG8. The final product boots directly into a
persistent Debian arm64 home server, with Debian init as **host PID 1 in the
initial PID namespace**, ordinary package-managed services and authenticated
headless access. A resident native supervisor or isolated Debian child is not
the selected product architecture.

**Android is to be retired from the final operating system.** Its present role
is a verified experimental return and management environment. Keep that route
during early mainline qualification, then replace its role with an independently
usable Linux rescue path and demonstrated Download recovery. Returning to
Android after each experiment is not a requirement of final resident operation.
Android retirement does not imply removing the bootloader, hypervisor,
TrustZone, calibration, device-identity or required firmware partitions.

The FYG8 vendor-kernel route remains a retained recovery/comparison resource;
it is no longer the final kernel architecture or the primary development track.
Do not update Samsung firmware, including the proposed One UI 8 / Android 16
route. Firmware stays FYG8 while the Linux kernel and device tree are developed
separately under the applicable target contract.

This goal records product direction and state, **never device authority**.
[AGENTS.md](AGENTS.md) and the [S22+ binding target contract](docs/operations/targets/S22PLUS_FYG8_TARGET_CONTRACT.md)
continue to govern actual effects. This selection changes no active lane,
permanent boundary, source review, grant or recovery owner. A90 and S20+
identities, goals, artifacts and authority remain separate.

## Where things stand (2026-12-03)

RAM Debian boots on the S22+. USB SSH, Wi-Fi gateway traffic and public HTTPS
have passed on RAM-root profiles. The single-mount handset trial ran the
installed Debian init as PID 1 from read-only UFS and restored healthy Android.
The [combined handset run](docs/reports/S22PLUS_INSTALLED_NETWORK_2026-12-02.md) subsequently proved the Wi-Fi gateway and an authenticated LAN SSH session on that same installed root.
The [phase-one report](docs/reports/S22PLUS_MAINLINE_PHASE1_2026-12-02.md)
summarizes the experiments, their VM comparisons, and the attended repeat cycle.
The [ML069 snapshot](docs/archive/roadmaps/GOAL_THROUGH_ML069_MAINLINE_UFS_2026-11-29.md)
preserves the earlier storage milestones.

| Area | Proven on mainline | Evidence |
| --- | --- | --- |
| Boot | uniLoader → mainline Linux + g0q DTB + RAM initramfs (current runs use the 7.2.11 floor kernel); packaged Debian SysVinit as initial PID 1 on the RAM root | [ML021](docs/reports/S22PLUS_MAINLINE_ML021_RUN_2026-11-04.md), [ML022](docs/reports/S22PLUS_MAINLINE_ML022_RUN_2026-11-04.md) |
| Access | USB NCM; fixed unprivileged SSH; rc2 start, nonroot SSH and rc6 stop in one boot (RAM root) | [ML026](docs/reports/S22PLUS_MAINLINE_ML026_RUN_2026-11-05.md), [ML028](docs/reports/S22PLUS_MAINLINE_ML028_RUN_2026-11-05.md) |
| Wi-Fi on RAM Debian | Managed wlan0, WPA2-PSK, DHCP and gateway reply. A separate boot verified public DNS and TLS-authenticated HTTPS over wlan0. | [Internet trial](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#can-the-mainline-station-reach-a-public-https-endpoint) |
| USB without replug | One MAX77705 `COM_USB` write configures the gadget with no cable change. The mechanism, and which kernel component should own the write, are open. | [Route run](docs/reports/S22PLUS_MAINLINE_MAX77705_ROUTE_RUN_2026-11-26.md) |
| Return to Android | PID 1's timer child issues `RESTART2("download")` at guest BOOTTIME 555 s; the owner restores original A and checks health. Route-timer run 5 was the first fully hands-off cycle. | [Run 5](docs/reports/S22PLUS_MAINLINE_MAX77705_ROUTE_TIMER_RUN5_2026-11-27.md), [run 6](docs/reports/S22PLUS_MAINLINE_MAX77705_ROUTE_TIMER_RUN6_2026-11-27.md) |
| UFS link | V13 link startup, Device Present, 60 s witness floor | [ML054](docs/reports/S22PLUS_MAINLINE_ML054_UFS_ROUTE_RUN_2026-11-27.md), [ML056](docs/reports/S22PLUS_MAINLINE_ML056_UFS_BOOT_FLOOR_RUN_2026-11-27.md) |
| UFS raw I/O | Polled UTP reads of capacity, GPT and a test block; one FUA write that persisted across reboot and that stock Android read back; 4 of 4 stability runs | [ML059](docs/reports/S22PLUS_MAINLINE_ML059_UFS_STORAGE_READ_PASS_2026-11-28.md), [ML060–061](docs/reports/S22PLUS_MAINLINE_ML060_ML061_UFS_PERSISTENCE_PASS_2026-11-28.md), [ML062–065](docs/reports/S22PLUS_MAINLINE_ML062_ML065_UFS_STABILITY_PASS_2026-11-28.md) |
| Upstream UFS stack | Upstream `ufshcd`/`ufs-qcom`/QMP PHY take the controller over at HS-G4 ×2 under a deny-by-default write gate; GPT and test block read through the block layer | [ML066](docs/reports/S22PLUS_MAINLINE_ML066_UFS_UPSTREAM_HANDOVER_PASS_2026-11-29.md) |
| native_data filesystem | In-kernel ext4 read-only mount with six root files matching (2 of 2). A read-write mount replayed the journal, left the filesystem clean and wrote marker sequence 1, read back; every write landed inside native_data. | [ML067](docs/reports/S22PLUS_MAINLINE_ML067_UFS_NATIVE_MOUNT_PASS_2026-11-29.md), [ML069](docs/reports/S22PLUS_MAINLINE_ML069_UFS_NATIVE_WRITE_PASS_2026-11-29.md) |

ML056–ML069 are 14 consecutive UFS link completions, and ML059–ML069 are 11
consecutive completed storage stages. Every mainline run closed
`ANDROID_CLOSED_HEALTHY`, and ML062–ML069 needed no physical action, replug
or host recovery step.

**Not yet on mainline:**
- package installation, persistent service configuration and reboot retention
  on the installed mainline root. The December 3 base-v1 handset run verified
  its read-only installed PID 1 and authenticated USB and LAN SSH;
- staying up: every run must end before the BOOTTIME ceiling, and the timer
  forces Download;
- frequency, thermal, battery and charge control. The write gate also keeps
  UFS clock gating and runtime power management off;
- watchdog and stall recovery (the Gunyah watchdog ABI is studied in
  [H0](docs/reports/S22PLUS_MAINLINE_GUNYAH_WATCHDOG_ABI_H0_2026-11-05.md)
  only), and a full Debian shutdown;
- a rescue path independent of Android, and sustained service across Wi-Fi reconnects.

## Milestone status

The milestones are defined in [Milestones toward the final server](#milestones-toward-the-final-server).

| # | Milestone | Status |
| --- | --- | --- |
| 1 | Mainline boot and access | **Done on the RAM root.** Boot, USB and recovery are claimed separately (ML021–ML028); the route write removed the replug. |
| 2 | Power and recoverability | **Open.** Verified early Download after report receipt and the 555 s fallback support bounded trials. The SMP handset reported three cpufreq domains and 17 temperature readings. Watchdog recovery, sustained thermal behavior and charge control remain open. |
| 3 | Protected Debian integration | **Storage half done.** Read-only UFS, journal replay and writes confined to native_data are proven (ML066–ML069). The single-mount successor proved installed Debian PID 1 on the handset. Step 5b also proved same-boot authenticated wireless LAN access to the installed root. |
| 4 | Useful persistent runtime | Installed PID 1 and authenticated USB and LAN SSH passed on the read-only handset root. A handset trial passed USB SSH during a verified WLAN outage and LAN SSH after a second DHCP lease. Debian-managed service restart and durable configuration remain open. |
| 5 | Resident recovery and updates | Open. |
| 6 | Android retirement | Open. |

### Current resident boot work (December 4)

All 13 retained ARM64 QEMU cases passed, including the signed controls.
Installed SysVinit took over the read-only root without the experiment
observer in the normal resident case. The shutdown helper released the
installed mounts when it executed from RAM. A failed service start left two
inodes to clean up. Both findings are reflected in the resident boot design.
The VM used virtio storage and synthetic network services. [QEMU qualification](docs/reports/S22PLUS_RESIDENT_QEMU_QUALIFICATION_2026-12-03.md) · [Resident boot design](docs/operations/S22PLUS_RESIDENT_BOOT_DESIGN_V1.md)

The first attended trial of resident design milestone 2 returned to healthy
original Android with `NO_PROOF`. The design review
narrowed the experiment to three SSH sessions in one boot: baseline LAN,
USB during one verified WLAN outage, then LAN after a second validated DHCP
lease. Installed SysVinit starts a supervisor that waits for verified root
admission before starting the services. The RAM observer loads the modules.

Common contract revision 90 adopted the M2 service owner's private read-only
procfs and the outer supervisor's confinement. The M2 host and guest now
check outage observations, the SSH and cleanup deadlines, missing process
waits and the final association count. Targeted host-key controls
independently failed only USB SSH or only the second LAN SSH. Revision 94
adopted one directed reconnect for M2 and requires a stop on an additional
autonomous association or unreliable monitoring. Fresh QEMU boots preserved
the first LAN and USB receipts and withheld the last LAN slot on either
stop. The first handset run stopped before SSH when the station worker exited.
The next stopped during Download endpoint identification before candidate
transfer. Both closed healthy on original Android. On December 4 the
corrected AP ran under a fresh owner after an empty pre-departure Download
census. The installed supervisor served three authenticated sessions in
order: LAN on the first lease, USB during the verified WLAN outage, and LAN
after the second lease. The final signed sample showed two associations,
complete cleanup and zero completed storage writes. Original Android
returned healthy. The goal reader records six completed topics.
[Handset result and recovery](docs/reports/S22PLUS_M2_SERVICE_RECONNECT_RUN_2026-12-03.md#december-4-handset-pass)
In QEMU the installed service supervisor completed both the
same-address and changed-address DHCP comparisons, with all three SSH slots
verified in each boot. All 15 defined cases have a passing VM comparison
across TAP and Slirp. With finish withheld, the timer reset once at guest
uptime 555.101 s.
[M2 VM results and proof limits](docs/reports/S22PLUS_M2_SERVICE_RECONNECT_H0_2026-12-03.md)

The December 4 M3 handset run passed. With WLAN disabled, the installed Debian answered all three USB SSH
challenges across idle, bounded load and cooldown. The 36 sets covered three cpufreq domains and 17 thermal
zones. The worker used 2.398 CPU seconds and exited before cooldown. The final gate showed zero admitted
writes, and original Android returned with verified fresh rooted health. Seven enrolled topics are complete.
[Handset measurements and recovery](docs/reports/S22PLUS_M3_SHORT_BASELINE_H0_2026-12-04.md#december-4-handset-result)

The first ten-minute candidate stopped before enabling WLAN when the initial CPU readings reached
39.0 °C against the 38.0 °C entry limit. The 45/50 °C successor then demonstrated ten minutes
of installed-root Wi-Fi on the handset. Its signed service result covers eleven wireless
and three independent USB SSH replies over 600.012 seconds, with zero admitted storage writes.
The hottest CPU reading during the wireless measurement interval was 41.7 °C.

The host stopped before sending early return because the in-memory SSH slot and station event
rows differed in representation from their persisted JSON arrays. The original owner observed
a new Download generation at N+861.431 s, restored original A once and verified fresh rooted
Android at grant+948.475 s. The terminal retains NO_PROOF for the complete operation and the
original goal reader stopped at that closure. Both ten-minute grants are consumed. The corrected host
collector now returns JSON arrays for both slot and event rows. Offline reconstruction from the
retained handset captures passes the production pre-send intent check and still rejects the
missing transmission. [Host verification](docs/reports/S22PLUS_TEN_MINUTE_WIFI_H0_2026-12-04.md#host-verification-of-the-return-intent)
[Handset results and recovery](docs/reports/S22PLUS_TEN_MINUTE_WIFI_H0_2026-12-04.md#handset-result-with-the-4550-cpu-thresholds)

The [early-return handset trial](docs/reports/S22PLUS_TEN_MINUTE_WIFI_H0_2026-12-04.md#handset-verification-of-early-return)
completed the eighth enrolled topic. It recorded eleven wireless and three USB SSH replies,
then sent the bound command and authenticated the same-boot acknowledgment. A new Download
generation accepted the original A once, and fresh rooted Android health passed. The
ten-minute terminal is PASS_INSTALLED_WIFI_TEN_MINUTES. Resident operation remains open.

### Remaining checks for a resident server (December 4)

The next proposed handset result is a Debian service reading back its own state
after a clean reboot on mainline. The earlier [P462](docs/reports/S22PLUS_DEBIAN_PACKAGE_P462_RUN_2026-10-27.md)
proved installation and retention of an embedded package with dpkg on the vendor kernel.
[P463](docs/reports/S22PLUS_DEBIAN_APT_P463_RUN_2026-10-27.md) stopped in host network setup
before it obtained package evidence. Its parser fix passed host tests. Mainline
[ML069](docs/reports/S22PLUS_MAINLINE_ML069_UFS_NATIVE_WRITE_PASS_2026-11-29.md) proved a bounded
kernel-stage ext4 write. These results supply comparison cases for the following proposals.

| Order | Handset question | Evidence to collect |
| --- | --- | --- |
| 1 | Can installed Debian retain a service-owned file and stop cleanly? | Verify a restorable copy of the affected native_data first. Write one fresh value in the designated service directory, sync the file and parent, stop the service and release the root from RAM. On the next boot read the same digest from the same root, record a new boot ID, check ext4 before any new write, and show no intervening image transfer. |
| 2 | Does the package lifecycle survive reboot? | Choose one initially absent, version-pinned arm64 package. Install and run it on boot A. On B verify its dpkg state, version and function before removing it. On C verify the executable is absent, the package is no longer installed, dpkg audit is clean and a separate service data file is intact. A package with a declared conffile can also demonstrate remove and purge semantics. |
| 3 | Can APT acquire packages over the server's intended network? | Start with retained package bytes or a signed local test repository for step 2. Separately check address, route, DNS, clock, TLS, signed repository metadata and package verification. Install and run the specified version from the authenticated repository. |
| 4 | Does a useful service return on its own? | Boot without the development host's permit. Verify persistent SSH host identity, automatic startup of one configured Debian service, an application response carrying the retained state, and recovery after client disconnect, service restart and WLAN lease renewal. |
| 5 | Can the phone run continuously on its intended power supply? | Increase observed uptime in stages. Record idle/load temperatures, battery and charge behavior, network outages and reconnects, service availability, log growth and remaining storage. Compare uptime against the planned interval and record any restart. |
| 6 | Can an operator recover from a failed boot or update? | Qualify a separately versioned rescue independent of the normal root, watchdog behavior, boot-loop containment, and rollback to a known-good kernel, DTB, modules and root data. Model interrupted writes and updates on disposable copies first. Test rescue on the handset before selecting a resident boot default or retiring Android. |

The [resident design](docs/operations/S22PLUS_RESIDENT_BOOT_DESIGN_V1.md#7-milestones-25)
places the narrow service write in M4. The original Android boot image restores the
boot path. Restoring Debian files requires a separate data copy. Package tests and
rescue qualification can be prepared in parallel on a disposable VM root. These are
planning items and carry no physical grant.

The [offline APT trial](docs/reports/S22PLUS_RESIDENT_APT_RETENTION_QEMU_2026-12-04.md)
passed on arm64 with one local tree package, two real QEMU reboots, retained
installation and retained removal. The operator selected a separate
[read-only native_data backup proposal](docs/plans/S22PLUS_NATIVE_DATA_READONLY_BACKUP_PROPOSAL_2026-12-04.md)
before M4. The model backup and restored boot passed. The handset data copy,
M4 candidate and physical approval are pending.

The operator then selected a [dedicated read-only RAM backup boot design](docs/plans/S22PLUS_NATIVE_DATA_BACKUP_RAM_BOOT_DESIGN_2026-12-04.md).
The ARM64 model streamed the 507,062 allocated blocks twice and booted the restored
copy. The FYG8 stock block-device claim alone does not exclude ordinary writers.
The [calibrated FYG8 backup candidate](docs/reports/S22PLUS_CALIBRATED_USB_BACKUP_H0_2026-12-05.md)
qualifies one read-only BOOT image and a separate attended owner. Full-size
model restore and calibrated USB NCM model transfer and interruption passed.
The approved handset run closed `ANDROID_CLOSED_HEALTHY / NO_PROOF`.
All 116 USB samples found the target path absent in the 120-second admission
window. No calibration, capture permit or backup followed. A later Download
generation admitted the sole original Android BOOT transfer, and all seven
current rooted health captures passed on a changed Android boot. The candidate
is consumed. The service-persistence experiment still awaits a verified handset
backup. [Physical run](docs/reports/S22PLUS_CALIBRATED_USB_BACKUP_H0_2026-12-05.md#first-attended-handset-run)

The [wired SSH comparison and routed backup successor](docs/reports/S22PLUS_BACKUP_USB_ROUTE_COMPARISON_2026-12-05.md)
reuse the successful NCM setup and gated MAX77705 route selection. The new
candidate sends signed switch observations before calibration. Its positive
USB-NCM model, interrupted capture, two-pass restore and independent review
passed. The routed handset run subsequently proved NCM enumeration and the
signed OPEN-to-USB switch transition. RAM calibration timed out before a UFS
permit; no handset backup exists. The original Android BOOT and fresh health
were verified. Both candidate grants are consumed. See the [physical result](docs/reports/S22PLUS_BACKUP_USB_ROUTE_COMPARISON_2026-12-05.md#attended-routed-result).

The [RAM sample progress successor](docs/reports/S22PLUS_BACKUP_RAM_SAMPLE_PROGRESS_2026-12-05.md)
qualifies host-side per-sample byte counts, local ACK send timings and rate
frame progress. QEMU distinguished partial first and second samples from a
partial rate response. The previous timeout has no retrospective byte count.
The [physical run](docs/reports/S22PLUS_BACKUP_RAM_SAMPLE_PROGRESS_2026-12-05.md#attended-handset-result)
completed both samples and ACKs and returned 24,472,887 B/s. The host stopped
125.094 s after the permit intent with no allocated staging blocks or signed
backup completion. Original Android returned healthy. This AP and grant are
consumed. The handset's media-admission stage and a restorable copy remain open.

The [attended UFS preparation run](docs/reports/S22PLUS_BACKUP_UFS_PREPARATION_2026-12-05.md#attended-handset-result)
confirmed GO receipt at boot +8.001 s and UFS worker success at +60.164 s.
The userspace partition receipt still returned ENODEV at +300.042 s, before
the 315 s host window expired. No backup was captured. The original owner
restored Android BOOT once and verified fresh rooted health. The precise
receipt condition remains unobserved. The operator selected a file-level
backup from read-only installed Debian using the proven installed UFS stack.

The [USB SSH file backup](docs/reports/S22PLUS_DEBIAN_FILE_BACKUP_2026-12-05.md)
transferred the model's files to the host, restored them to a fresh ext4 and
booted installed Debian PID 1 from that disk. The 9,081 restored members and
the independent re-export matched. The attended handset run verified the
signed USB route but ended before a read permit or SSH archive. The returned
Download USB node already existed about 98 seconds before the host recorded
its timeout. The original owner restored Android BOOT once and verified
fresh rooted health. The candidate is consumed. A restorable handset copy
and the later service-file write remain pending.

### Next attended unit

In consultation with Claude Opus 5.5, the selected next unit is the
[USB file-backup calibration follow-up](docs/reports/S22PLUS_DEBIAN_FILE_BACKUP_2026-12-05.md#calibration-follow-up).
The signed physical route was negotiated at 480 Mb/s. The original receiver
passed in QEMU, and a delayed ACK reproduced an early return before the
read permit. Revision 108 adds bounded host evidence and a calibration-only
cutoff for one fresh candidate. The physical cause and the handset archive
remain open. After an authenticated capture, verify the PC copy in QEMU,
then run the two-boot service-file check. Package persistence, host-independent
service startup, sustained power/thermal/network operation and independent
rescue remain on the resident roadmap.

## Operator roadmap

The operator's 2026-11-27 roadmap, steps 1 to 4, is done:

| Step | Content | Runs | Outcome |
| --- | --- | --- | --- |
| 1 | Shorter wait | ML055, ML056 | 60 s witness floor; session 424 s → 202 s |
| 2 | UFS read/write and persistence | ML057–ML061 | First raw reads; one FUA write persisted and Android read it |
| 3 | Stability | ML062–ML065 | 4 of 4 healthy, pattern present each time |
| 4 | Upstream driver handover | ML066–ML069 | 4b handover (report V18), 4c read-only mount (V19), 4d writable mount (V20) |

The step 4 design, gate and contract text are in
[the UFS route policy](docs/operations/S22PLUS_MAINLINE_UFS_ROUTE_V1.md) and the
[4b](docs/reports/S22PLUS_MAINLINE_UFS_UPSTREAM_4B_H0_2026-11-28.md),
[4c](docs/reports/S22PLUS_MAINLINE_UFS_NATIVE_MOUNT_4C_H0_2026-11-29.md) and
[4d](docs/reports/S22PLUS_MAINLINE_UFS_NATIVE_WRITE_4D_H0_2026-11-29.md) H0 reports.

**Step 5 (selected 2026-11-29): boot the native_data Debian on mainline.**
The operator confirmed 5a followed by 5b on December 1. [The first 5a ARM64 VM and handset census build](docs/reports/S22PLUS_MAINLINE_DEBIAN_ROOT_5A_H0_2026-12-01.md) establish a read-only comparison and installed PID 1 witness. The [December 2 handset census](docs/reports/S22PLUS_MAINLINE_DEBIAN_ROOT_CENSUS_V21_RUN_2026-12-02.md) matched all 8,175 archived boot inputs and restored original Android. It counted three changed non-boot rows and 69 unlisted names (VM 63). The [V22 path comparison](docs/reports/S22PLUS_MAINLINE_ROOT_DELTA_V22_H0_2026-12-02.md) locates the differences in VM fixtures, including a startup-directory change with identical V21 counts. The [V22 handset result](docs/reports/S22PLUS_MAINLINE_ROOT_DELTA_V22_RUN_2026-12-02.md) located the three changed rows and accounted for all six additional name fingerprints; original Android returned healthy.
- **5a. Root switch.** On December 2 the operator selected a read-only first handoff with minimal RAM startup configuration, the installed UFS init as PID 1, and timed original-Android return. Persistent startup writes belong to a later scope. The [read-only installed PID 1 pilot](docs/reports/S22PLUS_MAINLINE_READONLY_PID1_HANDOFF_H0_2026-12-02.md) now has a qualified boot-only AP and an authenticated two-record VM return. The [single-operation physical profile](docs/operations/S22PLUS_MAINLINE_RO_PID1_V1.md) binds the reviewed AP to immediate original-A return after both reports. The [first handset handoff](docs/reports/S22PLUS_MAINLINE_READONLY_PID1_RUN_2026-12-02.md) passed the UFS census, returned EBUSY without installed-PID-1 proof, and closed healthy on original Android in 166.12 seconds. Four VM comparisons isolated a pending exclusive block claim as a timing-dependent explanation. The [single-mount successor](docs/reports/S22PLUS_MAINLINE_SINGLE_MOUNT_2026-12-02.md) subsequently proved installed PID 1 and closed healthy.
- **5b. Access.** Completed on the handset. The workstation authenticated over the Wi-Fi LAN and verified that the session ran on the installed native_data root.
- **5c. Stay up.** Run past the BOOTTIME ceiling. This needs a contract
  change and a recovery redesign, because recovery would then depend on
  physical Download.

Candidate later steps, not yet selected: thermal, battery and charge policy;
restoring UFS power management; a resident rescue path and versioned updates;
Android retirement. CPU, idle, panic and watchdog work belongs to the kernel
track below.

### Kernel track (operator, 2026-12-02)

The one-CPU baseline still carries bring-up settings. Its built-in command line
in [g0q.fragment](workspace/public/src/mainline/s22plus_canary_h0/g0q.fragment)
is `maxcpus=1 clk_ignore_unused pd_ignore_unused panic=0 ignore_loglevel
log_buf_len=4M cpuidle.off=1`. `maxcpus=1` was a first-build simplification
(2026-10-27). `cpuidle.off=1` was an ML020 hypothesis for the USB failure
that ML020 refuted, and it was never removed. Treat the kernel configuration as
its own track, in this order. Each change is one variable with its reason and
a verifying run, and the configuration is pinned in the repository.

1. **Normalize: remove the bring-up settings.** The uncapped handset boot passed with CPU 0–7
   online in both authenticated samples, three cpufreq domains and 17 TSENS
   readings. The next setting is `cpuidle.off=1`. PSCI suspend and cluster
   power-down under Gunyah are unproven, so this needs the watchdog from step
   2. Then remove `clk_ignore_unused` and `pd_ignore_unused` one consumer at a
   time, because a missing DT dependency fails when its clock or domain is
   turned off.
2. **Operability and safety:** a rebooting `panic=` value with a qualified
   watchdog; kernel, DTB and modules versioned together with modules installed
   on the root; module signing. Steps 1 and 2 are prerequisites for 5c.
3. **Optimize, after measuring the real workload:** preemption model, cpufreq
   governor, I/O scheduler, `HZ`, `NR_CPUS=512` → 8, a release
   `LOCALVERSION` in place of `-g0q-ram-h0`.
4. **Slim down:** trim the arm64-defconfig base (about 3,000 built-in and 950
   module options) to what g0q uses, with boot-critical UFS, PHY and USB
   built in. The main gains are fewer drivers touching unknown hardware,
   faster boot and a smaller attack surface. Memory and storage are not
   constrained.

Server features are already configured: cgroups, memcg, namespaces, user
namespaces and seccomp are built in; nftables, bridge, veth and overlayfs are
modules.

### Continuing the attended research cycle

The operator wants the research to continue across rounds for as long as the
server goal has a useful next experiment. After each healthy closure, carry
the result directly into the next question, compare existing evidence or run
the relevant VM case, then qualify the next candidate. Use the remaining
slots of a matching attended grant when the profile admits the next step.
A successful milestone moves the work to the next selected milestone. An
expected negative result such as EBUSY moves it to diagnosis and a changed
comparison. Repeated identical results without new evidence call for a
different hypothesis.

If a grant ends or attendance lapses, pause new device effects and continue
authorized host work. When a fresh grant is required, prepare the next
eligible task and present its exact approval at that boundary. An uncertain
transfer, unhealthy return or lost recovery stops new launches. Preserve the
journal and use only the original owner's authorized recovery. Stop the
research on operator request, completion of the selected goal, or when no
authorized work can advance it without a decision or new evidence.

Use the [attended mainline server goal](docs/operations/S22PLUS_MAINLINE_SERVER_GOAL_V1.md)
to move from installed PID 1 to installed-root Wi-Fi and gateway traffic, then
to authenticated LAN SSH. One finite attended grant can cover the enrolled
stages and new qualified images within those stages. After
LAN access is proved, continue host design for 5c. A resident lifetime and
its recovery changes require their own effect scope. The [single-mount PID 1 candidate](docs/reports/S22PLUS_MAINLINE_SINGLE_MOUNT_2026-12-02.md)
proved installed Debian init as PID 1 on the handset at 70.504 s. The
v94 owner recovered original Android and verified rooted health at 179.12 s.
The single-mount AP and its one-attempt grant are consumed. The [combined network run](docs/reports/S22PLUS_INSTALLED_NETWORK_2026-12-02.md) proved the Wi-Fi gateway and authenticated LAN SSH against the same installed root on the handset. The owner restored healthy original Android at 194.09 seconds. This goal grant is consumed.

The [base-v1 run](docs/reports/S22PLUS_MAINLINE_BASE_V1_2026-12-03.md) proved
the consolidated experiment base on the handset: installed PID 1, Wi-Fi
gateway, key-only SSH on both USB NCM and the LAN, and a signed write-free
final UFS gate sample. It returned to healthy Android at 203.6 s. That goal
grant is consumed.

The [SMP handset run](docs/reports/S22PLUS_MAINLINE_SMP_RUN_2026-12-03.md)
proved eight online CPUs, read-only installed Debian PID 1, Wi-Fi gateway,
USB and LAN SSH, and a write-free UFS gate on the same boot. Original Android
returned healthy at 192.1 s. The one-operation SMP grant is consumed.

The Wi-Fi series ended on gateway success in slot two. The first installed
PID 1 operation is consumed. For the single-mount successor, the retained VM
already proves the checked mount can become the PID 1 root with a modeled
device receipt. The kernel already checks the pinned GPT, partition geometry, first-block
digest and disk read-only state at `STEP_SUPER`, before its private ext4 mount.
Its current device-number receipt, however, requires the later filesystem census.
The enrolled successor now passes the pre-mount identity to RAM, checks the tree
on its only ext4 mount and joins the installed PID 1 device to the signed
partition identity. See the [phase-one report](docs/reports/S22PLUS_MAINLINE_PHASE1_2026-12-02.md).

## Open questions carried forward

- **Wi-Fi on installed Debian.** Association, gateway traffic and public HTTPS passed on the RAM station. The installed-root handset subsequently passed gateway traffic and authenticated wireless LAN SSH. One directed reconnection has a three-session handset pass. A second handset observation verified ten minutes of continuous Wi-Fi with eleven wireless SSH replies. Longer operation remains open. See the [phase-one report](docs/reports/S22PLUS_MAINLINE_PHASE1_2026-12-02.md), [archived investigation notes](docs/archive/roadmaps/S22PLUS_WIFI_RESEARCH_GOAL_NOTES_2026-12-02.md) and [detailed Wi-Fi experiments](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md).
- **USB routing.** One `COM_USB` write is sufficient, but why the gadget
  needs it, and which kernel component should own it, are unproved. Before
  the route write, the first USB response depended on a physical replug
  ([ML048](docs/reports/S22PLUS_MAINLINE_ML048_NO_REPLUG_RUN_2026-11-11.md)).
- **Hands-off return.** Route-timer run 6 needed one host-side recovery step
  for a usbfs census race at the Download transition. Later runs did not hit
  it, but the race is not designed out.
- **UFS link.** CFG1 `QUNIPRO_SEL` bit 0 still reads clear although the link
  completes ([upstream-tolerance audit](docs/reports/S22PLUS_MAINLINE_UFS_UPSTREAM_TOLERANCE_AUDIT_H0_2026-11-19.md)).
- **Mount residual.** ext4 resolves the device by name inside the kernel;
  4c states this as a residual rather than closing it.

## Selected architecture and reuse

The initial preferred mainline boot route is:

    retained Samsung ABL -> reviewed uniLoader boot payload
                        -> mainline Linux + g0q DTB + minimal initramfs
                        -> admitted Debian root -> exec Debian host PID 1

uniLoader has delivered the FYG8 Android control, ML003's early mainline entry
and ML021's authenticated RAM PID1/USB boot. The single-mount and SMP handset runs
proved installed Debian PID 1 on read-only UFS. Host-independent startup
on the handset remains open. The initial carrier
should retain stock vendor_boot/DTBO and avoid changing the bootloader or
recovery partition. Pin the complete loader/kernel/patch/config/DTB/initramfs
set. Do not copy the sister port's Android-removal or flashing workflow.

Reuse Debian userspace, authenticated access design, package/data expectations,
host tooling and raw-first evidence/recovery practices where compatible.
Vendor modules, platform preparation, USB ownership, watchdog controls,
kernel health predicates and prior artifact reviews do not automatically
transfer to mainline. Required firmware remains privately retained and bound.

The bootstrap owns only temporary preparation and root admission. Debian owns
services, process reaping, device events, networking, logging, filesystem
policy and shutdown after exec. Target-specific long-lived helpers must be
ordinary Debian-managed services with explicit lifecycle and logs. Normal
resident boot must not require an interactive native shell or a development
host permission exchange.

Retain the current Debian init/root where compatible for initial integration.
Evaluate systemd, containers and other ordinary Linux facilities against the
new kernel's actual configuration and runtime; do not require a simultaneous
userspace migration merely to prove the new boot path. Display, desktop,
camera, telephony, sensors and system suspend are optional later work.

## Milestones toward the final server

1. **Mainline boot and access:** close the RAM-only canary with separate boot,
   USB and recovery claims.
2. **Power and recoverability:** qualify the actual Gunyah/watchdog interface,
   bounded timeout reset and defined failure coverage; conservative thermal
   and frequency control; battery/input-current/charge limits and policy-failure
   behavior. Demonstrate safe idle and sustained combined load. A normal reboot
   does not prove stall recovery, and charge-current control is not an SOC cap
   or battery bypass.
3. **Protected Debian integration:** qualify read-only UFS first, then the
   existing root's current journal and exact package/data state. Permit writes
   only under the selected native_data scope. Require full current-root
   admission before installed execution. NFS root is an optional intermediate
   way to test userspace without local filesystem writes.
4. **Useful persistent runtime:** prove host PID1, one userspace owner,
   authenticated SSH/networking, ordinary package installation/configuration,
   service lifecycle and the selected container workload. Show synchronized
   data/configuration retention across clean reboot in the same integrated
   system. Do not combine unrelated historical runs into a mainline PASS.
5. **Resident recovery and updates:** boot without the development host;
   qualify network reconnection, clean/crash shutdown behavior, startup after
   power loss/low battery, and a rescue route independent of the writable root.
   Version the kernel/DTB/initramfs/modules together and qualify failed-update
   recovery and reboot-loop containment. Preserve exact host recovery artifacts.
6. **Android retirement:** once the new recovery role is demonstrated, perform
   a separately scoped migration to Linux-only operation and any needed storage
   reallocation. Retain required firmware/identity/calibration and usable
   Download recovery. Final normal operation stays in Debian.

Maintain a supported kernel and a reviewable local patch set; a frozen port
release is not a security-maintenance plan. Firmware remaining on FYG8 retains
its own security limitations. Keep important data backed up away from the phone.

## Retained history and continuing boundaries

The goal through ML026 is preserved byte-for-byte in
[the mainline RAM snapshot](docs/archive/roadmaps/GOAL_THROUGH_ML026_MAINLINE_RAM_2026-11-05.md),
the goal through ML050 in
[the ML050 snapshot](docs/archive/roadmaps/GOAL_THROUGH_ML050_MAINLINE_UFS_2026-11-19.md),
and the goal through ML069 in
[the ML069 snapshot](docs/archive/roadmaps/GOAL_THROUGH_ML069_MAINLINE_UFS_2026-11-29.md).
They retain ML001–ML069 research/diagnostic history, exact report links,
proof limits, completed-unit summaries, the UFS link series table, the USB
route and route-timer series, and the earlier vendor-route snapshots. The
separate S22+ modem research closed on 2026-11-22
([closure](docs/GOAL_S22PLUS_MODEM.md)). Archival changes neither retained
evidence nor current authority. Historical next-step text is superseded by
the current selected bounded unit; consumed grants remain consumed.

This product change does not relax partition/evidence boundaries, activate a
mainline lane, grant unattended operation or authorize Android deletion now.
Each future effect still needs the applicable exact target, current health,
artifact/source, scope and recovery binding. Required operational policy
changes are separately reviewed rather than inferred from this goal.
Uncertain writes, transfers and controls never replay. Preserve private raw
evidence and distinguish functionality, filesystem consistency, recovery and
terminal health in every result.
