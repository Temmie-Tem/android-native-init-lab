# S22+ server7-30 · g0q FYG8 · 24 December 2026

## Attended operation under [revision 176](../operations/S22PLUS_LEAN_CONTRACT.md)

**Host only. Await independent review.** `177bea29…`, `f1091e00…` and `96f83aa4…` are withdrawn.
The [seal](../../workspace/public/src/platform/base_v2/home_server/seal.py) binds run 29. Delivery in `workspace/private/outputs/server7-30/`. Use this worktree root.

```sh
ap=527d09baed9264f7665e1c36c04059f876529acf0442e90301e53c722078710c
s=workspace/public/src/platform/base_v2/home_server
python3 -B "$s/import_delivery.py" "$ap" 60
```

After review import once as `server7-30-r176`. BOOT alone is insufficient.
**Only the operator** adds task storage to the matching session, attended only.
This prints both objects and uses the session expiry.

```sh
( set -eu
  g=../android-native-init-lab/workspace/private/s22plus-lean-session.json
  d=${g%/*}/outputs/s22plus-lean-images/server7-30-r176/task.json
  test -f "$g" && test ! -L "$g" || exit 1
  t=$(mktemp "$g.XXXXXXXX")
  jq -e --arg ap "$ap" --slurpfile d "$d" '
    select(.storage==null and .end_unix>now and
      .scope==$d[0].scope and .target==$d[0].target and
      (.attendance=="attended" or .attendance=="mixed") and
      (.ap_sha256 // $ap)==$ap and $d[0].ap.sha256==$ap)
    | .storage=($d[0].storage+{away:false,end_unix:.end_unix})' "$g" >"$t"
  mv -T "$t" "$g"
  jq -c .storage "$d" "$g" )
```

1. Confirm attendance for this run, ≥60% charge and time for recovery. Start `"$s/s22" lease` immediately after station authentication.
   Keep it running and stay for Download, original BOOT restoration and Android health.
2. `"$s/s22" show` gives the host and fingerprint. Use `ssh -p 2222 lab@HOST` from
   Termux. Use `sudo systemctl` for service status. Check `sudo id`, `sudo apt update`
   and `sudo apt install tree`. Services, keys, packages and home persist in C. Rescue on 2223 accepts the station key.
3. Use `"$s/s22" stop` for early armed return. Otherwise expect 30 minutes from
   promotion plus startup and recovery. **Withdrawing storage consent is an
   emergency stop without clean close proof.** BOOT restoration cannot undo writes.

`lab` login and `"$s/s22" status` show used and remaining 4 KiB blocks and flushes.
Debian may initiate LAN traffic only to router DNS. No listening ports
below 1024 inside, no ping, no rootless containers. The hard limit is 4,096 open files per process.

---

## What the host proved

The [lease client](../../workspace/public/src/platform/base_v2/home_server/lease.py)
checks attendance, run, AP, boot and consent every renewal. USB first, Wi-Fi second.
Renew every 45 s for 180 s. Silence closed C 32.003 s before expiry, keeping RAM
up. Withdrawal froze counts before admission, during apt and idle. Losing both
links can delay revocation until expiry.

Replay, metadata and rewrites count. Each row triggers at its first threshold.

| Action | 4 KiB blocks | Flushes | Seconds left |
|---|---:|---:|---:|
| Refuse new apt | 262,144 | 12,288 | 180 |
| Close C | 393,216 | 14,336 | 90 |
| UFS hard limit | 524,288 | 16,384 | 0 |

Budget closure skips the notice delay. Monitor free space separately because
ext4 reserves zero blocks. A burst or hard stop may require authorized replay.
Interrupted dpkg leaves SSH available. Inspect before separately authorized repair.

**Root boundary.** Linux 7.2.11 `fs/namespace.c:4839–4844,6333–6346` places
rootfs over empty immutable nullfs (`fs/nullfs.c:18–36`). Pivot directly and
detach RAM. Before mapped root runs, statmount must show ext4 over self-parented
nullfs. A retained `O_PATH` descriptor and fresh lookup must agree. The old
manager rebuilt identically, then failed this check when instrumented (tmpfs).
No guest breakout attempted. S20+ base_v13 lacks this extra RAM parent.
It binds `/ct` and pivots directly (keeper.c:107–115, main a77ade6e99, source only).

**Sealed boot.** [QEMU](../../workspace/public/src/platform/base_v2/home_server/sealed_boot.py)
matched the kernel and complete compressed archive inside each AP. Of 855 members,
854 were unchanged. Forced rdinit requires overlaying `/init`. It reuses the
handoff, promotion and storage code with simulated sensors, links, time peer,
permits, PCI and poweroff. The only additions were `/vm/` and its files
`g0q_ml030.ko` (PCI), `l2.gpt`, `l2.uuid`, `nonce` (model), `enroll` (MAC),
`host`, `known` (SSH server), `client`, `public` (operator). Fixture keys replace
credentials in memory only. No physical station, charger, watchdog or Download proof.

The old RAM probe failed before promotion with zero writes. Its key now works
only on loopback with forced UID output. RAM also needed DNS after files.
The worker’s 077 mask hid `/sys/fs` from mapped root. The private launcher uses 022.

The replacement passed probe, promotion, lease, C, SSH, sudo and login counters.
Signed read-only release matched 59,302 blocks and 116 flushes with 77 s left.
RAM ended at 1,800.023 s.

The station TLS install used 107,071 blocks and 134 flushes. Cold resume used
121 and 19. Time and budget each blocked apt. Heat close took 3.159 s
during apt and 2.995 s idle against 10 s. All 21 publication cuts passed two
subsequent starts. Read-only fsck, nine refusals, key removal, restart, memory
pressure, network rejoin, 20 loader cases, 1,051 copy cases, EL1–3, identical packs,
lean reader and offline import passed. Seal time 4 min 31 s.

## Useful later

[Heat](S22PLUS_SERVER_HEAT_H0_2026-12-24.md) and [station](S22PLUS_LEAN_RUNS_2026-12-23.md).

## Traps seen elsewhere

Mount lists hide ancestors. Network time lacks authentication. Journal integrity cannot prove freshness.
