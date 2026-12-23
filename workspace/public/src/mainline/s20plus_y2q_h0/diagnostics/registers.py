"""Generate a closed register set and its private address ledger from the pinned board."""
from pathlib import Path
from hashlib import sha256
import re
import subprocess
import sys

kernel, board, out = map(Path, sys.argv[1:])
assert __debug__ and sha256(board.read_bytes()).hexdigest() == "5237751d0b422ac5ba93819aecabf106206ef36db13f08a9ca45821b30b81ced"
gcc = (kernel / "drivers/clk/qcom/gcc-sm8250.c").read_text()
assert sha256(gcc.encode()).hexdigest() == "b3b3865de3a297f906d5562a720d8d304538cef3c8d3703dee026cfd6dba06c8"
lines = ["/* Generated. No selector or address comes from userspace. */"]
rows = ["name\tbus\taddress\tbits\tsource and clock\tread semantics"]
blocks = {}


def dt(path, key, kind="s"):
    return subprocess.check_output(["fdtget", "-t", kind, board, path, key], text=True).strip()


def define(name, value):
    lines.append(f"#define {name} {value}")


def block(name, symbol, index, evidence):
    node = dt("/__symbols__", symbol) if symbol else "/soc@0/" + next(
        n for n in subprocess.check_output(["fdtget", "-l", board, "/soc@0"], text=True).split()
        if n.startswith("watchdog@"))
    cells = [int(v, 16) for v in dt(node, "reg", "x").split()]
    hi, base, top, size = cells[index*4:index*4+4]
    assert not hi and not top and size
    blocks[name] = base, size, f"{node} sm8250.dtsi:{evidence}"
    define(name + "_BASE", hex(base))
    define(name + "_SIZE", hex(size))


def mmio(bank, name, offset, source, why):
    base, size, evidence = blocks[bank]
    assert offset % 4 == 0 and 0 <= offset <= size-4
    rows.append(f"{bank}.{name}\tMMIO\t{base+offset:#x}\t32\t{evidence} {source}\t{why}")


block("GCC", "gcc", 0, "948-960 XO/AO/sleep, live platform GCC")
block("HCI", "ufs_mem_hc", 0, "2502-2535 UFS_PHY_GDSC, core/aggr/iface/UniPro, XO and lanes")
block("APSS", None, 0, "6099-6104 fixed sleep clock")
define("SE0_PATH", '"'+dt("/aliases", "i2c0")+'"')
define("PM_PATH", '"'+dt("/__symbols__", "pm8150_0")+'"')
for group, names in {
    "display": "disp_hf_axi_clk disp_sf_axi_clk qmip_disp_ahb_clk",
    "pcie": "pcie_0_gdsc pcie_0_cfg_ahb_clk pcie_0_mstr_axi_clk pcie_0_slv_axi_clk pcie_0_slv_q2a_axi_clk pcie_0_aux_clk aggre_noc_pcie_tbu_clk ddrss_pcie_sf_tbu_clk pcie_0_pipe_clk",
    "ufs": "ufs_phy_gdsc ufs_phy_ahb_clk aggre_ufs_phy_axi_clk ufs_phy_axi_clk ufs_phy_unipro_core_clk ufs_phy_phy_aux_clk ufs_1x_clkref_en ufs_phy_ice_core_clk ufs_phy_tx_symbol_0_clk ufs_phy_rx_symbol_0_clk ufs_phy_rx_symbol_1_clk",
}.items():
    lines.append("static const struct branch "+group+"_gates[] = {")
    for name in names.split():
        domain = name.endswith("_gdsc")
        label = "gdsc "+name if domain else "clk_branch gcc_"+name
        start = gcc.index("static struct "+label+" = {")
        body = gcc[start:gcc.index("\n};", start)]
        field = ".gdscr" if domain else ".halt_reg"
        off = int(re.search(re.escape(field)+r" = (0x[\da-f]+)", body)[1], 16)
        source = "gcc-sm8250.c:"+str(gcc.count("\n", 0, start)+1)
        mmio("GCC", name, off, source, "power poll gdsc.c:60-90" if domain else
             "branch status/config clk-branch.c:17-26,43-58. No clear or FIFO. Delay/skip is not proof of lane lock")
        mask = (1 << 31) | (3 if domain or ".hwcg_reg" in body else 1)
        want = 1 << 31 if domain else 1
        lines.append(f'    {{ "{name}", {off:#x}, {mask:#x}, {want:#x} }},')
    lines.append("};")

