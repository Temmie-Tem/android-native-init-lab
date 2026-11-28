# ML069: native_data written on the upstream UFS stack (roadmap step 4d)

ML069 ran the [4d](S22PLUS_MAINLINE_UFS_NATIVE_WRITE_4D_H0_2026-11-29.md) V20
module once, attended, under one returned single-run approval. It used
capability-14 (`b4e77b96…`) and candidate a (qualified image `ef2b1917…`),
preceded by ML068. The start waited about 20 minutes, until the other lab
agent's attended S20+ trial released the target-session lease.

```
APPROVE S22PLUS MAINLINE RAM V1 35e1e22f3f08bcefc963fce87fec06446e00bbfb333d88647308ecb7b13ebe99 1800s 1operation attended
```

**Result: `PASS_MAINLINE_UFS_LINK` / `ANDROID_CLOSED_HEALTHY`** (closure
`4da47597…`). The run needed no physical action, replug or recovery. Counts:
1 N transfer, 1 original A transfer, 3 controls.

## Result

| Field | Value |
| --- | --- |
| Report | `V20_NATIVE_WRITE`, step `DONE`, operation errno 0; stage start 68.7 s guest BOOTTIME |
| Link | `OPERATIONAL`, HS-G4 ×2, GPT `a0de4421…`, test block `PATTERN` |
| Admitted first block | `81481607…`: the post-P463 block, journal recovery needed |
| Read-only phase | partition exact, LU0 read-only, six files `6e1d4268…`, release proved, first block unchanged |
| Previous marker | absent (`ENOENT`): first run |
| Read-write mount | errno 0; the mount replayed P463's journal |
| Marker | sequence 1, digest `e03aaa7d…`, written and fsynced in `var/lib/g0q-mainline-4d` |
| Release | proved; window closed afterwards |
| First block after the release | `ef8b80bf…`: incompat `0x2c2` (no recovery needed), state 1 (clean) |
| Read-back | fresh read-only mount, marker digest equal, release proved |
| Gate | 44 window writes, 87 blocks; 653 SCSI commands allowed, **0 refused**; 6 device-management refusals, as before |

## Timing (seconds from preflight)

| Event | Seconds |
| --- | ---: |
| Module permit | 111.7 |
| Download return | 118.4 |
| Final health | 211.8 |

From permit to return took about 7 s, including the replay, the write, both
remounts and the read-back.

## What this establishes

- **First write.** This is the first write to native_data since P463, made
  through the upstream Linux stack on the mainline kernel. The needs-recovery
  state P463 left was resolved by ext4's own journal replay, and the
  filesystem is now clean.
- **Write gate.** The gate admitted writes only inside native_data, and only
  while the window was open. Nothing tried to write elsewhere: no SCSI command
  was refused.
- **Persistence.** The marker chain starts at sequence 1, digest
  `e03aaa7d…`. The next V20 run must read exactly that as its previous
  marker.
- **Run tallies, ML056–ML069.**
  - Fourteen consecutive link completions.
  - ML059–ML069 are eleven consecutive completed storage stages.

## Evidence

- Run: `workspace/private/outputs/s22plus-ml069-ufs-native-write-h0-20261129-1/` (task-1, `operator-approval.json`, `operation-0001/io-mainline-evidence/control-intent.json`, `task-1/closed.json`)
- Capability and candidates: `workspace/private/outputs/s22plus-ufs-native-write-h0-20261129-1/`

## Next

**Step 4 is complete through 4d.** The next feature, as the operator chose,
is booting the native_data Debian on the mainline kernel. It gets its own
design and approval.
