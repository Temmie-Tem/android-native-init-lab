# FYG8 V2 idle soak design (H0 only)

Question: can one boot stay reachable at idle for 43,200 seconds, and what
does the last independent sample say when reachability changes? Stop the
comparison at the first negative. No bulk traffic, injected CPU load,
physical interface, storage device, recovery command or attended entry point.

* Inherit the pinned LISTENER_01 observer preamble, private mounts and
  passive socket. The RAM firmware directory is visible from both mount
  namespaces. Authenticate the USB stand-in before configuring the station.
* Two restricted virtual networks carry short authenticated HTTP messages.
  Use a fresh key per VM in tmpfs. Challenge each reply and bind the path,
  request, boot and cursor. Record bounded evidence on the host. An SSH
  identification exchange measures reachability only.
* The guest owns sampling on an absolute BOOTTIME schedule, independent
  of reads. It keeps bounded counters and one overwrite ring. The host
  checks both WLAN services every minute, reads deltas on USB every fifth
  minute and immediately after WLAN failure. Use WLAN if USB fails.
  Log both ends of every USB transaction, including unsuccessful setup.
* Fail closed on incomplete coverage, stale samples, authentication errors,
  gaps or ambiguous identity. Invalid evidence cannot become a healthy run.
  Both paths disappearing is an observation. Only a new authenticated
  boot proves a reset. Timing correlations are hints.
* Prove the 12-hour schedule with a scaled VM, exercise faults, then
  qualify the same guest at real speed for at least 30 minutes. The
  shorter control cannot earn a 12-hour verdict. Keep recovery accounting
  separate from observations. See the [qualification report](../../../../../docs/reports/S22PLUS_V2_SOAK12H_H0_2026-12-17.md)
  for the proposed physical scope. No adoption or activation here.
