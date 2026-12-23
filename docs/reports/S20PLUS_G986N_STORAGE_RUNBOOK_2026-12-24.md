# S20+ IYC2 · decision card · 24 December 2026

**HOLD · Y2Q-24-BOOT-ROUNDTRIP** · SM-G986N only · [Evidence, hashes and exact inverse](S20PLUS_G986N_STORAGE_SPLIT_H0_2026-12-24.md)

**One proposed decision.** Authorize one attended test of BOOT preservation on the exact split, conditional on every prerequisite below. End in the original layout. The intent would cover four named GPT blocks, one RAM BOOT A-to-B transfer, four conditional inverse blocks, intervening resets, possible firmware repair and reserved return. No factory reset, Linux installation, PIT upload or Android boot on the split. This card grants nothing. GPT changes require a separate immediate operator go outside [lean](../operations/S20PLUS_LEAN_CONTRACT.md). Do not spend an ordinary lean run on this test.

### Run now, from this worktree · host only

```sh
T=workspace/public/src/scripts/analysis/s20plus_iyc2_split_h0.py
timeout -k 5 120 python3 -B "$T" --rehearse
git diff --check
```

Expect exit zero, `IYC2 sealed pair OK`, `QEMU OK | 10 cuts | 15 inverse states | 10/12 repair faults mixed`, then **`H0 only | device HOLD`**. This checks host evidence only. Busy vm6 lock, missing inputs, changed hash or timeout means no result.

### Before any future go · all required

- [ ] Healthy enrolled IYC2 with original Magisk BOOT, no pending recovery. Same operator, host and connector. Exclusive owner through closure. Physical Download proven. Battery, time, space and thermal reserve qualified for the full fallback, including host loss. No current qualification.
- [ ] Exact recovery and live PIT identified. Verify all four LUs and untouched gaps. Prequalify RAM A and B on stock GPT, same behavior, distinct build markers and hashes, no mounts or holders. Prove independent rescue if BOOT cannot be sent. **Missing.**
- [ ] Independently reviewed RAM writer, inverse, durability and interrupted recovery tests, sealed commands, command deadlines and operator approval at effect. **Missing.** Current tooling has no live GPT command. Do not substitute a shell partitioner or change the runner.

### Future sequence only · stop at the first deviation

1. Hold RAM BOOT A. Match seal `8968f52c…` and both stock copies. Before each block require its specific authorization, durable intent and exact preimage. **Apply** target blocks 62,458,848 → 62,458,879 → 3 → 1. One aligned 4 KiB write each, sync and verify each. Require a surviving exact pair member after each step.
2. Fresh RAM boot. Verify complete split pair, 24/12/12 GiB, 256 MiB, 46,795,231 blocks, other LUs and PIT. Enter Download, send only qualified RAM BOOT B once. Require transfer success, fresh B marker, B digest and unchanged GPTs, PIT and mappings.
3. **Inverse** from full split uses the original bytes in the same order. After interruption classify both copies afresh. If only backup survives, protect it and restore primary first. Skip already exact blocks. No automatic retry. Cold RAM verification of all originals and original F2FS precedes any Magisk return. Prove rooted health and persistence.
4. **Stop** on mismatch, uncertainty, lost power reserve, unsafe heat, timeout, unplanned repair, wrong device or missing return. Keep owner and evidence. Download alone cannot restore these bytes. Use only a prequalified independent rescue under its own terms. No fallback full flash. Any subsequent permanent split, wipe and re-enrollment need separate decisions.
