# Linux 7.3.11 host rebuild

Run in a fresh linked worktree with the lab's private inputs available. The scripts have no device step. They never create a grant, import a delivery or select a baseline.

* Keep the original read-only tarball, extracted tree and trial evidence in `workspace/private/scratch/kernel-move`. Copy the verified **text index**, detached signature and stable public keyring from the retained `workspace/private/scratch/move73/auth/` into the same directory in the fresh worktree. The verification uses the retained release snapshot. Check kernel.org again before changing versions.
* The builder expects the sibling checkouts identified by [env.sh](env.sh), the existing ARM64 GNU toolchain, Debian build dependencies, local VM tools, the closed replay fixtures and the existing shared vm3 lock. Run with assertions enabled. QEMU needs local Unix sockets. The CPU entry test needs bubblewrap. Keep credentials, logs, images, generated patches and model disks private.
* Start from empty output directories. Preserve all current build results elsewhere if rebuilding. The scripts use `scratch/move73/{s22,warm}` and `analysis/{move73-y2q,s20-u7cw}` under this worktree's private root. The warm fixture expects its historic basename. Never point these directories at existing deployments. A disk stop leaves a marker and requires a report. Inspect any failed job before continuing.

From repository root run the following in order, one kernel at a time.

```bash
set -e
p=workspace/public/src/mainline/kernel73_h0
bash "$p/rebuild.sh" s22
bash "$p/rebuild.sh" s20
bash "$p/rebuild.sh" warm
(source "$p/env.sh" && job python3 "$C/compare.py" >compare.log)
```

[stage.py](stage.py) materializes [g0q](s22/series) and [y2q](s20/series) into the respective private `series/` directories. Each numbered patch applies with `patch --batch --forward --fuzz=0 -p1` in list order to a clean 7.3.11 tree. A shadow tree links untouched paths to read-only sources only after patching. Use an absolute object directory. No changes are made to a baseline source or the active owner.

* g0q uses the hash-bound December 23 effective port in `trial/evidence/22-7.3.11.patch`. Its generated overlay tables stay private. The public deltas add automatic ICC voting and thermal caps, RX and DMA, NCM and the 61-reading meter. The storage variant comes from [disk.py](s22/disk.py). Its PCI and board modules are separate. The main RAM build excludes both. [preroute.py](s22/preroute.py) compiles the optional ACM diagnostics separately.
* y2q reuses the four original public patches, with only the GENI, PCI controller and OSM files replaced. It stages the current v1.2 init and fresh private peers. The model alone gains fixture 05. Warm UFS uses the separate U7cw source and config and the same three ported files with its own lower L3 ceiling. Its VM has fresh keys. The scripts never package warm storage into the RAM comparison.
* The S22+ runtime suite is separate from the networkless kernel tests. On a supported normal-priority host use `bash "$p/s22/vm.sh" floor trial-floor-new` and the corresponding short and home cases with distinct trial directories. The original server5 harness still checks priority and CPU affinity. Never treat an unrun or timed-out guest as a pass.

See the [H0 report](../../../../../docs/reports/KERNEL_PORT_7_3_11_H0_2026-12-24.md) for exact coverage and the remaining qualification work.

## Attended 30-minute comparisons

Run from the repository root, one command at a time, with the inputs above. Use the fixed vm3 slot and the harness's normal priority. The server4 and server5 harnesses select opposite SMT siblings on the same six physical cores. The outer taskset also bounds the loader, S20+ guest and PC helpers. Use a fresh private area, the shared space monitor and the 18 GiB stop. Never reuse old station files to reconstruct a new delivery.

```bash
set -e
p=workspace/public/src/mainline/kernel73_h0
# First build s22 using the normal rebuild above, then exercise server5.
for mode in floor short home long; do
    bash "$p/s22/vm.sh" "$mode" "trial-73-$mode"
done
taskset -c 0,1,3,6,8,10 bash "$p/s22/compare30.sh"
KERNEL73_COMPARE30=1 taskset -c 2,4,5,7,9,11 bash "$p/rebuild.sh" s20
```

* The S22+ comparison reuses the 7.3.11 kernel and run 22's exact 1,800 s init and Debian archive. The two new WREG2 patches update independent board and VM release literals. The host check guards against a module that passes vermagic but refuses registration. Revisit on each release and retire it when both implementations derive the comparison from the kernel build. The separate server5 hour VM uses simulated telemetry. The board meter is sized for 30 minutes only.
* S20+ comparison mode adds patch 52 after the private peer definitions on both builds. It caps the existing extension, retains the physical dark-panel confirmation and arms no new fallback. The audit expects the same 1,800 s deadline. The sealer compares the audited AP, decoded BOOT, embedded board kernel and steady guest deadline to prevent assigning the short return window to an hour build. Revisit when the loader records the duration itself or the comparison is retired.
* Deliveries go under `workspace/private/outputs/compare73-{g0q,y2q}`. Use the normal BV21 importer for g0q, which creates its own task in the receiving checkout. Preserve the y2q pair's directory relative to the checkout, and the matching client under `workspace/private/analysis/compare73-y2q`. The normal recovery proof and original BOOT remain in the receiving checkout. No test chooses a device, starts a session or authorizes a boot.
