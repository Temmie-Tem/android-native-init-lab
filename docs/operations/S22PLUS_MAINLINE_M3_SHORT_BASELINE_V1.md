# FYG8 installed-root service measurement over USB

Status: **REVIEW_GATED_CAPABILITY**

The M3 USB measurement is consumed. See the [original selection](../archive/contracts/S22PLUS_EARLY_2026-12-18.md)
and the [common M3 evidence rules](DEVICE_ACTION_CONTRACT_DETAILS.md#s22-attended-m3-short-read-only-service-measurement).
No replay or longer trial follows.

Apply the complete [common M3 delegation](DEVICE_ACTION_CONTRACT_DETAILS.md#s22-attended-m3-short-read-only-service-measurement).
Keep both eight-CPU witnesses, qualified Image, DTB, overlay, module order, read-only installed Debian,
M2 supervisor confinement, private namespaces and read-only procfs. Leave the WLAN station disabled.
Use the fixed USB-NCM peer and three separate key-pinned unprivileged OpenSSH sessions.
The forced command returns the challenge, current boot and installed root identity.

Begin measurement by 180 seconds BOOTTIME. Observe three cpufreq domains and the 17 named TSENS zones
once per second for 36 sets over idle, work and cooldown windows of up to 12 seconds each.
Both last idle sets must be valid with all zones at most 38°C. A reading at or above 40°C or a 3°C
rise against that zone's last idle value stops new work and SSH. Invalid data, monitoring gaps above
1,500 ms, peer loss or expiry also stop the measurement. The sole cap-free UID/GID 1000 worker runs
fixed integer operations for at most 20 ms per 100 ms, up to 12 seconds BOOTTIME and 3 CPU seconds.
Work expires independently of the observer. Reap the worker before opening the cooldown challenge.

A positive needs all three original signed slot offers and dispositions, authenticated raw SSH replies
in the respective windows, actual worker CPU progress bracketing the second slot, worker exit and cleanup,
and a final storage gate with zero admitted writes. Preserve partial or negative evidence. Nonzero admitted
writes stop normal control. Close the initial control stream through its authenticated early return with
the existing 450/465-second limits, reset fork before 120, fallback at 555 seconds, and no reset at or after 570.
Only the original owner may perform its bounded original-A recovery. Fresh final rooted Android health
and the closed owner are required for the milestone. This child has one candidate transfer and no repeat.
