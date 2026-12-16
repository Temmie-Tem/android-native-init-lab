# FYG8 SK02 delivery · H0 only · 17 December 2026

**Sealed on `soak12h-reg` at `e3f54ee0950919081373543d105179e73f659a2a`.** This supersedes the provisional registration hold for the build, carrier and review inputs. The contract, approval and LINK_02 closure remain external. No device, lease or live runner was used.
The [two operator clauses](S22PLUS_V2_SOAK12H_CONTRACT_DRAFT_2026-12-17.md#L5-L30) cover attended start, permitted 15:00–23:00 KST absence with deferred physical recovery, and attended close. Neither clause was applied.

## Candidate and evidence

Private base `workspace/private/outputs/s22plus-v2-soak12h-board-20261217/`. The AP is `pkg02/package/pack-a/odin4/AP.tar.md5` (39,567,401 bytes). Two builds matched. Only `boot.img.lz4` is present. The independent check matched all 99 RAM members. The isolated parser reached its expected empty-device exit. Original A was checked separately.
AP SHA-256 `9178ad565e98cb0540a0562f55ce61ef12e6d1ae4eef37abf0558b45e7eee0d9`.
`sealed/delivery.json` SHA-256 `02e652b233897a7231d0f09f14e7631a1832fc8a5afbd49a6368385094310104`. The [catalog](../../workspace/public/src/device-action/bindings/s22plus_v2_soak12h_catalog.json#L1-L13) stays PENDING_CONTRACT.
[Board construction](../../workspace/public/src/platform/soak12h/build_board.py#L91-L178) keeps LISTENER_01's kernel, DTB, USB identity, relay and private station mounts. The binary contains `/network/fw` and no private firmware path. USB authentication precedes WLAN. Only an authenticated STA1 packet and same-boot single permit can promote the guardian.
[Live meter](../../workspace/public/src/platform/soak12h/board_live.inc#L14-L121) uses the retained calibrated 721-read ADC/gauge module, signed current, SOC and 17 CPU zones. Charge state is inferred. Missing skin is −1. PC USB power and current differ from the wall charger.
The [ring](../../workspace/public/src/platform/soak12h/meter.h#L3-L20) holds 32 × 324 bytes = 10,368 bytes in RAM. No guest UFS phase. The host retains timestamped transactions, authenticated samples and SSH banners. [Operator STOP](../../workspace/public/src/scripts/revalidation/s22plus_soak12h_owner_v1.py#L49-L83) is local to the station trace directory.

## ARM64 results

* Both VM controls authenticated all 27 STA1 stages. The UDP witness is a virtual NIC capture. [Seal replay](../../workspace/public/src/platform/soak12h/seal_soak.py#L38-L78) checked boot, challenge, MAC, samples, elapsed time, guardian and disarm.
* `trial-_qm34n58` modeled 43,200 s in 720.179 s. HEALTHY_12H with 721 HTTP/SSH pairs, 145 USB pulls, 482,211 USB response bytes including permit, 1,441 samples, 45 wraps and 8,643 modeled kicks.
* `trial-27xw6r2o` ran 1,805.100 real seconds after admission. All 31 pairs, seven pulls and 61 samples passed, with no 12 h verdict.
* `trial-4atzukh4` forced a DHCP request after guest second 70. Renew counters 0/1/1 and lease seconds 86,341/86,380/86,350. The first fixture renewed before sample one and was excluded.
* WLAN drop `trial-ccnaesn3` gave WIFI_LOSS_USB_ALIVE. Dual loss `trial-bzckwdxs` gave BOTH_LOST. Both disarmed on WLAN silence. Battery 45 °C, CPU 70 °C and failed lease controls also disarmed (`mtmiyyuj`, `dw7mxaf5`, `jm0aeo2l`). Frozen coordinator `owsj5msl` reached independent return with the simulated watchdog still armed.
* The [earlier reset and stale controls](S22PLUS_V2_SOAK12H_H0_2026-12-17.md#L13-L22) remain separate. Local emergency return may leave only the previous pull. Missing packets alone establish neither a reset nor its cause.
* RAM admission passed 21 refusals and one promotion in each ARM64 mode. Loader checks passed 20 cases, 1,051 copy cases and three exception levels. 74 focused tests, Python compilation, static ARM64 builds, all 105 original hashes, six shared successors and repository boundary checks passed.

## Time and remaining work

[Departure calculation](../../workspace/public/src/mainline/s22plus_root_handoff_h0/m4_collect.py#L24-L37) in seconds gives 240 + 120 + 43,425 + 105 + 680 = 44,570. A late 32 s bite, 120 s restart and 825 s refused re-entry give 45,547. The 46,500 s grant leaves 953 s, of which 60 s stay reserved. Maximum pre-departure spend is 893 s. A 14:00 grant ends 02:55 next day.
The guardian uses absolute boot seconds 820 and 43,420, with 5 s for Download. Unpromoted control exits by second 165 under normal scheduling. The original owner observes Download until grant end minus 680 s, restores exact A once and checks seven captures. No uncertain transfer repeats. Later manual recovery stays with that owner.
1. Require [healthy LINK_02 closure](../../workspace/public/src/scripts/revalidation/s22plus_mainline_m4_v1.py#L745-L774) on the authoritative checkout. Keep this worktree and its private inputs. No prior journal is imported.
2. As part of the operator patch in that checkout, integrate the branch and use [stage_delivery.py](../../workspace/public/src/platform/soak12h/stage_delivery.py#L34-L98) with the absolute donor worktree path. Adopt the new private `sealed/catalog.proposed.json` seal and the two clauses, including the DETAILS pin. Odin binds absolute paths. Staging and reparse passed in isolated `stage-test-szv2cx41` here only.
3. Commit the patch and regenerate [review inputs](../../workspace/public/src/platform/soak12h/review_soak.py#L46-L88) with a fresh `s22plus-v2-soak12h-review-*` name and the deployment base commit. The fresh reviewer must bind the deployed bytes. Apply accepted review records and the terminal selector only after review. Preparation, D0 within 300 s of grant, and exact attended approval remain.
No extra handset prerequisite was identified. During attended admission verify enumeration, signed STA1, promotion and the first two USB batches. Actual charger behavior, RF, natural DHCP/GTK, long Gunyah operation, reset, Download and Android return remain unproved.

## Fresh reviewer inputs

Private directory `workspace/private/outputs/s22plus-v2-soak12h-review-proposal-20261217/`. Base `17eddfbab34db8f3fa5c6a8033f8cc0f51899c40`. Verdict, findings and reviewer are null. SHA-256 values follow.

| File | SHA-256 |
| --- | --- |
| `reviewed-proposal.diff` | `7c4c76288af1a312904ab6f0728a16999d1e9cd1401328167ab3694631023274` |
| `soak12h.proposal.json` (170 pins) | `de0a64323814cf035465cbb03ff62d1ff2086d33656571d9d7a37363940db0cf` |
| `approved-terminal-v184.proposal.json` (269 + 2 worker pins) | `f33bef7b34f9654167e4a8978037593b6cf7e878a99c6514523f1ada59e0d11c` |
| `index.json` | `7e837cc8bbde01faa3ceb884aedf7dbb9cb961ba823eb3913261db1c060ddff1` |
