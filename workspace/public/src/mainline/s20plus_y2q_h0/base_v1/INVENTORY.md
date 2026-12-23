# Galaxy S20+ capability inventory before consolidation

Source paths in this table are historical provenance under s20plus_y2q_h0. The phone evidence is the operator's [lean run ledger](../../../../../../docs/reports/S20PLUS_LEAN_RUNS_2026-12-23.md) on main through run 31. The ledger in this checkout may lag main. Only the original images were exercised. A later successful run supersedes a refusal for that particular test.

| Phone observation | Linux | Source or exact retained source | Decision for 7.2.11 |
|---|---|---|---|
| 2–4 mux admission, reason timing, automatic Download, then ACM without replug | 6.18 | usb-mux/mux.h, usb-control, usb-ssh/return.patch | Carry the Debian port and its kernel guardian |
| 5 framebuffer console test returned, visible text unconfirmed | 6.18 | usb-mux/screen.h and screen.patch | Omit console test |
| 6 NCM, key-only lab SSH and witness | 6.18 | usb-ssh/service.h, peer.c | Use Debian's OpenSSH, keep NCM and witness |
| 7 boot, 10 PCIe identification after PHY correction, 12 DMA and firmware response despite length refusal | 7.2.11 | ram-acm-7, wifi/rc0-ssh, wifi/station/patches | Carry the corrected RC0 and brcmfmac port only |
| 8 inherited temperature, clock and power readings | 6.18 | diagnostics/readers.c | Omit standalone readers |
| 9 sticky status refusal corrected in 11, 1 GiB reclaimed and checked, TSENS, capped EPSS, timed protection | 6.18 | base2, retained init/base.c, heap.h, epss.h | Carry the Debian port with cooling and higher normal rows |
| 13 verified charger off, staged cooling under load, L3 row readback | 6.18 | long-off, long, retained init/off.h, thermal.h, bandwidth.h | Carry off-only and cooling, use OPP targets |
| 14 station, 16 Debian 13 RAM root, systemd, SSH and HTTP over both links | 7.2.11 | wifi/station, debian1/resident.inc, station, ramdisk.py | Carry network and userland |
| 15 echoed BCM requests, 17 collapse, 18 fast global control, 20 gate timing, 21 HF held fast, 22 HF alone gated slow | 6.18 | memfix, memladder, memclk, memsettle/hold-hf.patch | Retain local clock holds, omit probes and global exemption |
| 19 safe panel refusal, 23 read, hold, reread, off and visible darkness with working network | 7.2.11 | debian2/panel.h, debian3/panel_clock.h, panel_worker.h | Keep explicit panel sequence. Long confirmation was unproved in 23 |
| 24 prime ceiling and combined OPP test increased throughput, three incomplete sweeps cancelled steps | 6.18 | memstep/step.h, worker.inc, step.patch | Port normal ceilings and demand tracking, omit manual steps and observer |
| 25 UFS U1 observed an enabled idle controller with clocks held, no link start or command | 7.2.11 | ufs12/read.c, render.py, base.sh | Excluded. No data read or write inferred |
| 27 unified base, login, WLAN, cooling, automatic memory requests, prime speed | 7.2.11 | base_v1/init/epss.h, bandwidth.h, thermal.h | Unchanged in v1.2 |
| 29 working PM8150C thermistor, 18 good samples | 7.2.11 | debian4/base-v1.1.patch | Integrated directly in init/battery.h and adc_model.h |
| 31 panel confirmed dark, hour rejected at full charge | 7.2.11 | base_v1/init/off.h, extend.h | Revised SOC check and reasons. Hour remains unproved |

Run 1 stopped on the host. Run 11's hot return was inferred from timing. Neither an APSS watchdog bite nor a successful hour is established by this ledger. UFS is outside this base.
