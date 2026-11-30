# One attended S22+ Wi-Fi Internet trial

After the successful control-reserve station's rooted FYG8 Android closure
`d5ca5a37ab317d7339d67e65c666e8f9d27933fdcf1f1f976c9bd5409cd21ced`,
one new attended series can admit only candidate AP
`b07917e204ead4413844aabfcc15039e4185974e836c6e64159951a4a23e89a0` on
SM-S906N/g0q/S906NKSS7FYG8. It requires a fresh exact returned approval,
one durable one-operation claim, 1,800 s fitting within the two-hour outer
session, fresh D0, and exact original-A recovery as in the
[station policy](S22PLUS_MAINLINE_WIFI_STATION_V1.md). Both Wi-Fi cycle
launches remain consumed. Its unclaimed third slot terminated on success.

The station may perform its existing private-network trial. After a verified
WLAN gateway reply and a fresh matching association check it may attempt one
IPv4 UDP A query for `one.one.one.one.` to Cloudflare's primary standard
public resolver. It may make one TCP connection to port 443 on either of the
two standard IPv4 resolver addresses and send one TLS-protected HTTP HEAD
for the root of `one.one.one.one`. Use the first permitted A answer; on DNS
failure use the fixed primary address. Both sockets require SO_BINDTODEVICE
on wlan0. The probe accepts no URL, shell command, redirect, proxy,
credentials, user data or caller-selected destination. It retains only the
two enumerated results in the sealed traffic report. A final association
mismatch invalidates attribution. The local probe alarm is 14 s and its
parent timeout is 16 s with a one-second kill grace.

The probe uses SNI, authenticates the hostname and chain against the packaged
Mozilla roots and verifies certificate validity throughout its fixed private
qualification window (Unix seconds 1796081501 through 1796167901). Each new
effect checks the host's current UTC and reserves a full operation before the
window end. This avoids a dependency on the mainline guest's real-time clock.
A valid TLS HTTP status received from the fixed address can prove HTTPS when
DNS fails. Combined success requires both the permitted DNS answer and a valid
HTTPS status, in the same bracketed station result.

The boot image differs from the successful control-reserve station only in
the read-only test program, roots, traffic producer and per-run SSH keys.
The original four-report receipt, early Download, 555 s fallback, physical
attendance, single original Android transfer and final health verification
remain binding. The scope ends with this attempt.
