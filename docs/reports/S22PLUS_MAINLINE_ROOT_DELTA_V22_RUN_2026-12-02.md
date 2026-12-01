# S22+ read-only installed-root path comparison on the handset

The attended V22 run completed on December 2 and the original owner closed
`ANDROID_CLOSED_HEALTHY` (receipt `d41dc8eb5ab3…`). Candidate and rollback
each transferred once. The observer received a same-boot USB report, then
requested Download on the original connection. Final health verified the
original boot and supporting partition digests, rooted Android, and a new
boot ID at 247.2 seconds from grant opening. No physical replug was needed.

## Differences from the VM and the installation archive

All 9,007 reference rows were inspected. The three changed row IDs resolve
to `var/lib/dpkg/status`, `var/lib/dpkg/status-old` and `var/log/wtmp`,
also the three changed rows of the P463 VM fixture. No reference row was
missing, and none of the 8,175 boot inputs differed. The scanner hashed
199,364,898 bytes and enumerated 1,006 directories. All 69 unlisted name
slots fitted in the report. Every one of the VM's 63 name fingerprints
was present on the handset.

| Additional handset names | Number | Evidence for the identification |
| --- | ---: | --- |
| `var/lib/g0q-mainline-4d` | 1 | Fixed marker name and digest read back during ML069 |
| P463 phase-one early and runtime evidence files in `var/lib/lab` | 2 | Paths derived from the retained P463 run identity and producer naming rules |
| `var/log/messages.0`, `var/log/messages.1`, `var/log/messages.2` | 3 | The installed `/etc/init.d/lab-log` configures busybox syslogd with a 128 KiB rotation size and three backups |

Each identification matches the observed parent and a 64-bit prefix of the
hash over the whole relative path. The rotation names were checked after the
original comparison dictionary left three names unresolved under `var/log`.
V22 identifies archive row IDs and name fingerprints. It does not measure
the current contents of those extra files, the replacement dpkg database
bytes, or every descendant of an unlisted directory. No observed additional
name points into a startup directory. Installed execution still requires
admission in the boot that will execute it.

The authenticated result was rederived from the preserved USB packets.
The exact task begins `f8fb5db0` and its private receipts are in
`workspace/private/outputs/s22plus-root-paths-h0-20261202-2/`.
The [V22 preparation](S22PLUS_MAINLINE_ROOT_DELTA_V22_H0_2026-12-02.md)
covers the report limits and negative fixture with a startup-directory change.
