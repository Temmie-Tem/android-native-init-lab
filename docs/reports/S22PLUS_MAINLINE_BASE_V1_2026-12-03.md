# S22+ mainline experiment base v1 on the FYG8 handset

The [base-v1 child](../operations/S22PLUS_MAINLINE_BASE_V1.md) combines the verified installed-root features into one experiment base: the station Image and boot DTB, a shared-rail late UFS composite, a read-only installed-root PID 1 handoff, the Wi-Fi station and gateway path, and one key-only SSH attempt on each of USB NCM and the Wi-Fi LAN. The USB attempt does not depend on Wi-Fi. It also adds one signed final sample of the UFS write gate. Only the B1 late regulator bank (L7B/L9B against the station's `regulators-0`), B4 and the USB SSH attempt changed relative to the [installed network predecessor](S22PLUS_INSTALLED_NETWORK_2026-12-02.md). `native_data` stays read-only and `maxcpus=1` is unchanged.

## Host qualification

The rebuild4 AP `c3a0853436e727b516746a659e0c07ea734f77a0769419d7b530c068f3a344da` (boot.img `25d6a9ca…`) was packaged twice with identical bytes. The isolated Odin parser accepted it without a device. The retained QEMU comparison passed eight cases on rebuild3. Rebuild4 changes only a guard against nonpositive PIDs, and it repassed the normal and Wi-Fi-failure cases:

| Case | Result |
| --- | --- |
| Normal | USB and LAN SSH verified; both listener children exited 255 after orderly disconnect |
| Wi-Fi failure | USB SSH verified, no LAN listener, `wifi_errno=ENOENT` |
| Wrong board, stray LAN peer, stalled peer, no route, `/run` and inode prefill | Refused or degraded as specified (rebuild3) |

sshd (OpenSSH 10.0) exits 255 after an orderly client disconnect. The decoder accepts exit 0 or 255 for a verified attempt and refuses the old ECANCELED encoding. Gemini r3 raised six findings, all fixed. r4 returned PASS_GO. r5 (contract adoption and adapter) returned PASS_GO with three NITs, which were fixed, and r6 confirmed PASS_GO. The base-v1 review pins a 206-source closure. Backend review v96 refreshes the eight pins that drifted from v95.

## Attended handset result

**PASS_INSTALLED_BASE_V1** on the original FYG8 handset, under goal `c3fc52f5…` (one operation, 7200 s, attended).

- The installed Debian init witness arrived as PID 1. In the same boot the Broadcom station associated, leased an address and reached the on-link gateway.
- Key-only SSH sessions verified on both USB NCM and the Wi-Fi LAN. Both listener children reported raw status `0xff00` (exit 255).
- The final gate sample was read with `gate_errno=0`: 8838 SCSI commands allowed, 0 refused, 0 writes completed, and `writes_possible=false`. Seven device-management queries were refused (IDN 13, 3, 15). WLUN runtime PM stayed forbidden.
- Guest timing: ready at 85.739 s, final frame at 87.517 s.
- The owner then requested Download over the authenticated control stream. Candidate and original-A transfers each occurred once, with three device controls in total. Android boot, root and the original boot digest were verified, and the session closed `ANDROID_CLOSED_HEALTHY` without recovery. The 555 s fallback did not fire.

| Time from grant | Event |
| ---: | --- |
| 26.6 s | Candidate transfer complete |
| 140.5 s | Candidate evidence step complete |
| 148.9 s | Original Android transfer complete |
| 203.6 s | Original Android health verified and session closed |

The canonical private closure digest is `29a9e89abf5c01ba14412cd531b343ad6982736180e8cc8b4b8f7636e369d3fe`. Goal progress now lists `installed-pid1`, `installed-wifi`, `installed-lan-ssh` and `installed-base-v1` as complete, and this goal grant is consumed. This run covered one fixed boot with one SSH session per link. Resident service lifetime, reconnection, a writable `native_data` and uncapped CPUs remain open. The SMP successor (kernel track step 1) is being qualified on the host.
