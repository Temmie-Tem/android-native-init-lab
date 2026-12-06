# S22+ Debian arm64 package lifecycle in QEMU

**Result — PASS, host VM.** One QEMU system process booted the retained ARM64
kernel three times against one writable sparse copy of the installed Debian
ext4 model. The guest requested two real machine reboots. The host did not
replace the disk or restart QEMU between stages. A RAM PID 1 ran the checks
in a child rooted in the installed Debian filesystem. The guest network was
disabled. The package source was the previously qualified local Debian arm64
archive for tree 2.2.1-1. Its SHA-256 was checked before installation.

| Boot | Action | Verified evidence |
| --- | --- | --- |
| A | Simulate then install the single local package using apt-get. | Initially absent. Installed version 2.2.1-1, tree ran and listed the test data, package audit clean. File and boot identity recorded on the disk. ext4 unmounted before reboot. |
| B | Recheck and run the retained tree, then remove it using apt-get. | A new boot ID, same independent data file, installed version and package verification passed. The removal simulation selected only tree. Its executable disappeared, dpkg reported no installed package, and audit passed. ext4 unmounted before reboot. |
| C | Mount the disk read-only and check the deletion. | A third distinct boot ID, no tree executable or installed state, clean package audit, and the original data value survived. Guest unmounted ext4 and powered off. |

The final filesystem passed host e2fsck -fn. The original retained disk still
matched the sparse digest recorded by the earlier [resident VM qualification](S22PLUS_RESIDENT_QEMU_QUALIFICATION_2026-12-03.md).
This first exercise covers local install and removal. The December 5 network/service result follows below. Conffile purge and a handset package transaction remain open.

The host also qualified allocated-block backup and restoration on a separate copy
of the original model for the [read-only backup proposal](../plans/S22PLUS_NATIVE_DATA_READONLY_BACKUP_PROPOSAL_2026-12-04.md).
Private raw serial output, guest program, package and kernel provenance, three
boot identities and restoration evidence are under
`workspace/private/outputs/s22plus-resident-m4-apt-h0-20261204/`.

## Signed APT installation and HTTP service after reboot (December 5)

One ARM64 QEMU process booted twice from one writable disposable copy of the verified handset file restore. On A the installed Debian userspace verified the official Debian trixie arm64 InRelease and package index, then used apt-get to install the previously absent lighttpd 1.4.79-2. The isolated guest fetched the signed index and package over HTTP from a host mirror of Debian archive bytes obtained over HTTPS. Host gpgv, the release index hash and package hash were checked independently. APT's simulation selected only lighttpd. The post-install dpkg audit passed. The installer policy suppressed an immediate daemon start. The guest saved its configuration and a fresh content value, unmounted ext4 and requested a normal machine reboot.

The mirror was stopped before boot B. No host command launched the daemon. The installed SysVinit entered runlevel 2 using persistent inittab and Debian's rc and package-provided startup link. The fixture selected only that link in the disposable root and used a persistent static network setup on an isolated virtio network. The ready check verified the PID 1 executable, changed boot ID, package version, daemon executable and www-data UID. A host client received HTTP 200 and the exact saved content through a loopback-only forwarded port. The guest verified the access log, stopped lighttpd and remounted its root read-only before poweroff. Read-only e2fsck passed, and the initial restored image retained its original sparse digest.

The VM used a RAM bootstrap, a static address and HTTP for the signed repository. Public DNS/TLS from the installed handset, physical UFS package writes, and sustained availability still need their own evidence. During installation APT could not open a pseudo-terminal for its terminal log; the serial output, exit status, package state and HTTP response were verified. The first host mirror transport closed after InRelease. A new private VM copy used a fresh local mirror connection per guest TCP connection; all three archive requests completed.

Private evidence and the exact host and guest fixtures are in `workspace/private/outputs/s22plus-resident-apt-http-33PSVf2w/run-_84mrfmx/`. The adjacent mirror retains the signed Debian inputs.

## Installation alongside the existing boot services

