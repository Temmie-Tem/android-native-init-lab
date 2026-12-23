# S22+ FYG8 · image C: the 44 MiB split and a 25 minute page hold · offline H0 · 23 December 2026

**Decision: PASS_GO for one attended 30 minute run.** Image C is image B plus one device tree split and a stronger memory test. Nothing was run on the phone and nothing was imported. Someone must be next to the phone for the first boot: if the new 44 MiB is refused before the station is up, the phone may reboot in a loop and need the Download keys. The contract already requires attendance for released memory.

## Delivery

`workspace/private/outputs/rdx-pair/C/delivery/` in the `-dtmem` worktree. Same packager, kernel, station and return code as B. Study `DT-RDX-30M-C`, 1,800 s. Import from the main checkout, minimum battery 40% as for B: `python3 workspace/private/tools/lean/import_delivery.py <that directory> mem-c 40`.

| File | SHA-256 |
|---|---|
| AP.tar.md5 | `290da3f8b35424113cd922b9909906d967acf200ef71441ca64a8db73d6ba9cd` |
| boot.img | `33dd7eede88a087cf1ed7cf389ae3b910b5ccaa9f42cab5f3d907d540fa5f27d` |
| delivery.json (before import) | `36ab2096ef3ca579157445e5ce26ed0b2bf9ec6afbce55d603bb9614d93ab8c6` |
| DTB | `6fe628894ed40db0148ba2551b3d49a3edb0039471e3d73a1ca4dc61407d1a07` |
| PID 1 / initramfs | `f7d0f6e7facc70d7…` / `e22f86dd4e1979b5…` |
| hold_pages.ko | `f1c75eff522e4ce376b3908a8511c5844c584f1486d4d8ed3daf6400f0c0a74a` |

**Measured.** Compared with B only PID 1, the per-image keys, the page module and the DTB differ. The current lean runner accepts the AP and station input offline and rejects four altered inputs. Its 82 tests and the 10 canary tests pass.

## Device tree

`80c00000/04600000` became `80c00000/00600000` plus a new `memory@83e00000` with size `01400000`. Both keep `no-map`. No property refers to the old node. The diff of the two trees shows only this, and a dts round trip is identical. The build check admits exactly this DTB hash, only with the RDX option, and keeps the loader out of both released regions.

| MemTotal, KiB | Without split | With split | Gain |
|---|---:|---:|---:|
| VM, measured | 1,395,052 | 1,440,020 | 44,968 |
| Phone | 7,121,848 (run 5) | **7,166,816 expected** | 44,968 |

The gain is 45,056 KiB less 88 KiB for 22 page tables. RDX showed the same loss per 2 MiB (348 KiB for 87).

## The test

[hold_pages.c](../../workspace/public/src/platform/base_v2/dtmem/hold_pages.c), started by [hold.inc](../../workspace/public/src/platform/base_v2/dtmem/hold.inc) 75 s after service, with B's health checks.

- It asks the kernel for exact 2 MiB blocks inside the two regions (`alloc_contig_range`), so it never owns a page outside. Movable users are moved away. One fixed user keeps its whole block out, logged as `busy`.
- RDX first, then the hole. Each region goes from the middle outward. The block is logged before it is touched, then 0.5 s pass in the hole (0.05 s in RDX) so that the line can leave over USB. `free=` shows how many frames the kernel had not yet used. If it is below 512, this kernel had already touched that block earlier.
- First a load from every page, then the address-dependent pattern, then an immediate check. A refused load names its address. A refused store might only show up later as an SError.
- Checks at 1, 5, 10 and 20 minutes, then the inverse is written and checked at 21 and 25 minutes. It ends about 1,600 s after service, 200 s before the station finishes. It stops taking blocks below 256 MiB free or after 2 minutes.
- **Does it read DRAM?** The mapping is normal cacheable. Each write is cleaned and invalidated to the point of coherency, and each check does so again before reading. CPU caches cannot hide a foreign write, and our clean lines cannot overwrite one. A read may still come from the shared system cache (LLCC) in front of DRAM, which serves all masters. So foreign writes are visible, but this is not a test of DRAM cells.
- On a mismatch it logs up to 8 examples per region, keeps all pages until the reset, and the station runs on.

