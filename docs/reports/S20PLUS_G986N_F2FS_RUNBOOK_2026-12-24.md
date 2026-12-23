# S20+ IYC2 · one-file decision card · 24 December 2026

**HOLD all phone writes.** Only F2FS-FACTS-1 is proposed for approval. This is a future procedure, outside the ordinary BOOT runner. The [report](S20PLUS_G986N_F2FS_IMAGE_H0_2026-12-24.md) separates the measured layout from the factory format.

> I approve one attended S20+ SM-G986N IYC2 F2FS-FACTS-1 read-only census in healthy rooted Android, limited to mount identity, space, F2FS features, encryption properties and selected fields of both userdata superblocks, with no staging, file creation, storage writes, reboot or transfer.

## F2FS-FACTS-1 · proposed first step

Use the existing authorized, attended stock root shell only after prior recovery is closed and current target, port, original BOOT, Magisk 30.7, enforcing Android and health match. No automatic retry. Keep results private. This queries two fixed header locations and prints only scalar values. No payload, partition dump, user files, fscrypt context or cold-checkpoint claim.

```sh
set -eu
census_read() {
    metric=$1
    shift
    "$@" || {
        rc=$?
        printf 'REFUSE check=%s measured=%s limit=0\n' "$metric" "$rc"
        exit 1
    }
}
census_read mount awk '$2=="/data" {n++; print "direct37=" ($1 ~ /\/sda37$/), "type=" $3} END {print "data_rows=" n+0}' /proc/mounts
```

Require one directly verified sda37 F2FS mount. Stop on an alias or ambiguity and record the measured row count and backing match. Continue in that same verified shell.

```sh
census_read space stat -f -c 'unit=%S total=%b available=%a' /data
census_read features cat /sys/fs/f2fs/sda37/features
census_read crypto getprop ro.crypto.type
census_read metadata getprop ro.crypto.metadata.enabled
for offset in 1024 5120; do
    census_read version_"$offset" toybox od -An -tu2 -j $((offset+4)) -N4 /dev/block/sda37
    census_read geometry_"$offset" toybox od -An -tu4 -j $((offset+8)) -N24 /dev/block/sda37
    census_read mask_"$offset" toybox od -An -tx4 -j $((offset+2180)) -N4 /dev/block/sda37
done
```

Expect crypto type file and previously blank metadata property. Factory reference only — version 1 14, geometry 9 3 12 9 1 1, mask 499 hex. A 4 KiB-sector format could show 12 0 12 instead. Record each copy separately. Unsupported applet, unresolved backing, unreadable field, different layout or inconsistent copies ends this observation with the measured difference. Do not widen access. Check same-boot rooted health and stop. No undo is needed for this read. **Approval ends here.**

## Later only · independent decisions required

These commands describe the proposed separate regular-file trial. No staging, execution, cleanup or mainline write is covered above. First qualify policy on the exact enforcing build, available space, clean shutdown and a restricted return. Use only separately admitted copies of the identically named helper binaries. A staging directory is distinct from the image directory.

```sh
# Host build from worktree root
src=workspace/public/src/scripts/analysis/s20plus_f2fs_h0/image.c
out=workspace/private/analysis/s20-f2fs-h0/tools
mkdir -p "$out"
aarch64-linux-gnu-gcc -O2 -static -Wall -Wextra -Werror "$src" -o "$out/probe"
aarch64-linux-gnu-gcc -O2 -static -Wall -Wextra -Werror -DPREPARE_FILE "$src" -o "$out/create"
sha256sum "$out/probe" "$out/create"
```

In the future bound root shell, from the verified helper directory, run `./probe probe` only. Require the held backing match, 243481309184 bytes, policy_data=0 and encrypted control policy_local=1. An unsupported policy query proves nothing. Compare both headers and healthy free-space trend. Stop before creation for a **new** decision. A 12 GiB trial needs at least 36 GiB available by the conservative budget, plus actual allocation overhead. No active OTA/checkpoint, prior file, other owner or pending operation.

Only on that separate decision, `./create create` creates **one zero-filled file**, not a filesystem. Expect `CREATED bytes=12884901888 policy=0 pin=1 gc_count=<observed>`. Any failure or loss leaves the state unknown. Save the named check, measurement and limit. No retry, format or cleanup on failure. Recheck size, allocation, policy, pin, free space and identity after a clean Android cycle before any separate population decision. No extent authorization is issued here.

**Undo on a separately verified, authorized return only.** Revoke all maps and future boots using them. Verify no open users, loop, dm or mount and the exact original inode and generation under the held private parent. If uncertain stop. On stock Android only, execute once

```sh
rm /data/y2q_debian/debian.img
rmdir /data/y2q_debian
sync
```

Verify absence, space and rooted health. A nonempty directory, different inode, busy volume or missing receipt stops cleanup. No recursive removal. Deletion cannot repair writes to the wrong blocks.