A new disposable ARM64 guest used the same signed mirror and restored root.
The fixture left the original inittab in place and kept every pre-existing
runlevel 2 service enabled. It added a virtio address under
`/etc/network/interfaces.d` and an observation hook invoked by the existing
rc.local. After installation the guest rebooted on the same disk, with the
package mirror closed. Installed SysVinit entered runlevel 2, Debian's packaged
lighttpd ran as www-data, and a host HTTP client received 200 and the exact
saved content. The guest requested normal Debian shutdown. Read-only e2fsck
passed.

All eight original runlevel 2 start targets survived. The new tree included
`S01lighttpd`; the existing lab-usb target moved from `S02lab-usb` to
`S01lab-usb`. The inittab contents matched byte-for-byte. A handset APT
transaction must account for this legitimate update to an existing service
link as well as the newly installed package files. The individual health of
all eight services was outside this check.

The first host check stopped on a sparse-extent fingerprint, which includes
allocation layout. A second trial compared the source's logical nonzero pages
by position and byte content; that digest matched before and after. Its checker
then stopped on the changed lab-usb priority. The offline close reopened the
retained disk, compared every service link target, checked the HTTP access
log and the saved content against the initramfs token, and reran read-only
e2fsck. Both host exits are preserved. The [verified result](../../workspace/private/outputs/s22plus-apt-original-sysv-kbwzSu8B/run-r36jdtfn/verified-original-boot.json)
refers to the second trial, with no additional guest boot for that close.


## Persistent SSH identity alongside the HTTP service

On December 5 a client pinned the Ed25519 public host key already present on the restored Debian disk before boot. On two distinct ARM64 boots, ordinary Debian SysVinit automatically started the installed sshd and lighttpd. The client authenticated as lab (UID 1000) and read both the current boot ID and the exact application bytes over SSH. The boot IDs matched the serial observations and differed across the reboot. Both HTTP requests returned 200 and the same saved bytes. On each boot the client rejected an incorrect server key and the server denied an unknown client key. The guest requested its own reboot and final shutdown on a timer. Read-only e2fsck passed and the source disk's logical digest stayed unchanged.

The test used a private copy of the existing APT service disk, one VM-only client credential, the existing static virtio network, and two loopback forwards. Only the public host key was exported to pin the client. The first fixture mistakenly set FIFO inode types on its two replacement files and was stopped. The passing run used a fresh copy and verified regular-file types as well as permissions before boot. The [two-boot result](../../workspace/private/outputs/s22plus-resident-ssh-reboot-5CwtGSVP/verified.json) covers installed service startup and identity across a VM reboot. WLAN renewal, handset startup without the development PC and physical file retention remain open.


## Installed Debian APT write workload

On December 5 an ARM64 guest ran the package installation from its installed SysVinit boot on a disposable copy of the verified handset restore. APT used its ordinary on-disk locations for lists, caches, logs and the dpkg database. Its source was the isolated signed Debian mirror. The guest requested a clean reboot. On the next installed boot the mirror was offline and the packaged service returned the exact saved content over HTTP. The source disk remained unchanged and the working disk passed read-only e2fsck.

| Interval between guest syncs | Completed block writes | Data written |
| --- | ---: | ---: |
| Signed package index update | 66 | 146.61 MiB |
| Package plan, lighttpd install and dpkg audit | 431 | 48.36 MiB |
| Service configuration and saved file | 15 | 0.12 MiB |

The QEMU trace recorded 195.86 MiB submitted over both boots, including startup and shutdown. The disk allocated a net 138.98 MiB and 128 inodes relative to the source, including the VM boot fixtures. The resulting package list occupied 56,177,790 bytes. The two APT binary caches occupied a further 87,568,202 bytes. The offline checker first expected a compressed list filename. Inspection showed the installed configuration retained the uncompressed Packages file, and the checker read it from the completed disk. The [measurement](../../workspace/private/outputs/s22plus-resident-apt-io-bvP9Om5R/run-wla5r65v/measurement.json) includes the per-phase guest counters and whole-VM block trace totals.

