# S22+ FYG8 · server1 · 23 December 2026

**PASS_GO for H0.** The unscaled 30-minute VM completed with 12 UTC records exported and the watchdog armed through restart.
The private BOOT-only delivery for SM-S906N / g0q / S906NKSS7FYG8 is `workspace/private/outputs/server1/` in this worktree.
No live import, authorization, handset operation or hardware claim. No public service or persistent data. Service lasts 1,800 s with a 3,400 s host return budget.
Use **server1** and **40%** minimum, the higher of the retained Debian and RDX comparison floors.

## PC use

The [PC script](../../workspace/public/src/platform/base_v2/resident_ram/server1_pc.py) needs the original Debian lab client on the bound PC.
Import once from the main checkout. The unchanged importer creates its own task file.
After authorized resident SSH starts, run start once, then test as desired. Export again before minute 28. Reset loses all data.

```sh
cd /home/temmie/dev/android-native-init-lab
h=../android-native-init-lab-honey
python3 -B workspace/private/tools/lean/import_delivery.py "$h/workspace/private/outputs/server1" server1 40
pc="$h/workspace/public/src/platform/base_v2/resident_ram/server1_pc.py"
python3 -B "$pc" start
python3 -B "$pc" status
python3 -B "$pc" test
python3 -B "$pc" export
```

The script selects one current signed boot by binding, verifies the host proof and pins SSH. Start sets UTC, waits for the Unix socket and proxy listener, sends one GET per link and checks the combined export.
Status saves a private text file with service status and the last 30 journal entries.
Test skips the clock step. Export alone saves a private tar under `workspace/private/scratch/server1/` here.
The tar contains client data. Keep it private. It covers all collector logs and a UTC journal snapshot. Only the collector copy holds the writer lock, so the snapshots can differ in time.

## What changed

- [Build](../../workspace/public/src/platform/base_v2/resident_ram/server1.py) starts from the [armed RAM image](S22PLUS_RESIDENT_INTEGRATION_H0_2026-12-23.md).
  Image, early init, 13 modules, key setup, station exchange and five-unit probe match. Promotion, panel, thermal, guardian and armed restart code are unchanged.
  Outside Debian only the firewall and binding changed in the cpio. The reader needs study `BV2-ARMED-FINISH-30M` for its 116-byte finish.
