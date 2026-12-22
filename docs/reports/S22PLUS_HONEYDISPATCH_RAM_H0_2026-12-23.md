# S22+ FYG8 · HoneyDispatch in RAM · 23 December 2026

## Image and scope

Offline, diskless integration of the [resident 30-minute build](S22PLUS_RESIDENT_INTEGRATION_H0_2026-12-23.md)
and the [HoneyDispatch package](S22PLUS_HONEYDISPATCH_PACKAGE_H0_2026-12-23.md).
The [earlier VM](S22PLUS_HONEYDISPATCH_VM_H0_2026-12-23.md) tested persistent
volumes and collection. This trial has neither. No handset, network discovery,
router change, session, dispatch, installation or contract edit.

**Measured on the host.** The [overlay builder](../../workspace/public/src/platform/base_v2/resident_ram/honey_ram.py)
starts with the two retained resident final archives. Both matched the reported
XZ digests and decompressed to the corresponding newc streams. The two early
init executables, kernel, DTB, 13 modules, station binaries and transport are
unchanged. Outside Debian only the L1 rules and the new station binding differ.
The binding covers the trial archive before replacement of the donor binding.
The guardian, sole watchdog owner, signed exchange, 5 s health freshness,
panel sequence and absolute 820 s / 2,020 s alarms are inherited byte for byte.

The embedded kernel config equals the resident build config. SCSI disk, UFS
host, MMC, NVMe block, USB storage, virtio block and loop are disabled.
None of the modules provides a storage path. The Debian 13 systemd 257 RAM
tree totals 536 entries below its root and 49,228,787 bytes of board file
data. Python 3.13 and selected standard library modules came from a read-only
extraction of the retained arm64 model. The local and main model extracts
compared equal. The VM and board Debian trees differ only in the SSH client
public key and three resident service stderr settings.

| Embedded object | Bytes | SHA-256 |
| --- | ---: | --- |
| ARM64 Image | 44,243,456 | `3ba97f7c218a4fcea2b1268e144c752b80ef7ce31aaca11c348b604744d86bca` |
| Board early init | 861,440 | `0f30d253c59cae211c802ebcb77984501ec2e2a25e2c7503f2c1c002975576ba` |
| Board XZ | 21,484,128 | `4377181fb302a5c7badb0882806796bcc2eeb8a017807aa9924d9a1f2309d7b1` |
| VM XZ | 21,478,916 | `9c485360e2d45bf90fb6d350238aaa44b40b888ecfe520e5be964fc4e91c4d73` |
| uniLoader | 65,919,648 | `8dad2dc8bb0c2ec4e0e617cbdb35723636a2a2612d234dc5abbe2d35d16b0d98` |

The board archive grew by 3,225,432 bytes. It leaves 2,547,104 bytes in
the independent 24,031,232-byte RAM placement window. All 20 linked loader
cases and 1,051 aligned copy checks passed in Unicorn.

## Containment

The existing early L1 transaction precedes link startup. Input, forward and
output default to drop. The only external clients for TCP 18080, management
SSH 2222, resident HTTP 8081 and signed observation 8080 are the original
per-interface PC addresses on Wi-Fi and USB. TLS 47649 stays USB-only.
Loopback cannot reach 18080. TCP output requires an established reply to
that link's PC. Both workload UIDs are then denied, including loopback.
The station retains DHCP, gateway echo, the signed UDP witness and time
traffic to the PC. New external sends for those exceptions require UID 0.
There is no general DNS, IPv6, forwarding or public listener allowance.
VM-only socket mappings terminate inside a separate, loopback-only network
namespace. No port was published on the PC network.

The [passive entry point](../../workspace/public/src/platform/base_v2/resident_ram/passive.py)
generates a fresh in-memory seed. An unprivileged nginx worker reaches
the app through the group-restricted Unix socket. The app has a private
network namespace and only AF_UNIX. The collector, fetch code, archive,
timers, loop mounts and sample service are absent. The resident keys
oneshot mounts separate tmpfs volumes with nodev, nosuid, noexec and
nosymfollow. Logs have 8 MiB / 256 inodes, unused quarantine has 1 MiB /
32 inodes and journald retains the resident volatile 16 MiB limit.
All disappear on reset. The kernel lacks CFS bandwidth control, so do
not count the package's CPU quotas as enforced.

Health now requires all five resident units plus honey.slice, honey-app
and honey-proxy, the backend socket and the proxy PID file. The previous
PID 1 check, local SSH command and exact HTTP body still run. A stopped
workload gets no restart grace. Unit health cannot by itself establish
that the app is answering or recording requests.