The existing M4 exception admits one designated service file and its ext4 metadata, with a 60-second maximum write window. Package management requires distinct permission for package metadata, service configuration, maintainer scripts and shutdown I/O on the selected native_data volume. This measurement can size the next experiment. Physical UFS timing, write amplification, and the upper bound for other packages remain unmeasured.


## Offline configuration after an interrupted installation

On a disposable copy of the restored disk, installed SysVinit started the test. The guest synced the application data before the package change. APT downloaded the signed-index-selected lighttpd archive and dpkg unpacked it. When dpkg reported the exact version as unpacked, the host killed that VM process before configuration or clean shutdown. The retained superblock had the ext4 needs_recovery flag. The host stopped the package mirror and removed its forwarding rule.

A second VM process used the same disk and boot image. On its first boot the guest found the original application data, an unpacked package, and a matching dpkg audit diagnostic. The fixture ran dpkg configuration for lighttpd, verified installed status and an empty audit, wrote the test service configuration, and requested a normal reboot. The next installed boot served the original data over HTTP. Three distinct boot IDs were observed. Final read-only e2fsck passed and the source restore retained its logical digest. The [run result](../../workspace/private/outputs/s22plus-apt-recovery-7XQVIWSt/run-00h3yymd/recovery.json) binds the boot sequence to the private serial and service records.

This qualifies the unpacked-before-configuration state for this package in an ARM64 virtual block device. The host remained powered through the VM stop. Loss of UFS volatile cache, interruption during unpack, and handset recovery have separate failure modes. The handset's current read-only and single-file owners cannot configure packages or replay an ext4 journal.


## Direct official HTTPS and read-only service boot

On December 5 one ARM64 VM booted twice with the identical kernel, initramfs and disposable ext4 disk. The disk started from the verified handset file restore with the independently verified M4 service value added to model the current handset. The first scan checked the original tree. Installed Debian fetched trixie InRelease, the arm64 package index and lighttpd 1.4.79-2 directly from the official Debian HTTPS endpoint, with the original CA store, archive keyring and a TCP-only guest forward. The unprivileged download ran on a read-only root. A separate worker checked the release, index and package in RAM before the writable install. Offline APT installed only lighttpd. Both the clean first-boot release and next boot matched the qualified installed tree, including the existing M4 file.

After an ordinary machine reboot, a different boot ID ran the package's existing SysV runlevel entry under installed Debian PID 1. The model checked the installed service identity, its saved configuration and read-only ext4. The host received HTTP 200 and the exact fresh 65-byte file. The service stopped and the final read-only filesystem check passed. An independent VM test also attached the disk read-only at the hypervisor and counted zero guest write requests. The handset WLAN, its physical UFS gate and the two-boot Android return remain separate qualification work. [Two-boot result](../../workspace/private/outputs/s22plus-apt-handset-h0-flip0CGm/combined-_m_vcwvt/result.json) · [Read-only boot write trace result](../../workspace/private/outputs/s22plus-apt-handset-h0-flip0CGm/readonly-b-5m6lflc1/result.json) · [Host LAN DNS and TLS result](../../workspace/private/outputs/s22plus-apt-handset-h0-flip0CGm/bound-dns-https.json)

## First official HTTPS handset trial (December 6)

The FYG8 S22+ received the candidate BOOT once. The host opened the authenticated LAN listener and received no first-boot datagram before the observation deadline. It issued no package write permit. Package acquisition, installation, the Debian-to-Debian reboot and HTTP retrieval therefore have no handset result. The original owner restored Android BOOT once and validated all seven final health captures. The operation closed as NO_PROOF and ANDROID_CLOSED_HEALTHY after 1,075 seconds. [Closure and raw evidence index](../../workspace/private/outputs/s22plus-official-apt-attended-h0-20261205-1/task-1/closed.json)

