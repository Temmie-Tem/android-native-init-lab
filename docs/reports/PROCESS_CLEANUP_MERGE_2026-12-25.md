# Process cleanup merge | 25 December 2026

Host only. Merge `d9deb9be1a` brought `daf1ee5f0d` into `process-cleanup-20261224`. Main stayed
read-only. Wait for both runs and any recovery to close before merging back.

## What would change on main

| Directory under `workspace/public/src` | Changed files against `daf1ee5f0d` |
| --- | --- |
| `scripts/revalidation/` | None |
| `platform/soak12h/` | None |

The two conflicts were in `platform/base_v2/home_server/`. In `phone.py` the
copied LAN receipt keeps its size and hash, and main's storage limits and kernel
config stay in the new delivery. In `timing.py` only the old rehearsal uses
`s22-heat`. Production still requires main's leased Image and config pins.
The restart sources, lean-host suite, workflows and contracts match main.
The server5-73 helper again exports the restart builder's reference on demand
and accepts its one-argument extraction call. Both the kernel and VM fixture
matched the restart pins. No change to a return, storage or device decision.

## Sealed comparison

[Replay](../../tests/compare_sealed_builds.py) used the installed store. All 20,397
members matched the 27 manifest pins and the private origin ledger. For each
image it decoded the sealed AP, regenerated newc and Zstd, cross-built the
ARM64 loader, repacked BOOT and recreated the single-member AP. Every stage
compared equal byte for byte. Sizes below are bytes.

| Seal | BOOT | AP | AP SHA-256 |
| --- | ---: | ---: | --- |
| server7-30-r176 | 100663296 | 47441961 | `527d09baed9264f7665e1c36c04059f876529acf0442e90301e53c722078710c` |
| server5-73 | 100663296 | 46602281 | `67ae065c4cac6323836606dfbd4f7180b7b7523b27633a2a2608cbae0ad6b6b6` |
| v13h | 67108864 | 54016041 | `cdaadc6305b8ea872d5492524d4e55edefbdf26ad817718bafda3335737b5a56` |

This proves packaging equality for frozen guest files and identities.
Server7 reused the sealed, independently pinned leased kernel and the stored DT.
Server5-73 took both from the store. v13h used the sealed board kernel and DT
with the stored station assets and packaging tools. A fresh identity changes
the archive. No kernel rebuild, full guest source rebuild, VM or new phone proof.
Comparison outputs were temporary. No runnable delivery was issued.

```sh
for image in server7-30-r176 server5-73 v13h; do
  nice -n 15 ionice -c 3 /usr/bin/python3 -B tests/compare_sealed_builds.py "$image" || exit 1
done
```

## Tests and retirement

`/usr/bin/python3 -B tests/lean_host.py` passed, including 286 unit cases
counted with four declared skips. The direct S22+ suite initially lacked
source and fixture imports. The test now scopes both paths to discovery and
each case. Direct reruns of `tests.test_s22plus_lean` and `tests.test_s20plus_lean`
passed 95 and 103 tests respectively. The 15 input
and retirement tests, Python compilation, boundary and diff checks passed.

| Worktree | Branch | Tip | Commits outside main | Working files |
| --- | --- | --- | ---: | --- |
| awayrev | s22-awayrev | `bd1bb226b2` | 0 | Clean, no ignored files |
| rescue | s22-rescue | `d1774a2e6f` | 0 | Clean, two ignored Python caches |

Both tips and all branch reflog commits were ancestors of `daf1ee5f0d`.
`git rev-list --count daf1ee5f0d..TIP` returned zero for each. The
[read-only check](../../workspace/public/src/scripts/lab/check_retirement.py)
found no incoming links or literal build or record names. It checked status
and tips twice. Computed paths and the prior 163 unreadable locations remain
blind spots. Check owners and rerun immediately before removal. Nothing removed.

## Recorded limits

The comparison adds no handset thresholds. It allows zero differing bytes.
Byte mismatches give the check, measured and expected digests and first offset.

- **Confirmed** [S20+ runs 31–36](S20PLUS_LEAN_RUNS_2026-12-23.md).
  Replayed 316 samples from 13 runs with assumed freshness. The vendor reader
  truncates a 16-bit word to tenths. Policy accepts 1–25625 including 25603.
  This range comes from the SM-G986N gauge code, lines 474–499.
- **Contradicted** GOOD always has empty sense. Seven later captured HPB
  prefixes passed with modeled tails. Vendor `ufshpb.h` lines 61–62 and 92–93
  specify 20 data bytes, 18 sense bytes and at most two active and two inactive
  entries. Run 35 kept only the length. Its exact subtype remains plausible.
- **Confirmed** [S2 and S2b](S22PLUS_DISKROOT_S2B_H0_2026-12-24.md).
  The original receipt replayed errno 117 at phase 4. The VM missed a second
  read-only flag. The successor started at 45000 ms and took 17 ms with
  22 blocks and 10 flushes. Its local start range was [45000, 46000) ms
  and duration (0, 60000] ms. Never transfer those limits to server7.
- [Run 31](S22PLUS_LEAN_RUNS_2026-12-23.md#run-31-server6-short-first-debian-from-the-phones-own-disk-ended-by-our-heat-limit)
  closed after 65700 m°C crossed its 65000 m°C policy. Run 32's six hours
  on server5-73 were RAM-only. Neither qualifies server7 storage. Its first run
  still needs explicit attended storage consent. This merge requires no run.

## Useful later

- [Android headers, 2026-12-16](https://source.android.com/docs/core/architecture/bootloader/boot-image-header).
  Checked v2 DT handling and v4 layout against our two packagers and sealed bytes.
- [Linux-next reproducibility, blob bc1eb822](https://kernel.googlesource.com/pub/scm/linux/kernel/git/next/linux-next/%2B/master/Documentation/kbuild/reproducible-builds.rst).
  Read 2026-12-25. Checked timestamps and path maps against our meter and thermal builds.
- [SM8250 proposal, 2025-09-05](https://lists.openwall.net/linux-kernel/2025/09/05/1790)
  links S20 FE, S20, Note20 and Tab S7 work. [S22, 2025-08-27](https://lists.openwall.net/linux-kernel/2025/08/27/1467)
  targets r0q. Compared with our board identities only. No Tab S8 or LineageOS
  result was used to qualify a handset. The patch links use list mirrors.
- [Android common HPB, commit 13ed3c97](https://android.googlesource.com/kernel/common/%2B/13ed3c9732d1702f3a2e15ee2c88eb33fe85b849/drivers/ufs/core/ufshpb.c)
  checks the update alert. Checked the separate Samsung shape against vendor
  `ufshpb.c` and later recorded prefixes. Run 35 did not capture the missing bytes.

## Traps seen elsewhere

- [Samsung UFS quirk, commit 42d15918](https://cos.googlesource.com/third_party/kernel/%2B/42d15918da2684cd47a5ab8a4cf26134d0b2becb)
  extends Hibern8 timing. Compared with our U8 timing source. Applicability
  to a particular part needs separate evidence.
- [postmarketOS, 2021-11-21](https://postmarketos.org/edge/2021/11/21/msm8916-lk2nd/)
  reports missing cores with an older loader. [Asahi, March 2021](https://asahilinux.org/2021/03/progress-report-january-february-2021/)
  describes firmware-dependent DT handoff. Analogies only, unchecked on our phones.
  Keep the loader and DT in future comparisons.
