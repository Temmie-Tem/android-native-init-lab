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

## Staged APT installation qualification

The new two-boot carrier reuses all nine read-only acquisition checkpoints and their authenticated WLAN replies from the successful handset diagnostic. Except for the new init, every member of its read-only donor archive matches. The added file is the original qualified package application script. A tenth guest message confirms receipt and validation of the single write permit. The guest rechecks its remaining apply and clean-release time before opening the bounded native_data write window. Installation completion requires an ordinary unmount, sealed original-owner counters and verification of the allowed post-install tree. Boot B uses the same BOOT and a distinct boot ID. The packaged SysV service must return HTTP 200 with the exact saved 65 bytes from its read-only root.

An ARM64 QEMU guest downloaded the signed official Debian inputs, recorded all nine acquisition stages, accepted the permit and installed lighttpd 1.4.79-2. The guest rebooted, started packaged lighttpd as www-data under installed SysVinit and served the saved file. Captured accounting was 461 completed virtual writes and 1,596 4-KiB blocks on A, with zero writes on B. The final filesystem passed read-only fsck. The guest's virtual network and virtual disk model the board-specific drivers. Two separate guests used hypervisor-read-only disks. Deliberate signature corruption stopped after the metadata download. A late admission stopped after offline verification and before a write permit. The same final receiver reproduced the 6-, 9- and 13-milestone prefixes, and rejected altered authenticated fields, timing, boot identity, B writes and HTTP content. [VM qualifications](../../workspace/private/outputs/s22plus-apt-install-staged-F9wHL6sT/qualification.json) · [Retained progress checks](../../workspace/private/outputs/s22plus-apt-install-staged-F9wHL6sT/partial-controls.json)

Review of the staged decoder found that it could accept an impossible ordering on boot B. The final live and retained receivers now require the boot's admission to follow HELLO, its release to follow the HTTP observation, and the sealed release timestamp to precede 540 seconds. Replaying the original signed VM records and five signed timing controls through both paths confirmed the correction. The guest and BOOT bytes used in the VM qualification are unchanged. [Clock controls](../../workspace/private/outputs/s22plus-apt-install-staged-F9wHL6sT/b-clock-controls.json)

## Handset installation trial through release signature verification

The S22+ accepted JOIN at grant +51.81 s. The host verified its UFS identity, read-only mount, original Debian tree, fetch route, InRelease download and signature. The seventh progress request arrived at +104.35 s. The host recorded its matching ACK intent. The collection then timed out at +1015 s with no raw eighth request, no write permit and no B boot. The package installation and rebooted HTTP milestones remain open. The preceding read-only handset trial completed this same acquisition script and verified the package. [Physical closure and raw evidence](../../workspace/private/outputs/s22plus-apt-install-staged-attended-h0-20261206-1/task-1/closed.json)

The production collector records each in-window datagram before authenticating it. A host-only replay of the same receiver with the VM key recorded an invalid eighth request and withheld the ACK, recorded and acknowledged a valid one, and recorded neither when no packet was supplied. A snapshot of the running owner at +710.817 s found an empty receive queue and zero socket drops. There is no packet capture or guest exit status establishing whether the handset accepted the seventh ACK, completed its package worker, or sent an eighth request which was lost upstream. The PC independently downloaded matching pinned index and package bytes during the run. [Receive controls](../../workspace/private/outputs/s22plus-apt-install-staged-F9wHL6sT/receive-boundary-controls.json) · [Socket snapshot](../../workspace/private/outputs/s22plus-apt-install-staged-F9wHL6sT/active-owner-listener-snapshot.json) · [PC archive check](../../workspace/private/outputs/s22plus-apt-install-staged-F9wHL6sT/host-archive-availability-during-run.json)

The original owner restored Android BOOT once at +1018.775 s and verified seven original Android health captures by +1073.433 s. The candidate transferred once. The run closed NO_PROOF and ANDROID_CLOSED_HEALTHY. A further diagnostic should distinguish entry into the package worker and its bounded exit status from loss of the single progress datagram.

## What seven receipts establish

We re-opened both transferred BOOT archives and verified their signed progress with the respective host decoders. The same 73 initramfs entries, including the Wi-Fi startup, APT configuration and package scripts, appear byte-for-byte in both. The install image changes the init program and adds the package application script. The kernel, DTB and storage module match. The read-only worker, its namespace setup and its wait code also match in the two retained C sources. No installation process starts before the write permit. The first boot's authenticated receipt proves that the original Debian tree and the official InRelease signature passed. [Physical comparison](../../workspace/private/outputs/s22plus-resident-direction-Kd1sQmg3/physical-comparison.json)

On the install attempt the host recorded the correct reply address and port 6.4 ms after receiving stage 7. The read-only handset took 5.296 s from stage 7 to 8. The install attempt had another 55.65 s in which a new write permit could fit and the collector kept receiving until grant +1015 s. There is no handset receipt for ACK 7 or worker exit on that boot. The kernel logged the bound port's Download re-enumeration at +595.297 s. The recovery owner obtained its exact Download ticket at +1015.646 s and began the original BOOT transfer at +1017.256 s. The roughly seven minutes between re-enumeration and transfer are a separate cost of this unsuccessful run. A kernel event by itself cannot authorize recovery. [Owner timings and host observations](../../workspace/private/outputs/s22plus-resident-direction-Kd1sQmg3/physical-comparison.json)

Three fresh ARM64 QEMU guests booted the install code against separate hypervisor-read-only copies of the restored Debian disk. Each used the same collector and an isolated virtual LAN, with two guest-side boundaries written to the VM serial log. For the index failure case, the fixture changed one expected SHA-256 and the real APT helper rejected the downloaded index. For the two loss cases, the test link discarded one authenticated datagram. All three guests produced exactly the handset's seven-stage prefix and no ADMIT or write permit. All three virtual filesystems passed read-only fsck. [VM results and per-case evidence](../../workspace/private/outputs/s22plus-resident-direction-Kd1sQmg3/vm/boundary-results.json)

| Single fault in the model | Guest accepted ACK 7 and started the worker | Worker completed package verification | Host recorded stage 8 |
| --- | --- | --- | --- |
| Return path dropped ACK 7 | No | No | No |
| APT helper rejected the compressed index hash | Yes | No | No |
| The link dropped the guest's valid stage 8 before the collector | Yes | Yes | No |