The station script invokes iw from the early RAM root. Both iw and wpa_cli require /lib/ld-linux-aarch64.so.1 there. The candidate provides the loader under /run/net/lib and creates the interpreter link inside the supplicant chroot only. Reopening the transferred initramfs and exercising its helpers in an isolated ARM64 VM reproduced ENOENT for both. Adding the directory and interpreter link made both version commands succeed, including on the exact candidate kernel. This identifies a packaging defect. There is no handset stage receipt establishing the last instruction executed. The next candidate should carry the link and retain this package-level check alongside the existing APT two-boot evidence. [Reproduction](../../workspace/private/outputs/s22plus-apt-station-loader-h0-vfFtIqK5/result.json) · [Corrected package check](../../workspace/private/outputs/s22plus-apt-station-loader-h0-vfFtIqK5/fixed-result.json)

## Why the APT host saw no first packet

The December 5 handset had started Wi-Fi **from the installed Debian root** after reading the M4 service file. The December 6 APT image starts Wi-Fi **from the initial RAM root** to learn the boot phase before opening UFS. Both transferred BOOT archives contain the same kernel, DTB, seven station modules, five firmware and regulatory files, sixteen network libraries and the same station executables and lease script. The changed UFS module loads after the first authenticated exchange. The only changed station-script instruction disables interface IPv6 after the first successful `iw` check. [Reopened BOOT archives and closure comparison](../../workspace/private/outputs/s22plus-apt-wlan-comparison-m7fSPRH5/comparison.json)