**Expected coverage.** Hole: 95 to 100% (100% in the VM, no frame in use before the test). RDX: 84 to 87% in the VM, but the phone will probably be lower. The kernel fills this region first, and run 5 could take only 38%. The rest is not checked by pattern, though the running kernel lives in it.

## Reading the console log

| Log | Meaning |
|---|---|
| `mem-total-kib=7166816`, twelve `hold pass=` lines with `bad=0`, `hold final verdict=CLEAN passes=6/6 … rc=0`, `hold-return=0` | Good. Nothing wrote the held pages for 25 minutes. |
| `hold BAD … pfn= off= want= got=`, `BAD-RANGE`, `verdict=BAD … pages=kept`, `hold-return=5` | Bad. Someone else wrote there. **The station can still end HEALTHY_30M, so read this line.** |
| `BAD pass=0` in the hole with `got=0` everywhere | Silent refusal: loads return zero and stores are dropped. |
| Last line is `hold touch region=hole … pfn=X-Y`, then `synchronous external abort` or silence | Access refused in that 2 MiB. The previous steps give the good side of the edge. |
| `hold-exit=11` or 9, early Download | The helper died. PID 1 asked for the normal early return. (0 and 256 are normal exits.) |
| `hold-skip`, `hold-fork-error`, `verdict=INCOMPLETE`, `hold short`, `hold-return` other than 0 or 5, missing passes | No result. Not evidence for either side. |

## If the hardware refuses a page

- **After service, from the test.** The kernel has `panic_on_oops` off, so a refused load kills the helper and PID 1 returns early. If another kernel user then takes a refused page it can panic, and `panic=5` resets. Both happened in the VM. The return from a late panic is **proven on the phone** (run 2, at 360 s). The early return on a dead helper is proven in the VM only.
- **Reset by secure firmware or a stuck bus.** Inferred: the second boot is refused by the host and asks for Download, as in run 2. A stuck CPU is covered by the watchdog, armed from about 60 s.
- **Before service.** Not proven and not safe to assume. The kernel maps the hole from boot, so it may prefetch from or allocate there first. A fault at the same early point would repeat on every boot. ML003 showed such a loop with a fatal NoC reset reason. Against it: the VM used no frame of the hole before the test, CMA sits at `fe000000`, and see the r0q port below.

## VM results

Exact phone kernel, packaged module, real helper. The host reads guest RAM directly as an independent witness. [split_vm.py](../../workspace/public/src/platform/base_v2/dtmem/split_vm.py), logs in `rdx-pair/memc/`. A rebuild needs the 7.2.11 ACM source copied back to `rdx-pair/src`, removed again to save space.

| Case | Result |
|---|---|
| Phone arguments, real 25 minutes | CLEAN 6/6. Hole 11,264/11,264, RDX 38,144/44,288 (86.1%), final line 1,592 s after service. The host scan agreed. No hung-task, lockup or other kernel warning |
| Short minute | CLEAN. The host found the pattern in exactly the reported number of frames and in none outside. |
| Host flips one bit in each region | Both found with the right PFN and offset, pages kept, station state untouched, `rc` 5 |
| Four frames already in use | Their four blocks were skipped, all other blocks held, foreign contents unchanged |
| Helper killed during the hold, or station stopped before it | Pages freed, `INCOMPLETE`, early return requested, or `hold-skip` and no page taken |
| Final Download restart, or a panic, during the hold | Restarted at once, or reset after 5.8 s |
| 16 MiB of "RAM" that aborts | Last touch line names the block. Oops in the first load. Of six boots two asked for the early return and four reset, in two of these the panic text was read back |
| Exact loader image, 15 s | Same trace landmarks as B up to `kernel_init`, then the known VM interrupt fault |

**Not tested anywhere:** real xPU, Gunyah or secure firmware behaviour, an SError, other DMA masters, the state after a warm reset, and whether USB delivers the last touch line before a hard reset. A clean run covers only the held frames and only this idle workload.

## Making it the default in the resident Debian image (description only)