## PC verification

The [lab script](../../workspace/public/src/platform/base_v2/resident_ram/honey_pc.py)
takes the private `station-fields.json` and the corresponding signed
`station/` trace directory during service. It reconstructs the boot and
Wi-Fi peer from the trace, verifies the per-boot host proof and pins SSH
on both links. Each link sends two ordinary GETs and requires a count
increase of two. The app recounts newline-terminated ingest records under
the writer lock after close, including sealed logs. It publishes only the
integer. The non-root SSH user cannot read the log directory.

The SSH command also checks local refusal of empty UDP sends to two other
LAN addresses and an off-subnet documentation address. Timeouts and
remote refusals fail this check. No real public server is a target.
A missing route and a firewall denial have separate results. Use only
with an authorized current trial, the matching private client file
`workspace/private/scratch/ram30/board-client` and no concurrent traffic.
The VM uses its own key. Neither client private key is in the AP.

## BOOT-only delivery

**Measured.** The private output is
`workspace/private/outputs/s22plus-honeydispatch-ram30-20261223/`.
The AP has one member. Two independent packs agreed byte for byte.
BOOT v4 occupies exactly 96 MiB after padding, with 33,298,304 bytes of
zero padding between vbmeta and the footer. No further trimming was
needed. The retained outer signature does not authenticate the new payload.
QEMU entered the actual loader at EL1 and EL2 and rejected EL3.

| Object | Bytes | SHA-256 |
| --- | ---: | --- |
| `AP.tar.md5` | 45,516,841 | `1e1be04e7b16a7247887360abb4ec8bd252303250dec2c0fba6980fe50dea968` |
| `boot.img.lz4` | 45,514,831 | `d19119075a505b2c1f15f1969c6b062334ffef5dd3e301302ef13d5592ef20bf` |
| `boot.img` | 100,663,296 | `20318addd27301d479a9310232a88dc2868c9c25efb77f4f9b9a68a7c62634d9` |
| `delivery.json` | 2,419 | `5d3025bf01fbdd4db888a94249e37ad648e13d30285e41cbb24d3288586c5bff` |

The [delivery builder](../../workspace/public/src/platform/base_v2/resident_ram/delivery.py)
used private copies of the main checkout's lean reader and station.
The reader changed during preparation. The final copy of
`s22plus_lean.py` has SHA-256
`c7073e77e92b4b53f3e750af72f3af077846a7f95c39ad7bdd64265e10572fa9`.
Its `_pin` and `_check_boot` accepted the AP and decoded BOOT. The
`member` field is that actual compressed member's name, size and digest.
The builder also compared the embedded Image, DTB and XZ. Station
construction and preflight used the retained address and route captures
in place of live observation. The station rejected a shortened return
window, a wrong BOOT hash and an empty ACM identity. The builder's
additional comparison rejected a changed member size.

All delivery dependencies are local to the output directory. The separate
`station-fields.json` supplies the station and AP pins and 3,287 s minimum
return window. These absolute paths are specific to this worktree.
Keep the entire output private. It contains lab credentials. No target,
grant or recovery authorization is supplied.

## Continuous ARM64 VM result

**Measured.** One unaccelerated run of the [resident harness](../../workspace/public/src/platform/base_v2/resident_ram/exercise.py)
with the same kernel, two emulated NICs and no disk passed. All 27 signed
events verified. Systemd reached health at boot +20.510 s. The first
modeled feed was at +60.033 s. Modeled panel completion and the long
alarm followed at +60.037 s. The host measured 1,805.121 s from service
start to the end of the last probe at the 1,800 s slot plus five seconds.

- All 61 samples, 31 Wi-Fi HTTP challenges, 31 SSH banners and seven
  authenticated USB pulls passed. Zero transient misses, fallback reads
  or resets. All 362 feeds had strictly increasing health samples. Maximum
  age was 2.414 s and maximum gap was 5.018 s.
- At minutes 0, 5, 10, 15, 20 and 25 both links passed exact resident
  HTTP and pinned UID 1000 SSH checks. All 24 synthetic GETs returned
  200. Twelve SSH readbacks advanced by two each, from zero to 24.
  Each returned EPERM twice on the LAN and ENETUNREACH off-LAN.
  The Wi-Fi capture independently contains the twelve Wi-Fi test GETs.
  A separate host-proof test accepted one correct proof and rejected seven
  mutations.