In installed Debian the absolute interpreter path resolves to the same loader bytes carried by the APT image. In the APT image only the supplicant's child root has the interpreter link. The parent executes `iw` and `wpa_cli` before DHCP. Linux returns ENOENT when it cannot open their requested ELF interpreter. The dynamic linker's library search starts later. Both A and B use this same early station. [Linux execve](https://man7.org/linux/man-pages/man2/execve.2.html) · [Dynamic linker search](https://man7.org/linux/man-pages/man8/ld.so.8.html)

| Evidence | Result and limits |
| --- | --- |
| Mainline handset, December 4–5 | The ten-minute trial authenticated 11 WLAN and three USB SSH sessions. On the later file-readback image, the host received the DHCP lease notice at grant +119.69 s, finished SSH at +120.06 s and received the release datagram at +120.20 s. The APT listener uses a different UDP port on the same host interface. [Ten-minute handset result](S22PLUS_TEN_MINUTE_WIFI_H0_2026-12-04.md#handset-verification-of-early-return) · [Readback](../../workspace/private/outputs/s22plus-lan-reply-attended-h0-20261205-1/task-1/closed.json) |
| Package trials | The vendor-kernel P462 handset installed embedded `hello` using dpkg and ran it after reboot. P463's USB APT host parser stopped before package acquisition. The mainline APT VM fetched from official Debian, rebooted and served the exact 65-byte file over HTTP. Its adapter replaces `board_station()` with a preconfigured virtio interface and supplies test routes. This left early RAM execution outside that VM's coverage. [P462](S22PLUS_DEBIAN_PACKAGE_P462_RUN_2026-10-27.md) · [P463](S22PLUS_DEBIAN_APT_P463_RUN_2026-10-27.md) · [VM adapter](../../workspace/private/outputs/s22plus-apt-handset-h0-flip0CGm/board-final-model.py) |
| Paired ARM64 VMs on the transferred kernel | Identical diskless fixtures ran the packaged network tools. With the original layout `iw` returned shell status 127 on all 45 attempts. Adding the directory and one interpreter link produced an nl80211 query, a cross-root supplicant status response, DHCPACK, gateway echo and one authenticated HELLO/JOIN on the APT port. The virtual interface and supplicant test driver substitute for physical PCIe, Broadcom and WPA2 association. [Original](../../workspace/private/outputs/s22plus-apt-wlan-comparison-m7fSPRH5/as_shipped/result.json) · [Link added](../../workspace/private/outputs/s22plus-apt-wlan-comparison-m7fSPRH5/with_link/result.json) |
| Corrected package and routes | Rebuilding and reopening the RAM archive preserved all 71 original members and added `/lib` and `/lib/ld-linux-aarch64.so.1 -> /run/net/lib/ld-linux-aarch64.so.1`. All seven executables' dependency chains resolve in their intended root. The packaged route script opened and removed its two destination routes and the isolated resolver received the one expected DNS question. This test had no public egress. [Package check](../../workspace/private/outputs/s22plus-apt-wlan-comparison-m7fSPRH5/package-result.json) · [Route check](../../workspace/private/outputs/s22plus-apt-wlan-comparison-m7fSPRH5/with_link_routes/result.json) |

Claude Opus 5.5 challenged the version-only test, the archive identity and whether past SSH success covered UDP. After seeing the paired results and the previous handset datagrams, it accepted the missing interpreter as a blocker. Its suggested literal Debian `/lib -> usr/lib` alias failed on the actual RAM layout, which has no installed `/usr/lib` tree. The direct link to the carried loader passed. The spent run has no pre-HELLO device receipt, so the first step that actually failed on the handset is still unknown. Physical association under the new startup order and delivery to the new UDP port remain open. [First review](../../workspace/private/outputs/s22plus-apt-wlan-comparison-m7fSPRH5/opus/critique-answer.txt) · [Second review](../../workspace/private/outputs/s22plus-apt-wlan-comparison-m7fSPRH5/opus/rejoinder-answer.txt) · [Package controls](../../workspace/private/outputs/s22plus-apt-wlan-comparison-m7fSPRH5/package-result.json)

The host kernel enumerated the same Download generation later used by the original owner at grant +595.66 s. The restoration intent followed at +1017.17 s, **421.51 s later**, and all seven Android health checks completed by +1075.15 s. The LAN observer had a cutoff of +1015 s. A first-boot write permit already required a time **strictly earlier than +160 s** to leave the full write window, potential second-boot fallback and Android reserve. The earlier VM issued that permit at +98.72 s. The radio and public fetch on this handset have no such timing measurement. A future pre-permit timeout could hand control back to the existing recovery observer once writes become impossible. USB appearance alone grants no restore action. [Kernel and owner clock comparison](../../workspace/private/outputs/s22plus-apt-wlan-comparison-m7fSPRH5/host-timing.json) · [Budget and VM timestamps](../../workspace/private/outputs/s22plus-apt-wlan-comparison-m7fSPRH5/comparison.json)

The direct loader link was then packaged into a fresh BOOT with its own authentication key and TLS clock window. Of 71 donor members, 70 are byte- and metadata-identical. The remaining member is the RAM init, compiled from the identical board program with only those two per-trial parameters changed. The two new members match the tested directory and interpreter link. Two independently serialized AP archives matched, the boot image contained the exact initramfs once, and the isolated Odin parser accepted the BOOT-only archive with zero device actions. This prospective candidate still needs enrollment against the spent closure and an attended grant. [Fresh BOOT comparison and Odin result](../../workspace/private/outputs/s22plus-apt-ram-link-oiwheyxf/candidate-result.json)

The next handset measurements are the existing authenticated first contact, write permit, and HTTP result after reboot. The candidate retains the port, guest fallback and storage limits. If no first contact arrives again, a fresh DHCP transaction tied to this handset boot can place the station past its first association check. A previously cached AP lease cannot date that progress.

## Independent Carbon comparison (December 6)

Gemini 4 Carbon High first received the handset sequence and the VM adapter description with the Opus conclusion and loader tests withheld. It ranked early RAM station startup first, with two candidates inside that stage. One was the parent/child root's loader, mount or control socket setup. The other was a failure writing the IPv6 setting added after `iw`. It also raised loss on the new UDP port or AP isolation. The first CLI request timed out while the provider was still working. The independent answer came from the same Carbon conversation before it received the withheld results. [First evidence brief](../../workspace/private/outputs/s22plus-apt-carbon-eUqq4puk/blind/prompt.txt) · [Carbon's independent answer](../../workspace/private/outputs/s22plus-apt-carbon-eUqq4puk/retry/answer.txt)

The shipped kernel has IPv6 and proc sysctl built in. Its forced kernel command line contains no IPv6 override. PID 1 mounts its parent proc read/write, and the station writes `/proc/sys/net/ipv6/conf/wlan0/disable_ipv6` after its managed-interface check and before starting the supplicant. On the actual kernel with the interpreter link and a virtual interface, the original instruction changed the value from 0 to 1, followed by DHCPACK and an authenticated HELLO. Making just that sysctl read-only in a second disposable guest produced EROFS after `iw` succeeded, followed by zero DHCP ACKs and zero HELLOs. This identifies how to recognize the alternative and verifies that the normal packaged path succeeds on the virtual interface. The handset's first failed step remains unobserved. [Bound configuration and source order](../../workspace/private/outputs/s22plus-apt-carbon-eUqq4puk/source-checks.json) · [Ordinary proc](../../workspace/private/outputs/s22plus-apt-carbon-eUqq4puk/ordinary-proc/result.json) · [Injected read-only sysctl](../../workspace/private/outputs/s22plus-apt-carbon-eUqq4puk/injected-readonly/result.json)

The production receiver, exercised with synthetic signed inputs and a simulated clock, recorded HELLO and sent JOIN at grant +159, +160 and +161 seconds. Only the +159 case admitted the subsequent write. A wrong authentication tag at +161 and a guest-time-invalid HELLO each left a raw receive record. The closed handset trial recorded only listener start and a timeout. The write cutoff or a bad key at the receiver cannot, by themselves, explain that record. The prior handset sender sent one-way notifications. The APT guest sends its first request once and needs the authenticated reply to proceed. [Receiver boundary cases](../../workspace/private/outputs/s22plus-apt-carbon-eUqq4puk/late-contact.json) · [UDP delivery semantics](https://man7.org/linux/man-pages/man7/udp.7.html)

After receiving the loader comparison and the ordinary sysctl result, Carbon accepted the missing absolute interpreter path as a definite defect, withdrew the IPv6 hypothesis as a reason to change the image, and found no second required fix. It also withdrew its initial inference that another LAN peer's failed port probe would falsify a handset failure. We qualify its claim of physical causation. The shipped station cannot pass `iw` when reached, and the spent handset recorded no earlier stage. An AP's fresh DHCP ACK alone would still leave handset lease acceptance, gateway echo and delivery to the PC open. Blocking `getrandom()` before the guest sends its single HELLO is another possible source of delay with no timing evidence from this boot. An external probe during the real one-shot listener would itself be recorded and could end the trial on failed authentication. The success cases give no reason to introduce that probe as an admission condition. [Carbon's follow-up](../../workspace/private/outputs/s22plus-apt-carbon-eUqq4puk/challenge/answer.txt) · [Linux getrandom](https://man7.org/linux/man-pages/man2/getrandom.2.html)

Carbon emphasized that a timely HELLO still has to leave room for UFS admission, tree verification and the signed HTTPS fetch. The retained two-boot VM measured **97.005 s from host JOIN intent to the guest's write request arriving at the host**. The handset has no measurement for that interval. Compare those two existing records on the next attended trial. If the request arrives at or after the +160 s cutoff, the WLAN exchange has already succeeded and the host can identify the later interval without changing a timer. The revised UFS module passed its host-VM load controls and has yet to run in this physical APT transaction. [Timing and review record](../../workspace/private/outputs/s22plus-apt-carbon-eUqq4puk/discussion.json) · [UFS module controls](../../workspace/private/outputs/s22plus-apt-handset-h0-flip0CGm/storage-r2/test-phase.json)

## Handset result with the RAM interpreter link

The successor received an authenticated WLAN HELLO at grant +60.458 s, reporting guest uptime 19.259 s. The host recorded its JOIN intent at +60.467 s. Offline decoding verified the HMAC, boot phase A, task, initial block, complete-tree digest and signed clock against the packaged guest inputs. The guest's HELLO follows station association, DHCP and a gateway echo. This is the first physical evidence for that sequence in the RAM-first APT image. Delivery of JOIN back to the guest has no separate receipt.

No ADMIT request arrived before the +160 s write cutoff or by the end of the observation. No package write permit was issued. UFS admission, signed HTTPS acquisition, installation, reboot into the installed service and HTTP remain unproved in this trial. The carrier waits until guest BOOTTIME 60 seconds to start UFS, another 40.741 seconds after the guest timestamp in HELLO. The last packet cannot distinguish failure to accept JOIN, UFS admission or tree verification, and acquisition failure. A next test should distinguish these read-only stages before changing the write budget.

The host kernel saw Download on the bound port again at +595.08 s. Original BOOT restoration completed at +1018.795 s. The one candidate transfer and one original BOOT transfer closed with all seven rooted Android health captures at +1073.470 s. The formal service outcome was NO_PROOF and the terminal state was ANDROID_CLOSED_HEALTHY. [Closure and canonical timeline](../../workspace/private/outputs/s22plus-apt-ram-link-attended-h0-20261206-1/task-1/closed.json)

## Read-only APT stage qualification

The diagnostic uses the same Wi-Fi endpoint and a fresh authentication key. The guest echoes the JOIN challenge, then reports successful UFS identity, read-only mount, original tree verification, route preparation, release metadata download, release signature verification, package download and hash checks, offline verification, and clean zero-write release. Each completed step is authenticated against the same boot, task and station. The host retains its last verified receipt if a later step or the network fails. The guest uses the module's closed B media mode throughout and stages the package in RAM.

An ARM64 QEMU guest booted a hypervisor-read-only copy of the restored Debian disk. It fetched the official HTTPS data and completed all ten receipts through the production collector. A wrong first-block digest stopped a second guest after JOIN. A third guest downloaded genuine InRelease and then deliberately corrupted its signed plaintext in RAM. Debian's signature checker rejected it, and the host retained exactly six receipts through the download. Virtual storage and a virtual network adapt the board-specific drivers. The matched final case covers signed package acquisition and zero-write release. The handset's radio, UFS and return still require their own run. [Three VM runs and raw records](../../workspace/private/outputs/s22plus-apt-stages-kstwfCz4/stage-summary.json)

Retained traffic tests covered altered task, boot, sender, ordering, challenge, authentication, missing or wrong acknowledgments and deadline. The receiver rejects UFS completion before the physical 60-second floor and admits eligible late evidence up to the 555-second fallback. Boundary tests used correctly authenticated messages and rechecked all three VM sequences. [Receiver controls](../../workspace/private/outputs/s22plus-apt-stages-kstwfCz4/stage-wire-controls.json) · [Time boundary controls](../../workspace/private/outputs/s22plus-apt-stages-kstwfCz4/stage-time-controls.json)

## Handset read-only acquisition and release

All ten authenticated stage receipts were verified on the FYG8 handset on December 6. The PC received HELLO at grant +51.241 s and the handset's acknowledgement of JOIN at +51.284 s. UFS identity passed at +101.508 s, the read-only mount at +101.560 s, and the original Debian tree at +104.382 s. The guest reported its fetch route ready at +104.438 s, the official Debian InRelease download at +104.788 s and signature verification at +104.859 s. It completed acquisition and hash verification of the pinned arm64 lighttpd 1.4.79-2 package at +110.155 s. Independent offline verification completed at +110.477 s, followed by an ordinary unmount and sealed unchanged first block with zero writes at +110.677 s.

The original owner transferred candidate and original BOOT once each. Restoration completed at +118.732 s and seven rooted Android health checks closed the run at +173.483 s. The raw receipts reproduced AUTHENTICATED_READONLY_APT_STAGES and the terminal state was ANDROID_CLOSED_HEALTHY. This establishes physical acquisition and trust verification with the read-only B media gate. The preceding A-mode trial still has no intermediate observation after the host's JOIN. The remaining service milestone requires the separately admitted A-mode write transaction, a normal reboot and an exact HTTP file read. [Handset closure and raw evidence index](../../workspace/private/outputs/s22plus-apt-stages-attended-h0-20261206-1/task-1/closed.json)