1. Move `split()` and `delete_rdx()` into one helper used by `resident_ram`. Apply it to the retained parent DTB after the existing hash check, first with RDX alone, later with the split.
2. Replace the parent hash `2c9f4152…` with `72dd9715…` (RDX) or `6fe62889…` (both) where the final DTB is checked: `armed.py:21`, `honey_ram.py:41` and `ram_build.py:145`. Keep the parent hash for the donor itself.
3. Pass `rdx_h0=True` to `build_loader.build` in `package.py:55`. Rename the option once it is no longer an experiment.
4. Leave the page module out. Rebuild, repeat the VM set, and make the first boot attended.

RDX alone is supported by run 5. I would wait for C's 25 minutes before putting either into a multi-day image. Samsung's crash dump into RDX is lost.

## Web evidence

| Status | Fact | Source and check |
|---|---|---|
| Confirmed on a sister phone | The public S22 (r0q) port released exactly `81200000–83e00000` on 18 October 2026, gained 44 MiB (6,822 MiB), and kept using audio, Wi-Fi and later CDSP. No corruption reported. | [boot log, attempts 24 and 29](https://github.com/cammo1997/SM-S901E-Linux-Part-Working/blob/main/docs/boot-log.md). Same text in our pinned copy `9863baf2`. It is SM-S901E firmware and had no pattern test. |
| Confirmed | Samsung's layout has the video region at `83e00000` and the ADSP region at `84500000`. The 70 MiB size came from Qualcomm documentation. | [r0q patch, Oct 2025](https://lkml.indiana.edu/hypermail/linux/kernel/2510.1/06877.html), [original node, Dec 2021](https://lkml.rescloud.iu.edu/2112.1/01648.html). Both ranges match our phone's live FDT. |
| Confirmed elsewhere | Memory wrongly given to Linux fails as `ESR 0x96000010`, synchronous external abort, sometimes only under memory pressure. | [Monaco fix, March 2026](https://ratatoskr.run/linux-devicetree/2026/03/8250441/t), [UNO Q issue, Oct 2026](https://github.com/qualcomm-linux/meta-qcom-arduino/issues/16). Our VM abort gave the same ESR. |
| Plausible | Speculation or eviction on a protected cacheable range can trap in TrustZone and reset. | [U-Boot, Feb 2024](https://www.mail-archive.com/u-boot@lists.denx.de/msg502035.html), [cmd-db, March 2024](https://patchew.org/linux/20240327200917.2576034-1-volodymyr._5Fbabchuk@epam.com/). Not seen on our phone. |
| No gain for us | Upstream removed three other SM8450 nodes in July 2026 (`c0000000`, `ea000000`, `ed900000`). | [series, commit 0ed8261e](https://ratatoskr.run/phone-devel/2026/07/17247285/t). Our tree has no `c0000000` node, and the other two lie outside our RAM banks. |

## Useful later

- `CONFIG_MEMTEST=y` is already in our kernel. `memtest=1` tests all free RAM before the allocator starts, and an SM8450 reviewer [asked for exactly that](https://ratatoskr.run/linux-phy/2026/06/17163457/t). It covers what this test cannot, but before any console.
- A Motorola SM8475 phone [ran `memtest=1`](https://ratatoskr.run/linux-phy/2026/06/17163457/t) with the QHEE and trusted-UI VM nodes deleted and did not crash (July 2026). That is a lead for our "Keep" rows, on other firmware. It proves nothing for our phone.
- r0q attempt 29 runs CDSP with the full 32 MiB at `89900000`. Do not rank that region as free if compute is ever wanted.
- [Rounding fix for no-map edges](https://ratatoskr.run/linux-arm-kernel/2026/05/9001989/t) (applied August 2026). Our edges are page aligned.

## Traps seen elsewhere

- A released region can look healthy until page cache fills it. After C, one run with heavy file cache is worth more than another idle one.
- `alloc_contig_range` refuses a 2 MiB block that holds any fixed or CMA page. In my first VM layout CMA lay inside the hole and hid 73% of it.
- The r0q loader once left its DTB inside the CDSP region. Our loader check covers this for both released regions.
- A NoC fatal reset leaves no kernel text. Without the touch lines such a run would say nothing.
