# ML067: native_data mounted read-only on the upstream UFS stack (roadmap step 4c)

ML067 ran the [4c](S22PLUS_MAINLINE_UFS_NATIVE_MOUNT_4C_H0_2026-11-29.md)
V19 module once, attended, under one returned single-run approval. It used
capability-12 (`ec647915…`) and candidate a (qualified image `70febe1b…`),
chained to ML066's closure.

```
APPROVE S22PLUS MAINLINE RAM V1 4ff84d665e184e28a5b4aaf39c114e7ad7db2594dc2bd6099fde13eb1fc7b54b 1800s 1operation attended
```

**Result: `PASS_MAINLINE_UFS_LINK` / `ANDROID_CLOSED_HEALTHY`** (closure
`c661c3a8…`). The run needed no physical action, replug or recovery. Counts:
1 N transfer, 1 original A transfer, 3 controls.

## Result

| Field | Value |
| --- | --- |
| Report | `V19_NATIVE_MOUNT`, step `DONE`, operation errno 0, `timed_out` false; stage start 68.8 s guest BOOTTIME |
| Link (as ML066) | `OPERATIONAL`, HS-G4 rate B, 2 lanes each way, GPT `a0de4421…`, test block `PATTERN` |
| Partition | entry 41 at LBA 12,115,456, 50,189,568 blocks, errno 0 |
| First block before the mount | `81481607…`, the pinned post-P463 superblock block |
| LU0 read-only | yes |
| ext4 mount (read-only, `noload`) | errno 0 |
| Six files | 6 of 6, 3,594,691 bytes, list digest `6e1d4268…` (the pinned original-root digest) |
| Release | proved, errno 0 |
| First block after the release | unchanged |
| Gate | 354 SCSI commands allowed, **0 refused**; 18 device-management requests allowed, 6 refused (the same probe attribute writes as ML066: `wExceptionEventControl` ×3, `bActiveICCLevel` ×3); writes not possible |

## Timing (seconds from preflight)

| Event | ML067 | ML066 |
| --- | ---: | ---: |
| Module permit | 112.9 | 110.3 |
| Download return | 119.6 | 116.5 |
| Final health | 214.7 | 207.0 |

From permit to return took about 7 s, including the mount and the file
reads. ML066 took about 6 s.

## What this establishes

- **Read access.** The upstream Linux stack can read native_data's ext4
  filesystem, the Debian root installed in September, through an ordinary
  read-only ext4 mount. The mount checked the pinned superblock first. The
  six base files read back exactly as installed.
- **No writes.** Nothing tried to write. No SCSI command was refused, so ext4
  issued no write, and native_data's first block was unchanged after the
  release. The filesystem still has its journal-recovery flag from P463.
  That flag is expected and was left as found.
- **Run tallies, ML056–ML067.**
  - Twelve consecutive mainline runs completed the UFS link.
  - ML059–ML067 are nine consecutive completed storage stages.

## Evidence

- Run: `workspace/private/outputs/s22plus-ml067-ufs-native-mount-h0-20261129-1/` (task-1, `operator-approval.json`, `operation-0001/io-mainline-evidence/control-intent.json` with the decoded V19 result, `task-1/closed.json`)
- Capability and candidates: `workspace/private/outputs/s22plus-ufs-native-mount-h0-20261129-1/`

## Next

**4d** is a writable mount: the gate would open writes only inside native_data's
LBA range. It is out of the approved step-4 scope and needs its own contract
and approval. It would also have to settle the journal-recovery flag first:
either replay the journal, or replace the filesystem.