- [Run 5](S22PLUS_LEAN_RUNS_2026-12-23.md#run-5-173-mib-of-debug-reservation-released) measured **7,121,848 KiB** MemTotal. Use this as the estimate.
  B removes one 173 MiB no-map entry. All other properties and the reserve map match. No 44 MiB split or page probe.
  Run 5 touched 38% briefly. The server kernel differs from the RDX test kernel and can affect totals. Slow firmware use and crash behavior remain open.
- [Passive HTTP](S22PLUS_HONEYDISPATCH_RAM_H0_2026-12-23.md) on 18080 keeps the per-link PC source rules, default drops, blocked loopback and workload egress.
  The proxy uses a Unix socket. The app has a private network and AF_UNIX only. No sample fetcher, URL job, DNS, forwarding or Internet route was added.
  The HTTP restriction trusts the interface and address. It cannot authenticate a spoofed or translated client. Only SSH exports data.
- Volatile logs have 8 MiB and 256 inodes. The unused store has 1 MiB and 32 inodes. Journald has 16 MiB.
  Full storage can lose new requests. Honey and its mounts are optional. A collector fault must not withdraw the watchdog feed from healthy Debian.
- [Run 7](S22PLUS_LEAN_RUNS_2026-12-23.md#run-7-debian-with-systemd-serving-over-usb-and-wi-fi) lacked UTC. Station stages carry boot milliseconds.
  No local UDP 123 listener was visible. The firewall blocks the inherited NTP worker. No timesyncd or RTC write.
  The [helper](../../workspace/public/src/platform/base_v2/resident_ram/server1_admin.py) signals readiness over SSH, accepts one 2026–29 PC timestamp and steps CLOCK_REALTIME.
  Honey stays closed until that step. UTC depends on the PC and link delay. Early journal entries before the step may be wrong.
- Lab has key-only SSH, no root login, password or forwarding. Its `systemctl status` wrapper asks systemd for six fixed units over a lab-only socket.
  `journalctl --utc` reads directly through the journal group. `labctl export` streams tar. The export reader runs as hdapp.
  `labctl restart honey` and `labctl restart web` queue just the pair or resident HTTP. Use `python3 -B "$pc" honey` or `python3 -B "$pc" web` from the PC.
  Web participates in health. A long restart or a failed HTTP check can end the run.
- Retained arm64 trixie supplies ps, top, ss, ip, python3 and Python SQLite. Use `python3 -m sqlite3` for SQL.
  The model lacked arm64 curl and the standalone sqlite3 command. Future Debian packages are `curl` and `sqlite3`.

## Evidence

| SHA-256 | Object |
|---|---|
| `9f4e5c639a9a5f33d4e612799f9d32a35754e713b786e26380544aff12b8dbb4` | AP.tar.md5, 45,107,241 bytes |
| `37bb13fb972a3db0c3bc6125b8256da30de998bd8c6c60e68b7a2c77d9535acf` | boot.img, 96 MiB |
| `e068e897050f1199764f007d11eb4603bd679479d339fea21a6502f915ef8ecd` | delivery.json |
| `3ba97f7c218a4fcea2b1268e144c752b80ef7ce31aaca11c348b604744d86bca` | Linux Image |
| `72dd97150211a4bd2f7fedeba2513d77630c987136c751745429000a0aba818e` | B DTB |
| `3c32746add4e48f83737a5efd2c36beff118ff5d13c997894a26c9e14ca881d7` | armed init |
| `69bbce22e257c596f94d96f0f0e7e5951341efd23651e179e04830a51a0a60e4` | board Zstd, 21,062,404 bytes |
| `198506fe016b906239a7dbf17f4e5285100969602a4fa4727ddb7050a6df36ea` | VM Zstd |

Two identical packages have one boot.img.lz4 each. The loader has 2,968,828 bytes left. The retained outer signature does not authenticate the changed BOOT.
Unicorn passed 20 cases and 1,051 copy checks. QEMU entered EL1 and EL2 and rejected EL3. The lean reader replayed saved LAN inputs. The importer copied identical bytes with an empty target in an isolated namespace.

| cgroup v2 service | memory.max | cpuset.cpus.effective |
|---|---:|---:|
| Honey app | 160 MiB | 1 |
| Honey proxy | 48 MiB | 2 |
| Resident web | 64 MiB | 2 |
| Resident SSH | 256 MiB | 3 |

Each service can use one logical CPU. Both HTTP services share CPU 2. Other work can use these CPUs. The kernel lacks CFS bandwidth, so percentage quotas cannot apply.
The VM uses the same Image. All Debian entries match except three stderr settings. Virtual init, NICs, station identities, sensors, watchdog and intercepted Download model hardware.
The exact board archive was read back from the AP. QEMU virt cannot boot the g0q hardware DTB.

### VM and host checks

- The [VM harness](../../workspace/public/src/platform/base_v2/resident_ram/server1_vm.py) uses the original station observer with a timeout, no disk and only isolated loopback on the host.
  See `workspace/private/scratch/server1/` for the private console, pcap, traces, summaries, controls and exports.
- **Clean finish.** `combined30` verified 27 signed station events, 61 samples, 31 Wi-Fi challenges, 31 banners and 7 pulls.
  No misses, fallback or reset. Guest service reached 1,800.001 s. Host observation took 1,805.148 s.
  At minutes 0, 5, 10, 15, 20 and 25 both links passed pinned UID 1000 SSH and resident HTTP.
  Each pair of honey GETs returned 200. Six tar files held 2 through 12 cumulative records, each new pair within 4 s of PC UTC.
  The model armed at boot +1.667 s, handed over one descriptor and made 362 service kicks. Maximum health age was 4.740 s against 5 s.
  Last kick, signed armed finish and intercepted restart were at +1,869.336, +1,872.358 and +1,872.472 s. Zero stops.
  The standalone classifier verdict is null. The station replay, signed shutdown and armed trace checker passed together.
  `verified.json` SHA-256 is `87212261ea0923d7e03187b73ed0bb8e4ac1f84aedfba6bcb6fc03266fa448ee`.
  The final tar `wifi-1500.tar` SHA-256 is `4b28013e51c98530d40ef1433a16574874efc679913f7d2c6aa53013863ec63d`.
- **Wrong PC.** Slirp translated a second loopback source to the permitted gateway. That test did not establish refusal.
  In `wrong3`, only the two honey source bindings crossed links. Both SSH logins and service status passed.
  Both HTTP attempts failed and the counter stayed zero. The mismatch is synthetic. Real LAN isolation remains untested.
- **Stress.** In `stress11` both services restarted after SIGKILL with new PIDs. Both ran with zero effective capabilities, NoNewPrivs and seccomp.
  A paced allocation inside the app cgroup triggered 36 max events and one OOM kill in the parent slice. Both services were active after recovery.
  The health loop continued. Both links then returned HTTP 200. The two exports held one and two UTC records plus journal text.
  The lab account could not read the raw directory or reach the proxy on loopback. It read status, the journal and all four limits.
  ps, top, ss, ip and Python SQLite 3.46.1 ran. Explicit honey and web restarts produced fresh processes and both HTTP checks passed again.
- **Fault.** In `fault`, resident HTTP froze after feed one. The watchdog stayed armed, no more feeds occurred and the guardian requested Download 3.778 s later. No signed success.
  In the later freeze in `wrong3`, one feed used a still-fresh health sample before the return. A freeze is not detected instantly.
- **Regression checks.** Python compilation, shell syntax and 53 tests passed in separate processes with source and tests on the import path.
  Offline PC tests covered all six actions using mocked transport and the final tar. Ten negative admin commands failed closed. A retained run 7 station trace verified against its own binding and failed against server1.
  The importer smoke test used no real target, grant, connected observation or run. The placeholder import was removed.
- **Failures retained.** Zstd level 19 missed the loader gap. Level 22 fits. Journal group membership alone failed in the stripped root.
  The admin socket setup now fixes journal group ownership and setgid inheritance. Sending UTC after the helper prompt avoids counting SSH startup as clock error.
  Waiting for unit completion inside the root helper could time out. The helper now queues the job and the PC checks readiness. A backend-only check preceded a connection reset. The successful trial used one export per pair.
  Several busy-host guests returned early while armed. The common return code cannot isolate the failing gate. No deadlines were widened.
  A stress fixture missed the memory event after systemd removed the leaf cgroup. Read the parent slice across a restart.
  None of these results authorizes a phone action.

Rebuild in fresh private scratch with the retained donors. Run `server1.py` for `vm`, `board`, `fixtures`, `denied` and `loader`. Run [server1_vm.sh](../../workspace/public/src/platform/base_v2/resident_ram/server1_vm.sh) with `loader`, then `server1.py pack`.
Use separate VM calls with `vm-final combined30 normal`, `vm-stress stress11 stress`, `vm-denied wrong3 denied` and `vm-http fault http`.
The isolated wrapper uses the VM lock, a 300 s fault limit and a 2,130 s normal limit. Service intervals and deadlines stayed unchanged.

## server2

**PASS_GO for the H0 benchmark. HOLD for a clock A/B.** [Both images already skip clock cleanup](S22PLUS_SERVER2_CLOCKS_H0_2026-12-23.md). The kernel forces `clk_ignore_unused`. No command-line change was necessary or possible through the DTB.
The [build](../../workspace/public/src/platform/base_v2/resident_ram/server2.py) adds lab-only `memlat` and fresh station identity. The 300 s VM passed both logins, four UTC records, export, 120 benchmark rows and an armed finish. The delivery remains 1,800 s.
AP SHA-256 `884c9af595fc903b5b79dd6783d78ace67b23bb4fc8e22d5e4f8edc2b4cb16f6`. From the main checkout with `h` and `pc` as above, use **server2** and **40%**.

```sh
python3 -B workspace/private/tools/lean/import_delivery.py "$h/workspace/private/outputs/server2" server2 40
# Only during a separately authorized service window
for action in start memlat test export; do python3 -B "$pc" server2 "$action" || break; done
```

Results go to `workspace/private/scratch/server2/` here. Bare actions still select server1.

## Useful later

**Seen** means a search-index snapshot checked on 2026-12-23 when no publication date was available. Mailing-list posts came from public archive results. No downloaded code or binaries were used.

- **Confirmed locally.** [Linux cgroup v2](https://cdn.kernel.org/doc/html/latest/admin-guide/cgroup-v2.html) and [systemd resource control](https://www.freedesktop.org/software/systemd/man/latest/systemd.resource-control), seen. Check effective CPUs and memory events in the running guest.
- **Confirmed in source.** [S22 initial USB and simplefb, 11cf389c](https://git.zx2c4.com/wireguard-linux/commit/?id=11cf389c103f69d1170fbd70acbcc282cf03b748) and [linux-next 8e675856](https://kernel.googlesource.com/pub/scm/linux/kernel/git/next/linux-next/%2B/8e67585674c6cf2330d411eed8031423d4689c2b/arch/arm64/boot/dts/qcom) identify r0q. Our 7.2.11 source agrees. FYG8 g0q vendor DTS has USB role switching. Recheck the actual PHY supplies before SuperSpeed.
- **Confirmed in source.** [S20 af7bf2a2](https://git.zx2c4.com/wireguard-linux/commit/arch/arm64/boot/dts/qcom/Makefile?id=af7bf2a2bf8fe01b6e2f68af19517a4eec48bdbb) and [S20 FE 6657fe9e9f23 and pin correction, 2025-09-28](https://lists.openwall.net/linux-kernel/2025/09/28/95). Local SM8250 common DTS has USB, UFS and ramoops. The two board files name distinct firmware.
- **Confirmed in config.** [A510 counter erratum 2457168, upstream 573371ca](https://cos.googlesource.com/third_party/kernel/%2B/9a18b2ff1c0746bfe9fbededcf44f43b609a20b5%5E%21/). Local Kconfig and cpu_errata.c include the workaround. CPU revision applicability was not measured.
- **Plausible only, seen.** [OnePlus 10 Pro and Mi 10T Pro headless Debian ports](https://github.com/crazynucfan/phone-nodes) describe matched kernel, DTB and module packages. Compare those artifacts when designing updates. Their kexec fallback is untested here.
- **Plausible follow-up, no g0q test.** [postmarketOS, 2025-08-03](https://postmarketos.org/blog/2025/08/03/pmOS-update-2025-07/) reports a Wi-Fi firmware loader fix. [Asahi, 2021-03](https://asahilinux.org/2021/03/progress-report-january-february-2021/) explains why vendor DT conversion needs semantic review. Keep firmware lookup and DT provenance together.

## Traps seen elsewhere

- **Contradicted in this guest.** [systemd journal group defaults, v256, seen](https://www.freedesktop.org/software/systemd/man/256/systemd-journald.service.html) did not establish access in our minimal systemd 257 root. Check an actual non-root read.
- **Contradicted locally.** A downstream DTS omission does not establish free RAM on FYG8. Compare [SM8450 mailing-list proposal, 2026-07-12](https://lists.openwall.net/linux-kernel/2026/07/12/109) and [r0q placement review, 2025-10-14](https://lists.openwall.net/linux-kernel/2025/10/14/1367) with the [local memory audit](S22PLUS_MEMORY_RELEASE_NEXT_H0_2026-12-23.md). Neither qualifies a g0q release.
- **Plausible only, seen.** [LineageOS Tab S7](https://lineageos.github.io/lineage_wiki/devices/gts7lwifi/) is an Android SM8250 reference. [Tab S8](https://github.com/kubierend/sm-x700-linux) uses a postmarketOS overlay. [Tab S8+ r26](https://github.com/aaronsb/sm-x800-linux) reports a reset with DPMS off. None was tested here. Our [panel sequence](S22PLUS_SESSION_OLED_2026-12-14.md) has separate handset evidence.
- **Contradicted by the linked text, seen.** The [Note20 Ultra port](https://github.com/Glaysia/c2q-arch) describes S20 FE r8q in its instructions. No Note20 result was transferred or tested.
