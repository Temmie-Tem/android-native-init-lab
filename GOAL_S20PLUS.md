# Goal: S20+ G986N controlled onboarding

The operator intends to use the SM-G986N/y2q as a headless Linux server along the S22+ Debian arm64 path. The first useful server milestone is a repeatable mainline boot with authenticated SSH over USB networking. Persistent storage, service startup after reboot and sustained network access follow. Physical mainline boot through RAM PID 1 and its device-to-host USB ACM transmission were verified on November 29. The [handoff investigation](docs/reports/S20PLUS_G986N_MAINLINE_HANDOFF_RESEARCH_2026-11-23.md) traces the IYC2 firmware’s final ARM64 call through the y2q Linux 6.18 FDT and populated-root markers in QEMU with modeled firmware inputs.
The first attended Linux stage trial closed on 2026-11-25 at 07:39 KST. The one candidate transfer (6ba1cf82) and one original Magisk transfer (1b33d098) completed. The first restored Android boot passed Magisk root health. Complete baseline and return Samsung log snapshots each contained zero candidate frames. The guard was released and the candidate remains consumed. Physical Linux entry and PID 1 remain unproved. The archived host USB journal showed no candidate enumeration in the 248-second gap. The same Image reached the populated root with zero frames under two controlled VM inputs. On Nov 26 the [stock-origin physical Download control and two-site candidate](docs/reports/S20PLUS_G986N_MAINLINE_HANDOFF_RESEARCH_2026-11-23.md#11월-26일-물리-보존-대조와-후속-후보) recovered one record on the first observed healthy original Magisk return. The boot-only prebranch/primary_entry candidate (5841af93) passed nine VM cases and stock-snapshot reader checks. Its [attended physical trial](docs/reports/S20PLUS_G986N_MAINLINE_HANDOFF_RESEARCH_2026-11-23.md#11월-26일-두-조기-표식-실기-결과) closed on Nov 26 at 06:04 KST. Candidate and original boot transfers completed once each. First-restored-boot sec_log (2,097,136 bytes) showed zero prebranch and zero primary_entry frames. Fresh Magisk root health passed, the guard was released, and physical mainline entry remains unproved. The [stock-kernel direct-writer control](docs/reports/S20PLUS_G986N_STOCK_DIRECT_HANDOFF_2026-11-26.md#실기-결과) closed on Nov 26 at 22:04 KST. No authenticated candidate Android appeared within the observation window. Candidate-time FDT and log were unmeasured. Physical original AP restoration and same first-return Magisk health passed; the shared guard was released. A separate first-return read found no exact prebranch frame in the complete stock snapshot. The candidate stayed absent from USB until physical Download. A split-bank fixture reproduces a pre-marker range rejection. On Nov 27 the [same first-return stock FDT](docs/reports/S20PLUS_G986N_STOCK_DIRECT_HANDOFF_2026-11-26.md#11월-27일-원본-fdt의-삼성-커널-전체-목적지-판독) covered all 70,512,640 vendor runtime bytes in one RAM tuple without fixed reservation or initrd overlap. The [restored stock FDT input comparisons](docs/reports/S20PLUS_G986N_STOCK_DIRECT_HANDOFF_2026-11-26.md#11월-27일-initrd와-입력-fdt-조건-대조) matched both initrd endpoints and its length. The restored root compatible is a proper list containing qcom,kona and another token. The consumed loader requires a singleton. The list alone reproduced a pre-marker rejection in QEMU, and a host-only exact-token parser reached the stock kernel in four positive controls while seven negative controls still rejected. Candidate-time FDT and physical entry remain unobserved. The [fresh compatible-list stock-kernel control](docs/reports/S20PLUS_G986N_STOCK_DIRECT_HANDOFF_2026-11-26.md#11월-27일-문자열-목록을-지원하는-실기-후보-준비) passed host qualification and independent review. Its [Nov 27 physical trial](docs/reports/S20PLUS_G986N_STOCK_DIRECT_HANDOFF_2026-11-26.md#11월-27일-목록-지원-후보의-실기-부팅과-원복) proved the loader-to-stock-kernel handoff: tagged Magisk Android reached boot completion and UID 0 with one exact prebranch frame. Automatic Download restored the exact original boot and verified fresh rooted health and tag absence. Both APs were transferred once and the guard was released. The outer command returned code 2 on redundant finalization after the durable success. The [list-aware mainline trial](docs/reports/S20PLUS_G986N_MAINLINE_HANDOFF_RESEARCH_2026-11-23.md#11월-27일-메인라인-후보-실기-결과) closed on November 27. The source baseline had zero matches and the first restored boot had four exact prebranch and four exact Linux primary_entry frames. The operator observed a reboot on the first Download attempt, entered TWRP during the subsequent button operation, and switched to Download from TWRP. The host identified the same-port Download endpoint. A subsequent one-shot scan of that same original Android boot found all four prebranch frames immediately followed by primary_entry. The scan cannot attribute the four pairs to individual boots. The subsequent [C-stage physical trial](docs/reports/S20PLUS_G986N_MAINLINE_HANDOFF_RESEARCH_2026-11-23.md#11월-27일-linux-기기-트리-초기화와-pid-1-실기-결과) found four fresh FDT and four populated-y2q-root frames on its first Magisk return. The operator observed a boot loop after the C-stage candidate transfer and before original restoration. A separately reviewed same-first-boot scan recovered four ordered FDT-to-unflatten pairs at the expected 128-byte spacing. The 180-second observation did not see the candidate ACM witness. Each AP transferred once and final root health was confirmed. One candidate and one original AP completed, Magisk 30.7 root and boot completion were verified, and the owner exited 0 with its guard released. The [USB-independent PID1 trial](docs/reports/S20PLUS_G986N_MAINLINE_HANDOFF_RESEARCH_2026-11-23.md#11월-27일-usb-독립-pid-1-표식-실기-결과) closed healthy after one candidate and one original AP. The operator observed a boot loop. Neither later frame nor the ACM witness was recovered, and mainline userspace remains unproved. The [basic-setup trial](docs/reports/S20PLUS_G986N_MAINLINE_HANDOFF_RESEARCH_2026-11-23.md#11월-27일-기본-초기화-실기와-twrp-경유-복귀) transferred each AP once. The operator observed a candidate boot loop and TWRP after original restoration, then selected System. Candidate ACM was absent over 180 seconds. The first-return marker observation closed with a gap. Existing-owner recovery confirmed original Android, Magisk 30.7, UID 0 and Enforcing at 06:12 KST. A separate read on that same restored Android boot at 06:17 KST recovered four DT-ready frames and four basic-setup call-site frames in four ordered pairs, with zero basic-setup-return frames. This proves call-site reachability and the late writer at that site; the intervening TWRP and absent return frame leave reset cause open. The [consolidated successor survey](docs/reports/S20PLUS_G986N_MAINLINE_HANDOFF_RESEARCH_2026-11-23.md#s20-다음-실기의-통합-가능성-조사) selected one prospective USB2 PHY correction and stock y2q tuning, combined with compact progress across all 153 regular initcalls through RAM PID1 and ACM. The [integrated physical trial](docs/reports/S20PLUS_G986N_MAINLINE_HANDOFF_RESEARCH_2026-11-23.md#통합-후보-실기-결과와-첫-지연-probe-대기) closed healthy after one candidate and one original Magisk AP. The first restored Android returned 4 anchors and 8 verified snapshots. One intact bitmap proves regular entries 0–146 and returns 0–145 plus the first flush call site inside deferred_probe_initcall. Its return, candidate EL0 PID 1 and ACM remain unproved. Original Magisk 30.7, UID 0 and Enforcing were confirmed. The [static and QEMU comparison](docs/reports/S20PLUS_G986N_MAINLINE_HANDOFF_RESEARCH_2026-11-23.md#첫-지연-probe의-정적-분석과-rpmh-전원-도메인-대조) identified a missing PSCI cluster domain provider for the RPMh controller that supplies USB. The first flush also returned on virt with this supplier absent. The [USB and PID 1 host comparison](docs/reports/S20PLUS_G986N_MAINLINE_HANDOFF_RESEARCH_2026-11-23.md#실기-후보의-usb-전원인터커넥트와-pid-1-호스트-대조) verified the linked USB interconnect routes and received the unchanged candidate init’s 83-byte ACM banner on a virtual USB host. A separate QEMU trace distinguished a named deferred device’s retry return from driver success. The [Opus and Carbon host investigation](docs/reports/S20PLUS_G986N_MAINLINE_HOST_RESEARCH_2026-11-27.md) completed its initial three rounds per model. A [two-boot first-return replay](docs/reports/S20PLUS_G986N_MAINLINE_HOST_RESEARCH_2026-11-27.md#원복-판독과-부트루프-귀속-재검토) reopened host diagnosis: the legacy reducer misses the split frames and two intact worker records can belong to an earlier candidate boot. Opus and Carbon withdrew their broad closure judgment. The 159-entry kernel and resized Uniloader passed 74 positive and 23 negative QEMU cases. The independent producer records and authenticated SSH over composite virtual USB were verified. The [host integration through the Magisk return executor](docs/reports/S20PLUS_G986N_MAINLINE_HOST_RESEARCH_2026-11-27.md#원복-실행기를-통한-호스트-통합-검증) reproduced stale-worker attribution, tested recovery after interrupted acquisition, and booted the exact new writer through the loader in QEMU. The [new deferred-worker candidate](docs/reports/S20PLUS_G986N_MAINLINE_HOST_RESEARCH_2026-11-27.md#새-후보의-실기-준비) binds independent PID and worker records to the original Magisk return. The deferred-worker candidate transferred once on Nov 27. Its 180-second ACM observation was negative and its physical Download observation expired. The incident owner completed the original Magisk AP transfer once at 21:58:58 KST. First-return marker continuity was lost at Android identification. At 22:29 KST the existing owner verified completed original Android boot, Magisk 30.7, UID 0 and Enforcing, then closed and released its guard. The [same-boot D0 readback](docs/reports/S20PLUS_G986N_MAINLINE_HOST_RESEARCH_2026-11-27.md#11월-28일-같은-복귀-부팅의-r4-판독) recovered nine candidate-specific fixed anchors before basic setup. Multiple windows suppressed both samples. [Host comparison](docs/reports/S20PLUS_G986N_MAINLINE_HOST_RESEARCH_2026-11-27.md#여러-창에-남은-호출-직전과-첫-대기-반환의-호스트-판독) recovered independent before-call and first-flush-return witnesses from VM windows. All four witness combinations yielded the exact physical R4 summary, leaving both events unresolved by the historical R4 summary. The [separate same-boot presence scan](docs/reports/S20PLUS_G986N_MAINLINE_HOST_RESEARCH_2026-11-27.md#11월-28일-같은-android-부팅의-장치-호출-표식) recovered before-call hash 4c46de48 (f100000.pinctrl candidate) and after-return hash 1f080ab1 (7810000.funnel candidate) across nine windows. First flush return remains unproved. The [selected next experiment](docs/reports/S20PLUS_G986N_MAINLINE_HOST_RESEARCH_2026-11-27.md#tlmm-재시도-원인-후보와-첫-flush-구간의-다음-실험) separates the TLMM/PDC supplier check from callback-local deferral and measures the first flush barrier and completion. The [new host-qualified TLMM candidate](docs/reports/S20PLUS_G986N_MAINLINE_HOST_RESEARCH_2026-11-27.md#11월-28일-tlmm-및-첫-flush-관측-후보의-호스트-검증) kept the six handoff DTs and initcall order and distinguished PDC link deferral, callback-local -517 and first flush with or without a barrier on QEMU. The [reviewed TLMM physical owner](docs/reports/S20PLUS_G986N_MAINLINE_HOST_RESEARCH_2026-11-27.md#tlmm-실기-실행기와-입회-준비) issued a finite attended ticket on Nov 28 after fresh original-root health. The [Nov 28 physical trial](docs/reports/S20PLUS_G986N_MAINLINE_HOST_RESEARCH_2026-11-27.md#11월-28일-tlmm-실기-판독과-원본-복귀) proved initial TLMM deferral on the PDC supplier and recovered worker callback entry, IRQ success and wake-domain discovery. The first deferred flush installed a barrier and reached the completion wait. The physical TLMM callback return and first flush wait completion remain unproved. The [post-wake GPIO candidate](docs/reports/S20PLUS_G986N_MAINLINE_HOST_RESEARCH_2026-11-27.md#11월-28일-tlmm-wakeup-도메인-이후의-gpio-등록-경로) preserved all six handoff DTs and driver order. QEMU separated GPIO registration, the platform caller's TLMM result, first wait completion and outer flush return. The [GPIO trial owner](docs/reports/S20PLUS_G986N_MAINLINE_HOST_RESEARCH_2026-11-27.md#gpio-실기-실행기와-입회-승인) passed independent review and issued its attended ticket at 23:41 KST on Nov 28 after verifying the same healthy original Android boot. The [GPIO physical trial](docs/reports/S20PLUS_G986N_MAINLINE_HOST_RESEARCH_2026-11-27.md#gpio-실기-원복과-첫-부팅-판독-공백) closed at 23:50 KST after one candidate and one original transfer. The owner stopped before first-return identification and scanning. Health-only resumption proved fresh original Magisk health and released the guard. The [separate same-boot GPIO readback](docs/reports/S20PLUS_G986N_MAINLINE_HOST_RESEARCH_2026-11-27.md#같은-원복-부팅에서-읽은-gpio-등록-표식) recovered 24 authenticated slots across six windows. The worker reached the GPIO direction loop entry, and the first flush reached its barrier wait. Direction loop completion, TLMM callback return, wait completion and outer flush return remain unproved. The [next host-qualified direction candidate](docs/reports/S20PLUS_G986N_MAINLINE_HOST_RESEARCH_2026-11-27.md#11월-29일-gpio별-방향-레지스터-읽기와-반환의-호스트-검증) preserved the six handoff DTs and initcall order. QEMU traced 177 CTL loads and distinguished the pre-read GPIO from the last returned GPIO at five cuts. The [direction trial owner](docs/reports/S20PLUS_G986N_MAINLINE_HOST_RESEARCH_2026-11-27.md#gpio-방향-실기-실행기와-같은-슬롯-판독) and original Magisk return reader passed host qualification and independent review. The [attended direction trial](docs/reports/S20PLUS_G986N_MAINLINE_HOST_RESEARCH_2026-11-27.md#11월-29일-실기에서-회수한-gpio-19-반환과-gpio-20-ctl-읽기-직전) closed on Nov 29 at 04:01 KST with fresh original Magisk health. The first restored boot yielded same-slot pairs (19, 19) and (20, 19). GPIO 19 returned to the caller and the worker reached the north tile CTL pre-read site for GPIO 20; its load completion and callback return are unproved. The reset source, userspace PID 1, USB networking and SSH on y2q remain open.

USB without a cable replug and host-commanded Samsung Download now take priority over the [PM8150/UFS NOP trial](docs/reports/S20PLUS_G986N_UFS_FIRMWARE_AND_HANDOFF_2026-12-01.md#12월-3일-pmic-키-재부팅과-조건부-nop-실기-준비). The [first December 3 attended USB control run](docs/reports/S20PLUS_G986N_USB_DOWNLOAD_2026-12-03.md#12월-3일-첫-입회-실기) saw no USB2 enumeration in 180 seconds and sent no candidate Download command. Physical Download restored original Magisk and fresh rooted health at 02:55 KST. The USB candidate is consumed. The [activated route diagnostic successor](docs/reports/S20PLUS_G986N_USB_DOWNLOAD_2026-12-03.md#usb가-열거되지-않을-때의-경로-진단-후보) records PID 1, GENI and MAX77705 samples independently of candidate USB. The [attended diagnostic trial](docs/reports/S20PLUS_G986N_USB_DOWNLOAD_2026-12-03.md#0755-kst-케이블-유지-진단-실기) saw no candidate USB2 in 180 seconds. Manual Download and one original transfer attempt returned rooted Android at 08:00 KST. The transfer receipt is unproved despite Odin exit 0 and 100% output. The first-return route scan did not start. Both transfer attempts remain consumed. The [three-phase cable comparison](docs/reports/S20PLUS_G986N_USB_DOWNLOAD_2026-12-03.md#케이블-유지분리재연결-비교-준비) passed five ARM64 model cases. The 08:42 one-shot BOOT comparison failed at the child fd check in host reproduction. At 09:01:52 KST the staged read-only successor proved the current 64 MiB BOOT equals the original Magisk image, with 29 ordered markers and fresh same-boot health. The operator authorized the separate host-only disposition. The exact old guard was released at 09:07 KST with historical transfer and first-return log still unproved. The [attended comparison owner](docs/reports/S20PLUS_G986N_USB_DOWNLOAD_2026-12-03.md#기존-실기-마감과-케이블-비교-실기-준비) passed independent review and fresh S20+ preparation. The [completed three-phase trial](docs/reports/S20PLUS_G986N_USB_DOWNLOAD_2026-12-03.md#0921-kst-케이블-비교-실기) observed both host ports vacant before the cue, then one matched 74-byte query and 103-byte reply on the returned candidate after one confirmed replug. The candidate reported initial UDC not attached and no opened I²C adapter, leaving BC/CC and CONTROL1 unknown. One physical Download return and one original Magisk transfer restored fresh rooted Android at 09:26:58 KST. Terminal PARTIAL, both attempts consumed, guard released. [IYC2 disassembly and firmware comparison](docs/reports/S20PLUS_G986N_USB_DOWNLOAD_2026-12-03.md#iyc2-펌웨어와-전송된-후보에서-확인한-geni-초기화-순서) proves the candidate checks I²C protocol and FIFO before adapter registration. Stock registers the adapter in probe and selects its mode on runtime resume. The [next attended SE0 diagnostic](docs/reports/S20PLUS_G986N_USB_DOWNLOAD_2026-12-03.md#qup0와-se0의-등록-단계-관측) records the reached QUP0/SE0 stages, return codes and the PID 1 path/open result after registration. The candidate passed 11 board-code paths, seven packaged PID 1 USB model cases and eight boot handoff cases. The [09:53 KST SE0 trial](docs/reports/S20PLUS_G986N_USB_DOWNLOAD_2026-12-03.md#0953-kst-se0-실기-결과) returned two readable snapshots at 5.006 and 16.336 guest seconds. QUP0 child population returned 0 in both, but the resource-bound SE0 probe marker stayed unset. The [SE0 platform binding successor](docs/reports/S20PLUS_G986N_USB_DOWNLOAD_2026-12-03.md#se0-플랫폼-장치-생성과-probe-전-단계) distinguishes device_add success and resource identity, GENI matching and pre-probe stages. Unmodified previous Image boots on virtual fixtures reproduced the same zero marker with both zero and one sysfs device. S22+ used SE5 without its default pinctrl; the S20+ comparison preserves its board and pins. The 09:53 trial closed with same-return rooted health at 09:58:23 KST after a snapshot framing error, with a return-log observation gap. The [10:14 KST SE0 trial](docs/reports/S20PLUS_G986N_USB_DOWNLOAD_2026-12-03.md#1014-kst-se0-장치-등록-및-전원-공급자-대기-실측) proved registration at the expected resource and GENI matching at 5.049 and 16.245 guest seconds. Both snapshots showed device_links_check_suppliers deferring on the power controller (-517). The six candidate trees reference SM8250_CX on RPMhPD. The [RSC and RPMhPD comparison](docs/reports/S20PLUS_G986N_USB_DOWNLOAD_2026-12-03.md#se0-전원-공급자와-opp-호스트-대조) reproduced a CX OPP registration error (-95) on both transfer Images in QEMU. With only PM_OPP enabled on the virtual comparison kernel, registration succeeded and SE0 reached its callback. The [10:44 KST G3 physical trial](docs/reports/S20PLUS_G986N_USB_DOWNLOAD_2026-12-03.md#1044-kst-전원-공급자-실기-관측) retained the same board configuration. The replug prompt closed after 28.11 seconds without a recorded confirmation. No query or G3 samples were obtained, so the physical supplier stage remains unresolved. Both transfers completed once. First-restored Magisk root passed and the guard was released at 10:48 KST. The [fresh G3 comparison](docs/reports/S20PLUS_G986N_USB_DOWNLOAD_2026-12-03.md#g3-재관측-준비와-완료-확인-시간) keeps that consumer and power-domain configuration, with a 55-second completion window after the visible replug cue. Its [10:57 KST physical result](docs/reports/S20PLUS_G986N_USB_DOWNLOAD_2026-12-03.md#1057-kst-rpmhpd-공급자-등록-실패-실측) showed a registered RPMhPD child, provider registration returning -95 and matched SE0 deferring on the power supplier (-517) at 5.001 and 5.068 seconds after PID 1 began sampling. The [OPP-enabled G4 comparison](docs/reports/S20PLUS_G986N_USB_DOWNLOAD_2026-12-03.md#opp-활성-후보와-재연결-후-control1-판독) qualified the same board with PM_OPP enabled, adapter progress and one post-replug CONTROL1 read conditional on driver and chip identity. The [11:18 KST physical G4 run](docs/reports/S20PLUS_G986N_USB_DOWNLOAD_2026-12-03.md#1118-kst-opp-활성-실기) completed one candidate transfer. There was no replug completion, query or candidate USB descriptor in the 180-second host window. The physical Download wait then expired with zero endpoints. The [December 4 original-only recovery](docs/reports/S20PLUS_G986N_USB_DOWNLOAD_2026-12-03.md#12월-4일-원본-magisk-boot-복원-완료) restored the original Magisk boot once at 15:35:37 KST and verified the same first-return Android with Magisk 30.7, UID 0 and SELinux Enforcing. The incident closed at 15:36:41 KST with the guard released. G4 supplier, adapter and switch results remain unmeasured. Original Magisk was restored once and first-return root health and guard release were verified at 11:01 KST. Candidate and original boot transfers completed once each. First-return rooted Magisk health passed and the guard was released at closure at 10:20 KST. Physical NOP and post-key PMIC evidence remain pending. The [USB-independent G4 successor](docs/reports/S20PLUS_G986N_USB_DOWNLOAD_2026-12-03.md#12월-4일-usb-독립-opp-부팅-관측-후보) matches the G4 DT and kernel config, and distinguishes CX request entry, RPMhPD registration, SE0 and DWC3/PHY callbacks, PID 1 and gadget reachability in reserved RAM. The exact candidate passed six board handoffs and four no-USB virtual readback cases. Physical boot-stage recovery remains unmeasured and G4 stays consumed. The [following OPP boot-checkpoint trial](docs/reports/S20PLUS_G986N_USB_DOWNLOAD_2026-12-03.md#12월-4일-예약-ram-표식-실기와-원본-복귀) closed on Dec 4 at 16:19:38 KST. Both boot APs transferred once, first observed original Android and Magisk root were healthy, and the guard was released. The 180-second host USB window and the 2,097,136-byte first-return scan yielded no candidate enumeration or checkpoint. Physical CX, PID 1 and USB progress remain unproved. The [integrated handoff successor](docs/reports/S20PLUS_G986N_USB_DOWNLOAD_2026-12-03.md#12월-4일-초기-인계와-opp-표식-통합-후보) places the verified early writer and OPP checkpoints in disjoint slots, retains the G4 board and kernel configuration, and passed raw ARM64 handoff cuts and independent no-USB readback. The integrated physical attempt closed on Dec 4 at 17:02:06 KST after one candidate AP and one exact original Magisk AP. First-return Android and root passed and its guard was released. The complete first-return scan had no prebranch, primary-entry or OPP checkpoint, and the 180-second window had no candidate USB enumeration. Linux entry and subsequent stages remain unproved for this candidate. The [OPP-enabled one-replug comparison](docs/reports/S20PLUS_G986N_USB_DOWNLOAD_2026-12-03.md#12월-4일-opp-활성-상태에서-한-번-재연결할-비교) has a fresh boot AP with identical board DT and final config, passing three early and four late ARM64 model cases. It observes the untouched cable for 30 seconds, then conditionally one confirmed phone-side replug, and finishes within the inherited 180-second observation. The [OPP-enabled physical comparison](docs/reports/S20PLUS_G986N_USB_DOWNLOAD_2026-12-03.md#12월-4일-opp-활성-재연결-실기-결과) recorded the exact candidate USB descriptor once on the same USB2 port at 61.235 seconds after transfer, between the replug cue and confirmed completion. Nothing enumerated before the cue. The candidate descriptor is set by PID 1 and proves its USB gadget reached enumeration. The first-original scan yielded no OPP or early records. One candidate and one original transfer closed with healthy rooted Android and guard release at 17:32:17 KST.
This file grants no device authority. The binding target contract is
`docs/operations/targets/S20PLUS_G986N_TARGET_CONTRACT.md`. Independent review
returned `PASS_GO` for the exact D0 onboarding closure and the payload-free
Download-return D1 helper; `AGENTS.md` contains one exact S20+ registry row.
This file still grants no standing device authority.
The [onboarding report](docs/reports/S20PLUS_G986N_ONBOARDING_D0_H0_2026-08-12.md) retains the identity evidence.
The [y2q mainline H0 port](docs/reports/S20PLUS_G986N_MAINLINE_Y2Q_H0_2026-11-22.md) builds a USB-first RAM witness. The [TWRP observation and AP audit](docs/reports/S20PLUS_G986N_TWRP_OBSERVE_SOURCE_VIEW_2026-11-22.md) checked both boot images against live capacity. The [corrected UniLoader run](docs/reports/S20PLUS_G986N_UNILOADER_ANDROID_F1_2026-11-22.md#corrected-ap-result) closed `NO_PROOF_UNILOADER_ORIGINAL_ROOT_RETURNED` at 22:51:32 KST on November 22. Candidate and original Magisk boot transfers completed once each. Candidate Android and the FDT marker remain unproved; fresh rooted Android and FDT marker absence were verified after physical rollback. The compatibility run released its guard and its candidate remains consumed. The [stage successor](docs/reports/S20PLUS_G986N_UNILOADER_STAGE_H0_2026-11-22.md#attended-first-return-owner) adds build-bound post-guard and vendor printk witnesses. Its [attended run](docs/reports/S20PLUS_G986N_UNILOADER_STAGE_H0_2026-11-22.md#attended-stage-result) closed at 23:09:52 KST on November 22 with one candidate transfer, one original Magisk transfer and fresh rooted Android. Both fixed pstore files were missing on the first observed return. The S20+ guard is released and the stage candidate is consumed. The [stock PMSG physical-return control](docs/reports/S20PLUS_G986N_PMSG_DOWNLOAD_CALIBRATION_H0_2026-11-22.md) describes the original preparation. The separate ADB Download comparison closed with zero marker matches. The later PROCA compatibility run also closed with original Magisk healthy and candidate Android unproved.

## Current State

The [upstream fingerprint SPI reservation candidate](docs/reports/S20PLUS_G986N_MAINLINE_HOST_RESEARCH_2026-11-27.md#11월-29일-지문-spi-예약을-반영한-gpio-24-경계-실험) passed host qualification and independent review. The six handoff DTs reserve GPIOs 20–23 and 40–43, with 173 actual model CTL reads. Recoverable milestones distinguish GPIO 24 pre-read after 19, its callback return, GPIO registration, signed TLMM callback results and first-flush completion/return. On Nov 29 the approved candidate transferred once. Its physical Download arrival window closed with zero endpoints at 04:31:59 KST. The independently reviewed one-run recovery restored the original boot once. At 04:39:38 KST the run closed healthy and released its guard. The complete first-return log contained zero current and zero historical windows, leaving physical GPIO 24, TLMM and first flush outcomes unproved. The [host reconstruction and selected next experiment](docs/reports/S20PLUS_G986N_MAINLINE_HOST_RESEARCH_2026-11-27.md#선택한-다음-실험) reproduced the physical zero summary both without a new window and after overwriting a completed one. The [RAM/ACM successor](docs/reports/S20PLUS_G986N_MAINLINE_HOST_RESEARCH_2026-11-27.md#11월-29일-samsung-로그와-독립된-ram-관측-후보) records GPIO 24 callback return, first flush wait completion and outer return even when the Samsung anchor fails. Host models distinguish live ACM, retained slots and loss of either channel. The [reviewed attended owner](docs/reports/S20PLUS_G986N_MAINLINE_HOST_RESEARCH_2026-11-27.md#ramacm-실기-실행기와-download-입회-알림) issued a 900-second ticket on Nov 29 at 05:16:30 KST after verifying the same restored Magisk boot. The [live ACM trial](docs/reports/S20PLUS_G986N_MAINLINE_HOST_RESEARCH_2026-11-27.md#ramacm-실기-결과와-원본-복귀) closed at 05:23:54 KST after one candidate and one original transfer. The popup appeared within the physical cue window and original rooted health passed. Candidate ACM was absent and the complete first-return snapshot yielded zero windows, leaving GPIO 24 return and both first-flush boundaries unproved. The [one phone-end replug successor](docs/reports/S20PLUS_G986N_MAINLINE_HOST_RESEARCH_2026-11-27.md#11월-29일-휴대폰-측-케이블-1회-재연결-준비) passed host qualification and independent review. The [attended replug trial](docs/reports/S20PLUS_G986N_MAINLINE_HOST_RESEARCH_2026-11-27.md#휴대폰-측-재연결-실기-결과와-원복) closed healthy at 05:58:29 KST after one candidate and one original transfer. The operator confirmed completion 29.888 seconds after the candidate transfer. The [full host journal](docs/reports/S20PLUS_G986N_MAINLINE_HOST_RESEARCH_2026-11-27.md#호스트-전체-usb-저널-재판독) proves enumeration of the exact candidate build and host CDC ACM binding on a separate USB 2.0 path. The SuperSpeed-bound observer selected no tty. Banner, GPIO/flush status and returned windows were absent from its evidence. The [connector-aware H0 receiver](docs/reports/S20PLUS_G986N_MAINLINE_HOST_RESEARCH_2026-11-27.md#usb-20-후보와-superspeed-download를-구분한-수신기-호스트-검증) matched both historical logical routes to one Type-C connector. The unchanged parser decoded the 126-byte guest captures via the read-only FD handoff. The [attended connector trial](docs/reports/S20PLUS_G986N_MAINLINE_HOST_RESEARCH_2026-11-27.md#type-c-커넥터를-공유하는-실기-실행기와-입회-준비) passed independent review. A 15-minute ticket was issued at 06:21:04 KST on the same restored Android boot; acceptance and transfers at issuance were zero. The [physical USB2 trial](docs/reports/S20PLUS_G986N_MAINLINE_HOST_RESEARCH_2026-11-27.md#실기-usb-20에서-받은-pid-1-배너와-첫-flush-완료) received 126 bytes from the build-matched RAM PID 1, including status 7bb proving GPIO 24 callback return, first flush wait completion and true outer return. The first-return snapshot had zero windows. One candidate and one original AP completed, rooted Android health passed, and the owner closed successfully at 06:27:24 KST. A [host-qualified bidirectional ACM candidate](docs/reports/S20PLUS_G986N_MAINLINE_HOST_RESEARCH_2026-11-27.md#ram-pid-1과-usb-20-acm-nonce-왕복의-호스트-검증) returned a fresh host nonce and sampled RAM status through virtual High-Speed CDC ACM, including 7bb and idle control 047. The [attended nonce runner](docs/reports/S20PLUS_G986N_MAINLINE_HOST_RESEARCH_2026-11-27.md#usb-20-acm-nonce-실기-실행기와-원복-준비) passed independent review. Its ticket was issued at 06:55:46 KST on the same restored Magisk boot and expires at 07:10:46 KST. No transfers occurred at issuance. The [attended nonce trial](docs/reports/S20PLUS_G986N_MAINLINE_HOST_RESEARCH_2026-11-27.md#양방향-acm-실기-결과와-원복) closed healthy at 07:03:40 KST after one candidate and one original transfer. The replug cue appeared, with no recorded completion or USB2 enumeration in the observation window. No nonce was sent. Physical roundtrip remains unproved. The [fresh attended nonce candidate with a live chat replug cue](docs/reports/S20PLUS_G986N_MAINLINE_HOST_RESEARCH_2026-11-27.md#재연결-팝업과-채팅-안내를-함께-쓰는-양방향-acm-실기-준비) passed host and independent review. Its ticket on the same restored Magisk boot was issued at 07:15:00 KST and expires at 07:30:00 KST. The [physical nonce round trip](docs/reports/S20PLUS_G986N_MAINLINE_HOST_RESEARCH_2026-11-27.md#실기-usb-20-acm-양방향-nonce-응답과-원복) passed. The S20+ RAM PID 1 returned the fresh 128-bit host nonce and 7bb on the same USB2 generation after a single 74-byte request. Original SuperSpeed Magisk restoration and rooted health passed. The trial closed at 07:28:15 KST. The [first S20+ UFS link-only H0 candidate](docs/reports/S20PLUS_G986N_MAINLINE_HOST_RESEARCH_2026-11-27.md#s20-첫-ufs-링크-후보의-순정-dt-대조와-acm-호스트-검증) returned a fresh nonce and the result of one media-free virtual HCI link command over USB2 ACM. The phone backend uses fixed host power and clock votes and requires retained controller readiness. The [attended UFS owner and original recovery](docs/reports/S20PLUS_G986N_MAINLINE_HOST_RESEARCH_2026-11-27.md#s20-ufs-링크-실행기와-재연결-입회-준비) passed independent review. Its ticket on the same restored Magisk boot was issued at 08:07:59 KST and expires at 08:22:59 KST. The [IYC2 firmware, PHY replay and stock UFS observations](docs/reports/S20PLUS_G986N_UFS_FIRMWARE_AND_HANDOFF_2026-12-01.md) identified HCI 3.0 and Samsung KLUEG8UHDB-C2D1 at HS-G1/A with two lanes in each direction on the same rooted Android boot, without a USB replug. The [automatic-first attended runner](docs/reports/S20PLUS_G986N_UFS_FIRMWARE_AND_HANDOFF_2026-12-01.md#12월-2일-자동-연결-우선-실험-준비) passed host and independent review. The [December 2 physical run](docs/reports/S20PLUS_G986N_UFS_FIRMWARE_AND_HANDOFF_2026-12-01.md#12월-2일-실기-결과와-원복) closed NO_PROOF with fresh original Magisk health. No USB2 enumeration or nonce request was observed in 180 seconds. Ticket-directory lock contention prevented the fallback cue. The first candidate remains consumed. Its [fresh successor and corrected replug runner](docs/reports/S20PLUS_G986N_UFS_FIRMWARE_AND_HANDOFF_2026-12-01.md#잠금-수정-후-새-후보-준비) passed host checks on both attachment routes and on the preceding SuperSpeed original recovery. Its [first physical UFS response](docs/reports/S20PLUS_G986N_UFS_FIRMWARE_AND_HANDOFF_2026-12-01.md#12월-2일-재연결-후-첫-ufs-상태-응답) was authenticated over USB2 after one confirmed replug: HCE 1, busy, no link command. The run closed with one original transfer and healthy fresh Magisk at 01:32 KST; this candidate is consumed. A [host-qualified first-busy-register candidate](docs/reports/S20PLUS_G986N_UFS_FIRMWARE_AND_HANDOFF_2026-12-01.md#첫-비영-busy-레지스터를-구분하는-호스트-후보) now reports the first nonzero name and full value at sent=0. The [attended runner](docs/reports/S20PLUS_G986N_UFS_FIRMWARE_AND_HANDOFF_2026-12-01.md#첫-비영-레지스터-실기-입회-준비) decoded seven busy responses across automatic and confirmed-replug USB2 paths in host tests and revalidated the SuperSpeed original recovery evidence. The [December 2 physical result](docs/reports/S20PLUS_G986N_UFS_FIRMWARE_AND_HANDOFF_2026-12-01.md#실기에서-확인한-utrlrsr과-원복) identified UTRLRSR=0x00000001, sent=0 over USB2 after one replug. At 02:01 KST the consumed candidate closed with verified healthy original Magisk. The [read-only UFSHCI sample](docs/reports/S20PLUS_G986N_UFS_FIRMWARE_AND_HANDOFF_2026-12-01.md#전송-목록-run-인계와-기존-링크-상태의-읽기-전용-관측) passed 13 virtual ACM cases. IYC2 UFSDxe can set transfer-list RUN. The physical writer remains unidentified. The [attended sample runner](docs/reports/S20PLUS_G986N_UFS_FIRMWARE_AND_HANDOFF_2026-12-01.md#run-유지-표본-실기-입회-준비) decoded full register words on both automatic and confirmed-replug USB2 paths and verified the SuperSpeed original recovery evidence. The [physical sample](docs/reports/S20PLUS_G986N_UFS_FIRMWARE_AND_HANDOFF_2026-12-01.md#s20-실기의-run-유지-표본) returned UTRLRSR=1, UTMRLRSR=0, HCS=0x10f and IS=0x400 with sent=0 after one replug. The consumed run closed at 03:03:29 KST with one original transfer, same-return rooted health and a retained-log observation gap. The [next passive experiment](docs/reports/S20PLUS_G986N_UFS_FIRMWARE_AND_HANDOFF_2026-12-01.md#기존-링크를-유지하는-다음-관측) pairs RUN/HCS/IS/AHIT samples 100 ms apart to identify newly asserted events. Fifteen H0 ACM cases separated passive indications from synthetic local attribute queries. Physical Active/Hibern8, gears and active lanes remain unmeasured. A [new passive boot candidate](docs/reports/S20PLUS_G986N_UFS_FIRMWARE_AND_HANDOFF_2026-12-01.md#hibern8-이중-표본-후보의-호스트-검증) returned both register sets in one nonce-bound ACM reply and passed 18 virtual cases, with nine measured windows and no UIC or media commands. Passive UFS observation is closed at operator request. Further passive repeats were not run. The [local DME_GET candidate](docs/reports/S20PLUS_G986N_UFS_FIRMWARE_AND_HANDOFF_2026-12-01.md#수동-관측-종료와-로컬-dme_get-후보) distinguishes fresh completions and conditional query-time attributes over ACM in 21 host cases. The [physical local GET run](docs/reports/S20PLUS_G986N_UFS_FIRMWARE_AND_HANDOFF_2026-12-01.md#s20-실기-로컬-dme_get) returned all seven attributes after one USB2 replug. Initial IS was 0x400. TX0 FSM was 5 at both reads, PA_PWRMODE was 0x11, TX/RX gears were 3/3 and active lanes 1/2. The pre-query Hibern8 state remains unknown. The [NOP H0 comparison](docs/reports/S20PLUS_G986N_UFS_FIRMWARE_AND_HANDOFF_2026-12-01.md#기존-run을-유지한-nop-호스트-대조) reached one NOP IN on an emulated, owned list. The S20+ board has no verified ownership of the firmware-allocated transfer list and issues zero doorbells. The operator closed this unit at H0 with RUN preserved. The [follow-up list-swap H0](docs/reports/S20PLUS_G986N_UFS_FIRMWARE_AND_HANDOFF_2026-12-01.md#전송-목록-교체와-시간-초과-복원-h0) temporarily stopped the idle transfer list and completed one NOP on its own virtual DMA pages. The original base/RUN returned with HCE retained. Outstanding DMA held both mappings, and physical timeout recovery remains unproved. The [IYC2 Download and DMA audit](docs/reports/S20PLUS_G986N_UFS_FIRMWARE_AND_HANDOFF_2026-12-01.md#iyc2-download-전환과-원래-목록의-수명) reproduced the stock warm-reset programming and two UFSDxe initialization paths. Neither pre-reuse DMA quiescence on physical Download nor a surviving firmware list mapping is established. The [candidate-owned NOP H0](docs/reports/S20PLUS_G986N_UFS_FIRMWARE_AND_HANDOFF_2026-12-01.md#후보-소유-목록과-hce-정지-확인-h0) now leaves the original list retired. One virtual NOP stopped the candidate list with HCE=1. Timeout return required a fresh HCE=0 read; a failed stop kept the mappings and return gate closed. Physical NOP and rollback after a pending UTP remain unproved. The [board AP and return-path rehearsal](docs/reports/S20PLUS_G986N_UFS_FIRMWARE_AND_HANDOFF_2026-12-01.md#보드용-nop-후보와-원복-실행기-호스트-검증) qualified AP 705b5910 at H0. A missing reply after 180 seconds or a hold suppresses the Download cue and original dispatch even across restart. The [IYC2 reset and USB loss audit](docs/reports/S20PLUS_G986N_UFS_FIRMWARE_AND_HANDOFF_2026-12-01.md#usb-응답-유실과-ufs-블록-리셋-뒤-dma-정지) identified the SM8250 reset line and recovered three cached outcomes in a host socket model. The [virtual ACM readback](docs/reports/S20PLUS_G986N_UFS_FIRMWARE_AND_HANDOFF_2026-12-01.md#같은-부팅의-usb-acm-재열거-뒤-nop-결과-재조회) recovered all three RAM outcomes across both loss timings, with one NOP per boot and return held on stuck HCE. The [new board AP 05d8e5f3](docs/reports/S20PLUS_G986N_UFS_FIRMWARE_AND_HANDOFF_2026-12-01.md#보드-ap에서-꺼낸-pid-1의-nop-결과-재조회) returned those three cached outcomes using its extracted PID 1 in six VM loss tests. The connected control preserved its first reply. The [attended preparation check](docs/reports/S20PLUS_G986N_UFS_FIRMWARE_AND_HANDOFF_2026-12-01.md#재조회-후보-실기-준비와-승인표-보류) verified both archives and seven virtual exchanges. With sync still active after 200 modeled polls, the candidate SMMU helper returns without a success or timeout result. The [key-recovery preflight](docs/reports/S20PLUS_G986N_UFS_FIRMWARE_AND_HANDOFF_2026-12-01.md#키만-사용하는-복구를-위한-pm8150-판독-전용-입회-준비) found that IYC2 XBL can configure the combined key for DVDD hard reset while stock Android can configure warm reset. The [consumed PON-only trial](docs/reports/S20PLUS_G986N_UFS_FIRMWARE_AND_HANDOFF_2026-12-01.md#pm8150-키-설정-실기-판독과-원본-복귀) read enabled DVDD_HARD_RESET on the combined keys and both single-key S2 enables clear. It returned to healthy original Magisk at 23:41:04 KST with one transfer each. The key-cause reading preceded that return. NOP recovery and admission remain open. One original Magisk transfer and fresh rooted Android health closed the run at 05:28:14 KST. The [attended local GET preparation](docs/reports/S20PLUS_G986N_UFS_FIRMWARE_AND_HANDOFF_2026-12-01.md#로컬-get-7회-한정-실기-입회-준비) binds only this AP to at most seven local queries, automatic-first USB2 admission and the original SuperSpeed recovery path. The [physical window](docs/reports/S20PLUS_G986N_UFS_FIRMWARE_AND_HANDOFF_2026-12-01.md#s20-실기-hibern8-이중-표본) after one USB2 replug showed RUN=1, HCS=0x10f, IS=0x400 and AHIT=0 in both samples, with no newly asserted enter or exit bit. One original transfer and fresh rooted Magisk health closed the run at 03:34:44 KST. The [attended window runner](docs/reports/S20PLUS_G986N_UFS_FIRMWARE_AND_HANDOFF_2026-12-01.md#hibern8-이중-표본-실기-입회-준비) separates comparable from inconclusive register pairs over both USB2 attachment paths.

- Operator and photographic identification: Galaxy S20+ 5G, model `SM-G986N`.
- Photographed software: One UI 5.1, Android 13, build/baseband suffix `G986NKSS8IYC2`, kernel series `4.19.113`.
- Bootloader unlock: completed, based on operator statement and the photographed
  developer-options state.
- USB debugging: enabled/allowed based on the operator statement.
- Direct ADB verification: terminal one-shot D0 PASS. USB debugging and host
  authorization were verified with one exact row in state `device`.
- Routine public-property D0: PASS for the exact same target. Current Samsung
  sales/OMC properties are `boot_sales_code=KTC`, `csc_sales_code=KTC`,
  `omcnw_code=KTC`, `omc_path=/optics/configs/carriers/KTC/conf`, and
  `omc_etcpath=/prism/etc/carriers/KTC`; the distinct `carrier_id` property is
  `KOO`. The evidence therefore records current sales/OMC configuration `KTC`
  and boot carrier ID `KOO` separately rather than claiming one unqualified
  CSC value.
- Live public identity: `SM-G986N` / `y2q` / `y2qksx` /
  `G986NKSS8IYC2`; fingerprint
  `samsung/y2qksx/y2q:13/TP1A.220624.014/G986NKSS8IYC2:user/release-keys`.
- Platform: Qualcomm `kona`, QTI `SM8250`, `aarch64`, ABI list
  `arm64-v8a,armeabi-v7a,armeabi`.
- Software health: Android 13 / SDK 33, first API 29, security patch
  `2025-03-01`, user/release-keys, kernel `4.19.113-27166950`, SELinux
  `Enforcing`, boot complete, boot animation stopped.
- Boot security observations: `flash_locked=0`,
  `vbmeta_device_state=unlocked`, verified boot `orange`. These corroborate the
  unlocked state but grant no root or flash authority.
- Operator-provided Download Mode photograph records the following
  screen-visible state: `CURRENT BINARY: Samsung Official`, `FRP LOCK: OFF`,
  `OEM LOCK: OFF (U)`, `KG STATUS: CHECKING`, `WARRANTY VOID: 0x0`,
  `QUALCOMM SECUREBOOT: ENABLE`, `SECURE DOWNLOAD: ENABLE`, RPMB fuse set and
  provisioned, `RP SWREV: B8(1,1,1,0,1,1) K0 S0`, `SPU:5`, and
  `HDMI STATUS: NONE`. This is photographic observation, not a host/ADB/Odin
  probe. It corroborates the unlocked state but does not prove flash readiness,
  rollback availability, recovery, root, or partition safety.
- The Download Mode screen's DID is a private device identifier and is omitted
  from tracked text. A clearer follow-up photograph makes the previously
  untranscribed RP SWREV and red status rows readable and is bound by SHA-256
  `e3ce871f7381b1f64abdccab4fcdbf7eeed565475704b3d122bd225e3920e7be`.
  The initial full-screen photograph remains bound by SHA-256
  `2ea3eac21446264aac030bf00c25727c3bdf478712984d9d1b8154ee524bfe4c`.
- Download Mode entry was performed by the operator outside this agent's
  command path. This recording sent zero device commands and grants no exit,
  reboot, Odin, transfer, D1, or F1 authority.
- Durable result: `PASS_S20PLUS_G986N_D0_ONBOARDING_READ_ONLY`; private result
  SHA-256 `bda29a458c11eab7634bf1d0ea9186ba314f55604e06fe0fca331ab8e6a60cef`.
- Routine result: `PASS_S20PLUS_G986N_ROUTINE_D0_READ_ONLY`; private result
  SHA-256 `5c1825b643f1745c6ed0c84b19cf4cce0246b20c4e3eb60cdb8e6047d03ba04f`.
  Its four bounded host invocations comprised two global inventories and two
  exact S20+ reads; S22+, A90, and other-target command counts were all zero.
- Counts: six bounded host ADB invocations total, including two inventories;
  three commands addressed to S20+, and zero to S22+, A90, or another target.
- Effects: device writes, root use, reboot, mode transition, payload transfer,
  and partition access all zero/false. D1/F1 authority remains false.
- Root, recovery path, rollback artifact, partition identities, and flash
  readiness: unknown and not inferred.
- S22+ and A90 state, profiles, evidence, approvals, and commands remain wholly
  separate.
- Host-only stock-artifact acquisition: exact Samsung FUS version
  `G986NKSS8IYC2/G986NOKT8IYC2/G986NKSS8IYC2/G986NKSS8IYC2` was downloaded for
  `SM-G986N` / `KTC`. The private five-file firmware ZIP passed ZIP64 integrity
  validation and is bound by SHA-256
  `1add7bd2e8b122b0668a44b084fd5e5cd62fb7b90472412d12348599d10d64d7`.
- Stock boot candidate: the AP appended MD5 verified successfully; its sole
  extracted `boot.img.lz4` decoded to a 64 MiB Android boot image bound by
  SHA-256
  `29fde3a189b906ea20ed0e14fcd7a448e005597b82e3adceea64196284bd31ab`.
  This is an offline artifact candidate, not a demonstrated rollback or flash
  authorization.
- Samsung-published source: the operator completed the official Release Center
  download for exact row `SM-G986N` / `G986NKSS8IYC2`. The intact outer bundle
  is bound by SHA-256
  `3ae8f4606ce54e931535b72c5e339494655fd5b01a8b0abc45088033410fa1a5`;
  the extracted target-only `SM-G986N_KOR_13_Opensource.zip` is bound by
  SHA-256
  `f21189586ed4739b4810a81346cee0fdd6b82aa8fd7854b6ca337e7cac13d31e`.
  Both passed ZIP integrity checks.
- Samsung kernel source: `Kernel.tar.gz` passed gzip integrity and is bound by
  SHA-256
  `4ed0aa2f390d9d847eee313693fe8b9b726f4decefc40b3ba8fde1b64272ae6d`.
  It identifies Linux `4.19.113` and exact defconfig
  `arch/arm64/configs/vendor/y2q_kor_singlex_defconfig`. The required external
  GCC 4.9/Qualcomm Clang 10 toolchain, generated final `.config`, reproducible
  build, and stock-kernel byte identity remain unproven. Detailed H0 evidence
  is in
  `docs/reports/S20PLUS_G986N_STOCK_ARTIFACT_ACQUISITION_H0_2026-08-13.md`.
- Magisk boot-only H0: official Magisk v30.7 and its tag source were pinned;
  the APK is bound by SHA-256
  `e0d32d2123532860f97123d927b1bb86c4e08e6fd8a48bfc6b5bee0afae9ebd5`.
  Its official `magiskboot` accepted the exact stock boot as Android boot v2
  with a gzip ramdisk, raw ARM64 kernel, DTB, Samsung marker, and AVB 2 footer.
  The ramdisk and DTB read-only tests both classify as stock/clean.
- Direct kernel evidence: Samsung's `extract-ikconfig` recovered the embedded
  final stock configuration, including `CONFIG_IKCONFIG=y`,
  `CONFIG_MODULES=y`, `CONFIG_MODULE_SIG=y`, and
  `CONFIG_MODULE_SIG_FORCE=y`; its text is bound by SHA-256
  `5e4e4a986f7aae396dc3ebb03818a4c0b9bea5f6948c5e17eb6abaf8d988f760`.
- AVB blocker: the stock boot's valid AVB 2 footer and the AP's separate
  top-level `vbmeta.img` both bind the exact stock boot digest. Magisk's
  Samsung AP flow modifies the separate VBMeta flags and the official first
  install flashes patched AP together with BL, CP, and CSC. That is not a
  boot-only transaction and is outside the permanent boundary.
- Current rooting verdict:
  `FORMAT_COMPATIBLE_AVB_AND_TRANSPORT_UNQUALIFIED_NO_GO`. No patched image was
  created. Detailed H0 evidence is in
  `docs/reports/S20PLUS_G986N_MAGISK_BOOT_ONLY_FEASIBILITY_H0_2026-08-13.md`.
- Routine connected-action simplification is independently reviewed and
  active for S20+ only. It covers exact routine reads, one-shot attended
  normal/Download/recovery reboot
  dispatch, the pinned Magisk v30.7 APK install, and no-clobber device-hash-
  verified staging of the exact stock AP. It grants no launch, patch, Odin,
  partition, root, or F1 action. The reviewed runner SHA-256 is
  `709a89fb35f643170a72e613105af68816a0a17ee622865f2d7ebdac6442c444`.
  The H0
  design is
  `docs/reports/S20PLUS_G986N_ROUTINE_CONNECTED_ACTIONS_H0_2026-08-13.md`.
- Patched-AP retrieval is independently reviewed and active for the current
  exact operator request. It accepts exactly one
  `magisk_patched-30700_[A-Za-z0-9_-]{1,64}.tar` in Download, verifies its
  device and host SHA-256, and publishes no-clobber into the private firmware
  tree. It grants no device write, root, patch, flash, partition, or F1 action.
  The active runner SHA-256 is
  `7b1d8989db5ffbf012cbf356e4e1411d5e487e965361b4ea61307a508b17bc72`.
- Patched-AP retrieval completed with
  `PASS_S20PLUS_G986N_PATCHED_AP_RETRIEVED_VERIFIED`. The exact
  `magisk_patched-30700_kFiLC.tar` is `7,362,972,672` bytes and bound by
  SHA-256
  `a025e13cf5665701df2229e07ecdab404a906d816aa7dd93aa3393bf8797b5f6`.
  It is a read-only private artifact under the target's private firmware tree;
  no partial remains. The private result SHA-256 is
  `c6183f5679510d713d2cefc7c58f7fbeebb811fbeb86e503f6567ca8f4b3e292`.
  The run issued zero device-effect, S22+, A90, other-target, reboot, root,
  partition, flash, or F1 commands.
- The exact `enter-download` D1 control was dispatched once and the operator's
  subsequent “다운로드 모드 진입” confirmation closed it as
  `download-observed`; it was not replayed. The private dispatch result SHA-256
  is `0f62006aa71e5d1a76e87f994d2c465fa47a8d550f2fe0e3fe99c5ab18418e84`.
- The attended, payload-free Download-mode return helper is active as an exact
  D1 action. It requires an empty USB baseline while the phone is physically
  held in Download mode, then one exact endpoint and the operator confirmation
  token before a single `odin4 --reboot -d` dispatch. It performs no AP or
  partition transfer and releases its guard only after exact normal-Android
  health. Runner SHA-256:
  `c00558393235b82e50b8df833fd97064801c3f297f1ce067cefcee27332a2bb6`.
- Odin host preparation found the full Magisk AP unsafe for direct use because
  it also contains recovery, DTBO, super, persist, VBMeta, and other members.
  A host-only builder extracted only its `boot.img` and prepared candidate and
  stock rollback AP files whose sole TAR member is `boot.img.lz4`. Candidate AP
  SHA-256 is
  `1b33d098ea34b0396330cedf2e40c508704f1ba035b1f81e80a8526a637f1be2`;
  stock rollback AP SHA-256 is
  `48a11265a6730a6ab842b07f63cffe9cbdf1582a919b02abdaf1d2b9a2e0bd6b`.
  Official Magisk v30.7 `magiskboot` accepted the candidate as boot header v2
  and its ramdisk test returned the Magisk-patched classification. These are
  private host artifacts only: Odin was not invoked, no flash occurred, and no
  S20+ F1 process or live flash authority exists.
- A target-specific one-shot bootstrap F1 was reviewed, but connected prepare
  exposed a pre-transfer Download profile mismatch: this device reports product
  `SM8250` and may negotiate the same physical port through two exact paired-
  controller topology identities retained publicly only as SHA-256. A
  correction was briefly activated, then suspended after its first approved
  execute exposed an endpoint-session defect before transfer. That historical
  activation grants no current authority.
- The first exact approved execution failed closed before candidate intent or
  Odin transfer because prepare-time Download device-node inode/devnum was
  incorrectly treated as stable across re-enumeration. Host validation and
  journal inspection proved candidate/rollback intents and raw transfer logs
  absent. A proposal to accept any fresh matching
  Download endpoint was rejected because it could transfer approval to another
  device on the same port. The dormant runner restores prepare-time endpoint
  identity equality. Only the exact host-only zero-effect abandon for this
  prepared run passed review and cleared its guard; F1 remains suspended and
  the approval must not be reused.
- The activated F1 correction now makes prepare start from exact healthy,
  root-absent Android. In one guarded execution it records a no-replay intent,
  records an empty endpoint baseline, dispatches exactly one Download reboot,
  observes an endpoint arrival after that baseline, and only then emits an
  approval token. Execute requires stable path, endpoint hash, `st_dev`, inode,
  `st_rdev`, topology, and USB profile continuity while treating mutable
  `ctime_ns` as observational; the freshly read complete identity is still
  pinned at Odin dispatch. If a stable field changes, the runner records
  the changed endpoint and stops before Odin; an attended
  `--confirm-candidate-endpoint` with token
  `S20PLUS-G986N-CANDIDATE-ENDPOINT-REENUM-CONFIRM` is required to bind that
  one observed endpoint for the sole candidate transfer. Recovery uses an
  explicit two-step physical handoff and never auto-selects a generic endpoint.
  The active runner SHA-256 is
  `fe86f61166a7f719678ca74431abb0de4f1638ead514289f973601f5b47c4cda` with
  normalized SHA-256
  `6ceec9037dad1e486450a7fc1085aeb5e527b1e3d1ec7420ac6aa23f03bb823e`.
  This correction passed independent `PASS_GO`; `F1_ACTIVE` is true, no run was
  created by activation itself, and activation grants only the attended
  boot-only F1 capability described by the target contract.
- Closed pre-candidate run state: one F1 run completed only its exact initial
  Android-to-Download transition and then stopped on endpoint re-enumeration
  before candidate intent. Host journal inspection records no candidate
  intent/result/raw output and no rollback evidence; partition transfer count
  is zero. The operator has returned the exact device to normal Android. A
  generic owner-aware `--abort-pre-candidate` health-only closure passed
  independent review and completed without Odin. Its terminal receipt records
  zero partition transfers, no candidate/rollback evidence, and both replay
  permissions false; the owning shared guard is released. Receipt SHA-256 is
  `c50a7e619015bd5061585adcbdedf6d8f3000e23b10c3e6a67f945e006ac470d`.
  Active runner SHA-256 is
  `11ca8aaef183e76c6eeec1a43e75b00bbc14e4b51650e3122c8f4bbdfdc8799f`;
  normalized SHA-256 is
  `457c6c9c06a70b431a0c352d7707c1d421bbe89f190667eb2eab608cab49c57e`.
  The closure refresh binds shared `device_action_f1_v2.py` SHA-256
  `4e61a7511cc2ed103d1cac4d1afdd2c91d6edc41e30d9bc2832229286d9ee290`;
  its intervening P3.18 changes are confined to S22+ overlay selection and do
  not change the S20+ Odin-output classifier used by this runner.
- Policy proportionality and future blockers are audited in
  `docs/reports/S20PLUS_G986N_POLICY_FRICTION_AUDIT_2026-08-14.md`.

## Completed D0 onboarding unit

The S20+-only D0 onboarding inventory completed and proved that it:

1. selects one exact authorized `model:SM_G986N` ADB row;
2. reads only bounded unprivileged identity and normal-health facts;
3. stores raw execution evidence only under `workspace/private/` with serial,
   topology, and boot ID represented by SHA-256 digests;
4. proves that no command was addressed to S22+, A90, or another device; and
5. creates no D1, F1, root, reboot, mode-transition, transfer, or partition
   authority.

The durable onboarding active-intent guard remains present. That D0 is consumed
and must not be replayed. The separately reviewed routine public-property D0
process is active for current direct operator-requested reads under the binding
contract. Its first successful read recorded the exact device's public Samsung
CSC/OMC properties and preserved their KTC/KOO role distinction. The
operator-provided photograph records Download Mode state without creating a
host-connected process.

## August 2026 bootstrap selection

On 2026-08-14 the operator explicitly accepted the possible irreversible Knox
warranty/security-state change from the first custom boot. That decision is
recorded for this exact S20+ bootstrap campaign and unchanged hazard class.
The permanent scope remains boot-only; TWRP, VBMeta, BL, CP, CSC, and all other
partition writes remain excluded.

The next unit is the smallest P1 correction needed before a fresh bootstrap:
absorb the expected Android-to-Download USB re-enumeration inside the same
guarded, freshly approved F1 invocation using causal empty-baseline/arrival and
dispatch-time endpoint pinning. It must not require a second magic confirmation
for an otherwise unchanged target/artifact/session. After host validation and
independent review, perform a fresh connected prepare, obtain its fresh exact
approval, execute the one boot-only Magisk candidate, observe bounded root or
no-proof, and perform the already-authorized mandatory stock-boot rollback.
Candidate replay remains forbidden.

The fresh approved candidate was transferred exactly once and booted the exact
S20+ into healthy rooted Android; the durable late observation proved root in
the Magisk SELinux domain. The predecessor's ctime-only endpoint ambiguity was
closed by the independently reviewed recovery continuation. The fixed stock
boot rollback then transferred exactly once. Final exact-target Android health
proved a changed boot ID and root absence, both replay permissions are false,
S22+/A90 command counts are zero, and the shared guard is released. The
terminal verdict is
`PASS_S20PLUS_G986N_MAGISK_ROOT_PROVEN_STOCK_ROLLBACK_HEALTHY`; private recovery
result SHA-256 is
`f4cad9dcf5c0b147395e48db6b009d6abb3ac8e09c064a0b6e2885e76d53a8db`.
No candidate replay or resident-root promotion occurred.

The operator observed the same first-boot failure and recovery fallback after
both patched and stock boot transfers; factory reset restored normal boot in
both directions. That symmetry leaves the cause unclassified and makes a data-
encryption/metadata/mount transition at least as plausible as a boot-image
mismatch. The reset erased the most useful failure-state evidence. Before any
resident-root attempt, capture bounded recovery logs before resetting and plan
for complete data loss as a likely recovery cost.

The current bounded unit is a separate resident-root F1 design, not a replay
or relaxation of the completed bootstrap run. Its active runner is
`workspace/public/src/scripts/revalidation/s20plus_g986n_magisk_resident_f1.py`
at SHA-256
`226842be1c5a32dd72e4af3f5d4e9936a2d389489ce09f1d904b56e955b99a22`
and normalized SHA-256
`d9a47bbc6627fbfc2f57ee18952c5d9524527c23978873ea541e04c7617c8fdc`.
It binds the same fixed patched boot and stock rollback, permits one candidate
and at most one failure-recovery rollback, and treats healthy exact-target
Magisk root as terminal success with zero rollback. Its fresh approval must
explicitly accept another factory reset and complete data loss. First-boot
failure parks for operator reset; later finalization is read-only and requires
exact identity, changed boot ID, and root proof. Independent review returned
`PASS_GO` and the capability is now `BINDING - ACTIVE`; activation itself
created no resident run or approval.

The first fresh resident run then transferred the fixed patched boot exactly
once. Initial Android observation timed out and parked without replay or
rollback. After operator recovery/factory-reset handling, the read-only
finalizer proved the exact S20+ returned with a changed boot ID and working
Magisk `uid=0(root)`. Terminal verdict is
`PASS_S20PLUS_G986N_MAGISK_RESIDENT_ROOT_HEALTHY`: candidate transfers `1`,
rollback transfers `0`, both replay permissions false, other-target/S22+/A90
command counts zero, and the shared guard released. Private terminal result
SHA-256 is
`14dfeb9bae3567dc20da9719104bceb06bf64d1a14e7880775eeb8826602fdd2`.

An ordinary reviewed Android reboot subsequently returned the exact target to
healthy Android. The routine control resolver closed the pending reboot, and a
fresh bounded read proved Magisk `uid=0(root)` on the first attempt. Magisk
`30.7:MAGISK:R` (`30700`) and `magiskd` remained active, SELinux remained
`Enforcing`, PID 1 remained stock `/system/bin/init` in `u:r:init:s0`, and the
identity remained stable throughout the read. The terminal read-only verdict
is `PASS_S20PLUS_G986N_ROOT_BASELINE_COMPLETED`; no command was addressed to
the concurrently connected S22+.

The host-only native-init architecture review is now recorded in
`docs/plans/S20PLUS_G986N_NATIVE_INIT_PHASED_DESIGN_2026-08-15.md`. It selects
a data-only Magisk `late_start` native canary as N1, followed by private
mount/UTS supervisor mechanics, a boot-ramdisk overlay canary, a retained
pre-userspace witness, and only then a global native PID 1. The current kernel
has no PID or user namespace, no veth, and no devtmpfs, so the A90 isolated-
Debian topology and a blind direct-PID1 candidate are not portable.

The next commit-sized unit is H0 implementation of the deterministic N1 module,
static AArch64 canary, no-clobber one-shot evidence format, hostile host tests,
and a draft exact recovery-aware root-data transaction. The current common and
target contracts do not authorize arbitrary `su`, `/data/adb` writes, or a
Magisk module install; no such capability, runner, artifact, approval, staging,
reboot, or device command was created by the design. Persistent Magisk root is
the prerequisite now proved, not itself proof of native init.

The reviewed R1 implementation closes preparation-output loss, post-stage
identity/helper drift, partial canary/result and read-only-audit publication
cuts, rooted-Android monotonic state recovery, truthful
`completed-source-unobserved` terminals, and stock-terminal identity binding.
Mechanical activation set both R1 constants true without changing those
command surfaces. It created no connected run or approval; fresh connected
preparation and operator attendance remain mandatory.

That H0 implementation is now complete and recorded in
`docs/reports/S20PLUS_G986N_NATIVE_CANARY_N1_H0_2026-08-15.md`. The tracked C
source SHA-256 is
`31a4413f5d1d320d81ddb8720ff2f0303fb5198cd14a746af4c6cbe47bed3f2e` and the
deterministic builder SHA-256 is
`bcbbc60052631d810ffa3f866e7077fdbc394f161c701d00f17d9c1a3166c0cc`.
The canonical private output contains a 597,720-byte static AArch64 canary at
SHA-256 `38e14e6f54374fc98604bdd61e50922ce9bff1c96feae7572221be548902066c`
and an exact four-member 598,551-byte module ZIP at SHA-256
`e06c88c3a1c029658160b974bc5938acc1f89ab68ea9a7d7d7169d5bd51525a2`.
Two native builds and two ZIP builds were byte-identical, and the QEMU/native
hostile suite passed 16/16 after remediating the initial independent review's
strict-result, intent-durability, canonical-ZIP, cleanup-authority, and artifact-
fsync findings, plus the first re-review's NUL escape, nonexistent standalone
stock-recovery authority, and namespace-fixture findings. The root-data draft
created no device authority. The final independent H0 re-review returned
`PASS_GO` for that exact artifact closure.

The operator then selected the optional binding-policy unit. A common R1
boundary, exact target specialization, exact root-data runner, separate
stock-recovery owner, and hostile host tests are now implemented and active.
Both activation constants are true. Activation created no run,
approval, staging, `su`, install, reboot, factory reset,
Download transition, or Odin transfer. Independent changed-closure review
returned `PASS_GO` for the exact frozen dormant closure. The dormant
implementation was then activated mechanically by rotating only its constants,
reviewed identities, registry/status wording, and assertions. Live preparation
remains a later explicit attended decision.

The narrowed candidate requires zero pre-existing Magisk modules and an absent
`modules_update` tree. It audits the exact canary update/active/state directory
shapes, modes, owners, file hashes, and disable-marker mode. Staging and
privileged installation have separate intents: a cut before install closes
only through exact-current same-target health/root, unchanged zero-module and
Magisk state, plus exact staged cleanup, records the current boot identity, and
records zero install attempts. The privileged Magisk sink receives only an exact re-hashed
direct shell-owned `0600` ZIP inside one exclusively claimed non-shared
shell-owned `0700` stage under `/data/local/tmp`, never a normal shared-storage
pathname. Host preflight binds that source ZIP as mode `0600` and the generated
binding as mode `0400`; bounded interrupted-push cleanup accepts only their
AOSP-derived `0666`/`0444` modes or the completed normalized `0600` modes.
Concurrent independently authorized same-shell-UID writers are
outside this lane, while the non-root shell owner keeps exact cleanup available
after a stock/root-absent return. Android-root recovery
and normal execution freshly rebind every reboot source and reject reuse of the
prepared or any earlier durable boot ID. Android-root recovery
revalidates only its frozen runner/helper closure rather than candidate build
inputs; candidate-builder import is prepare-only, and recovery CLI startup is
tested with that source missing. It includes a fresh
exact Magisk version and on-device helper-byte check before persistent recovery
effects. Physical Magisk Safe Mode is deliberately excluded: official v30.7
also changes persistent Magisk configuration/database state, including the
Zygisk setting, outside this finite module/state surface. Pre-promotion
uncertainty is therefore stock-only. Stock dispatch also pins the exact reviewed recovery owner and stock
artifact, while a completed transfer can resume health finalization without
reopening the AP. Its empty baseline is followed by a durable physical intent
and a 300-second initial wait for exact same-session arrival; an intent-only cut
may only observe the current endpoint and cannot refresh the physical action. A reporting cut after Odin
intent is observation-only and never resends the transfer. Rooted and stock
cleanup each follow a durable branch-specific terminal input. Canonical canary evidence is byte-identical to the C writer,
not merely JSON-equivalent. The CLI exposes an
automatically allocated closed-grammar `run-id`, never a caller path.

The active root-data runner is 223,363 bytes at SHA-256
`63e58f99b06275ed0d1eeacc5d87dbb7fdc1a9f471fcd7645f447345b23a3b52`
(normalized
`39cdf9eda1eb4fa8240bab49c1a45fdf54b63431908fd6721cdde2453e77544c`).
Its active stock-recovery owner is 61,312 bytes at SHA-256
`b029afc3d4a899e4d83304773f8405519bacdb02de742de015a52c97689cc2a6`
(normalized
`0bb7eab8a87d11758dac20103ede5ac16c5acbdf3cbc3b511cb30842c4f29f2d`).
Focused host tests pass 119/119; the exact eight-module S20+ aggregate passes
281/281.
Independent H0 review returned `PASS_GO` for the finite classifier, the
remote-shell quoting/root-context correction, and the source-derived Magisk
metadata candidate. Earlier rotations passed separate post-activation review;
the current metadata rotation also passed final post-activation review.
Each mechanical identity rotation introduced no further logic change; the CLI
surface and authority remain unchanged.
The base R1 capability remains active. One later attended run consumed its
sole install attempt after the old host grammar rejected Magisk v30.7's
legitimate leading system-as-root line. Installation replay remains forbidden.

The exact no-install continuation candidate is bound only to predecessor
binding SHA-256
`89098a4190d3ab2a85ddf0efd8b12ffdd800f79cf4146b8302f8e23832cf1845`
and predecessor runner SHA-256
`35dfc7557c5c9e9b3e62d4865e81122572c57d0464997f4e2a35904a0b15432f`.
It writes a zero-effect predecessor/current-runner receipt, rebinds the same
prepared boot before privileged reads, and starts only at the read-only
post-install audit; it cannot stage or install. Candidate identity is 223,363
bytes, SHA-256
`e2725e77dc552384eedc669902e35790af940d15fc786240171b50cc608ea420`,
normalized
`39cdf9eda1eb4fa8240bab49c1a45fdf54b63431908fd6721cdde2453e77544c`.
Focused candidate validation had 118 logic passes and one expected stale-hash
failure. Independent review returned `PASS_GO`; a separate identity-only
rotation produced the current active root-data identity above, with post-rotation
focused 119/119 and canonical eight-module 281/281 validation. The incident is recorded
in
`docs/reports/S20PLUS_G986N_NATIVE_CANARY_R1_INSTALL_TRANSCRIPT_INCIDENT_2026-08-16.md`.

The active continuation passed its read-only post-install audit and performed
the first reboot exactly once. The canary wrote its canonical intent but no
result, so execution stopped without replay. The preauthorized Android-root
recovery created one disable marker, performed one recovery reboot, and closed
with terminal verdict
`RECOVERED_S20PLUS_G986N_NATIVE_CANARY_N1_DISABLED_ROOTED_HEALTHY`: exact
target rooted healthy, canary `intent-only`, module disabled, staged inputs
absent, stock attempts zero, both replay permissions false, and the shared
guard released. Private terminal result SHA-256 is
`146230b0744b956bfa03c5088b7022ffe89be4d2596f0ebd3bb600eb495c7d66`.

On 2026-08-16 three fresh connected preparations verified the exact target,
Android health, and working Magisk root, then stopped before guard publication
at the Magisk install-closure read. They created no approval, staging, install,
reboot, Download, Odin, or partition effect. The incident and self-blocked H0
remediations are recorded in
`docs/reports/S20PLUS_G986N_NATIVE_CANARY_R1_PREPARE_INCIDENT_2026-08-16.md`;
the first classified retry did not prove Magisk absence because the raw
multiline script was not quoted across ADB's argument join. The reviewed fix
now sends each fixed root script as one `su -c` command and verifies UID 0 in
the same closure probe. The third preparation then exposed a separate host
metadata bug: official Magisk v30.7 installs `util_functions.sh` as `0755`,
while the runner accepted only non-executable modes. The independently reviewed
correction now requires the source-defined `0755` mode through one shared
parser/validator table. It creates no current run or approval. Any later
connected preparation still requires fresh direct operator authority.

A later reproducible-kernel-build unit would still need exact toolchain
acquisition and a demonstrated matching build; the newly recovered embedded
final `.config` removes the configuration-evidence gap but does not itself
prove stock-kernel byte identity.

## Native USB substrate decision

The S20+-only USB H0/source audit and bounded D0 observation are recorded in
`docs/reports/S20PLUS_G986N_NATIVE_USB_SUBSTRATE_H0_D0_2026-08-16.md`.
They bind the exact stock controller and live UDC to `a600000.dwc3`, confirm
configfs support/mounting, and show that DWC3 MSM dual-role, configfs ACM,
MAX77705 Type-C/PD, extcon, and Samsung USB-notifier components are built into
the exact final stock kernel. The automatic physical attach path is still the
Samsung notifier chain rather than a direct A90 transplant, but it avoids the
S22+ module-loading closure.

The next USB-specific bounded unit is H0 construction and hostile validation
of N3-U0: one temporary resident-Magisk boot overlay, one rc file, one static
AArch64 ACM witness, one owned configfs gadget, and one finite versioned serial
banner. It must close stock gadget ordering, exact cleanup, host observation,
and boot-only rollback before independent review. No candidate, USB-mode
write, reboot, boot transfer, or live authority was created by the H0/D0
decision, and A90/S22+ identities, artifacts, and commands remain separate.

That host construction is now complete and recorded in
`docs/reports/S20PLUS_G986N_N3U0_ACM_HOST_BUILD_H0_2026-08-16.md`. The witness
derives its owned `/dev/ttyGS<n>` from the exact ACM `port_num` instead of
assuming stock left port zero free, never writes `mode=peripheral`, and restores
the stock `g1` UDC after every returned effect path. Two full artifact builds
were byte-identical and the hostile host suite passes 11/11. The exact closure
is still `REVIEW_PENDING`: no connected observer, fresh boot-only candidate
binding, independent review, run, approval, or live authority exists.

The bounded host observer is now implemented separately and recorded in
`docs/reports/S20PLUS_G986N_N3U0_USB_OBSERVER_H0_2026-08-16.md`. Its 14/14
fake-sysfs/PTY suite proves dynamic `ttyACM<n>` discovery, exact product and
banner selection, empty baseline, physical-topology binding, conflict
rejection, and post-read endpoint identity without touching a live USB device.
At that point `OBSERVER_ACTIVE` remained false and N3-U0 had no independently
reviewed combined closure, attended boot owner, fresh run/approval, transfer,
rollback journal, or live authority.

The exact combined closure was subsequently reviewed independently in
`docs/reports/S20PLUS_G986N_N3U0_COMBINED_H0_REVIEW_2026-08-16.md`. The first
pass correctly returned `NO_GO` because an unbind write followed by a failed
readback could skip stock-gadget restoration and because observer target
metadata reversed Android `device` and `product`. The rotated witness now
acquires restoration ownership before the unbind boundary and its selftest
models effect-before-failure; the observer and test now pin `device=y2q` and
`product=y2qksx`. Fresh review returned `PASS_GO`, with focused 25/25 and exact
S20+ aggregate 315/315. This is host-closure qualification only:
`OBSERVER_ACTIVE` is still false and no attended owner, run, approval, boot
transfer, rollback, or final-health authority was created.

The following H0 design unit is recorded in
`docs/reports/S20PLUS_G986N_N3U0_ATTENDED_OWNER_H0_DESIGN_2026-08-16.md`. Its
dormant plan binds candidate AP
`3aad497979cfa0f247aef68f50ea792f40127afa037c134eeb0d2e96798ca7af`
and known-good resident Magisk rollback AP
`1b33d098ea34b0396330cedf2e40c508704f1ba035b1f81e80a8526a637f1be2`,
the exact reviewed observer and transport closure, one attempt per boot
transfer, mandatory rollback after candidate intent, no replay, and final
resident rooted Android on a newly observed boot ID that reuses no prepared or
intermediate durable boot ID. The host suite passes 13/13, including hardlink,
invalid-MD5, metadata, member size/hash, and boot-ID-reuse hostile cases. This is not an executable
F1 runner: it has no prepare/approval/ADB/Odin/USB-open path, its active flag is
false, and the target contract grants it no live authority. After two
blocker-first remediation rounds, independent final review returned `PASS_GO`
for the exact dormant H0 closure only; executable journal and contract gates
remain unstarted.

The next H0 unit implements that first journal gate in
`docs/reports/S20PLUS_G986N_N3U0_ATTENDED_F1_JOURNAL_H0_2026-08-16.md`.
`s20plus_n3u0_attended_f1.py` remains inactive and exposes only a host plan,
but its internal state core now provides atomic no-replace strict-typed
receipts, one shared guard, intent-before-effect nodes for initial Download,
candidate, rollback mode or physical recovery, and resident rollback, a fresh
arrival-bound per-run approval, no replay after each intent, fresh non-reused
resident final boot/root proof, and terminal-before-guard-release resume. The
focused hostile suite passes 23/23. The first independent review returned
`NO_GO` because pre-terminal writers did not require the owning guard and the
journal binding omitted its own runner bytes. The rotated candidate requires
the exact guard at every mutation and binds its normalized source identity. A
second review then rejected stale prepared-orphan reactivation after a newer
run. The current allocation guard is therefore published first with the full
prepared value; only its current guard may reconstruct a missing prepared
receipt, while older guardless prepared runs remain inert. A third review found
that the generic allocation publisher could
still recreate a guard for an older prepared run. The latest candidate limits
that publisher to a direct empty run directory; existing prepared runs can
only validate a current guard and can never publish a replacement. Fresh
independent review then returned `PASS_GO` for the exact dormant H0 journal
core. Actual
ADB/Download/Odin/USB/root consumers,
end-to-end command-count fixtures, integrated independent review, contract amendment, and
activation remain future gates; this unit grants no live authority.

The completed dormant consumer-integration H0 unit is recorded in
`docs/reports/S20PLUS_G986N_N3U0_ATTENDED_F1_CONSUMER_H0_2026-08-16.md`.
It pins the reviewed journal, Android/Download/Odin/root helper, N3-U0 USB
observer, and Odin classifier, then drives the journal through one closed fake
backend protocol. Its 16/16 suite proves intent-before-effect and exact command
counts for complete automatic and physical rollback paths, plus no replay,
guard-first rejection, foreign endpoint rejection, uncertain rollback, and
zero-backend terminal resume. The first independent review returned `NO_GO`
because the internal rollback helper lacked its own dormant gate and accepted
a caller endpoint separate from the durable intent. The rotated candidate
gates that helper and derives the backend endpoint only from
`begin_rollback()`'s returned intent. Fresh review returned `PASS_GO` for the
exact frozen dormant harness, and a mechanical status/identity rotation records
that verdict. `INTEGRATION_ACTIVE` remains false, the CLI is only
`--render-plan`, no concrete live backend is exposed, and the target contract
still grants no N3-U0 F1 authority. Concrete helper wiring, raw
evidence publication/cut resume, integrated executable review, contract amendment, and
activation remain future gates.

The next H0 unit implements the fixed concrete backend primitives in
`docs/reports/S20PLUS_G986N_N3U0_ATTENDED_F1_BACKEND_H0_2026-08-16.md`.
It has no live CLI and keeps `BACKEND_ACTIVE=false`, but its no-input
`FixedBackend` now binds the reviewed Android/Download/Odin/root helper, N3-U0
observer, exact candidate/resident AP definitions, and classifier. The 17/17
host suite proves exact source boot revalidation, fixed ADB reboot shape,
stable Download endpoint, candidate-versus-rollback artifact isolation,
intent endpoint equality, local-parse grammar conversion, exact banner/root
receipts, dormant method/helper command count zero, and rejection of ambient import
substitution across the bootstrap's transitive helper closure. Independent
review rejected those two gaps before fresh exact-byte review returned
`PASS_GO`. A later shared-transport raw-first change added one exact capture
dependency; the backend now pins it. Independent dependency-only review
confirmed every N3-consumed API definition remained AST-identical and returned
`PASS_GO`. Durable raw evidence and the attended physical-entry
bridge are explicitly false; this remains H0-only and inactive and
grants no N3-U0 F1 authority. Evidence ownership/cut resume, integrated review,
contract amendment, and activation remain future gates.

The next bounded H0 unit adds the dormant atomic private evidence owner in
`docs/reports/S20PLUS_G986N_N3U0_ATTENDED_F1_EVIDENCE_H0_2026-08-16.md`.
It pins the exact journal, concrete backend, and integration bindings and
publishes command stdout, stderr, and a strict typed result through
file-fsynced atomic no-replace names plus directory fsync. Its 18/18 hostile
suite classifies intent-only and raw-publication cuts as consumed with replay
forbidden and rejects impossible order, raw drift, indirect nodes, duplicate
keys, bool/integer substitution, foreign paths, and source drift at both
publication and certification boundaries. Results bind distinct evidence-owner
and journal identities, and every direct file helper repeats the dormant gate
and fixed-root/run-id/name checks, including root-to-run-to-file UID/GID
continuity. Three blocker-first review rounds closed source binding at the
actual boundary, direct-helper path/gate isolation, and complete ownership
continuity; fresh review returned `PASS_GO`. This owner remains H0-only and
inactive. It now pins the rotated backend, whose exact dependency closure also
received `PASS_GO`; the backend still does not yet call it, so
integrated command-return capture, journal-result derivation, physical entry,
contract amendment, and activation remain future gates.

The next bounded dormant H0 unit is now implemented in
`docs/reports/S20PLUS_G986N_N3U0_EVIDENCE_EXECUTION_INTEGRATION_H0_2026-08-20.md`.
It exact-loads the journal, consumer model, concrete backend, and atomic
evidence owner, constructs the fixed backend internally, captures actual
subprocess returns after durable intent, publishes a full operation receipt,
and derives a missing journal result with zero command replay. A restart cannot
recreate the same-invocation effect marker. Host fixtures also found and closed
the missing candidate Android-return attribution after the ACM banner. The new
execution suite passes 14/14, the five-module aggregate passes 92/92, and the
complete N3-U0 aggregate passes 130/130. The
backend, evidence owner, and execution join received independent `PASS_GO` and
are `PASS_GO_NOT_ACTIVE`; all activation booleans remain false. The two
blocker-first review rounds first removed caller-backend/forged-evidence helper
reachability and then corrected real-bootstrap Odin capture recursion.
Physical-entry integration, target-contract amendment, mechanical
activation, fresh preparation, and fresh attended approval remain future
gates. No connected action or N3-U0 live authority was created.

On 2026-08-20 a fresh attended routine `enter-download` succeeded after two
effect-free inventory failures. The operator observed Download mode and the
control guard closed. The reviewed payload-free exit then consumed exactly one
`odin4 --reboot -d` with return code zero, but the USB character endpoint was
observed as changed rather than absent. The phone nevertheless returned to
normal Android by direct operator observation. The original finalizer rejected
that truthful `RECOVERY_PENDING...UNKNOWN` result before health collection, so
the exit guard remains held and no replay is permitted. A narrow recovery-only
finalizer rotation now accepts only this exact rc0/changed one-shot shape,
preserves dispatch as unproved, repeats fresh exact Android health, and can
release the guard without Odin. Exact-byte independent review returned
`PASS_GO`. The first retained-run invocation then failed closed with no terminal
or guard release because the reconnected Android endpoint used the other
already allowlisted paired-controller topology recorded by the Download
intent, while the health helper still required the older Android-only hash.
The next narrow rotation binds fresh Android health to that exact durable
Download endpoint topology. Exact-byte independent review returned `PASS_GO`;
the retained run then used this health-only continuation successfully. The
terminal preserves the original UNKNOWN source verdict and
`exit_dispatch_proven=false`, proves exact healthy S20+ Android, and records
the single prior effect as non-replayable. The shared guard is released. No
Odin, reboot, transfer, or payload command was sent by finalization.

The next bounded unit proposes an S20+-only autonomous research session in
`docs/reports/S20PLUS_G986N_AUTONOMOUS_RESEARCH_SESSION_H0_2026-08-21.md`
and models it at
`workspace/public/src/scripts/revalidation/s20plus_g986n_autonomous_research_h0.py`.
The common policy candidate initially delegates only exact-target public reads,
normal reboot, and a new atomic payload-free Download roundtrip. Root profiles
remain deferred until their complete launcher/parser closure exists. The lane
stops in healthy normal Android at
`READY_FOR_ATTENDED_F1` and grants no F1 intent, approval consumption, Odin
payload, partition access, root write, or generic shell. The owner is dormant:
`RESEARCH_ACTIVE=false`, its CLI is only `--render-plan`, and its device/root/
effect/transfer lists are empty. Exact session budgets, expiry conditions,
private-output rules, hostile tests, independent policy review, live
coordinator implementation, and a later mechanical activation remain required
before any autonomous connected action exists.

Six independent reviews returned `NO_GO` before that policy closed, and their
findings are the constraints the model now carries: the draft contradicted its
own Odin exception and could not reuse the attended disconnect/reconnect exit; a
caller-backend hook existed; session budgets could reset; the two-effect
Download roundtrip was charged as one effect; a budget edge left an entry with
no return slot, so the return effect is now reserved before entry; relationally
forged counters could reset history; expiry recovery trusted an unbound phase
string and counter debit was not atomic with both scope snapshots and the
intent, so every recovery node must bind its fixed current guard,
campaign/session/ordinal/source/endpoint/policy, actual predecessor bytes and
both counter scopes in one atomic no-replace node; and the owner's recovery
validator was caller-self-certified and was removed completely. The owner is now
permanently render-only, defers all root actions, and grants no recovery action.


Fresh exact-byte independent review returned `PASS_GO` for this dormant policy
H0 only. A mechanical status rotation records
`H0_AUTONOMOUS_RESEARCH_POLICY_PASS_GO_NOT_ACTIVE`; no dispatch, backend,
recovery validator, root action, connected command, campaign, or session was
created. The separate live coordinator and its full current-guard/canonical
journal/cut recovery remain the next bounded unit.

Luna MAX implemented the first separate coordinator unit as a dormant H0
journal/state-machine candidate. It closes the fixed private guard and
canonical opening/session chain, exact empty Download baseline before entry,
allowlisted Download topology, two-scope monotonic counters and reserved
return, fresh non-reused post-effect boot health, and the zero-F1 readiness
terminal. The candidate is explicitly not mechanically activatable: it has no
ADB/USB/Odin observer or command backend, no public-health evidence owner,
no child-session rollover, and no complete reporting-cut finalizer. Independent
review reproduced and closed fixed-root/guard ownership, expiry, and cached-time
blockers, then returned `PASS_GO` for the exact dormant H0 model. The mechanical
status rotation records `H0_AUTONOMOUS_RESEARCH_COORDINATOR_PASS_GO_NOT_ACTIVE`
with all activation/live-integration flags still false. Live action integration,
another independent review, target status rotation, fresh attended campaign
opening, and activation remain future gates.

The next bounded unit closed the exact public-health observer/parser consumer.
It pins the reviewed coordinator and D0 inventory sources, binds the fixed
six-command transcript and exact healthy target/build/boot/SELinux result, and
accepts no caller command, callback, path, serial, or executable. Independent
review returned `PASS_GO`; the mechanical status is
`H0_AUTONOMOUS_PUBLIC_HEALTH_PASS_GO_NOT_ACTIVE`, with active, live authority,
mechanical activation, and durable-evidence integration all false. A strict
private evidence owner and campaign read/byte accounting are the next unit;
reboot/Download control remains later and F1/R1 remain attended.

## Attended root-health D0 capability

The separate fixed root-health D0 remains independently qualified and active at commit `c68f8c55cf` (43/43); it requires one fresh attended request and never permits generic `su`.
One fresh 2026-08-31 invocation stopped terminally after three host commands because the public pre-snapshot had the wrong field count; the fixed `su` command was not invoked, no retry occurred, and the failure receipt SHA-256 is `ddbab45528249b7c6c65e61d53e2a036ce5a4c67834ec78f7483038c5ebc1296`.
Host-only analysis proved exec-out double escaping; the exact two-fragment public-argv repair passed 21/21 and independent `0/0/0` review, while the public/root scripts and root shell quoting remain unchanged.
The corrected active runner is 39,819 bytes at SHA-256 `24f69cc5aa43c70558e3594534ee684db0a038e972d1b0db2f1b8d8446af2d44`; a second fresh invocation stopped after its initial nonzero ADB inventory with host/inventory 1, selected/snapshot/root/effects 0, receipt SHA-256 `2b3839be4e8870f7e7d5778e064b0968d64d779086342edb7ee56cf6ba419b63`, and no retry. After physical reconnection, routine D0 passed, then a third separately requested root-health invocation passed exact UID/GID 0, Magisk 30.7/30700, `u:r:magisk:s0`, enforcing SELinux, and stock PID1 `/system/bin/init`/`u:r:init:s0`; result SHA-256 is `88412056fb713ca127ea2bd56c0b86b1491435356faae2a371375b083ff1a180`, all effects/writes/reboots/other-target commands were zero, and any later invocation still requires a new request.

## Autonomous public-health evidence/accounting H0 qualification

The fixed private evidence owner is exact-byte qualified as
`H0_AUTONOMOUS_PUBLIC_HEALTH_EVIDENCE_PASS_GO_NOT_ACTIVE` (31/31 focused,
94/94 aggregate). It models only the initial ordinal-1 512-KiB evidence lease,
retained returns, zero-command reporting, and a parked settlement. Partial
publication remains `uncertain-consumed`: no replay, refund, control, or next
read. Its active/live/mechanical/coordinator gates and every command surface
remain false; trusted writer, durable order, execution, and activation are future.

## Autonomous public-health read-leaf coordinator H0 qualification

The separate leaf is exact-byte qualified as
`H0_AUTONOMOUS_PUBLIC_HEALTH_READ_LEAF_PASS_GO_NOT_ACTIVE` (46/46 focused,
140/140 aggregate). It pins the frozen coordinator/evidence bytes and admits
only the initial ordinal-1 lease plus a completion that always parks; control,
terminal, reboot, Download, root, R1, and F1 successors remain absent. The 19
evidence files keep their 512-KiB charge, while eight structural JSON nodes
have per-node limits and one 48-KiB aggregate. All live/writer/clock/execution/
mechanical gates remain false.

After a future combined review and activation, one fresh exact-target/
current-boot attended opening may enable its finite read without per-action prompts.
Permanent mutation or recovery-path risk always stops for fresh consent.

## Phase-B runtime-primitives qualification

Campaign Phase A, recovery predecessors, start-interlock, runtime, and receipt-06 remain inactive; the proxy audit, pure two-pass incremental parser, and x86-64 seccomp artifacts are exact-byte qualified only as `H0_*_PASS_GO_NOT_ACTIVE` after 40/40, 33/33, and 42/42 focused validation and independent final `0/0/0` reviews.
They close modeled ADB 34 version isolation, immutable ordinal framing, x32 denial, and raw execveat values but implement no real socket/proxy, authenticated wire observation, executor-owned argv/env, ADB child, journal, interlock/recovery composition, contract/mechanical activation, or live authority; a fresh post-activation attended opening is still required, while permanent mutation or recovery-path risk always stops for fresh consent.

## Recovery/TWRP execution

The T0 campaign closed as
`NO_PROOF_T0_RETURNED_STOCK_RECOVERY_HEALTHY`: its candidate and exact-stock
rollback transfers are both raw-derived complete, later Android/root health is
good, and the live recovery digest is exact stock
`dd797bc0a462d2486ff71c020e89d1137df46299374e48855012e36e86f97e0e`.
Recovery ADB/marker proof was absent, so T0 itself remains `NO_PROOF` and its
candidate is permanently non-replayable.

T1 closed as `NO_PROOF_T1_RETURNED_STOCK_RECOVERY_HEALTHY`. Its transferred
TWRP reached root ADB and matched version, incremental, security fields, adbd,
and marker; only `sys.usb.config=mtp,adb` differed from the predeclared `adb`.
The one-shot stock rollback then proved healthy rooted Android and exact stock
recovery. Both T1 transfers are proved and neither can replay.

Revision 5 and the exact target section activate attended T2. Its byte-distinct
candidate AP is
`6d10b3154f2e899ee64305f3f3279d7d5243eb917f1fedb413b8f88d22ec88cb`;
rollback remains exact stock. The active owner is
`7f5519ef76091f491165a0be5ce81733f0343318057d02f7577954db1d1a0d11`
(normalized `67f5f1708037afb6ba8c3f2879e70195453bc36df112bb37e0a37378bebd66a7`).
It revalidates the exact T1 terminal/raw observation, requires current serial
continuity, and accepts only the observed `mtp,adb` alongside a new T2 marker.
The first approval expired before candidate intent; reviewed same-boot cleanup
closed it with zero transfers. A second fresh run is terminal
`PROVED_T2_RECOVERY_RETAINED`: one candidate transfer, exact root-ADB T2 marker,
zero rollback/other transfers, guard released, and TWRP intentionally retained.

The earlier narrower B0 candidate
carries the fixed recovery-canary ramdisk in an ordinary 64-MiB `boot` image,
disables automatic `/system/bin/recovery` start, and retains PID1, ueventd,
the fixed root-ADB banner, and marker. Recovery-partition reads/writes are zero;
the fixed rollback is the known resident Magisk boot AP. Exact-byte artifact
review returned `PASS_GO_H0` at 10/10 tests and findings 0/0/0. That
artifact-only milestone did not prove runtime acceptance or live authority.
The reviewed exact owner, mandatory rollback state machine, and target-contract
activation are supplied by the bounded activation below. The first runtime
transfer is now attributed, but its B0 claim remains `NO_PROOF` and mandatory
resident recovery remains open as recorded below.

The consumed B0 run is terminal
`NO_PROOF_B0_RETURNED_RESIDENT_HEALTHY`: candidate/rollback attempts are 1/1,
resident rollback and fresh rooted health are proved, both replays are false,
the shared guard is released, and its global candidate claim remains consumed.
Its detailed revision and incident history remains in the binding target
contract and named reports rather than this current-state goal.

## Current P0 PID1 Odin F1 state

Status: `P0_PID1_ODIN_F1_REVIEW_PENDING_NOT_ACTIVE`

V2 and V3 are both consumed `NO_PROOF`, which is not a native PID1 disproof: V3
transferred one proved boot-only candidate and completed its full 180-second ACM
observation without the exact banner. One attended physical Download entry then
completed the fixed resident-Magisk rollback and exact rooted-Android health,
terminal `NO_PROOF_P0_RETURNED_RESIDENT_HEALTHY` at SHA-256
`3e306e703a68017850b206221454c5d311fe7cc88daad62b6fb8f19b5d2f6193`, with
candidate/rollback 1/1, both replays false, recovery-partition access and
other-target commands zero, and the shared guard absent. The P0 owner is dormant
and still bound to the consumed minimal candidate; any next PID1 candidate needs
a new H0 design, review, activation, fresh prepare and approval.

## Current TWRP baseline

Status: `PROVED_S20PLUS_G986N_TWRP_BASELINE_HEALTHY`

Retained T2 is the default preparation/terminal environment for new native-init owners adopting the [baseline profile](docs/operations/S20PLUS_TWRP_BASELINE_V1.md). The September 8 connected qualification left the phone in TWRP with no partition-content read/write. September 23 H0 maintenance found the shared guard absent but did not refresh device health. Boot rollback proof remains separate; new F1 owners must bind their actual TWRP start/return route.
Report: [TWRP baseline qualification](docs/reports/S20PLUS_G986N_TWRP_BASELINE_QUALIFICATION_2026-09-08.md).

The shared TWRP F1 engine/runtime has `PASS_GO_H0` for recovery preparation, boot rollback without auto-reboot, physical TWRP return, abort and durable finalization. Revision 27 dependency/baseline bindings were refreshed on September 23 with 49 focused tests and independent review; current H0 checks pass. The standalone shared runtime remains unconfigured; P2 adopts it through its own reviewed profile below. Details are in the same report.

## Current P1 PID1 exec-handoff witness state

Status: `NO_PROOF_P1_PID1_WITNESS_RETURNED_RESIDENT_HEALTHY`

P1 is consumed and closed, candidate/rollback 1/1 completed with final rooted Android health. Root/kmsg acquisition was not reached. Its one-run recovery exception is closed, with no candidate or rollback replay. [P1 recovery report](docs/reports/S20PLUS_G986N_P1_RUN_RECOVERY_2026-09-08.md). The September 23 [P2 RAM snapshot implementation and live result](docs/reports/S20PLUS_G986N_P2_RAM_SNAPSHOT_H0_2026-09-23.md) passed independent H0/activation review and 44 focused runtime/activation/integration tests, then ran under the exact attended approval. P2 is now consumed and closed as `NO_PROOF_NATIVE_PID1_RETURNED_TWRP_HEALTHY` at 2026-09-23 04:15:44 KST: candidate/rollback boot transfers 1/1 completed, physical Download and retained-T2 return completed, fresh TWRP health passed and shared guard released. The one acquisition returned a shell execution error instead of a snapshot frame despite the reader artifact being present and hash-correct before/after; command framing is the leading H0 diagnosis, with dynamic snapshot/PID1 proof still unknown. The automatic rollback Download command had an uncertain outcome and was never resent. Original raw evidence, failed preparation, activation records, consumed source provenance and journals remain private and unchanged; no replay or automatic recovery is claimed. Direct native USB remains the eventual resident direction.

## Current classic-fastboot state

The attended four-`getvar` census is terminal
`PASS_S20PLUS_G986N_FASTBOOT_GETVAR_CENSUS_RETURN_HEALTHY`: it proved a
same-target classic bootloader endpoint (`product=kona`, `is-userspace=no`) and
healthy Android return; both census ordinals are consumed.

The one-use `fastboot boot` support probe is consumed and terminal
`NO_PROOF_S20PLUS_G986N_FASTBOOT_BOOT_RETURNED_HEALTHY`; no replay, partition
write, or persistent mutation occurred. Exact stock-ABL UEFI extraction and
ARM64 disassembly now prove that classic fastboot registers only `getvar:` and
`reboot-fastboot`. `download:` and `boot` are absent, explaining the observed
`unknown command` before any accepted data phase. Exact stock has a fastbootd
route. Retained T2 contains the binary and generic service bytes, but its exact
ADB-only root USB policy removes the fastboot FunctionFS route and redirects
fastboot requests to ADB. The detailed evidence is in
`docs/reports/S20PLUS_G986N_FASTBOOT_BOOT_SUPPORT_F1_H0_2026-09-03.md`.
This T2 census required a separately reviewed volatile D1 enable; it is not an
as-is read-only entry, PID1 claim, or mutation authority.
The fastbootd census is consumed `NO_PROOF` with healthy return and no replay.
The first staged prep probe is consumed `NO_PROOF` after mount `ENOENT`, with
healthy Android return and zero USB switch/fastboot/persistent/partition work.
Q1 passed prep; Q2 is consumed `NO_PROOF` after no host fastbootd endpoint.

## Early-boot observation H0 (2026-09-05)

Static audit found identical ramoops geometry in both stock board overlays and
the retained T2 artifact; PMSG retention and native PID1 execution remain unproved.
The fixed readiness D0 is independently reviewed and active; one exact read passed
`METADATA_READY_RETENTION_UNPROVED`. Revision 8
autonomy rules and fixed D0 task authorization: [contract review](docs/reports/S20PLUS_RESEARCH_AUTONOMY_CONTRACT_REVIEW_2026-09-05.md).

The PMSG marker D1 was then activated at its pre-approved SHA and its single V1
transaction was consumed. The writer stopped at exit `65` in the descriptor
stage after every root/Magisk/SELinux/PID1/identity/boot predicate passed; no
marker byte was written and no reboot occurred. The read-only resume closed it
at `NO_PROOF_PMSG_TRIAL_HEALTHY` and released the guard. The cause is a host
script defect proven offline against the target's own mksh: the generated
scripts verified their pinned descriptor through `/proc/self/fd/N`, which an
exec'd helper resolves to itself, and mksh marks `exec`-opened descriptors
above 2 close-on-exec. V2 uses `/proc/$$/fd/N`. Independent review returned blocking findings on its
first draft; the corrected V2 adds a fixed write-path probe that gates the
marker intent, removes every `PATH`-resolved helper it owns, and executes its
complete probe/writer/reader through the target's own shell in test. It is
dormant at normalized SHA-256
`d51eb1b6f51adc0739b9e17053b52bbab8ca2e39d211921ebd204c02ba21c52b` and awaits a
fresh independent review and operator request. PMSG retention across the
ordinary warm-reboot route remains unproved, as does native PID1 execution.
Evidence: [V1 trial failure](docs/reports/S20PLUS_G986N_PMSG_WARM_REBOOT_D1_TRIAL_FAILURE_2026-09-05.md).