All three outcomes fit the handset's record. A parser rejection on receipt has a different signature in the retained controls. Even a successful local UDP send would leave reception on the handset open. In the injected hash failure the child's exit code was 100, while PID 1 printed its own errno 2. A future failure report needs the child's exit status or signal and the last operation. The two index files and the package together occupy 66,142,750 bytes, below the shared 192 MiB RAM cache limit. Both images disable APT's binary package caches. Peak memory use and radio conditions on the handset remain unknown. [Linux send(2)](https://man7.org/linux/man-pages/man2/send.2.html)

A fourth read-only VM tested a proposed inference from network traffic. The fixture changed one expected mode in the package worker's local check of its sources file. The guest accepted ACK 7 and entered the worker. The check exited with status 1 before the script's first index HTTPS invocation. The collector again retained seven stages. Even a monitor at the gateway could observe no new HTTPS connection in that case. Packet absence cannot establish that the seventh ACK was lost. [Pre-network control](../../workspace/private/outputs/s22plus-resident-direction-Kd1sQmg3/vm-pre-network/board-vm-b3w08c4z/result.json)

## Decision for the persistent service

Claude Opus 5.5 and Gemini 4 Carbon High independently reviewed the same anonymized hardware and VM evidence. Each first preferred a signed bundle to isolate the outstanding install and reboot. Each then received the other's actual answer, the three model counterexamples and the measured handset timings. Both revised their recommendation to one changed direct-HTTPS install. Opus selected a success or failure outcome in the existing stage-8 position. Carbon preferred a separate one-way worker message and optional AP capture. Carbon withdrew its inference from absent HTTPS, and Opus withdrew the suggestion to repeat terminal receipts after checking the ordered collector. Carbon's first client call timed out and its independent answer was obtained in the same conversation before the exchange. [Discussion provenance](../../workspace/private/outputs/s22plus-resident-direction-Kd1sQmg3/discussion.json) · [Opus rebuttal](../../workspace/private/outputs/s22plus-resident-direction-Kd1sQmg3/opus/rebuttal.txt) · [Carbon rebuttal](../../workspace/private/outputs/s22plus-resident-direction-Kd1sQmg3/carbon/challenge/answer.txt)

The first useful service still requires a handset install and an ordinary reboot of the same image. A staged alternative could carry the official InRelease, Packages index and package in RAM and have the handset verify the Debian archive key, index hash and package hash before installation. This would isolate persistence and startup from another large network fetch. It would leave a direct online installation in the same transaction unproved. The operator selected that online behavior, and the preceding read-only handset trial already supplies the relevant acquisition comparison. [Debian archive authentication](https://manpages.debian.org/trixie/apt/apt-secure.8.en.html#SIGNED_REPOSITORIES)

Use one changed online candidate. Reuse the existing LAN exchange, allow one authenticated terminal result at the stage-8 position for an ACK timeout or worker error, and preserve the first failing operation and the real child exit status or signal. The guest can stop immediately on local failure. Diagnostic delivery should never open the media, grant a retry or add a wait to a successful install. Check that the media stays read-only after a signed failure or a late or missing write permit, including when the terminal report is lost. Reuse the established full-path reference for the positive control, including sealed install state, distinct boot ID, SysV service and exact HTTP bytes. If the changed trial again ends without discriminating evidence before a permit, stop repeating the integrated design and offer the independently verifiable staged install as a separate milestone. No change to an execution path or device permission is made by this decision.

This choice reuses the existing bound endpoint and avoids adding an observer to the access point. Complete loss of Wi-Fi can still hide the final result. Optimizing the time spent in recovery is a separate host-side opportunity if the original owner can obtain the exact ticket earlier and retain its no-replay guarantees. Neither that work nor a new diagnostic partition is a prerequisite for testing the service. Independent normal startup, LAN reconnect, sustained service under battery and charging limits, and recoverability after failed boot or update remain the later resident acceptance criteria. [Current server roadmap](../../GOAL.md#current-route-to-a-usable-server-december-6)

## Eighth-stage terminal result and handset readiness

The BOOT-qualified guest uses the existing eighth progress slot for either package acquisition success or one authenticated terminal failure. A real timeout waiting for ACK 7 has no worker exit code. For a package worker that ended, PID 1 reports the last bounded operation marked in the RAM cache together with the actual exit code or terminating signal from the worker or its namespace wrapper. A shell exit of 137 remains an exit of 137. On failure the guest sends once without waiting for a reply. The host records the raw slot before authentication. A verified failure ends collection before a positive eighth ACK or any write permit. Loss of the terminal packet leaves the last authenticated prefix. [Guest changes](../../workspace/public/src/mainline/s22plus_root_handoff_h0/resident/apt_stage8_guest.patch) · [Paired decoder controls](../../workspace/private/outputs/s22plus-apt-stage8-result-F3Cc7EFV/wire-controls.json)

The successful arm64 QEMU case downloaded the signed official Debian metadata and arm64 lighttpd 1.4.79-2 over HTTPS. After the one authorized VM write window and clean release, the same image booted with a distinct boot ID. Installed SysVinit started lighttpd and an HTTP client received the exact saved 65 bytes with status 200. The storage model counted 461 completed writes over 1,596 4-KiB blocks on boot A and zero writes on B. The post-run filesystem passed read-only fsck. The guest's network and storage drivers are virtual in this test. [Two-boot and negative results](../../workspace/private/outputs/s22plus-apt-stage8-result-F3Cc7EFV/qualification.json)

| Induced condition on read-only virtual media | Retained observation | Write permit |
| --- | --- | --- |
| ACK 7 dropped on its return path | ACK 7 receive timeout, no child status | None |
| APT helper rejected the compressed index hash | Index download, exit 100 | None |
| Local sources-file preflight failed | Preflight, exit 1 | None |
| Namespace package worker killed during the index step | Index download, signal 9 | None |
| Terminal packet dropped | Seven authenticated stages, cause unknown | None |
| Damaged InRelease signature or late write admission | Six or nine authenticated stages respectively | None |

The independent review covered revision 117, the exact BOOT, candidate owner, both decoders and v124 connector. The newly registered task passed the fixed Android identity, root and original partition health checks. Its proposal covers one 1800-second attended attempt with the original recovery owner. At preparation it had zero controls, transfers and grants. [Independent review](../../workspace/private/outputs/s22plus-apt-stage8-result-F3Cc7EFV/independent-review.json) · [Attended proposal](../../workspace/private/outputs/s22plus-apt-stage8-result-attended-h0-20261206-1/task-1/proposal.json)

## Handset package acquisition and write-permit acceptance

The attended FYG8 trial completed the eighth stage successfully. The handset accepted JOIN at grant +52.820 s, verified the UFS disk and read-only Debian tree, and reported a valid official InRelease signature at +104.854 s. At +116.622 s it reported the completed package download and verification, 11.768 s after the signature. Offline verification completed at +116.746 s. The owner received ADMIT at +116.930 s and sent one write permit. At +116.986 s the guest authenticated its acceptance. All ten progress records and their host reply intents revalidated. [Closed run](../../workspace/private/outputs/s22plus-apt-stage8-result-attended-h0-20261206-1/task-1/closed.json)

No raw boot-A release reached the collector by +1015 s. The full retained decoder verifies the sequence through the tenth ACK intent and then stops at the missing release. The guest emits its tenth progress message before receiving that ACK, opening the write window, mounting read-write, running the installer, sealing counters and checking the resulting tree. Consequently actual write count, dpkg completion and saved content on the handset remain unknown. The owner issued no normal reboot acknowledgement and received no boot-B HELLO or HTTP response. The scientific result is NO_PROOF. The single operation is consumed. [Raw evidence index](../../workspace/private/outputs/s22plus-apt-stage8-result-attended-h0-20261206-1/task-1/raw-index.json)

The host kernel recorded the bound port's Download re-enumeration at +595.864 s. The recovery owner obtained its exact Download ticket at +1015.664 s. Original Android BOOT restoration ran once from +1017.292 to +1018.825 s and all seven rooted Android health captures passed by +1073.984 s. The terminal state is ANDROID_CLOSED_HEALTHY. This restores the Android boot path and leaves the Debian data outcome open. [Canonical timeline](../../workspace/private/outputs/s22plus-apt-stage8-result-attended-h0-20261206-1/task-1/timeline.json)

The next discriminating observation is a separately scoped, read-only inspection of native_data with journal replay disabled. Check filesystem state, the dpkg entry for lighttpd 1.4.79-2 arm64, the SysV startup link, the service configuration and the hash of the 65 bytes specific to this transaction. The known pre-install PC restore and the successful QEMU disk were checked using read-only debugfs. Their expected package and file states are distinguishable, and the authenticated JOIN supplies this handset run's expected file hash. This PC comparison performed zero reads of the handset disk. If the dataset is dirty or only partially installed, record that state before selecting any repair. [Readback reference](../../workspace/private/outputs/s22plus-apt-stage8-result-F3Cc7EFV/handset-readback-reference.json)

## Mountless cold package inspection qualification

The stock Android inspection opens the exact FYG8 LU0 native_data block node with O_RDONLY and O_EXCL and reads ext4 through a bounded libext2fs I/O manager. No filesystem journal is replayed. The only mount is a private tmpfs for the verified reader. The two passes use the same descriptor. A dirty, orphaned or recovery-needed volume yields superblock evidence only. On clean media the host compares the package status/version/architecture, numbered pending dpkg updates, exact SysV start link, configuration digest and this handset transaction's 65-byte content. A match describes the inspected fields. Service startup still requires its own evidence. [Reviewed reader](../../workspace/public/src/mainline/s22plus_root_handoff_h0/apt_inspect/reader.c)

Seven ARM64 system VM cases exercised absent files, a matching install, a different 65-byte value, a partial dpkg status with a pending update, a dirty superblock, a foreign UUID, and a matching fixture using the handset filesystem geometry and features. All virtual disks were read-only. A further system VM used the actual FYG8 shell, toybox, linker and libraries to stream the same ELF into a private RAM mount and inspect the physical-geometry fixture. The parent mount stayed intact. Actual Android SELinux and the handset filesystem state remain for the attended run. [VM results](../../workspace/private/outputs/s22plus-apt-cold-inspect-TzyAAcsl/qemu.json) · [Stock bootstrap qualification](../../workspace/private/outputs/s22plus-apt-cold-inspect-TzyAAcsl/stock-h0/qualification.json)

Revision 118 and the standalone attended reader passed independent review. Preparation checked fresh original Android health through the existing seven captures. The proposal allows one 300-second read and zero BOOT transfers, service starts or persistent data writes. [Exact approval proposal](../../workspace/private/outputs/s22plus-apt-cold-inspection-attended-20261206-1/proposal.json)

## Physical cold readback of the installed service

The original Android remained on the same boot throughout the attended inspection. The mountless reader opened the identified native_data block node read-only and exclusive. Both passes found clean ext4 and the same results. The dpkg record was `install ok installed` for arm64 lighttpd 1.4.79-2, with zero numbered pending updates. The SysV link `/etc/rc2.d/S01lighttpd` pointed to `../init.d/lighttpd`. The 346-byte configuration matched the PC reference. The 65-byte `/var/www/s22-apt-server/retained.txt` matched the digest derived from this handset's signed installation transaction. The reader returned success, both seven-capture Android health brackets passed, and there were zero native_data write operations or BOOT transfers. [Physical inspection result](../../workspace/private/outputs/s22plus-apt-cold-inspection-attended-20261206-1/run/result.json)

This directly establishes the persisted package, startup registration, configuration and content. The installation run still lacks its signed release and rebooted HTTP response. The next milestone is to boot the installed service with a separately qualified read-only candidate and retrieve the saved file over the LAN. Reuse the observed post-install state and transaction hash.

## Physical read-only service boot

The fresh FYG8 boot sent an authenticated phase-B HELLO 36.9 s after candidate transfer launch, at 10.4 s of Linux uptime. The host recorded its signed JOIN reply intent 9.4 ms later. Its task, token, first-block digest and expected tree matched the installed reference. The next expected report, ADMIT, follows JOIN receipt, read-only UFS admission, the ext4 mount and the installed-tree comparison. No ADMIT reached the collector. It issued no service permission or LAN HTTP GET. This leaves service startup, HTTP content and final storage counters unverified. The earlier physical inspection remains evidence for the persisted installation and file. [Protocol evidence](../../workspace/private/outputs/s22plus-cold-service-attended-h0-20261206-1/task-1/operation-0001/io-mainline-evidence/apt)

The host kernel logged Download re-enumeration on the bound port at candidate launch +580.3 s. After the collection deadline the existing recovery owner identified Download, transferred the original Android BOOT once and verified all seven rooted health captures. The operation closed at grant +1075.75 s with one candidate transfer, one original transfer and scientific status NO_PROOF. For a successor, reuse the existing authenticated progress reports at JOIN acceptance, UFS admission, read-only mount and tree verification before changing lighttpd or its installation. [Terminal closure](../../workspace/private/outputs/s22plus-cold-service-attended-h0-20261206-1/task-1/closed.json) · [Canonical timeline](../../workspace/private/outputs/s22plus-cold-service-attended-h0-20261206-1/task-1/timeline.json)

## Read-only cold service progress qualification

The successor uses the original authenticated progress exchange for four checks before service admission. The first report follows validation of the phase-B JOIN fields. The remaining reports follow read-only UFS binding, a checked ext4 ro,noload mount, and comparison of the installed tree with its expected digest. Each message carries the current task, boot, challenge, ordinal, file token and guest time. The decoder can recover a contiguous authenticated prefix after interruption. A reply intent records a host action. Only a subsequent guest message shows that the guest advanced beyond the acknowledgement.

| ARM64 VM case | Last authenticated report | Service result |
| --- | --- | --- |
| Normal installed root | Tree verified | SysVinit started lighttpd. One HTTP 200 returned the expected 65 bytes. The final release recorded zero write commands and blocks. |
| Wrong first-block digest in JOIN | None | Admission stopped before the first report. |
| UFS binding failure | JOIN accepted | No permission or GET. |
| Mount failure | UFS bound | No permission or GET. |
| Wrong installed file | Mounted read-only | No permission or GET. |
| First ACK dropped after recording the reply intent | JOIN accepted | The guest timed out waiting for the ACK. No permission or GET. |

Only the early init changed within the ramdisk. The kernel, DTB, modules, installed-file reference, fixed LAN GET and original Android recovery are inherited from the previous cold boot. The private qualification retains both the old and new VM results and the refreshed host LAN interface binding. This qualification covers the VM and the packaged candidate. The physical outcome requires the separately attended owner. [Candidate qualification](../../workspace/private/outputs/s22plus-cold-stages-h0-20261206/qualified-delivery.json)

## Physical read-only progress through the ext4 mount

The attended FYG8 run produced three authenticated stage reports. At Linux uptime 10.015 s the guest had accepted the bound JOIN. At 60.207 s it had opened and identified the read-only UFS partition. At 60.257 s it had mounted the expected ext4 root with journal replay disabled. The host recorded its stage-three ACK intent 8.22 ms after receiving the report. No fourth report, service permission, HTTP request or release record was present at closure. The final write counters and response content therefore remain unmeasured. The retained decoder independently reconstructed the three-stage prefix. [Authenticated stage records](../../workspace/private/outputs/s22plus-cold-stages-attended-h0-20261206-1/task-1/operation-0001/io-mainline-evidence/apt)

The unobserved interval starts with receipt of the third ACK and includes the tree scanner, comparison against the installed reference, the final digest check and delivery of the fourth report. The historical QEMU wrong-content case stopped at the same observed stage. That case demonstrates one possible cause. The handset supplied no scan error or mismatched path. A scoped successor can reuse the existing failure response pattern to distinguish an ACK timeout from a scanner or comparator failure before service admission. Keep the installed-tree acceptance criterion and the existing installation.

Download re-enumerated on the bound port at candidate launch +580.36 s. The original recovery owner observed exact Download and completed its single original Android BOOT transfer at grant +1019.03 s. All seven final rooted Android health captures passed at +1073.44 s. The one-operation owner closed with scientific result NO_PROOF and terminal state ANDROID_CLOSED_HEALTHY. [Closure](../../workspace/private/outputs/s22plus-cold-stages-attended-h0-20261206-1/task-1/closed.json) · [Timeline](../../workspace/private/outputs/s22plus-cold-stages-attended-h0-20261206-1/task-1/timeline.json)

## Cold tree terminal diagnostic

Claude Opus 5.5 and Gemini 4 Carbon High both identified mount ACK loss and tree comparison failure as observationally indistinguishable in the preceding handset run. Both suggested an object ordinal so the host can map a mismatch to its known reference. The signed trace contains the third report and its ACK intent, with no subsequent receipt. The original reader found clean ext4. The actual tree rows exclude timestamps and include ownership, mode, links, size, content, target and extended attributes. Each guest request is one-shot. Both missing ACK and known comparator failure can wait for the same timed Download fallback. These checks narrow the relevant hypotheses. [Private consultation results](../../workspace/private/outputs/s22plus-cold-verdict-h0-20261206/consultation.json)

The new candidate reuses the authenticated fourth progress slot. An observed ACK3 timeout, failed scanner or comparator, or final digest mismatch generates at most one terminal message. A comparator mismatch can name the one-based ordinal of a known object and affected fields, or classify a missing, unexpected or duplicate object. No filename or file bytes are sent. The host decodes the ordinal against the sealed reference. A terminal cannot earn stage-four credit, trigger a reply, open service permission or cause a GET. Silence remains an unknown cause. A successful fourth report follows the original complete installed-tree acceptance check.

Seven ARM64 VM runs covered the successful SysV HTTP 200 with the exact 65 bytes and zero writes, an intentionally altered body (reference row 9191, content field), scanner exit 23, comparator signal 9, dropped mount ACK, final digest mismatch and dropped terminal. The terminal-loss case retained three authenticated stages without a failure classification. None of the six negative cases issued the service permission or a GET. Original and modified comparator ELF files were independently reproducible. Only init and the comparator differed across the two initramfs member sets. Independent review qualified the exact BOOT and connector. The host LAN adapter's current interface index was rebound to the same interface identity and address. [VM and candidate evidence](../../workspace/private/outputs/s22plus-cold-verdict-h0-20261206/qualified-delivery.json) · [Reviewed capability](../../workspace/public/src/device-action/bindings/s22plus_mainline_cold_verdict_v1_review.json)

## Handset identifies the boot dependency file

The physical S22+ acknowledged JOIN at Linux uptime 10.429 s, reported read-only UFS binding at 60.177 s and confirmed the ext4 ro,noload mount at 60.218 s. At 62.991 s the host received the signed terminal form in slot four. Revalidation against the task, peer key, boot, token, sequence and expected tree identified reference row 114 as `etc/init.d/.depend.boot`. The comparator exited 65 and reported a difference in the content field alone. On this boot the guest had advanced past the third ACK and completed its tree scan. The host sent no fourth ACK or service permit and made no HTTP request. The first differing row terminates the comparison, so later rows and final storage counters remain unverified. [Authenticated terminal result](../../workspace/private/outputs/s22plus-cold-verdict-attended-h0-20261206-1/task-1/operation-0001/terminal.json)

The pre-install baseline recorded 1,068 bytes for this file. The authorized post-install reference uses the 781-byte file generated in the qualifying VM. The previous two-boot, staged cold-boot and verdict-model ext4 copies all retain the same reference digest. The size and metadata fields matched on hardware. The report carries no actual file bytes or digest. It establishes neither an ordering difference nor a change in required dependency edges. A bounded read-only comparison of this one file can distinguish those possibilities before any change to the installed-tree policy. The earlier mountless package, startup link, configuration and 65-byte content observations stand. [Expected tree rules](../../workspace/private/outputs/s22plus-cold-verdict-h0-20261206/delta-rules.json)

The original recovery owner observed exact Download and finished restoring Android BOOT at grant +606.081 s. All seven final rooted Android health captures passed at +660.918 s. The single approved operation is consumed with one candidate transfer and one original BOOT transfer. The service test closed NO_PROOF and the device closed ANDROID_CLOSED_HEALTHY. [Closed operation](../../workspace/private/outputs/s22plus-cold-verdict-attended-h0-20261206-1/task-1/closed.json) · [Canonical timeline](../../workspace/private/outputs/s22plus-cold-verdict-attended-h0-20261206-1/task-1/timeline.json)

## Mountless boot dependency file comparison

The PC reference was extracted from the retained successful ARM64 service disk and matched the 781-byte digest in the prior install delta. It declares 16 TARGETS, one INTERACTIVE member and 29 direct prerequisite pairs across 12 rules. The new inspection runs on the original rooted Android and reuses its fixed shell-v2 transport, RAM-only unshared mount, LU0 native_data binding, bounded read-only ext4 I/O and Android health brackets. Only the compiled dependency-file reader is streamed. It opens the filesystem without mounting it or replaying the journal. It returns the exact bytes of the one named, regular, single-link file only after matching two passes on clean ext4. The host checks length and SHA-256, saves the private file, and compares the declared targets, interactive members and directed prerequisites. A declaration or prerequisite order change is reported separately. Graph equality alone does not establish identical service scheduling.

Nine read-only ARM64 system VM cases ran the Android shell and toybox from the FYG8 image, the same private staging script and the new static ELF against disposable physical-geometry ext4 images. Cases included an identical file, reordered statements and lists, one replaced edge at the same byte length, changed interactive membership, whitespace only, unsupported syntax, dirty ext4, a symlink and an oversized file. The single-edge fixture removed mountkernfs.sh and added mount-configfs as a prerequisite of udev. The ordering case retained all 29 direct dependencies. Unsupported syntax preserved the private original and gave no graph verdict. Dirty, symlink and oversize cases yielded no retrieved file. Six clean fixture outputs survived extraction byte-for-byte. The previous reader, compiled without the new profile, reproduced the same legacy binary before and after the source change. VM device aliases and namespace are synthetic; physical ADB, Magisk and Android security policy are exercised only by the separately approved owner. [Qualification](../../workspace/private/outputs/s22plus-depend-boot-h0-20261206/qualification.json) · [PC reference](../../workspace/private/outputs/s22plus-depend-boot-h0-20261206/reference.boot)

## Handset boot dependency readback

The attended Android reader retrieved the same 781 bytes in both mountless samples of clean native_data. The host re-decoded the raw capture and verified the private copy. The PC digest is `f3c4c1a042b74b5e156bb6d3c47090cff219ac6accb9fae7dceff4a94a3d09e2`; the handset digest is `b75dde7544dfdd0ad68cace053575ac65564c3beffff9a3271c04e48603a7c14`. Both contain the same 16 TARGETS, the single INTERACTIVE member udev, 12 dependency rules and 29 direct prerequisites. Every individual rule line matches byte-for-byte, including the order of its prerequisites. The TARGETS list and the placement of rule lines differ. For example, brightness and networking exchange positions in both the target list and the rule sequence. This establishes the reason for the first row mismatch. Actual boot scheduling and service startup still require their own observation. [Private handset file](../../workspace/private/outputs/s22plus-depend-boot-attended-20261206-1/run/depend.boot) · [Comparison and health brackets](../../workspace/private/outputs/s22plus-depend-boot-attended-20261206-1/run/result.json)

Rooted Android health passed all seven captures before and after. The boot identity and protected partition hashes matched across the inspection. The owner recorded zero native_data writes and zero BOOT transfers. The next candidate can bind the exact recovered dependency-file digest at this path and retain the complete tree check for every other object. A new service boot requires separate qualification and attended approval.

## Service boot with the recovered file reference

The new cold-boot candidate uses the physical SHA-256 for the content of `etc/init.d/.depend.boot`. Every remaining expected row and metadata field equals the previous install reference. The unchanged comparator checks the entire installed tree, including every listed prerequisite file, before SysVinit may start the service. Both the host JOIN and guest validate the resulting tree digest. The prior Android readback was independently decoded against its retained PC baseline, private byte copy and both health brackets.

On the read-only ARM64 model the recovered dependency file passed the full scan, installed SysVinit started lighttpd, and one on-link GET returned HTTP 200 with the expected 65 bytes. The final release counted zero storage write commands and blocks. With the old 781-byte PC file the comparator stopped at row 114. With the recovered dependency file and altered web content it stopped at row 9191. Neither negative case received a permit or HTTP request. The kernel, DTB, modules, comparator, scanner, timers, return code and service payload are reused. The ramdisk changes comprise the single-row rule data and the coordinator built with the new tree digest and fresh key. The loader package reopened successfully and the attended task passed preapproval Android health. Its physical service result remains pending. [Candidate and VM results](../../workspace/private/outputs/s22plus-depend-service-h0-20261206/qualified-delivery.json) · [Attended proposal](../../workspace/private/outputs/s22plus-depend-service-attended-h0-20261206-1/task-1/proposal.json)

## Handset reaches the start dependency file

The physical owner accepted JOIN and verified the UFS binding and the ext4 ro,noload mount. Its authenticated terminal report at Linux uptime 62.050 s identified the first mismatch at row 115, `etc/init.d/.depend.start`, with exit code 65 and only the content field set. The preceding `.depend.boot` row passed with its recovered digest. The expected and observed sizes for `.depend.start` are both 231 bytes, compared with 221 bytes in the pre-install baseline. The PC reference includes lighttpd in TARGETS and as a prerequisite of rc.local. File bytes and dependency edges on the handset were not transmitted. The comparator stopped before permission, SysV service startup and HTTP, leaving later rows, including `.depend.stop`, unmeasured. [Authenticated terminal](../../workspace/private/outputs/s22plus-depend-service-attended-h0-20261206-1/task-1/operation-0001/terminal.json)

The recovery owner observed exact Download, completed one original BOOT transfer at grant +604.253 s, and passed all seven rooted Android health captures at +658.971 s. The scientific result is NO_PROOF for the HTTP milestone. The task closed ANDROID_CLOSED_HEALTHY. To avoid another boot merely to discover the next generated dependency-file difference, scope a separate mountless read to the two remaining start and stop files and compare each with its own PC reference. [Closure](../../workspace/private/outputs/s22plus-depend-service-attended-h0-20261206-1/task-1/closed.json) · [Timeline](../../workspace/private/outputs/s22plus-depend-service-attended-h0-20261206-1/task-1/timeline.json)

## Paired start and stop dependency readback

The signed row 115 diagnosis identifies a content difference in the start file. The PC start reference has 231 bytes and ten directed prerequisites. The stop reference has 347 bytes and fifteen directed prerequisites. Start explicitly declares an empty INTERACTIVE group. Stop omits that declaration. The readback compares each file against its own sealed post-install reference.

Nine ARM64 QEMU cases exercised the stock FYG8 shell and static reader. In two mixed cases, changing only order in one file and replacing one prerequisite in the other produced the expected distinct classifications in both directions. The cases also covered exact files, optional declaration presence, dirty ext4, missing and hard-linked files, unsupported syntax, an oversized file beside a valid one, and simultaneous maximum-size files. With 896 bytes per file the complete output used 3,850 of 4,096 bytes. The host rechecked both records before saving either copy and rejected damaged frames. [Qualification](../../workspace/private/outputs/s22plus-depend-pair-h0-20261206/qualification.json)

Independent review passed. The stock Android preapproval check passed all seven captures, and the standalone one-operation, 300-second attended statement was prepared. [Attended proposal](../../workspace/private/outputs/s22plus-depend-pair-attended-20261206-1/proposal.json)

## Handset start and stop dependency comparison

The attended stock Android reader completed one mountless, read-only inspection on clean native_data. Both samples agreed. The 231-byte start file differs only in the order of TARGETS members. All ten direct dependencies, including the lighttpd prerequisite of rc.local, match the PC reference. The 347-byte stop file changes the ordering of TARGETS and of the prerequisites on the umountfs line. All fifteen direct dependencies match. Neither file changes group membership, rule targets or statement order. [Physical readback and private file receipts](../../workspace/private/outputs/s22plus-depend-pair-attended-20261206-1/run/result.json)

All seven original Android checks passed before and after the read. The boot identity and protected partition digest remained the same, with zero native_data write operations and zero BOOT transfers. The readback establishes the cause of the row 115 content mismatch and supplies a measured stop-file reference. Installed SysV startup and the 65-byte LAN HTTP response still require a separate service trial.

## Service boot with measured start and stop files

The two-hash service candidate retains the preceding installed-tree rules with exactly the observed start and stop Content fields replaced. The existing boot dependency row, scanner, comparator and other rows remain byte-exact. The candidate reuses the kernel, DTB, modules, installed Debian disk and recovery path. The coordinator carries the derived full-tree digest and a fresh peer credential. The two packaged BOOT archives matched, and the archive was reopened and qualified.

On an ARM64 VM with a read-only copy of the installed Debian disk and a virtual LAN, all four authenticated stages passed, including the full-tree check. The installed SysVinit ran as PID 1 and started the installed lighttpd under UID/GID 33 using its saved rc2 link in the filtered test runlevel. The single HTTP GET returned status 200 and 65 bytes with SHA-256 `746c0e938d28c9fdcdfe16041e4453b7d4d0ecb7e017b26ebbe0ae5acc208099`. Service shutdown and read-only release completed with zero write commands and zero written blocks. Restoring the old start file alone stopped the comparator at row 115. Restoring only the old stop file stopped it at row 116. Changing the web body stopped it at row 9191. All three controls ended before service admission and HTTP. [Qualified delivery and four VM records](../../workspace/private/outputs/s22plus-pair-service-h0-20261206/qualified-delivery.json)

Independent review and all 79 terminal tests passed. The connected FYG8 handset passed all seven preapproval original Android health checks. A fresh 1,800-second one-operation attended proposal is ready. Physical service startup and the LAN response are pending. [Attended proposal](../../workspace/private/outputs/s22plus-pair-service-attended-h0-20261206-1/task-1/proposal.json)

## Physical cold service boot and LAN response

The attended FYG8 candidate completed JOIN, UFS identity binding, the clean read-only mount and the full installed-tree comparison. The installed SysVinit ran as PID 1 and used the saved rc2 registration in the filtered test runlevel to start the installed lighttpd. The service identity check verified UID and GID 33. One on-link HTTP GET returned 200 with exactly 65 bytes and SHA-256 `746c0e938d28c9fdcdfe16041e4453b7d4d0ecb7e017b26ebbe0ae5acc208099`. The guest confirmed service stop and clean release, reporting zero write commands and zero written blocks. [Authenticated service proof](../../workspace/private/outputs/s22plus-pair-service-attended-h0-20261206-1/task-1/operation-0001/mainline-evidence.json)

The candidate BOOT transfer completed at grant +19.187 s. The host verified the service result at +108.455 s. The original owner completed its one original Android BOOT transfer at +116.762 s, and all seven rooted Android health checks passed at +171.219 s. The run closed ANDROID_CLOSED_HEALTHY with one candidate and one rollback transfer. Independent normal boot, persistent LAN SSH identity and longer availability remain separate milestones. [Closure](../../workspace/private/outputs/s22plus-pair-service-attended-h0-20261206-1/task-1/closed.json) · [Timeline](../../workspace/private/outputs/s22plus-pair-service-attended-h0-20261206-1/task-1/timeline.json)

## Local startup on both sides of an ordinary reboot

The candidate reuses the physical paired-service tree, known 65-byte application body, installed SysV runlevel links, WLAN station and read-only UFS path. Both boots independently check the clean root and the full tree before handing off to installed SysVinit. The PC observes the two services at the reported LAN lease. HTTP and SSH must succeed before the PC sends its first authenticated control reply. On the first clean release only, the original owner can consume one ordinary reboot with a fresh deadline check. The second clean release selects Download for the original Android return.

The earlier two-boot SSH fixture established key pinning and negative-client behavior. The candidate's known server key and the authorized lab client were matched to the installed tree and retained credentials. With the stock protected proc mount, a fresh VM verified the keys and then refused the PAM session. A diagnostic writable-proc VM isolated that failure. The final trial keeps the stock account checks and original pam_loginuid callback. Only that callback receives access to its own kernel audit file in a private mount namespace. The forced command confirmed both UID and kernel login UID 1000. A separate scope check observed the original read-only proc mount and no inherited mount handles in the user session.

On the final ARM64 model, two different boot IDs were observed on the same image. Both times the on-link HTTP request returned 200 with 65 bytes and SHA-256 `746c0e938d28c9fdcdfe16041e4453b7d4d0ecb7e017b26ebbe0ae5acc208099`. Each pinned SSH session returned its own boot identity and the same saved bytes before the first control reply. Both releases reported zero writes. Wrong-server and wrong-client controls on the same pre-authentication path stopped before a reboot reply. Ten isolated guardian cases exercised the actual return decision with the reset syscall intercepted. The qualified archive contains a single BOOT payload. This model used virtio storage and a virtual LAN. Physical WLAN reconnection, normal reboot and Android recovery are pending. [Qualified delivery and VM evidence](../../workspace/private/outputs/s22plus-local-reboot-h0-20261206/qualified-delivery.json)

Independent review passed. The exact handset task passed all seven foreground Android health captures and awaits one 1,800-second attended grant. [Attended proposal](../../workspace/private/outputs/s22plus-local-reboot-attended-h0-20261206-1/task-1/proposal.json)

## Physical local startup and LAN reconnection

On the S22+ the same candidate BOOT started installed SysVinit, lighttpd and sshd on two distinct kernel boots. The LAN client completed a direct HTTP GET and a pinned Ed25519 SSH login before sending the first boot-control reply on each boot. Each HTTP response had status 200, length 65 and SHA-256 `746c0e938d28c9fdcdfe16041e4453b7d4d0ecb7e017b26ebbe0ae5acc208099`. The forced SSH command returned execution UID 1000, audit login UID 1000, that boot's ID and the same file. The clean releases reported zero UFS write commands and blocks. [Authenticated two-boot proof](../../workspace/private/outputs/s22plus-local-reboot-attended-h0-20261206-1/task-1/operation-0001/mainline-evidence.json)

SSH completed at grant +105.19 s and +193.61 s. After the first clean release the observer sent one ordinary reboot reply at +105.53 s. After the second it selected Download at +193.97 s. The original Android BOOT transfer finished at +202.58 s and all seven rooted health checks passed at +256.74 s. The owner closed with one candidate and one original BOOT transfer. This result covers independently started services during the attended read-only trial. The PC remained connected for observation, the reboot request and recovery. Longer availability on operating power and unattended rescue remain open. [Closed run](../../workspace/private/outputs/s22plus-local-reboot-attended-h0-20261206-1/task-1/closed.json) · [Timeline](../../workspace/private/outputs/s22plus-local-reboot-attended-h0-20261206-1/task-1/timeline.json)

## Three-minute installed service observation in QEMU

The first endurance model kept the previously verified Debian disk read-only and both installed services running on the same ARM64 boot. At guest time offsets 0, 60, 120 and 180 seconds, the client opened fresh HTTP and pinned SSH connections. All four HTTP responses returned status 200 and the original 65-byte file. Each SSH response matched the same boot ID, content, UID and kernel login UID 1000. The guest uptime reports spanned 180.000 s; first to last client SSH completion spanned 179.885 s. The service stopped and sealed its disk with zero write commands and blocks. The client selected the model's final return path. The four observations establish sampled availability on a virtual LAN. Wireless reassociation, input power, battery trend and physical temperature remain unmeasured in this model. [Four raw observation pairs and timing](../../workspace/private/outputs/s22plus-service-power-h0-6ggC63/service-qualified.json)

For a handset pilot use the selected operating supply and a demonstrated USB Download path. Keep the initial three-minute service window within the existing recovery timing; the new service samples and power observations still need an enrolled candidate and a fresh attended approval. [Battery observation preflight](S22PLUS_M3_SHORT_BASELINE_H0_2026-12-04.md#battery-observation-preflight-for-the-installed-service-december-6)

## Physical three-minute service and battery trial on PC USB

With the S22+ on the same PC USB port throughout, the LAN host received HTTP 200 and the expected 65-byte file and authenticated as the installed lab user with the pinned SSH host key at all four checks. The first and last checks spanned 181.979 seconds on the host and 182.000 seconds on the guest, all on one boot. Service availability between probes and steady-state temperature beyond this interval remain unmeasured.

| Guest elapsed (s) | Battery (°C) | Cell (V) | Net battery current (mA) | Gauge SOC (%) |
| ---: | ---: | ---: | ---: | ---: |
| 0 | 26.9 | 4.3370 | +371.9 | 100 |
| 60 | 27.5 | 4.3377 | +362.5 | 100 |
| 120 | 27.9 | 4.3377 | +365.6 | 100 |
| 182 | 28.3 | 4.3380 | +322.7 | 100 |

All four instantaneous readings showed net current into the battery. Reported SOC stayed at its 100% cap. USB input power was unmeasured. The signed release recorded zero UFS write requests and blocks. One candidate transfer and one original Android BOOT return completed, followed by all seven rooted Android health checks. [Closed trial](../../workspace/private/outputs/s22plus-pc-power-attended-h0-20261206-1/task-1/closed.json) · [Service and battery samples](../../workspace/private/outputs/s22plus-pc-power-attended-h0-20261206-1/task-1/operation-0001/io-mainline-evidence/m4-result.json)

## Physical ten-minute service and battery trial on PC USB

With the PC USB port and cable unchanged, all eleven LAN probes returned HTTP 200 and the same 65-byte file with the expected SHA-256. Each probe established a fresh SSH connection using the installed host key and verified UID 1000 on the same Debian boot. The first and last probes spanned 602.018 seconds on the host and 602.002 seconds on the phone.

| Guest elapsed (s) | Battery (°C) | Cell (V) | Net battery current (mA) | Gauge SOC (%) |
| ---: | ---: | ---: | ---: | ---: |
| 0.0 | 24.4 | 4.3369 | +277.3 | 100.0 |
| 60.0 | 25.1 | 4.3369 | +259.4 | 100.0 |
| 120.0 | 25.7 | 4.3372 | +266.4 | 100.0 |
| 180.0 | 26.3 | 4.3362 | +207.8 | 100.0 |
| 240.0 | 26.8 | 4.3366 | +259.4 | 100.0 |
| 300.0 | 27.2 | 4.3366 | +269.5 | 100.0 |
| 360.0 | 27.6 | 4.3389 | +249.2 | 100.0 |
| 420.0 | 28.0 | 4.3372 | +221.1 | 100.0 |
| 480.0 | 28.4 | 4.3373 | +152.3 | 100.0 |
| 540.0 | 28.7 | 4.3381 | +190.6 | 100.0 |
| 602.0 | 29.0 | 4.3366 | +193.0 | 100.0 |

The last four temperatures were 28.0, 28.4, 28.7, 29.0 °C over 182.0 seconds, with a net change of +1.0 °C. Net battery current was positive at 11 checks, zero at 0 and negative at 0. Current readings are instantaneous and refer to the battery. These measurements leave USB input power, continuous availability between checks and behavior beyond ten minutes open.

The authenticated read-only release recorded zero UFS write requests and blocks. One candidate BOOT transfer and one original Android BOOT return completed. All seven rooted Android health checks passed. [Closed trial](../../workspace/private/outputs/s22plus-pc-ten-attended-h0-20261207-1/task-1/closed.json) · [Service and battery samples](../../workspace/private/outputs/s22plus-pc-ten-attended-h0-20261207-1/task-1/operation-0001/io-mainline-evidence/m4-result.json)

## Thirty-minute PC USB service qualification

On the same ARM64 installed Debian model, one boot completed 31 HTTP and authenticated SSH probes over 1801.548 host seconds and 1801.999 guest seconds. The guest sealed the original block with zero writes. The simulated telemetry exercised a discharge sample, a flat late interval and timestamps beyond 1,000,000 ms. Separate missing-sensor and 42°C controls each ended after one probe. The fixed DHCP callback, run with the actual ARM64 DHCP client against an isolated server, accepted a 2025-second lease and rejected a 2024-second lease before configuring the address. The packaged kernel, base DTB, gauge identities, ADC provider, installed Debian data, SSH keys and original Android recovery remain those of the ten-minute trial. [Model measurements](../../workspace/private/outputs/s22plus-pc-thirty-h0-20261207/board-vm-wor8zpd5/result.json) · [Lease controls](../../workspace/private/outputs/s22plus-pc-thirty-h0-20261207/lease-checks.json)

For the physical observation, record all 31 temperatures and count positive, zero and negative instantaneous battery currents. Look for the earliest sampled interval that lasts at least ten minutes through the end, spans at most 0.5°C peak to peak and differs by at most 0.2°C between its first and last three-sample means. Report the observed range and start time if present, or the continuing temperature change if absent. This descriptive criterion can be evaluated after the service proof and does not change the 0°C and 42°C stop thresholds. Physical steady-state behavior is still open.

## Physical thirty-minute service and battery trial on PC USB

The S22+ stayed connected to the same PC USB port. On one installed Debian boot, all 31 Wi-Fi LAN HTTP probes returned 200 and the expected 65-byte file. Each probe authenticated a fresh SSH connection using the installed host key and verified the lab user's UID. The samples spanned 1801.995 seconds on the host and 1802.002 seconds on the phone.

The battery temperature changed from 27.9 to 33.8°C. Over the last 10.03 minutes it changed by +0.9°C. No interval through the end met the prespecified temperature stability criterion. The criterion used a final interval of at least ten minutes, a peak-to-peak range of at most 0.5°C and a difference of at most 0.2°C between the first and last three-sample means. Net current into the battery was positive at 31 samples, zero at 0 and negative at 0. These are instantaneous measurements at the service probes. USB input power and behavior beyond this interval remain unmeasured. [Temperature and current chart](../../workspace/private/outputs/s22plus-pc-thirty-attended-h0-20261207-1/report/battery-trend.png)

| Guest elapsed (s) | Battery (°C) | Cell (V) | Net battery current (mA) | Gauge SOC (%) |
| ---: | ---: | ---: | ---: | ---: |
| 0.0 | 27.9 | 4.3377 | +343.0 | 99.5 |
| 60.0 | 28.5 | 4.3372 | +322.7 | 100.0 |
| 120.0 | 28.9 | 4.3384 | +328.1 | 100.0 |
| 180.0 | 29.3 | 4.3370 | +325.0 | 100.0 |
| 240.0 | 29.6 | 4.3380 | +310.2 | 100.0 |
| 300.0 | 30.0 | 4.3380 | +271.9 | 100.0 |
| 360.0 | 30.3 | 4.3383 | +292.2 | 100.0 |
| 420.0 | 30.5 | 4.3369 | +241.4 | 100.0 |
| 480.0 | 30.8 | 4.3392 | +238.3 | 100.0 |
| 540.0 | 31.1 | 4.3377 | +282.0 | 100.0 |
| 600.0 | 31.3 | 4.3394 | +215.6 | 100.0 |
| 660.0 | 31.5 | 4.3378 | +274.2 | 100.0 |
| 720.0 | 31.7 | 4.3372 | +208.6 | 100.0 |
| 780.0 | 31.9 | 4.3383 | +233.6 | 100.0 |
| 840.0 | 32.0 | 4.3380 | +183.6 | 100.0 |
| 900.0 | 32.2 | 4.3383 | +193.8 | 100.0 |
| 960.0 | 32.4 | 4.3392 | +180.5 | 100.0 |
| 1020.0 | 32.5 | 4.3370 | +243.8 | 100.0 |
| 1080.0 | 32.6 | 4.3388 | +190.6 | 100.0 |
| 1140.0 | 32.7 | 4.3373 | +142.2 | 100.0 |
| 1200.0 | 32.9 | 4.3369 | +155.5 | 100.0 |
| 1260.0 | 33.0 | 4.3378 | +185.9 | 100.0 |
| 1320.0 | 33.1 | 4.3383 | +152.3 | 100.0 |
| 1380.0 | 33.2 | 4.3378 | +180.5 | 100.0 |
| 1440.0 | 33.3 | 4.3391 | +132.0 | 100.0 |
| 1500.0 | 33.4 | 4.3381 | +147.7 | 100.0 |
| 1560.0 | 33.5 | 4.3380 | +137.5 | 100.0 |
| 1620.0 | 33.6 | 4.3370 | +152.3 | 100.0 |
| 1680.0 | 33.6 | 4.3392 | +103.9 | 100.0 |
| 1740.0 | 33.7 | 4.3383 | +109.4 | 100.0 |
| 1802.0 | 33.8 | 4.3392 | +86.7 | 100.0 |

The clean release proved zero UFS write commands and blocks. One candidate transfer and one original Android BOOT return completed, followed by seven successful rooted Android health checks. [Closed trial](../../workspace/private/outputs/s22plus-pc-thirty-attended-h0-20261207-1/task-1/closed.json) · [Service and battery samples](../../workspace/private/outputs/s22plus-pc-thirty-attended-h0-20261207-1/task-1/operation-0001/io-mainline-evidence/m4-result.json)

## One-hour PC USB service qualification

The preceding physical thirty-minute trial supplied the service, storage, sensor and recovery baseline. The hour candidate retains the installed Debian files, original HTTP content and SSH keys, sensor calibration, UFS write restrictions and original Android recovery. It increases the sample cap from 31 to 61 and the measured interval from 1800 to 3600 seconds. DHCP admission now requires 3825 seconds. The B-only exclusive storage release must start and produce its accepted record before 3805 seconds. The Download guardian is scheduled for 3820 seconds with a 3825-second final reset bound. For one 5100-second attended operation, the effect-time checks protect the existing 680-second Android reserve.

An accelerated ARM64 model booted the installed services and completed 61 fresh HTTP and pinned SSH exchanges. Test-only clocks advanced both sides between observations. The VM run took 110.75 wall seconds including startup; it measures protocol behavior and leaves hour-long radio, thermal and charging behavior to the phone. Replaying the measurements with the host's elapsed time restored to actual wall time was rejected. The final slot, clean B release, zero storage writes, thermal stop, missing sensor, original-A reserve and DHCP duration boundary were checked. The packaged handset coordinator uses the actual boottime clock. [Physical baseline](#physical-thirty-minute-service-and-battery-trial-on-pc-usb) · [Accelerated model](../../workspace/private/outputs/s22plus-pc-hour-h0-20261207/board-vm-c08olb17/result.json) · [Lease boundaries](../../workspace/private/outputs/s22plus-pc-hour-h0-20261207/lease-checks.json)

Use the same temperature criterion as the physical thirty-minute experiment. Find the earliest interval lasting at least ten minutes through the end with a maximum range of 0.5°C and an absolute difference of at most 0.2°C between the first and last three-sample means. Count charging, zero and discharging current across all 61 samples. The 0°C and 42°C stop thresholds remain in force.

## Physical one-hour service and battery trial on PC USB

The one-hour trial closed with NO_PROOF. On a single identified Debian boot, the first 24 probes (0 through 23 minutes) verified HTTP 200 and the expected 65-byte hash, pinned SSH host identity, UID and loginuid 1000, and fresh battery telemetry. These complete probes spanned 1380.004 host seconds and 1380.002 guest seconds. At 24 minutes a 25th authenticated service message and HTTP 200 with the expected bytes arrived. The host established the TCP connection for SSH and completed descriptor handoff. The SSH process produced no stdout or stderr in 12.082 seconds and the host timeout terminated it (rc -15). The preceding SSH captures took 219–239 ms. The last service message received no acknowledgment. The retained bytes leave the SSH substage and cause unresolved.

Temperature rose from 31.0 to 34.0°C through minute 23. Net battery current was positive at 24 samples, zero at 0 and negative at 0 (+35.9 to +218.8 mA). The 60-minute stability criterion could not be evaluated. During the trial the operator observed a static boot screen. Panel state was not independently traced, and brightness, panel power and ambient temperature were unmeasured. The effect of the visible screen on the thermal trend remains unresolved. A matched panel-off run would distinguish that operating condition. [Observed temperature and current](../../workspace/private/outputs/s22plus-pc-hour-attended-h0-20261207-1/report/battery-trend.png)

| Guest elapsed (s) | Battery (°C) | Cell (V) | Net battery current (mA) | Gauge SOC (%) |
| ---: | ---: | ---: | ---: | ---: |
| 0.0 | 31.0 | 4.3394 | +160.2 | 100.0 |
| 60.0 | 31.4 | 4.3378 | +182.8 | 100.0 |
| 120.0 | 31.7 | 4.3377 | +154.7 | 100.0 |
| 180.0 | 32.0 | 4.3378 | +218.8 | 100.0 |
| 240.0 | 32.2 | 4.3377 | +200.8 | 100.0 |
| 300.0 | 32.4 | 4.3384 | +129.7 | 100.0 |
| 360.0 | 32.6 | 4.3384 | +119.5 | 100.0 |
| 420.0 | 32.7 | 4.3384 | +155.5 | 100.0 |
| 480.0 | 32.8 | 4.3383 | +134.4 | 100.0 |
| 540.0 | 33.0 | 4.3394 | +71.1 | 100.0 |
| 600.0 | 33.1 | 4.3380 | +58.6 | 100.0 |
| 660.0 | 33.2 | 4.3398 | +78.9 | 100.0 |
| 720.0 | 33.3 | 4.3384 | +109.4 | 100.0 |
| 780.0 | 33.4 | 4.3373 | +76.6 | 100.0 |
| 840.0 | 33.5 | 4.3388 | +121.9 | 100.0 |
| 900.0 | 33.5 | 4.3388 | +119.5 | 100.0 |
| 960.0 | 33.6 | 4.3381 | +121.9 | 100.0 |
| 1020.0 | 33.7 | 4.3380 | +66.4 | 100.0 |
| 1080.0 | 33.7 | 4.3388 | +35.9 | 100.0 |
| 1140.0 | 33.8 | 4.3372 | +114.1 | 100.0 |
| 1200.0 | 33.8 | 4.3388 | +93.8 | 100.0 |
| 1260.0 | 33.9 | 4.3395 | +66.4 | 100.0 |
| 1320.0 | 33.9 | 4.3384 | +76.6 | 100.0 |
| 1380.0 | 34.0 | 4.3388 | +50.8 | 100.0 |

B-only read-only admission was in force. The host received no signed clean release or final write counters and cannot report a measured zero-write result. The candidate and original Android BOOT transferred once each. Final health rederived from seven successful rooted Android checks. [Closed trial](../../workspace/private/outputs/s22plus-pc-hour-attended-h0-20261207-1/task-1/closed.json) · [Failed SSH capture](../../workspace/private/outputs/s22plus-pc-hour-attended-h0-20261207-1/task-1/operation-0001/io-mainline-evidence/local-service/first/sample-24/lan-ssh.capture.json)

## Day monitoring and short attended sensor-loss rehearsal

The requested overnight use includes periods without an operator. Conditional autonomous F1 for this target is inactive. The preceding trial verified a fresh Download endpoint, one automatic original-A transfer and rooted Android health after the measured SSH timeout. Its scheduled fallback leaves early recovery after loss of monitoring unproved. The next physical unit is the short attended rehearsal in the [common scope](../operations/DEVICE_ACTION_CONTRACT_DETAILS.md#short-attended-safety-sample-loss-rehearsal). Physical approval for the day trial remains pending.

The monitoring candidate sends the FYG8 battery measurement in the authenticated service request. Direct LAN HTTP and pinned SSH retain separate evidence. A timely authentic sensor sample allows the next observation after a recorded SSH timeout. Bad identity, corrupt evidence, missing safety telemetry and the existing thermal limits stop measurement. One installed-Debian system VM served the test file, ran an actual SSH command into its timeout and accepted the next SSH probe. A subsequent thermal-stop fixture released its virtual storage with zero write commands and blocks. A separate ARM64 loopback test advanced the schedule over 1,441 samples, produced the 1/4/12/24-hour checkpoints and kept the injected SSH miss visible at each checkpoint. These are modeled timings and battery values. The candidate records both actual elapsed clocks at reporting boundaries. [System VM result](../../workspace/private/outputs/s22plus-pc-day-h0-20261207/board-vm-jckrasuy/result.json) · [Checkpoint fixtures](../../workspace/private/outputs/s22plus-pc-day-h0-20261207/result.json)

The short image reuses the three-minute read-only BOOT contents, including its UFS gate and short DHCP startup. Only the coordinator and its power module differ in the initramfs. On its second normal measurement the coordinator sends an authenticated park marker and deliberately stops sampling. The separate guardian reads an atomic timestamp via a dedicated sysfs attribute. A same-kernel VM obtained the timestamp while an injected sensor parameter callback held its lock. A separate ARM64 model exercised missing, stale and malformed timestamps, early release, the absolute deadline and the platform-readiness stop. On the handset, the default return remains bounded at 550/555 seconds. Evidence for early recovery must show the predicted short return, exact Download identity, a single original BOOT transfer, healthy Android and no physical intervention. The parked path has no signed final filesystem seal or write counters. The rehearsal grants no UFS log write. [Short-image system VM](../../workspace/private/outputs/s22plus-pc-watch-h0-20261207/board-vm-_dniduuz/result.json) · [Blocked-sensor test](../../workspace/private/outputs/s22plus-pc-watch-h0-20261207/stuck-sensor-result.json)

Independent DHCP fixtures ran the retained ARM64 client across renewal of a two-hour lease on an isolated LAN. The callback accepted an unchanged endpoint and invalidated the link on a changed server or address. The phone's own overnight lease, service availability, charge and temperature remain unmeasured. Day-long host and guest integration and activation depend on the physical recovery evidence. [Lease test with changed server](../../workspace/private/outputs/s22plus-pc-day-h0-20261207/lease-final-long.log) · [Lease test with changed address](../../workspace/private/outputs/s22plus-pc-day-h0-20261207/lease-final-short.log)

## Physical sensor-loss rehearsal

The S22+ completed the attended B-only trial on its existing PC USB attachment. The first signed sample at guest uptime 62.840 s reported 29.8°C and +203.1 mA. The HTTP read and pinned SSH check passed. The second signed sample at 122.841 s reported 30.3°C and +182.8 mA and carried the intentional park marker. A fresh Download endpoint appeared on the expected port 97.506 s after the PC received that marker. The corresponding guest uptime estimate is 220.347 s. This is consistent with the 90 s stale-sample guardian and subsequent USB enumeration, well ahead of the 550 s absolute fallback. The exact instant of the reset syscall was unobserved.

The original owner transferred the experimental BOOT once and the original Android BOOT once. All seven rooted health checks passed. The operator confirmed no button or cable intervention through Android return. This proves early hands-off recovery for the exercised loss of the measurement process. The parked path produced no final filesystem seal or measured write counts. Overnight operation retains its separate qualification and approval. [Closed owner](../../workspace/private/outputs/s22plus-pc-watch-attended-h0-20261207-1/task-1/closed.json) · [Timing and operator confirmation](../../workspace/private/outputs/s22plus-pc-watch-attended-h0-20261207-1/report/attended-recovery-assessment.json)
