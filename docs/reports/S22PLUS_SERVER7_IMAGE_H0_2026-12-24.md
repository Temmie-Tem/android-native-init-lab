# S22+ server7-30 · g0q FYG8 · 24 December 2026

## Attended operation under [revision 176](../operations/S22PLUS_LEAN_CONTRACT.md)

**Host only. Await independent review.** Both `177bea29…` and `f1091e00…` are withdrawn.
The [seal](../../workspace/public/src/platform/base_v2/home_server/seal.py) binds run 29. Delivery in `workspace/private/outputs/server7-30/`. Use this worktree root.

```sh
ap=96f83aa480a816c79f53d0ef117c7f6042cd87f0468c67a17e7b370b6930b880
s=workspace/public/src/platform/base_v2/home_server
python3 -B "$s/import_delivery.py" "$ap" 60
```

After review import once as `server7-30-r176`. The adapter includes storage at task
publication. The pinned main importer omits it. BOOT alone is insufficient.
**Only the operator** adds storage to the matching session. This command prints
both exact storage objects and uses the session expiry.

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

1. Start at ≥60% with the imported task, attendance confirmed for this run and time
   for recovery. Start `"$s/s22" lease` immediately after station authentication.
   Keep it running and stay for Download, original BOOT restoration and Android health.
2. `"$s/s22" show` gives the host and fingerprint. Use `ssh -p 2222 lab@HOST` from
   Termux. Check `sudo id`, `sudo apt update`, `sudo apt install tree`. Services,
   keys, packages and home persist in C. Rescue on 2223 accepts the station key.
3. Use `"$s/s22" stop` for early armed return. Otherwise expect 30 minutes from
   promotion plus startup and recovery. **Withdrawal is an emergency stop.**
   BOOT restoration cannot undo file writes.

---

## Boundaries and evidence

**Storage.** [PC](../../workspace/public/src/platform/base_v2/home_server/lease.py)
checks live ownership, authenticated boot, AP, task, departure, attendance and
unchanged consent. USB first, Wi-Fi fallback. Renew every 45 s. A fresh MAC binds
the challenge, boot, scope, consent, counters and ≤180 s of phone boot time.
UTC changes cannot extend it. Start draining 35 s before lapse. No reopen.
Without renewal RAM stayed up. Verified close preceded expiry by 31.120 s. The local
relay passed process kill, both paths lost, changed consent, wrong boot, future,
stale and repeated permit tests. Withdrawal reached zero commands before admission.
During apt and idle UFS counts froze at 1,287 and 1,072. Later requests failed.
Neither earned clean close. Preserve evidence and use RAM. Loss of both links can
delay revocation to local expiry. Existing station safety returns still apply.

The gate counts replay, metadata and rewrites against 2,097,152 blocks of 4 KiB
and 16,384 flushes in 1,800 s.
Stop service at 1,835,008 blocks or 14,336 flushes. The retained UUID-matched
superblock has zero reserved blocks. Require the budget plus 262,144 free blocks
before service and poll blocks and inodes during it. Rapid allocation can outrun
polling. Stop admitting apt at 180 s left, close at 90 s. Normal-priority
thermal closure took 4.468 s during apt and 4.794 s idle against 10 s.
Hard stops can leave dirty ext4. Only an authorized mount can replay it.
Two interrupted dpkg cases kept SSH and sudo, left the package unpacked and
showed `sudo dpkg --configure -a`. Inspect first. Repair needs separate authority.

**Isolation.** RAM creates the service namespaces before joining the mapped user
namespace. The child detaches the old tree with `pivot_root`, then locks inherited
mounts in a private copy. OpenSSH reset connections without mapped `CAP_SYS_CHROOT`.
Only guest mounts and deliberate exports remained. RAM pins read-only SSH policy.
A privileged administrator can still replace guest programs. For the CT1 owner,
carry over detach, real-root control files, seccomp, proc masks and host sysctls.
CPU 1 gets 85 ms per 100 ms, leaving CPU 0 free. Limits include 64 PTYs, 4,096
open files per process and 64 new outbound flows tracked concurrently. Private,
shared and link-local destinations are blocked except DNS to the resolver. Home SSH
is metered per source. HoneyDispatch stays in RAM.

**H0 checks.** Replayed 793 readings and the terminal peak.
Nine read-only refusals, network loss and rejoin, disk restart, memory pressure,
key revocation and the packaged HoneyDispatch WSGI request passed. The TLS
installation used 107,558 blocks and 137 flushes. Resume used 124 and 19.
Separate apt update and install windows counted 5 and 178 flushes.
All 21 publication cuts passed two cold starts each. After interruption at
selector sync, verified A was available in RAM. After the final parent sync
the same C resumed. The full recovery fixture renewed twice, booted C again
and passed read-only fsck. The final image passed the 20 loader cases, 1,051 copy cases,
EL1–3, identical double pack, lean reader and offline relocation.
Sealing took 4 min 39 s. Regenerate the removed kernel with `bash "$s/kernel.sh"`
for H0 rebuilds. No live import or grant access.

## Useful later

[Heat](S22PLUS_SERVER_HEAT_H0_2026-12-24.md), [station runs](S22PLUS_LEAN_RUNS_2026-12-23.md)
and [CT4](S20PLUS_LEAN_RUNS_2026-12-24.md).

## Traps seen elsewhere

An intact journal cannot prove freshness. Unauthenticated network time can be
wrong. VM latency and synthetic link failure cannot qualify phone recovery.
