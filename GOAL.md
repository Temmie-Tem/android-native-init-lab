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

For the current operator priority and the next decision, start at the
[autonomous frontier](#autonomous-frontier). The dated sections below retain
earlier evidence and do not restart a held task.

## Current route to a usable server (December 6)

Installed Debian retained its service file on native_data across separate physical boots and read it before network startup. The PC verified the file over Wi-Fi SSH and received the authenticated clean-release record. Official HTTPS acquisition and the resulting installed package on native_data now have physical evidence. The installed service has now served the saved file over the physical LAN on a separate read-only boot. Local read-only startup and LAN HTTP/SSH passed on both sides of one ordinary handset reboot. Three-, ten- and thirty-minute service trials passed on the same PC USB supply. Operation beyond thirty minutes remains open. The ARM64 two-boot trial already covers signed acquisition, package installation, SysV startup and the exact HTTP response. Reuse that evidence and the verified off-device data copy. [Handset file readback](workspace/private/outputs/s22plus-lan-reply-attended-h0-20261205-1/task-1/closed.json) · [Two-boot APT result](workspace/private/outputs/s22plus-apt-handset-h0-flip0CGm/board-vm-s0xcpp1x/result.json)

The read-only diagnostic completed all ten authenticated stages on the physical handset. It mounted and verified the original UFS Debian tree, downloaded official Debian metadata and lighttpd 1.4.79-2 over Wi-Fi, verified the signature and package chain, and released native_data with zero writes. The later install trial reached release signature verification and closed before a write permit. Both operations are consumed and both restored healthy Android. Three ARM64 QEMU controls reproduced the install trial's seven receipts by dropping the stage-7 acknowledgement, making APT reject the downloaded index, or dropping the valid stage-8 report after successful acquisition. The actual handset cause is open. A new read-only download trial by itself would repeat a completed milestone. [Physical acquisition](docs/reports/S22PLUS_RESIDENT_APT_RETENTION_QEMU_2026-12-04.md#handset-read-only-acquisition-and-release) · [Install record and three controls](docs/reports/S22PLUS_RESIDENT_APT_RETENTION_QEMU_2026-12-04.md#what-seven-receipts-establish)

**Installation and readback.** Direct official Debian HTTPS acquisition and write-permit acceptance passed on the installation boot. Its signed release and second-boot HTTP proof remained missing. A separately attended, mountless Android inspection then found a clean native_data with lighttpd 1.4.79-2 arm64 installed, zero pending dpkg updates, the exact SysV startup link, matching configuration and matching transaction-specific 65-byte file. Both Android health brackets passed. [Physical cold readback](docs/reports/S22PLUS_RESIDENT_APT_RETENTION_QEMU_2026-12-04.md#physical-cold-readback-of-the-installed-service) · [Result](workspace/private/outputs/s22plus-apt-cold-inspection-attended-20261206-1/run/result.json)

**Cold service boot.** The preceding handset boot stopped at the content check for row 115 before starting the service. The one-operation paired stock Android readback has now closed successfully. The recovered 231-byte start and 347-byte stop files have all ten and fifteen respective direct dependencies from the PC references. Only list ordering differs. Both Android health brackets passed on the same boot. The two-hash candidate passed the full-tree check, installed SysV startup and the 65-byte HTTP test in ARM64 QEMU. Its three changed-file controls stopped before service admission. On the physical S22+, the complete tree passed, installed SysVinit started lighttpd, and one LAN GET returned HTTP 200 with the exact saved 65 bytes. Release recorded zero storage writes. The single original BOOT return and seven Android health checks completed. [Handset service trial](docs/reports/S22PLUS_RESIDENT_APT_RETENTION_QEMU_2026-12-04.md#physical-cold-service-boot-and-lan-response) [Service qualification](docs/reports/S22PLUS_RESIDENT_APT_RETENTION_QEMU_2026-12-04.md#service-boot-with-measured-start-and-stop-files) [Paired handset result](docs/reports/S22PLUS_RESIDENT_APT_RETENTION_QEMU_2026-12-04.md#handset-start-and-stop-dependency-comparison)

| Priority | Work and reason |
| --- | --- |
| Required for a useful server | Reuse installed SysVinit, UFS, USB maintenance SSH and WLAN service access. The service file survived a later handset boot. The installed lighttpd served the retained file on a separately admitted cold boot. Both physical boots started the services locally and served the verified file over HTTP and pinned SSH before the PC's first control reply. The first clean release selected one ordinary reboot. The second returned to healthy Android. [Two-boot handset result](docs/reports/S22PLUS_RESIDENT_APT_RETENTION_QEMU_2026-12-04.md#physical-local-startup-and-lan-reconnection) |
| Required for stability | Keep the verified data copy, original BOOT, current health, bounded writes and recovery owner for physical trials. Use the real service to measure reconnects, power input, battery, charging temperature, sustained availability and storage growth. Before unattended use, demonstrate recovery from a failed normal boot or update independently of that root. |
| Server boot display | Extinguish the OLED after boot and verify that the same boot keeps serving HTTP and SSH. No-reset shutdown sequencing and same-boot service checks passed with a modeled DSI link. The short physical observation found MDSS powered and all five sampled clock branches enabled under the MMCX reference. Both service checks and original Android recovery passed. The command sequencer now rejects active autorefresh, conflicting routes and busy or unobserved state before sending. The reset-free DSI0 candidate then ran once on the handset: every access gate and the DSI0 link state passed, but the bootloader hands over with INTF1 autorefresh enabled (`0x80000002`) and scanout still advancing, so it sent no packet (`SKIP_AUTOREFRESH`) and returned to healthy Android. The next candidate must stop and drain autorefresh as the FYG8 vendor driver does before the same four packets. Revision 134's drain candidate then ran once: autorefresh stopped and drained in one 2.6 ms poll, all four packets completed with no error (`DONE`), and the handset returned to healthy Android. The December 8 panel state was unobserved. On December 14, [two automatic shutdown runs](docs/reports/S22PLUS_SESSION_OLED_2026-12-14.md#panel-observation) completed the drain and four packets. The operator saw the dark screen during the second service run. The effect on power consumption is unmeasured. [Panel identification, earlier physical results and candidate limits](docs/reports/S22PLUS_MAINLINE_HEADLESS_PANEL_OFF_H0_2026-12-07.md). |
| Can follow the usable server | Revisit idle states, UFS power management and governor tuning if the measured power or thermal margin is insufficient. Kernel slimming, systemd migration, containers, desktop rendering and camera can follow the minimum service. Modem research stays closed. |
| Stop as parallel development | Retire the mountless block-backup track from the active queue. New ACK collectors, duplicate Wi-Fi/USB comparisons and a general explanation of UFS or USB routing add no persistence evidence. Reopen a specific item if the selected path fails, cannot restore required data, or misses a measured operating requirement. |

Keep qualification for the components a change can affect. Reuse the unchanged kernel, DTB, modules, installed init, SSH and original-owner return at their verified revisions and within the applicable contract. At each step retain the smallest test that distinguishes a real failure from success. An open mechanism question can remain in the backlog when the same hardware path already delivers the required result.

**Review reuse for the resident milestones.** Common revisions 103–108 were six changes for one backup objective. Revision 105 added host sample/ACK metadata within the preceding transfer limits. Revision 108 bounded a host calibration wait and kept the existing device and return budgets. Their earlier single-candidate wording made even these successors common-contract work. Revision 109 is already adopted. Build and qualify its M4 candidate under that text. Reuse unchanged source-bound reviews, original return evidence and the verified PC restore. Review the changed UFS window, two-boot authentication, one-shot control and their interaction with recovery together. Each build still needs its actual bindings and the operation still needs its attended grant. The ML069 and SMP donor source contain the same LU0 extent predicate. In the donor the deadline check precedes locking of the counters; revision 109 requires admission under the lock. This changed section needs its own implementation evidence. A routine correction during M4 preparation does not itself select another common revision.

On December 5 the operator gave advance consent to apply necessary changes within this S22+ resident-server goal once their required independent review passes. Apply the exact reviewed revision without asking for a second adoption decision. Record the review and amendment identity with the change. Existing target boundaries, exact attended device grants, budgets, original-owner recovery and no-replay conditions still govern execution.

At the next genuine change of effect (for example APT modifying the package database), design the scope around the server operation and its bounded permitted variations. Put replaceable candidate hashes in the reviewed runner binding and permit bounded host diagnostics explicitly where appropriate. This is future scope design; revision 109 still covers only its one qualified candidate and one operation.

### Handset evidence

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
consecutive completed storage stages. All runs in that series closed
`ANDROID_CLOSED_HEALTHY`, and ML062–ML069 needed no physical action, replug
or host recovery step.

**Not yet on mainline:**
- observing the installed package’s enabled service start on the handset and
  deliver saved content after reboot. File retention, installed PID 1 and
  authenticated SSH already have handset evidence;
- staying up: every run must end before the BOOTTIME ceiling, and the timer
  forces Download;
- sustained frequency and thermal behavior, battery and charge control. The write gate also keeps
  UFS clock gating and runtime power management off;
- watchdog and stall recovery (the Gunyah watchdog ABI is studied in
  [H0](docs/reports/S22PLUS_MAINLINE_GUNYAH_WATCHDOG_ABI_H0_2026-11-05.md)
  only), and a full Debian shutdown;
- a rescue path independent of Android, and long-duration application service across Wi-Fi reconnects.

## Milestone status

The milestones are defined in [Milestones toward the final server](#milestones-toward-the-final-server).

| # | Milestone | Status |
| --- | --- | --- |
| 1 | Mainline boot and access | **Done on the RAM root.** Boot, USB and recovery are claimed separately (ML021–ML028); the route write removed the replug. |
| 2 | Power and recoverability | **Open.** Verified early Download after report receipt and the 555 s fallback support bounded trials. The SMP handset reported three cpufreq domains and 17 temperature readings. Watchdog recovery, sustained thermal behavior and charge control remain open. |
| 3 | Protected Debian integration | **Storage half done.** Read-only UFS, journal replay and writes confined to native_data are proven (ML066–ML069). The single-mount successor proved installed Debian PID 1 on the handset. Step 5b also proved same-boot authenticated wireless LAN access to the installed root. |
| 4 | Useful persistent runtime | Installed PID 1, USB SSH through a WLAN outage, LAN SSH after a second DHCP lease, a service file surviving a later physical boot, and signed lighttpd acquisition have passed. The subsequent physical cold inspection verified the installed lighttpd, startup link, configuration and saved bytes. Automatic startup and an exact LAN HTTP read on a later service boot remain open. |
| 5 | Resident recovery and updates | Open. After the first durable service, demonstrate a normal boot without the development PC, LAN reconnect with SSH and HTTP, charging and thermal stability under service load, and recovery from a failed boot or update. The present ten-minute WLAN run and Android rollback remain useful baselines. |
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

### Remaining checks for a resident server (December 5)

| Order | User-visible result | Evidence and dependencies |
| --- | --- | --- |
| 1. M4 | Installed Debian retains its service file on native_data. | Physical write and cold readback passed on separate BOOT images. Carry the original same-image normal-reboot check into the packaged-service milestone. |
| 2. Writable Debian and APT | A package obtained from a signed repository runs as a service after reboot with its saved configuration. | A separate scope must admit legitimate package database, service and log writes within native_data. Exercise address, DNS, time, repository verification, install and service startup in the same transaction. Use the retained local package only to diagnose a fetch failure. ARM64 VM evidence now covers removal retention and a signed APT install of lighttpd followed by automatic startup and an external HTTP response with saved content. The [installed SysVinit APT run](docs/reports/S22PLUS_RESIDENT_APT_RETENTION_QEMU_2026-12-04.md#installed-debian-apt-write-workload) also measured writes with persistent package indexes. Size the separate handset transaction for those files and clean shutdown. |
| 3. Independent startup and access | Unplug the development PC. After a normal boot the server starts its service and accepts LAN SSH with its persistent host key. | [Two VM boots](docs/reports/S22PLUS_RESIDENT_APT_RETENTION_QEMU_2026-12-04.md#persistent-ssh-identity-alongside-the-http-service) authenticated the same installed host key and served the saved data over SSH and HTTP. Verify that behavior on the handset after WLAN lease renewal. Keep the existing USB maintenance path. A prospective scope must cover removal of any host permit needed by the trial. |
| 4. Continuous service | The same service stays reachable on its intended power supply for the operating interval. | Extend the observed interval from minutes to hours and overnight as measured margins permit. Observe real charge and battery behavior, idle and serving temperatures, availability, restart cause and disk growth together. The [battery source audit](docs/reports/S22PLUS_M3_SHORT_BASELINE_H0_2026-12-04.md#battery-observability-on-the-qualified-smp-base-december-5) identified the missing ADC modules/channel and a different mainline conversion. The [host conversion and one-channel overlay](docs/reports/S22PLUS_M3_SHORT_BASELINE_H0_2026-12-04.md#reusing-the-fyg8-conversion-on-mainline) recover both retained board temperatures without a new scaling driver. The [three-minute service model](docs/reports/S22PLUS_RESIDENT_APT_RETENTION_QEMU_2026-12-04.md#three-minute-installed-service-observation-in-qemu) passed four fixed HTTP/SSH observations on one boot. The [ADC driver and board pin preflight](docs/reports/S22PLUS_M3_SHORT_BASELINE_H0_2026-12-04.md#battery-observation-preflight-for-the-installed-service-december-6) passed offline. The operator selected the current PC USB port for the first physical three-minute service and battery trial. The candidate passed the [integrated ARM64 model](workspace/private/outputs/s22plus-pc-power-h0-20261206/board-vm-rqamsmp9/result.json) with four HTTP/SSH samples across 181.75 host seconds, using simulated gauge and temperature inputs. Missing telemetry and the 42°C boundary both ended the model after one sample with zero disk writes. The [physical three-minute trial](docs/reports/S22PLUS_RESIDENT_APT_RETENTION_QEMU_2026-12-04.md#physical-three-minute-service-and-battery-trial-on-pc-usb) passed four HTTP/SSH checks; the battery rose from 26.9 to 28.3°C with net charging current at every sample. Android recovery and seven health checks passed. [Physical ten-minute service and battery trial on PC USB](docs/reports/S22PLUS_RESIDENT_APT_RETENTION_QEMU_2026-12-04.md#physical-ten-minute-service-and-battery-trial-on-pc-usb) passed all eleven LAN HTTP and SSH checks. The last four temperatures were 28.0, 28.4, 28.7, 29.0 °C over 182.0 seconds, with a net change of +1.0 °C. Net battery current was positive at 11 checks, zero at 0 and negative at 0. The [physical thirty-minute trial](docs/reports/S22PLUS_RESIDENT_APT_RETENTION_QEMU_2026-12-04.md#physical-thirty-minute-service-and-battery-trial-on-pc-usb) passed 31 HTTP and SSH checks. The battery temperature changed from 27.9 to 33.8°C. Over the last 10.03 minutes it changed by +0.9°C. No interval through the end met the prespecified temperature stability criterion. Net current into the battery was positive at 31 samples, zero at 0 and negative at 0. The [physical one-hour attempt](docs/reports/S22PLUS_RESIDENT_APT_RETENTION_QEMU_2026-12-04.md#physical-one-hour-service-and-battery-trial-on-pc-usb) stopped at minute 24. All 25 HTTP reads matched and the first 24 SSH and battery samples passed. At the next SSH check the connected client timed out with no stdout or stderr. Temperature rose from 31.0 to 34.0°C through minute 23 and the operator observed a static boot screen during the trial. The [overnight monitor and short attended sensor-loss rehearsal](docs/reports/S22PLUS_RESIDENT_APT_RETENTION_QEMU_2026-12-04.md#day-monitoring-and-short-attended-sensor-loss-rehearsal) reuse this evidence. The [attended sensor-loss rehearsal](docs/reports/S22PLUS_RESIDENT_APT_RETENTION_QEMU_2026-12-04.md#physical-sensor-loss-rehearsal) observed fresh Download 97.506 seconds after the signed park marker and a healthy no-touch original-Android return. Overnight activation requires its own recovery evidence. A full-hour stability result and screen-off baseline remain open. The original Android BOOT returned and all seven health checks passed. Prepare power and rescue work alongside persistence. A longer boot requires its own qualified time budget and recovery. |
| 5. Reliable recovery | Recover service and data after a failed boot or update. | [Offline package recovery](docs/reports/S22PLUS_RESIDENT_APT_RETENTION_QEMU_2026-12-04.md#offline-configuration-after-an-interrupted-installation) restored service and existing data in QEMU after interruption between unpack and configuration. Qualify a known-good rescue independent of the writable root, bounded reset/boot-loop behavior and a usable data restore path. Demonstrate physical recovery before changing the resident boot default or relying on unattended service. |

The [local APT lifecycle](docs/reports/S22PLUS_RESIDENT_APT_RETENTION_QEMU_2026-12-04.md) passed install and removal retention across two VM reboots. A [second VM trial](docs/reports/S22PLUS_RESIDENT_APT_RETENTION_QEMU_2026-12-04.md#signed-apt-installation-and-http-service-after-reboot-december-5) installed a network service through APT on a copy of the actual restored root. With its repository shut down, the next guest boot served the retained content through packaged lighttpd under installed SysVinit. [P462](docs/reports/S22PLUS_DEBIAN_PACKAGE_P462_RUN_2026-10-27.md) is vendor-kernel dpkg evidence. [ML069](docs/reports/S22PLUS_MAINLINE_ML069_UFS_NATIVE_WRITE_PASS_2026-11-29.md) proves a range-confined mainline kernel write. Neither establishes general APT or service persistence on the installed mainline handset.

### Backup selection and closure

Across the four mountless-reader trials and two installed-root file-export trials, five ended without a backup and one captured it. Their six physical timelines total about 30 min 8 s, excluding development, review and VM time. The [block backup series](docs/reports/S22PLUS_CALIBRATED_USB_BACKUP_H0_2026-12-05.md) qualified a VM restore but did not return handset data. The [installed-root USB SSH file export](docs/reports/S22PLUS_DEBIAN_FILE_BACKUP_2026-12-05.md#verified-handset-copy) returned a signed 206,018,560-byte archive. All 9,081 entries matched on a newly created ext4, its re-export matched byte for byte and the restored installed Debian booted as PID 1 in QEMU. After the operator confirmed Download, the original owner restored Android BOOT and verified fresh rooted health. That grant is consumed.

Use this read-only, writer-excluded installed filesystem and its wired SSH archive as the recovery baseline for M4. Retain this known-good copy. Refresh the backup when material package or data changes need protection. Wi-Fi SSH is a possible alternative carrier if USB becomes unavailable, with WLAN credentials, DHCP and a separately qualified export path as dependencies. A small configuration-only archive cannot recreate this installed root. Reconsider a raw image if a future requirement needs filesystem-level state the file restore cannot reproduce. Restoration to handset media remains a separate effect.

### Service persistence trials

The [ARM64 SysVinit service fixture](workspace/public/src/mainline/s22plus_root_handoff_h0/file_service_vm.py) passed on a disposable copy of the restored handset filesystem. Installed SysVinit was PID 1 and the service's direct parent on both boots. It started a fixed service as UID/GID 1000 to create and sync one file on A and read it on B. The installed root view stayed read-only; only the service had an fd to its writable state directory on A. The existing mounted-tree checker admitted 9,080 entries before the write and 9,081 after it. One ext4 and the same kernel/ramdisk served both boots without an intervening transfer. A recorded 19 disk writes (160 sectors), B recorded zero. Both ordinary unmounts and exclusive reopens succeeded. The working disk passed read-only e2fsck and the restored source digest stayed intact. The test uses RAM inittab and virtio, and has no physical grant.

A first-block pin frozen before A cannot admit a legitimate post-write root. After A releases its disk the guest computes a fresh first-block digest. The VM host verifies it, saves the file and block digests, and acknowledges the reboot. Two additional read-only controls refused a wrong first-block digest before mounting and a wrong file value during tree admission before starting installed init. Private evidence: `workspace/private/outputs/s22plus-m4-sysv-26vuh8bb/result.json`. The earlier RAM-PID-1 comparison is retained at `workspace/private/outputs/s22plus-m4-file-on-restored-copy-h0-20261205/result.json`.

The VM control now durably consumes its write opportunity before sending the first permit and records the clean receipt and reboot intent before the restart command. Previously a partial serial reply could park the RAM shutdown actor past its ACK deadline. In the interruption test the host withheld only the final newline after the service file was synced and ext4 released. Boot A powered off at the bounded refusal with no second boot, and read-only e2fsck passed. Restarting the actual sender on that consumed journal refused a second write before disk admission; the disk digest stayed unchanged. An incomplete initial phase also stopped before mounting. This tests interrupted serial control on virtio. Private results: `workspace/private/outputs/s22plus-m4-sysv-bsj9f62q/result.json` and `interrupted/restart-result.json` in the same directory.

For the handset, use the existing authenticated exchange and one-shot journal to bind these receipts to the admitted boots. Port the ML069 expiring, range-confined UFS write window and preserve its teardown order: ordinary unmount, positive exclusive release while the gate can still admit delayed writes, close gate, set read-only, verify clean media. The two-boot model does not exercise physical UFS. The operator adopted [common revision 109](docs/operations/DEVICE_ACTION_CONTRACT_DETAILS.md#s22-m4-one-service-file-across-two-boots) after independent scope review. Physical implementation, qualification, registration and a fresh attended grant remain open. The operator requested one audible notification when the qualified physical approval text is issued.

The [M4 UFS component build](workspace/public/src/mainline/s22plus_root_handoff_h0/resident/build_m4_ufs.py) now produces an ARM64 composite from the pinned SMP donor. It preserves the ML069 extent predicate, with one boot-local window capped at 60 s. Open, expiry check at command admission, counters and close use the same spinlock. The host C fixture exercised the range edges, expiry instant, early close and refused reopen. On boot A media admission requires the original exact first block. Boot B requires a load-time post-write digest, consumes the window closed, and shares the clean ext4/UUID/geometry checks. There is no generic sysfs opener or legacy marker writer. An isolated diskless QEMU boot of the actual SMP kernel submitted the compiled module seven times. Missing/malformed/duplicate phase arguments failed with EINVAL; both valid phase formats reached the board check and failed with ENODEV on virt. The UFS provider and writes were never started in these tests. Build and QEMU results are in `workspace/private/outputs/s22plus-m4-ufs-uxsz0b0r/`. The component requires the RAM supervisor to join authenticated permits to the window and to measure actual media release before returning the signed evidence.

The [M4 host exchange](workspace/public/src/mainline/s22plus_root_handoff_h0/m4_control.py) and [ARM64 TLS peer](workspace/public/src/mainline/s22plus_root_handoff_h0/resident/m4_control.go) passed a two-boot protocol test using mutual TLS 1.3, per-boot challenges and the existing USB route verifier. The host durably consumed the write opportunity before sending the first permit. The permit included an absolute guest deadline; a release at expiry could not authorize a reboot. Boot B reverified A's signature, owner, pinned media and reboot intent before receiving a read-only media selection. An unpaired client, wrong owner, repeated boot, expired authority and mismatched file digest all failed at their respective stages. Private result: `workspace/private/outputs/s22plus-m4-auth-oOIkc7Ei/result.json`. The ARM64 peer ran under qemu-user against a modeled RAM supervisor and retained route data. Integrated physical work remains: RAM supervisor binding to the real module, service and independent Download timer, then the runner's original-owner recovery and reviewed exact candidate.

The ARM64 integrated VM now runs the TLS peer, bootstrap, installed SysVinit service and RAM shutdown actor on the same machine across two boots. The host receives measurements from the real service and filesystem. The service's readback digest and reaped PID, exclusive reopen, post-unmount SHA-256 and kernel write counts are checked before closure. The TLS peer permits only initial-namespace root PID 1 on the shutdown connection. A recorded 19 writes; B read the same file with zero writes. The final-image pair and read-only e2fsck passed. With the final reboot command withheld after durable closure, A stopped without a second boot and its disk also passed e2fsck. The image used a disposable copy of the actual restored root, virtio block and network, and a retained USB route observation. Results and exact host fixture: `workspace/private/outputs/s22plus-m4-integrated-KlIJJxW1/`, success `run-8l1bsie3`, cutoff `run-s3qaaql5`.

The handset module now has a restricted control for the physical write window. Only the original RAM PID 1 address space can request A's one opening after the worker has admitted the partition. The kernel reclaims that same partition, verifies its superblock, and clears the disk read-only flag only behind the range-limited admission gate. The closing PID 1 requests exclusive release, closes the gate and sets the gendisk read-only, even on a failed claim. Only successful clean readback produces the closure digest, counters and release time. A diskless VM running the actual ARM64 SMP kernel rejected attempts to open or seal through module-load parameters. Module and nine checks: `workspace/private/outputs/s22plus-m4-ufs-idvn0bfl/`. Physical carrier integration still needs to bind the live NCM route, this kernel control and its receipt to the tested service and TLS path, followed by original-owner recovery and exact runner qualification.

The [handset RAM adapter](workspace/public/src/mainline/s22plus_root_handoff_h0/resident/m4_handset_io.c) now compiles for ARM64 with the retained recovery/USB board code and fixed peer filter. It starts the unprivileged pinned TLS peer on accepted NCM, checks selection against the live boot, loads the phase-specific module after the 60 s floor, and compares the admitted read-only partition fd, geometry, UUID-based identity and exact first block. It translates the absolute write deadline and the kernel's sealed receipt without changing units. An ARM64 host test consumed both selection frames from the integrated VM evidence and rejected stale identities and malformed closure counts. A single RAM return owner retains a private mount namespace and accepts root PID 1 requests over a credentialed local socket. Its 550 s fallback reserves 5 s up to the outer 555 s bound. Diskless ARM64 QEMU exercised normal A return, refused normal B return, foreign sender, lost control and missing platform readiness with simulated reset endpoints and a compressed timer. Evidence: `workspace/private/outputs/s22plus-m4-handset-io-0rjl2xg9/`. This is an object-level integration; the installed-service entry, protected physical mount/teardown, final carrier, runner and physical recovery observations are pending.

The M4 [handset PID 1](workspace/public/src/mainline/s22plus_root_handoff_h0/resident/m4_handset_init.c) now joins the live USB adapter, full tree scan, restricted UFS window, installed service, RAM teardown, kernel-sealed disk state and authenticated final action. Its first system test found SysVinit automatically mounting sysfs at an empty /sys. The leftover submount prevented ordinary ext4 release. The current candidate supplies a read-only sysfs view and removes it before releasing the root; its minimal dev tmpfs moves with the RAM actor so inherited console fds remain valid.

The actual handset PID 1 source passed the two-boot ARM64 system test on a restored handset filesystem with virtio substituted for physical I/O. The guest read back the original file with zero B writes. When the host withheld the final ACK after A's signed release the independent return owner ended that boot without a second boot. The latter case used a shortened model fallback and represented Download by QEMU poweroff. Private cases: `s22plus-m4-candidate-CHw7t2PD/vm/run-8c223ye9` and `s22plus-m4-candidate-CHw7t2PD/vm-cut/run-rlvosonl` under `workspace/private/outputs`. The physical image passed 20 retained loader cases, three emulated entry levels, repeat packaging, boot-only Odin archive inspection and full inner-member/permission comparison. Checked image, qualified delivery and USB credentials are private in `workspace/private/outputs/s22plus-m4-candidate-r3-hM256i3f/`. The [two-generation collector](workspace/public/src/mainline/s22plus_root_handoff_h0/m4_collect.py) and paired signed receipt verifier are available for host owner integration. The M4 runner and stable terminal now enroll this exact AP under revision 109. The independent execution review at `73dc697ea6` confirmed fixes for connector owner naming and the actual 240-second Odin transfer bound. In a fresh 1800-second grant, candidate transfer must start before 100 seconds and the phase-A reboot before 340 seconds to retain both the observation allowance and original Android reserve. Rejected or absent paired evidence leaves service-file state unverified. The closed predecessor and restorable archive passed their checks. The physical operation is consumed and closed. Installed Debian created and synced the file on the S22+. The signed A release verified 14 permitted writes over 20 blocks, with 237 ms from ready measurement to release. After the host issued normal restart, 118 USB snapshots yielded the old interface once and no device on the bound path in the other 117. Boot B supplied no authenticated response. A fresh Download generation appeared 582.415 s after reboot admission. The original owner restored Android once; all seven final health captures passed at grant +747.45 s. The second boot may have reached its RAM fallback, but its stage and trigger are unproved. The paired scientific result is NO_PROOF.

The [closed M4 run](workspace/private/outputs/s22plus-m4-service-attended-h0-20261205-1/task-1/closed.json) retains all captures through the existing paged H0 finalizer. The [readback inputs](workspace/private/outputs/s22plus-m4-service-attended-h0-20261205-1/task-1/h0-readback-input.json) derive the expected file digest, post-release superblock and device identity from the original signed A chain. For the next trial, reuse the known-good cold-boot USB path, read-only UFS selection and installed readback helper. Only qualify a read-only successor after binding those expected bytes to the new owner. Keep ordinary warm restart and USB re-enumeration as a distinct open dependency for PC-independent service. The consumed M4 write must never be repeated.

Revision 110 enrolls one separately attended cold readback of the existing service file. Its ARM64 RAM supervisor admits only the previous handset's signed partition identity, full post-release block and 102-byte file value; the image has fresh USB and TLS identities. The kernel starts directly in its closed readback phase. The [readback verifier](workspace/public/src/mainline/s22plus_root_handoff_h0/m4_readback.py) authenticates the prior owner's release and the new owner's reply separately. On a read-only QEMU disk from the earlier two-boot model, installed SysVinit read the expected file, the peer authenticated a new boot and the disk remained byte-identical with zero writes. Changed post-release block and write-phase requests stopped before the service permit. The exact BOOT-only AP and runner passed independent review at `34c0ca2797`. Host and VM evidence is in `workspace/private/outputs/s22plus-m4-readback-h0-4UkHSrXm/`. The [cold handset trial](workspace/private/outputs/s22plus-m4-cold-readback-attended-h0-20261205-1/task-1/closed.json) is consumed. All 118 host samples across 119.71 s reported no USB device on the selected topology. The TLS exchange never started; no media selection or service read permit was issued. The screen was reported on, with no stage-identifying text. A new Download generation was observed at +598.487 s, the sole original Android BOOT transfer finished at +601.5 s and all seven rooted-health captures passed at +656.0 s. The result is NO_PROOF for file retention. Comparison against the earlier successful first-boot carrier confirms identical kernel, DTB, UFS module, TLS peer binary and scanner binaries. The board USB source differs only in its candidate serial. The precise cause of the missing USB enumeration is unresolved.

The [network-independent service VM](workspace/private/outputs/s22plus-local-service-vm-jIbpngHN/result.json) ran the existing 9,081-row tree admission, installed SysVinit and unprivileged file reader on the prior VM disk with QEMU networking disabled and stdin closed. The guest returned the expected digest after clean release; the read-only disk stayed byte-identical with zero writes and zero blocks written. The guest serial transcript proves this only for virtio. The next handset direction is fixed read-only local startup from the signed M4 state, then publication of the measured outcome (including a distinct boot identity) through an independently usable reporting path. The established installed-root LAN service is one candidate; its previous USB-dependent enrollment cannot be reused as evidence of independent startup. A fresh reviewed operation must preserve the Download timer, original Android recovery, limits and attendance.

The revision 111 successor now starts the exact read-only service before networking. The installed Debian service runs as UID/GID 1000, checks the existing file, and exits before WLAN association or DHCP. Its one key-only OpenSSH reply binds the stored digest and fresh client challenge to installed PID 1 and the current mount. Independent review found that Linux can assign another block device number after reboot. The corrected candidate checks the protected partition node against the current mounted root and includes that number in its authenticated DHCP-address notice. The host checks this boot's number in the SSH reply. The last RAM notice independently binds ordinary ext4 release, the pinned post-write first block and the kernel write counters to the same boot.

The [integrated QEMU run](workspace/private/outputs/s22plus-local-lan-service-vm-WwHO0PiL/run-ucya8ces/result.json) used an isolated TAP LAN with dynamically assigned DHCP, a root-owned supplicant in a RAM chroot, installed SysVinit/OpenSSH, a pinned client and a read-only disk. The host learned the lease from the candidate, read the service digest, and authenticated the final release with zero writes. A foreign SSH key obtained no reply; a mismatched file stopped before network startup. QEMU exercised the supplicant's global control socket; Broadcom RF association on this candidate still needs handset evidence. The exact R6 BOOT-only AP and live owner passed independent review at `24d0eeab8c`. Seven qualified WLAN modules and the existing station inputs are reused. The [attended handset trial](workspace/private/outputs/s22plus-local-lan-service-attended-h0-20261205-1/task-1/closed.json) consumed its one approval. The host opened the LAN listener and timed out waiting for the first datagram. It received no lease notice, issued no SSH request and received no file digest or clean-release receipt. The original owner completed its single Android BOOT restoration at grant +696.8 s. All seven fresh Android health captures passed at +751.8 s. The operation closed ANDROID_CLOSED_HEALTHY with scientific status NO_PROOF.

The [ARM64 control-socket reproduction](workspace/private/outputs/s22plus-wpa-control-reply-rj5umrzA/verified.json) used the shipped wpa_cli and wpa_supplicant, the two original filesystem views and a synthetic interface. The station script runs its client outside the supplicant chroot. Its client reply socket was under /run, which resolves to different directories in those views. The external STATUS request timed out. With the reply socket in the already shared /run/wpa_supplicant, the same client received interface status. The earlier VM exercised its control client inside the daemon's chroot and skipped this physical station branch. These records identify a defect that can prevent DHCP even after successful association. The phone sent no stage witness to show where this boot stopped. The [one-line prospective station change](workspace/private/outputs/s22plus-wpa-control-reply-rj5umrzA/proposed-station.patch) is staged for a new qualified candidate. Keep the original task consumed, retain the same read-only service and recheck the external-client path before its next attended run.

Revision 112 enrolls the [shared reply directory successor](workspace/private/outputs/s22plus-lan-reply-attended-h0-20261205-1/task-1/task.json) after the consumed LAN trial. The new BOOT-only AP differs in its station client reply directory and three fresh credential members. The [integrated ARM64 run](workspace/private/outputs/s22plus-lan-reply-vm-tSmt9TAj/run-g8j_n358/result.json) observed the local service file read, an external interface STATUS reply from the chrooted supplicant, a dynamic lease, authenticated SSH with the original digest, and a zero-write release. A synthetic interface and virtio TAP model network delivery. Independent review covered the immutable carrier and runner at `732d72e60b`.

The [physical result](workspace/private/outputs/s22plus-lan-reply-attended-h0-20261205-1/task-1/operation-0001/io-mainline-evidence/m4-result.json) authenticated a new Debian boot, an installed local service read before networking, and the original 102-byte file digest. The host received the WLAN address notice at grant +119.7 s, obtained the pinned SSH reply and received the authenticated release at +120.2 s. The guest recorded 76.272 s since boot at release, the original post-write block digest, zero admitted write commands and zero written blocks. One original Android BOOT transfer completed at +131.0 s; all seven fresh rooted Android health captures passed at +186.0 s. The [owner closed](workspace/private/outputs/s22plus-lan-reply-attended-h0-20261205-1/task-1/closed.json) and its approval is consumed. The result establishes persistence across distinct physical boots. Continuous operation, a normal reboot of the same resident image and general package writes on the handset remain open.

For a future experiment requiring evidence independent of the handset's network, prefer a bounded UFS witness only if an independently reserved location can be qualified. Reopening the [actual Android phase 2c capture](workspace/private/outputs/s22plus-lan-reply-vm-tSmt9TAj/previous-android-read.json) reproduced ML060's fixed 4 KiB pattern with zero Android writes. The historical block is beyond native_data and retains the old pattern. This establishes the carrier and recovery-side reader but grants no new slot. The [filesystem file pilot](docs/reports/S22PLUS_DEBIAN_FILE_FIRST_P426_P427_RUN_2026-10-13.md) returned no authenticated file; its reader used a later native boot. A file on native_data would invalidate this M4 zero-write trial even if the service file contents stayed identical.

Keep this candidate strictly read-only. For a separately scoped diagnostic, reuse the exact-target LU0 and GPT bounds checks, the fixed block writer and the bounded Android read after healthy recovery. First establish that any proposed slot lies outside every partition, GPT copy and other reserved use; preserve the historical pattern. Consider only a few fixed, authenticated checkpoints tied to the new run, boot and original file digest. Record local file completion and the furthest verified network stage. Accept only complete authenticated records and keep absent, stale or torn records inconclusive. Count the witness writes separately and retain zero native_data writes; whole-device zero-write proof would no longer apply to that diagnostic. A local record alone cannot establish that the PC received an SSH reply. This follow-up does not gate the current readback.

The retained Android32 primary and backup GPT headers and entry-array CRCs agree. The primary header and first two entry-array blocks match the [ML059 handset digest](docs/reports/S22PLUS_MAINLINE_ML059_UFS_STORAGE_READ_PASS_2026-11-28.md). Entry 41 ends at LBA 62,305,023. The last usable LBA is 62,305,270, leaving 247 four-KiB blocks (988 KiB) at the tail. The historical marker splits this into 512 KiB before it and 472 KiB after it. Unallocated GPT space alone does not prove exclusive ownership by the experiment. For a few fixed records, investigate a disjoint reserved extent in this existing gap before considering shrinking Debian. A named GPT partition in the gap would change both GPT copies and the hash required by existing readers and recovery checks. A larger partition carved out of Debian would also change ext4 geometry. Neither is part of the pending read-only candidate.

For the upcoming APT milestone, the [original SysV boot comparison](docs/reports/S22PLUS_RESIDENT_APT_RETENTION_QEMU_2026-12-04.md#installation-alongside-the-existing-boot-services) now covers coexistence with the existing startup configuration. On a disposable restored root, the signed lighttpd install served the saved bytes over HTTP after an ordinary reboot with its package mirror offline. The inittab hash and all eight original runlevel 2 service targets survived. The lab-usb priority changed from S02 to S01 and lighttpd added S01. Include expected service-link priority updates in a future package-write scope. Physical APT remains open.

The [ARM64 rescue trial](docs/reports/S22PLUS_RESIDENT_QEMU_QUALIFICATION_2026-12-03.md#recovery-of-the-installed-debian-init) recovered the packaged HTTP service and its existing data after loss of the Debian init executable bits on a disposable copy. An independent RAM boot repaired this one recognized fault and rebooted once. A second occurrence stopped on the recorded attempt. Handset rescue and recovery from an interrupted write remain open.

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

The December 5 route above selects power, charge and resident rescue for server qualification. UFS power tuning is conditional on measured need. Android retirement follows demonstrated independent recovery.

### Kernel track (operator, 2026-12-02)

The one-CPU baseline still carries bring-up settings. Its built-in command line
in [g0q.fragment](workspace/public/src/mainline/s22plus_canary_h0/g0q.fragment)
is `maxcpus=1 clk_ignore_unused pd_ignore_unused panic=0 ignore_loglevel
log_buf_len=4M cpuidle.off=1`. `maxcpus=1` was a first-build simplification
(2026-10-27). `cpuidle.off=1` was an ML020 hypothesis for the USB failure
that ML020 refuted, and it was never removed. The items below record the earlier kernel work order. For bounded M4 retain the qualified SMP configuration. Select a tuning change only for an observed service, power or recovery need, and verify the affected behavior.

1. **Normalize: remove the bring-up settings.** The uncapped handset boot passed with CPU 0–7
   online in both authenticated samples, three cpufreq domains and 17 TSENS
   readings. If idle-power measurements justify revisiting `cpuidle.off=1`, PSCI suspend and cluster
   power-down under Gunyah need qualified watchdog recovery first. Evaluate `clk_ignore_unused` and `pd_ignore_unused` one consumer at a
   time, because a missing DT dependency fails when its clock or domain is
   turned off.
2. **Operability and safety:** a rebooting `panic=` value with a qualified
   watchdog; kernel, DTB and modules versioned together with modules installed
   on the root; module signing. Before extending uptime, satisfy the applicable recovery, versioning, signing and thermal conditions for the selected candidate. Prioritize idle and clock changes by measured need.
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

## Autonomous frontier

Use the [shared experiment workflow](docs/operations/EXPERIMENT_WORKFLOW.md)
for planning. This queue supplies topics to the [autonomous runbook](docs/operations/S22PLUS_AUTONOMOUS_CYCLE_V1.md).
Neither a topic nor a completed host check creates authority.

**December 16, V2 is the development path.** The [independent ARM64 VM platform](docs/operations/S22PLUS_PLATFORM_V2.md)
owns new host experiments. The [V1 baseline](workspace/public/src/legacy/s22plus_v1/README.md)
preserves the 105 originals at `26d6880cce` with four archived shared files.
Existing grants, closed records and recovery owners retain their original scope.

[Standalone validation](docs/reports/S22PLUS_PLATFORM_V2_2026-12-16.md)
covers a conditional CPU and RAM study, an isolated 180 s run, synthetic meter
silence, pause and recovery from completed checkpoints, and refusal after
uncertain starts. The 43,210 s envelope is modeled. No 12-hour observation
or handset recovery is claimed.

[FYG8 V2 preparation](docs/reports/S22PLUS_V2_FYG8_PREPARATION_2026-12-16.md)
covers a separate ARM64 reader on synthetic sysfs, calibrated native L1
replay and original-owner recovery evidence. The private 180 s study uses
the retained native L1 producer. The new reader object is a separate VM
artifact. The [attended registration and foreground checks](docs/reports/S22PLUS_V2_ATTENDED_READY_2026-12-16.md)
passed under the v171 worker. [Pilot 01](docs/reports/S22PLUS_V2_PILOT_01_RUN_2026-12-16.md)
then completed 179.998 s of CPU work and a 170 s LAN comparison at 83.541 Mbps.
The V2 host decoded the physical L1 evidence. One candidate and one original
BOOT transfer ended in verified healthy Android at 380.786 s. This attended
grant and candidate are consumed. No replay or new unattended scope follows.

[Guardian loss 01](docs/reports/S22PLUS_V2_GUARDIAN_LOSS_01_READY_2026-12-16.md)
reached the return request in ARM64 VMs with and without the ordinary D
signal. The full service VM recorded a 1,002 ms poll and a request 2 ms
later. A final worker error prevented the omission. The [v172 attended run](docs/reports/S22PLUS_V2_GUARDIAN_LOSS_01_RUN_2026-12-16.md)
confirmed the omission through authenticated L1 and DONE, saw Download
and returned to healthy original Android in 382.044 s. The exact physical
trigger remains unknown. One grant and candidate consumed. No replay.

[LAN diagnostic 01](docs/reports/S22PLUS_V2_LAN_01_RUN_2026-12-16.md)
returned to healthy original Android in 383.421 s. With the normal pilot
guardian, GET 8 connected but stalled after 327,017 body bytes. This preceded
CPU load by about 3.98 s or more under the retained timing estimate. Four
later SSH probes failed. USB control continued for 41 more responses and
disarmed. CPU ran 179.994 s. No 170 s LAN rate. The candidate and attended
grant are consumed.

[Observer H0](docs/reports/S22PLUS_V2_OBSERVER_H0_2026-12-16.md)
distinguished an application stall from injected packet loss after the same
327,017 received body bytes. Separate work cancellation preserved control.
The 17 VM cases also distinguished a silent worker from a silent observer
and a missing host receipt. The handset cause remains open.

[Observed service 02](docs/reports/S22PLUS_V2_OBSERVED_02_READY_2026-12-16.md)
integrates sender TCP counters, WLAN state, sensor copies, kernel error
counts and a separate USB request to stop the workload. Thirteen ARM64 VM
cases cover normal completion, observation loss, three partial responses, a first-byte timeout
and recovery behavior. The reviewed v174 backend retains the resident
worker and all previous receipts.

The [observed service 02 run](docs/reports/S22PLUS_V2_OBSERVED_02_RUN_2026-12-16.md)
closed NO_PROOF after 404.734 s. The host received no Wi-Fi switch request.
USB observation, CPU and HTTP measurements were never established.
The original owner observed Download, restored BOOT and verified seven
health checks. The physical trigger remains unknown. No replay.

[USB-first station 02](docs/reports/S22PLUS_V2_EARLY_USB_02_READY_2026-12-16.md)
separates the first wireless request from USB access. The isolated RAM
diagnostic distinguishes seven module insertions, interface setup, AP
association, DHCP, address readback, gateway and local send from host
receipt. Thirteen station cases and three return controls ran in ARM64 VMs.

The [station 02 run](docs/reports/S22PLUS_V2_EARLY_USB_02_RUN_2026-12-16.md)
authenticated USB before the first wireless module. All 27 signed stages
and one matching 164-byte UDP packet reached the host. Original Android
passed seven health checks in 151.573 s from start. The single attended
approval is consumed. Both earlier service failures remain unexplained.

**Current goal.** Transition the short FYG8 service to unattended V2
operation while keeping the validated recovery owner. The [first integrated
service](docs/reports/S22PLUS_V2_BRIDGE_02_READY_2026-12-16.md) has a
separate attended registration. Seventeen ARM64 VM cases covered the
28-stage startup, HTTP and SSH service, observer loss, partial GETs,
control loss and return requests. The 170 s LAN window completed in
both the normal and missing auxiliary observer cases. The VM evidence
does not establish physical recovery.

The [USB1 service run](docs/reports/S22PLUS_V2_BRIDGE_02_RUN_2026-12-16.md)
closed NO_PROOF. All 117 host samples found no USB device. Neither station
nor workload admission occurred. The worker restored original Android and
verified all seven health checks at 225.416 s. The operator reported no
physical intervention. Screen state and the initiating return mechanism
remain unknown. The boot and approval are consumed. The service binary also used a different NCM serial from the
station-derived host plan. That defect would reject a present device but
does not explain the absence of enumeration.

On the same ARM64 kernel, configfs creation and NCM function linking
succeeded with all four combinations of private mounts and a local socket.
No physical controller was bound. The offline service identity matches
the pilot capture and rejects the station-only capture.

The [service identity comparison](docs/reports/S22PLUS_V2_LINK_01_RUN_2026-12-16.md)
closed NO_PROOF after a [fresh qualification](docs/reports/S22PLUS_V2_LINK_01_READY_2026-12-16.md).
The seven USB fields matched the transferred BOOT. All 117 endpoint
captures were absent, and the candidate port remained unattached in
3,016 paired samples while the stock port detached and returned.
USB authentication, the signed startup sequence and workload never
completed. The worker restored original Android once and passed all
seven health checks at 226.315 s. The trigger remains unproved.
The approval and candidate are consumed. V2 unattended operation is
still unregistered.

The [parallel startup comparison](docs/reports/S22PLUS_V2_PARALLEL_H0_2026-12-16.md)
ran 14 isolated ARM64 VM cases. Wi-Fi-side DHCP and a distinct diagnostic
datagram completed without the USB NIC when the VM recorded progress
locally. The physical USB1 protocol still waits for USB permission and
per-stage acknowledgements. USB HS and PCIe0 PHYs share a regulator.
Physical concurrency, actual wireless association and return remain untested
for this design. No device authority or registration changed.

**Priority.** Isolate the USB regression before introducing parallel
startup. The [seven-run comparison](docs/reports/S22PLUS_V2_USB_REGRESSION_H0_2026-12-16.md)
found four authenticated successes, one study with no USB probe, then
two integrated studies with no endpoint. A nine-case virtual USB sweep
reached authenticated hello on both paths and separated descriptor and
authentication failures. The real failure remains unresolved.

The [STA1 control run](docs/reports/S22PLUS_V2_CONTROL_01_RUN_2026-12-16.md)
reproduced enumeration, NCM, authentication, 27 signed events and the
matching 164-byte LAN receipt with the [original station executables](docs/reports/S22PLUS_V2_CONTROL_01_READY_2026-12-16.md).
An endpoint disappeared in the first USB inventory during automatic
return. No original transfer was intended at that point. The existing
attended recovery owner restored A once. All seven final checks passed
at 243.236 seconds. No unattended return claim. This candidate and grant
are consumed.

The [ready pair trial](docs/reports/S22PLUS_V2_READYFD_01_RUN_2026-12-16.md)
preserved USB enumeration, NCM, authentication, all 27 signed events
and the matching 164-byte datagram. The [inert socket pair](docs/reports/S22PLUS_V2_READYFD_01_READY_2026-12-16.md)
alone did not reproduce the earlier missing endpoint in this run.
The initial host USB inventory stopped again during return. The same
attended owner restored A once and passed seven checks at 166.007 s.
The operation and approval are consumed. No automatic recovery credit.

The [reread comparison](docs/reports/S22PLUS_V2_REREAD_01_RUN_2026-12-16.md)
closed healthy in 152.364 s with automatic original BOOT restoration
and all seven checks. The measured NCM node was entry 15 of 17. The
departure occurred during verification after an empty enumeration.
The existing empty-census path continued. The [new first-inventory
reread](docs/reports/S22PLUS_V2_REREAD_01_READY_2026-12-16.md) was not
exercised on hardware. It passed three offline cases with this owner's
retained evidence. Keep that distinction and the older integrated USB
non-enumeration open. The candidate and approval are consumed.

The [USB causal comparison](docs/reports/S22PLUS_V2_USB_CAUSAL_DESIGN_2026-12-16.md)
found both integrated returns near 149 s after experimental transfer.
Two distinct guest waits and opposite simulated route decisions can
end at the same 120 s deadline. No guest checkpoint identifies the
failed branch. Both virtual ready-pair arms reached authenticated USB
with the expected difference in mount visibility. Physical routing,
full-system emulation of the switch and a handset comparison remain open.

The [mount comparison](docs/reports/S22PLUS_V2_MOUNTNS_02_READY_2026-12-16.md)
has one pre-authorization change, a private mount namespace in the
observation child. Candidate 01 was held offline. The actual kernel
cannot find firmware through a child-private alias. Candidate 02 uses
the same RAM firmware directory after USB authorization. Three guest
boots with synthetic firmware verified the lookup difference. This
downstream issue does not explain the two missed USB enumerations.

The [mount trial](docs/reports/S22PLUS_V2_MOUNTNS_02_RUN_2026-12-16.md)
enumerated 60.837 s after the experimental transfer. NCM, USB
authentication, 27 signed steps and the matching 164-byte datagram
succeeded. Original BOOT was restored automatically and seven checks
passed at 152.809 s. No initial inventory reread was exercised. This
candidate and its one-operation approval are consumed. The two earlier
integrated failures remain unexplained.

The [listener trial](docs/reports/S22PLUS_V2_LISTENER_01_RUN_2026-12-16.md)
enumerated 60.821 s after the experimental transfer. NCM, authentication,
27 signed steps and the 164-byte receipt succeeded. Original BOOT was
restored automatically. All seven checks passed at 152.456 s. Neither
release messaging nor a matched inventory reread was exercised. This
candidate and its one-operation approval are consumed.

The [serial H0 comparison](docs/reports/S22PLUS_V2_SERIAL_H0_2026-12-16.md)
found identical configfs write order. Only write 9 of 16 differs. Both
serials fit the kernel and the successful pilot used LINK's value.
STA1 needs USB to deliver the route record. The older retained UDC
reader rejects both closed tasks. No serial candidate was built or run.

The [LINK_02 trial](docs/reports/S22PLUS_V2_LINK02_RUN_2026-12-17.md)
matched USB NCM 61.940 s after transfer. The signed USB trace stopped at
`interface-start` (16/28 stages). The passive receiver classified `ATTACHED`
with zero datagrams. The pre-auth failure branch remains VM-only evidence.
The service result was `NO_PROOF`. The original owner restored BOOT once
and all seven health checks passed at 190.540 s. The task and approval are consumed.

**Next question.** Does changing only the normal post-auth firmware path
from the private alias to `/network/fw` allow the station to report
`interface-configured`? The [namespace comparison](docs/reports/S22PLUS_V2_MOUNTNS_02_READY_2026-12-16.md)
supports this hypothesis. The handset did not establish a firmware error.
Hold the serial comparison. No new device authority, reread, replay or session.

See the [earlier archive comparison](docs/reports/S22PLUS_PLATFORM_2026-12-16.md)
and [handset prerequisites](docs/reports/S22PLUS_TWELVE_HOUR_PREP_2026-12-14.md).

For a resumed cycle, take the first unmet in-scope question. State the
changed comparison and stopping condition in the existing topic note.
A healthy negative calls for a changed comparison. After three equal failures,
move the approach to the end with a `PARKED` note and its reason. Insert new
items with their reason where the evidence warrants. Respect earlier stop conditions.
Mark a device item done only on a matching closed run and link its report.
Keep one next decision here and move extended history to the reports.

### Evidence and deferred topics

The original numbers below identify prior roadmap items. Their order does
not override an operator hold, a newer priority or an unresolved recovery.

1. **Watchdog qualification (attended).** **DONE.** [W12 r5](docs/reports/S22PLUS_W12_R2_PREFLIGHT_2026-12-12.md#attended-w12-r5-result) closed NO_PROOF on December 13. The three same-boot records confirm receipt of step 00, successful module load and WREG1 SKIP_CONDUIT before the UID or watchdog status query. One candidate and one original BOOT transfer ended with healthy rooted FYG8 at +120.46 s. W12 through r5 are consumed. [FYG8 discovery replay](docs/reports/S22PLUS_W12_R2_PREFLIGHT_2026-12-12.md#fyg8-version-discovery-and-w12-conduit-observation) reproduced the skip through a failed SMCCC version feature query. The [attended conduit observation](docs/reports/S22PLUS_W12_R2_PREFLIGHT_2026-12-12.md#attended-w12-conduit-result) is consumed. It confirmed cached SMCCC 1.0, conduit NONE and PSCI method smc on the same kernel and DTB, then restored healthy original Android at +117.77 s. No watchdog was opened. Both the registrar and the subsequent UID dispatch depend on the same conduit. [Offline discovery comparison](docs/reports/S22PLUS_W12_DISCOVERY_H0_2026-12-13.md) confirmed two separate checks and reproduced UID and STATUS delivery in a synthetic FYG8 guest. P437 provides historical status evidence only. The [attended W12 guest snapshot](docs/reports/S22PLUS_W12_GUEST_SNAPSHOT_2026-12-13.md#attended-guest-snapshot-result) is consumed. All eight CPU contexts matched the FYG8 UID and returned zero STATUS result and flags. One original BOOT transfer and seven final checks restored healthy Android at +120.87 s. Shared object identity and timer behavior remain unproved. The [attended W12 lifecycle](docs/reports/S22PLUS_W12_LIFECYCLE_2026-12-13.md#attended-lifecycle-result) passed and is consumed. All 14 acknowledged keepalives returned fresh active status with flags 0x80000001. Both disabled checks passed across the 33-second dwell. One candidate and one original BOOT transfer ended in healthy rooted Android at +217.46 s. [Retained W3 comparison](docs/reports/S22PLUS_W12_LIFECYCLE_2026-12-13.md#w3-comparison-and-next-decision) rejected all 14 active samples offline. The [attended W3 trial](docs/reports/S22PLUS_W3_2026-12-13.md#attended-w3-result) is consumed. It closed NO_PROOF after the authenticated Wi-Fi switch decision. All 118 checks found no USB network device. No TLS permit or stall followed. The original owner restored BOOT once and verified healthy rooted Android at +230.46 s. The [W3 USB diagnostic successor](docs/reports/S22PLUS_W3_USB_2026-12-13.md#attended-w3-usb-result) is consumed. Three keepalives and a pending CPU 7 stall attempt preceded an authenticated request from a different boot. The host refused re-entry, observed Download and restored the original BOOT once. Healthy rooted Android returned at +218.18 s. The operator confirmed hands-off return without Upload or RDX. The session runner reports W3 QUALIFIED. The physical reset cause remains unproved. No session grant was recorded.
2. **Autonomous base candidate.** **DONE.** The [first unattended handset run](docs/reports/S22PLUS_SESSION_FIRST_PREFLIGHT_2026-12-14.md#first-handset-result) closed ANDROID_CLOSED_HEALTHY on December 14 after 16 progress acknowledgements and verified watchdog disarm. The original BOOT returned automatically and all seven final health captures passed. The [base VM](docs/reports/S22PLUS_SESSION_BASE_VM_2026-12-13.md) and [initial qualification](docs/reports/S22PLUS_SESSION_BASE_QUALIFICATION_2026-12-13.md) provide the build lineage. Use the successful base for fresh candidates. The first handset owner is consumed.
3. **Display output and panel off.** **Panel off DONE.** [Two closed runs](docs/reports/S22PLUS_SESSION_OLED_2026-12-14.md#panel-observation) reached drained/DONE. The operator saw the screen dark in the 45 s service experiment. The 30 s display was unobserved. A visible test pattern in the splash buffer at `0xb8000000` (1080x2340 a8r8g8b8, stride 4320) remains untested. Keep any static image under 10 minutes at full brightness.
4. **Hands-off return robustness.** The [five consecutive normal returns](docs/reports/S22PLUS_SESSION_IDLE_2026-12-14.md#return-and-health) criterion was met on December 14. None needed a host recovery or continuation. These runs did not force the historical Download census or USB re-enumeration races.
5. **Rebooting panic.** Add `panic=` with a reboot value plus lockup detectors to the base kernel, so that a panic reaches a reset without waiting for the watchdog bite. Done when one induced oops returns hands-off.
6. **Idle power.** [Guarded WFI versus PSCI comparison](docs/reports/S22PLUS_SESSION_IDLE_2026-12-14.md#handset-observations) completed. All eight CPUs entered state 1, with 99.202% pooled residency and 34 rejections. Battery temperature and net charge power were recorded in both arms. System power savings remain unmeasured. The matched WFI control used the new kernel with state 1 disabled. A [v161 remote repeat](docs/reports/S22PLUS_REMOTE_IDLE_2026-12-14.md#handset-result) closed healthy with all eight CPUs entering state 1 again, 99.187% pooled residency and 24 rejections. Keep deep idle opt-in under the watchdog.
**CPU performance priority.** Additional idle power optimization is paused at the operator’s request. The [CPU baseline](docs/reports/S22PLUS_CPU_DVFS_2026-12-14.md#baseline) measured active schedutil scaling on all three groups and a healthy automatic Android return. The [temporary performance comparison](docs/reports/S22PLUS_CPU_DVFS_2026-12-14.md#short-governor-comparison) confirmed five governor restorations and reduced CPU 0/4/7 probe times by 79.21%, 61.78% and 54.97%. [Eight fully busy workers](docs/reports/S22PLUS_CPU_DVFS_2026-12-14.md#full-load-and-protective-stop) reached the 70 °C experiment cutoff after 3.594 s. All workers stopped and Android returned automatically. The [48-second comparisons](docs/reports/S22PLUS_CPU_DVFS_2026-12-14.md#sustained-comparisons) reached 45.5 °C on CPUs 0–3 and 50.6 °C with staggered work on CPUs 4–7 as well. Staggering raised aggregate throughput 27.12% over four continuous workers. All five returns closed automatically. Keep schedutil. A device thermal throttle was not established. That series did not test long-duration stability or application-level gains.

**CPU service follow-up.** [Installed SSH and HTTP comparison](docs/reports/S22PLUS_SERVER_LOOP_2026-12-14.md). Owners 19–21 returned automatically with exact health. At 52 s the staggered workers completed 27.05% more aggregate operations than CPUs 0–3 alone. Active local HTTP p95 was 3.94 versus 1.75 ms. Keep schedutil, prefer 0–3 for latency-sensitive background work, and reserve staggered bursts for throughput. All 234 local HTTP and 15 LAN SSH reads verified. The current 82 s service and 240 s owner cannot test a ten-minute continuous run. Reverse-order matched repetitions and representative LAN throughput remain open before adopting the faster profile.

**Long CPU and LAN.** [Recovery, timing, CPU and network evidence](docs/reports/S22PLUS_SUSTAIN_2026-12-14.md). Same-boot goal met. Owner 32 completed 609.996 s on CPUs 0–3 with 600 s verified paced LAN at 2.0945 Mbps, HTTP p95 17.179 ms, peak 48.7 °C and +0.064% final versus initial minute throughput. No sampled ceiling drop. Owners 22–32 all closed healthy and 8,144 captures were rechecked. Lease released. Maximum bandwidth and long-term reliability remain unmeasured.

**Nine-hour preparation (H0 only).** [Design](docs/reports/S22PLUS_NINE_HOUR_H0_2026-12-14.md) and [short ARM64 VM integration](docs/reports/S22PLUS_NINE_HOUR_PREFLIGHT_2026-12-14.md). The VM crossed 825 s and sequence 255 with four workers, served verified HTTP for 1296.793 s, and stopped on a separate late control loss. Sensor timing and timer handoff remain unqualified on the handset. No task, approval change or scheduled run. The proposed 35,100 s budget is inactive.

**Short meter integration (H0 only).** [ARM64 builds and VM results](docs/reports/S22PLUS_METER_INTERLEAVE_H0_2026-12-14.md). The 180 s asynchronous meter pair (board init 6e1276a0) passed all eight VM cases and two injected faults. The separate guard derivative 96d4e5f5 issued intercepted return requests after 90.417 s of sample age and after 1.010 s with its observer blocked. In the integrated VM, the same guard ran alongside 179.998 s CPU and 170 s LAN. Normal and stop paths sealed with zero virtual writes and reached the intercepted return. Physical recovery and long timers remain open. No registration or device action.

**Twelve-hour service preparation (H0 only).** [Single-boot plan, simulated load, VM results and hold points](docs/reports/S22PLUS_TWELVE_HOUR_PREP_2026-12-14.md). Two unregistered BOOT packages passed isolated parsing. The new VM crossed sequence 255 and verified 1,290 s of isolated LAN. The 43,210 s build parked at the injected stop after 161 active checks, sealed B with zero virtual writes and reached an intercepted return at 842.196 s. A second boot of the same virtual image was refused with a copied consumed receipt and requested intercepted return at 32.041 s. Only the accelerated fixture covered all twelve hours. The pre-activation receiver passed the archived ARM64 transport tests, a second stop at 161 active checks and isolated VM replay. A 400 ms GET interval leaves at least 4 MiB for other logs under the stated row-size assumption. The revised short VM verified 425 bodies in 170 s. The one-shot guest requires a DHCP offer of at least 43,425 s. The host observed a 7,200 s lease, and the phone's offer is unknown. In two isolated 180 s ARM64 VM trials the station renewed four times. In two other VMs the server was stopped after one renewal. Both withdrew their address at guest 151 s and reached the intercepted return more than 26 s before expiration. The two handset images still require a single sufficiently long lease. V1 remains unchanged. Candidate review and enrollment, attended recovery qualification, a matching live controller and operator grant are pending. No phone operation or scheduled start.

7. **Clock and power-domain cleanup.** Remove `clk_ignore_unused` and `pd_ignore_unused` one consumer at a time. Done when both are gone with Wi-Fi, USB, UFS and SSH healthy. The [three guarded performance runs](docs/reports/S22PLUS_SERVICE_PERF_2026-12-14.md#hardware-results) returned healthy on December 14. Each yielded five CPU, memory, direct file read and verified LAN SSH samples. All 19 observed leaf clocks and the one observed domain were already off. No disable was attempted. Both boot flags remain and the effect of actual gating is unmeasured. The [post-DCS comparison](docs/reports/S22PLUS_PANEL_POWER_2026-12-14.md#hardware-results) verified ICC zero in owner 12 and ICC zero plus device runtime suspend and NOM vote 256 → 0 in owner 13. [Owner 11](docs/reports/S22PLUS_PANEL_POWER_2026-12-14.md#interrupted-control-return) needed attended original-owner recovery after a USB inventory departure. Both subsequent returns were automatic, without triggering the new bounded reread. All three closed healthy. The combined medians for local compute, copy and direct reads stayed within 0.36% of control. Deep residency fell 0.282 percentage points. Keep release opt-in pending display wake, shared consumers and input-power verification.
8. **USB route ownership.** Explain why the gadget needs the MAX77705 `COM_USB` write, and move it into the owning kernel driver. Done when the route works without the userspace write.
9. **Wi-Fi endurance.** Hold continuous Wi-Fi and SSH for the guardian limit, with periodic replies and reconnection, and record failures.
10. **Kernel slimming.** Trim the arm64-defconfig base to what g0q uses. Done when the trimmed kernel passes the base candidate checks.

Outside the session (needs its own contract scope): 5c resident uptime past the guardian, Android retirement, and any item that needs a denylisted effect.

## Open questions carried forward

- **Wi-Fi on installed Debian.** Association, gateway traffic and public HTTPS passed on the RAM station. The installed-root handset subsequently passed gateway traffic and authenticated wireless LAN SSH. One directed reconnection has a three-session handset pass. A second handset observation verified ten minutes of continuous Wi-Fi with eleven wireless SSH replies. Longer operation remains open. See the [phase-one report](docs/reports/S22PLUS_MAINLINE_PHASE1_2026-12-02.md), [archived investigation notes](docs/archive/roadmaps/S22PLUS_WIFI_RESEARCH_GOAL_NOTES_2026-12-02.md) and [detailed Wi-Fi experiments](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md).
- **USB routing.** One `COM_USB` write is sufficient, but why the gadget
  needs it, and which kernel component should own it, are unproved. Before
  the route write, the first USB response depended on a physical replug
  ([ML048](docs/reports/S22PLUS_MAINLINE_ML048_NO_REPLUG_RUN_2026-11-11.md)).
- **Hands-off return.** Route-timer run 6 needed one host-side recovery step
  for a usbfs census race at the Download transition. During the December 5 file export the return observer also stopped at USB re-enumeration. The operator confirmed Download and the original owner completed recovery. Resolve this dependency before relying on that path without attendance.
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
userspace migration merely to prove the new boot path. Display rendering, desktop,
camera, telephony, sensors beyond the required telemetry and system suspend are optional later work. Boot-time OLED shutdown is part of the server goal.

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
   and the lifecycle of one useful Debian-managed service. Show synchronized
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
