# S22+ attended RAM Wi-Fi station trial

Status: **REVIEW_GATED_CAPABILITY**

The sole eligible candidate is the g0q boot-only AP with SHA-256
`c398b74e34412a73510b64a01e39daf893015e521aea1af109466d9730bb250e`.
Only the operator's SM-S906N/g0q/S906NKSS7FYG8, Android origin, original
verified A, physical attendance and one new 1,800-second one-operation grant
are eligible. The prior station AP and both enumeration APs remain consumed. The existing
mainline session, exclusive owner, fresh D0, candidate claim, exact Odin
delivery-path verification for both APs, original-A recovery and rooted health
apply. A successful host preparation does not open the grant.

The packaged RAM station retains the enumeration board's post-arm PCIe power,
reset, bus discovery, USB switch and timed return limits described in the
[enumeration policy](S22PLUS_MAINLINE_WIFI_ENUMERATION_V1.md). Its station DT
and kernel may bind the BCM4389C1 PCI function, its DMA domain, MSI and wake
GPIO. The brcmfmac/WCC driver may reset and initialize this one function,
transfer its FYG8 firmware, board data and CLM data into radio memory, and
start the radio. The fixed userspace may scan, authenticate, associate and
reassociate with the single operator-selected private network, obtain IPv4
by DHCP, and send at most three ICMP echo requests to its WLAN IPv4 gateway
in the first link trial. If the target identity changes after a probe, its
result is unattributed even when packets were sent. SSID, secret, addresses and raw reports stay private.
The ordinary fixed station startup and late-interface observers are included.
There is no media, UFS, AP mode, external traffic endpoint or general shell
in this profile. The temporary boot AP contains the private supplicant profile.

The diagnostic successor preserves the first station's kernel, DT, firmware,
network trial and single reset owner. The brcmfmac module records a maximum
of 64 ordered stage names with signed return codes and an overflow flag in
module memory. Its boot-local, read-only parameter remains available following
PCI detach while the module is loaded. The station report includes that
snapshot or an explicit unavailable result, plus the current driver binding
and endpoint wireless-PHY and network-device counts. It exports no kernel
addresses or arbitrary kernel log. Only the identified successor and a fresh
attended grant may exercise the station effects.

The USB report service operates in its own network namespace. Its pinned
unprivileged forced command and port-bound host socket provide four first
reports in order (enumeration, station, link and traffic) before N launch
plus 240 seconds. A not-ready status with empty output allows another read
inside that window. A negative traffic result is valid. After saving and
validating all four reports for the same boot, the same owner may send one
fixed SSH return request containing the digest of the four complete captured
files. It must recheck the mounted USB interface, exact host key, run keys,
target, grant, unchanged capability, consumed owner and original time window.
The return intent is durable before launching SSH; an uncertain outcome does
not authorize retry. This command cannot supply a reboot target. The guest
checks all four local files and its current boot before signaling the single
armed return child. Only that child may issue RESTART2(download), once. It
accepts an early commit at a sampled guest BOOTTIME below 540 s. A scheduling
delay after acceptance can place the call in the 540–555 s interval or later.
Without an accepted early commit the child waits for the original 555 s
threshold. Both branches share the final BOOTTIME check below 570 s before
the sole syscall. These are userspace clock checks; kernel completion has
no guaranteed deadline. A lost USB session leaves the timer armed. A request or disconnect alone proves neither
Download arrival nor original-A completion.

The original 660-second Download observation and original A remain with the
same owner. During this candidate's recovery observation, one initial USB
inventory departure before endpoint enumeration can trigger a new read at
the same sequence within the existing deadline. A failed inventory produces
no ticket. Generation, topology, complete measured identity and all transfer
checks still apply. An ambiguous transfer never replays. If observation
stops, only the original owner's existing bounded attended fallback applies.