hci = (kernel / "include/ufs/ufshci.h").read_text()
lines.append("#ifdef Y2Q_MODEL\nstatic const struct reg hci_regs[] = {")
for short, reg in zip("VER CAP HCE HCS IS IE AHIT UTRLRSR UTMRLRSR".split(),
        ("UFS_VERSION CONTROLLER_CAPABILITIES CONTROLLER_ENABLE CONTROLLER_STATUS INTERRUPT_STATUS "
         "INTERRUPT_ENABLE AUTO_HIBERNATE_IDLE_TIMER UTP_TRANSFER_REQ_LIST_RUN_STOP UTP_TASK_REQ_LIST_RUN_STOP").split(), strict=True):
    off = int(re.search(r"\bREG_"+reg+r"\s*=\s*(0x[\da-fA-F]+)", hci)[1], 16)
    mmio("HCI", "model_only_"+short, off, "include/ufs/ufshci.h:25-51, y2q ufs-link/link.h:21-43",
         "W1C on write only" if short == "IS" else "identity, live status or control readback. No queue access")
    lines.append(f'    {{ "{short}", {off:#x} }},')
lines.append("};\n#endif")
for index, count in enumerate((16, 9)):
    bank = f"TM{index}"
    block(bank, "tsens"+str(index), 0, "5048-5069 no switchable clock or domain specified")
    for i in range(count):
        mmio(bank, f"sensor{i}", 0xa0+i*4, "tsens-v2.c:44,127-138, vendor tsens2xxx.c:297-330",
             "repeated temperature status. IRQ clear is separate")
    mmio(bank, "ready", 0xe4, "tsens-v2.c:45,137 and vendor tsens2xxx.c:62-64,156-174", "polled readiness")
for d, count in enumerate((4, 3, 1)):
    bank = f"CPU{d}"
    block(bank, "cpufreq_hw", d, "6253-6264 XO and GPLL0 sources, no bus vote")
    for key, start, n in (("enabled", 0, 1), ("feedback", 32, 1), ("per_core", 176, 1),
                          ("freq", 256, 40), ("volt", 512, 40), ("request", 800, count)):
        for i in range(n):
            mmio(bank, key+str(i), start+i*4, "qcom-cpufreq-hw.c:119-159,239-255,411-423,543-549",
                 "enable, vote, feedback or table readback. Interrupt clear separate")
for i, name in enumerate(("EN", "STS", "BARK", "BITE")):
    mmio("APSS", name, 8+i*4, "qcom-wdt.c:33-39,276-277, vendor watchdog_v2.c:774-777",
         "dumped without ping. Only RST write pets")
for name, off in zip("TYPE SUBTYPE PON_REV PON_SUB PON WARM POFF OFF S3".split(),
                     (0x104, 0x105, 0x801, 0x805, 0x8c0, 0x8c2, 0x8c5, 0x8c7, 0x8ca), strict=True):
    rows.append(f"{name}\tSPMI SID0\t{off:#x}\t8\tboard.dts:4469-4496 active arbiter, "
                "qcom-spmi-pmic.c:22-26,169-180, qpnp-power-on.c:71-80,978-995, ufs-link/pon-read.h:52-68"
                "\tID or latched cause. Clear requires separate write")
gauge = (kernel/"include/linux/mfd/max77705-private.h").read_text()
assert sha256(gauge.encode()).hexdigest() == "5578656274bca0afbf4852a74dd65562efffbe7475dd1631b3a042820a02e00f"
iin = int(re.search(r"\bIIN_REG\s*=\s*(0x[\da-fA-F]+)", gauge)[1], 16)
for addr, bits, fields, source in (
    (0x36, 16, dict(iin=iin), "vendor max77705-private.h:145, max77705_fuelgauge.c:784-812, Linux max77705-private.h:158, max77705-hwmon.c:24-30,51-67"),
    (0x66, 8, dict(id=0, rev=1), "max77705.c:61-65,1095-1113"),
    (0x69, 8, dict(ok=0xb2, inputs=0xb3, phase=0xb4, mode=0xb7, cv=0xbb, source=0xbe, wired=0xc0, path=0xc3),
     "max77705-private.h:68-87, max77705_charger.c:178-224,268-312,454-499,1081-1110"),
    (0x36, 16, dict(temp=8, vcell=9, current=10), "max77705-private.h:102-108, max77705_fuelgauge.c:180-201,348-391,616-649")):
    for name, offset in fields.items():
        define("MAX_"+name.upper(), hex(offset))
        rows.append(f"{name}\tI2C {addr:#x}\t{offset:#x}\t{bits}\tboard.dts:12,1413-1429 SE0 GENI se clock, "
                    f"vendor drivers/mfd/max77705.c:44-48,1131-1137 {source}\t"
                    "identity, settings or sampled levels. IRQ latch, command, FIFO and watchdog kick excluded")
(out/"registers.h").write_text("\n".join(lines)+"\n")
(out/"registers.tsv").write_text("\n".join(rows)+"\n")