- The authenticated BV2CLOSE confirmed disable and 362 feeds at boot
  +1,868.655 s. The guardian recorded a single unarmed return at
  +1,868.657 s. The VM result combines trace replay, signed close and
  guardian state. The standalone classifier verdict is null.

Private scratch is `workspace/private/scratch/ram30/`. See
`full30/{console.log,trace.jsonl,verified.json,lan.pcap}`,
`full30-pc.log` (captured harness stdout), `carrier/`, `delivery.log` and
the `fail-*/` directories. The trace SHA-256 is
`fe0e3af2cfc7a9691592928ae92d074a73748e637861e2f08fb71c59a07adb6c`.
The verified result SHA-256 is
`91eb595037a2db65486147ead9e517d074db87d9f0a66294ab087e43709f1063`.

## Failure boots

**Measured.** The [fault overlays](../../workspace/public/src/platform/base_v2/resident_ram/fixtures.py)
are confined to VM copies. Times are from guest boot. All startup
refusals returned unarmed. Each runtime loss returned armed without
a second feed.

| Injection | Feeds | Return, s |
| --- | ---: | ---: |
| Broken resident HTTP unit | 0 | 13.129 |
| Next boot with spent route decision | 0 | 19.512 |
| Missing Debian root | 0 | 9.902 |
| Full key-generation tmpfs | 0 | 14.366 |
| Both HoneyDispatch tmpfs volumes out of bytes and inodes | 0 | 15.558 |
| Killed running app | 1 | 62.320 |
| Killed running proxy | 1 | 62.041 |
| Frozen PID 1 alone | 1 | 64.795 |
| Removed Wi-Fi address | 1 | 61.280 |

The quota fixture added only a guest-local host route for the off-LAN
documentation address. Root, app, proxy and lab UIDs each got EPERM
on an empty UDP send over that route. It then filled both volumes and
systemd refused the backend's state directory with ENOSPC. The first
attempt showed ENOSPC but the keys service discarded the probe's stdout.
Only the fixture's output stream changed for `fail-quota2/`. The original
batch therefore has one rejected result, superseded by the measured repeat.
In the two unit-loss boots the main processes had zero effective
capabilities, NoNewPrivs set, seccomp filter mode and memory.max values
of 160 and 48 MiB respectively.

Early VM work also uncovered a conflict between the sandbox's private
devices and direct console stderr. The app failed at systemd step STDERR
with no feed. Keeping the workload on journald allowed startup with the
sandbox intact. No physical outcome follows from the modeled watchdog,
power, mux, radio, panel or VM poweroff.

## Reproduction and limits

From this worktree with fresh private scratch and the retained inputs,
run the following offline. New trial keys change the binding and hashes.
Each `run.sh` uses the shared vm5 lock with a 3,600 s wait and a bounded
timeout. The VM contains no real client private key.

```sh
ram=workspace/public/src/platform/base_v2/resident_ram
python3 -B "$ram/honey_ram.py" vm
python3 -B "$ram/honey_ram.py" board
python3 -B "$ram/package.py" loader
"$ram/run.sh" loader
python3 -B "$ram/package.py" pack
python3 -B "$ram/honey_ram.py" delivery
python3 -B "$ram/fixtures.py"
"$ram/run.sh" vm-final full30 honey
"$ram/run.sh" vm-unit fail-unit unit
"$ram/run.sh" vm-final fail-spent spent
for fault in missing full quota app proxy hung network; do
    "$ram/run.sh" "vm-$fault" "fail-$fault" "$fault"
done
```

**Host checks.** Python compilation passed for the six changed scripts
and 13 embedded app files. All 53 offline tests passed in separate
processes, comprising 13 package, 13 BV21 delivery, six L1 and 21
resident VM tests. The first combined run lacked the tests import path
and the next hit a shared module-name collision. No assertion changed.
The scoped identifier, link and whitespace checks passed.

**Inferred.** The measured image fits this bounded passive trial.
The firewall trusts an interface and source address. That does not
authenticate the PC at HTTP level. The count measures complete log
lines in RAM, with no persistence or guarantee under concurrent traffic.
The tests cover synthetic requests and explicit local egress refusals.
They do not demonstrate router isolation, resistance to source spoofing
or behavior under sustained load.

**Unknown and operator decision.** Real link availability, DHCP timing,
power, thermal margins, panel state, watchdog behavior, Download and
Android restoration remain untested for this image. The operator must
decide whether to authorize an attended BOOT-only trial including the
lab requests and non-root SSH checks on both links. No public exposure,
port forwarding, active collection or persistent deployment is proposed.
