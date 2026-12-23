"""Use the shipping board's RC0 and QMP bindings against RAM-backed VM resources."""
import subprocess as sp
from pathlib import Path


def populate(dt, board, case):
    def call(*args):
        sp.run(["fdtput", *args], check=True, timeout=4)

    def get(node, prop):
        return sp.check_output(["fdtget", "-tx", board, node, prop], timeout=4, text=True).split()

    def cells(node, prop, *values):
        call("-tx", dt, node, prop, *(format(v, "x") for v in values))

    def text(node, prop, *values):
        call("-ts", dt, node, prop, *values)

    def new(node, name, ph):
        call("-pc", dt, node)
        text(node, "compatible", name)
        cells(node, "phandle", ph)

    sim = "/sim"
    new(sim, "lab,y2q-sim", 0x731)
    for key, n in (("clock", 1), ("reset", 1), ("gpio", 2), ("power-domain", 0)):
        cells(sim, "#" + key + "-cells", n)
    cells(sim, "gpio-controller")
    for ph, name, uv in ((0x732, "l5a", 880000), (0x733, "l9a", 1200000)):
        new("/"+name, "regulator-fixed", ph)
        text("/"+name, "regulator-name", name)
        for bound in ("min", "max"):
            cells("/"+name, "regulator-"+bound+"-microvolt", uv)
    phy, rc, wl = "/soc@0/phy@1c06000", "/soc@0/pcie@1c00000", "/regulator-wlan-enable"
    for ph, node, keys in (
        (0x734, wl, "regulator-name enable-active-high startup-delay-us"),
        (0x735, phy, "reg #phy-cells clock-names clock-output-names #clock-cells assigned-clock-rates reset-names"),
        (0x736, rc, "reg reg-names linux,pci-domain num-lanes max-link-speed phy-names clock-names reset-names samsung,y2q-rc0-id-only iommu-map")):
        call("-pc", dt, node)
        for k in ("compatible status samsung,y2q-late "+keys).split():
            call("-tbx", dt, node, k, *sp.check_output(["fdtget", "-tbx", board, node, k], text=True).split())
        cells(node, "phandle", ph)
        if node != wl:
            for prop in ["clocks", "resets"] + (["assigned-clocks"] if node == phy else []):
                words = [int(x, 16) for x in get(node, prop)]
                words[::2] = [0x731] * (len(words)//2)
                cells(node, prop, *words)
    cells(wl, "gpio", 0x731, 0, 0)
    cells(rc, "perst-gpios", 0x731, 1, 1)
    cells(rc, "power-domains", 0x731)
    cells(rc, "phys", 0x735)
    cells(rc, "wlan-enable-supply", 0x734)
    text(rc, "pinctrl-names", "default", "sleep")
    cells(rc, "pinctrl-0")
    cells(rc, "pinctrl-1")
    cells(phy, "vdda-phy-supply", 0x732)
    cells(phy, "vdda-pll-supply", 0x733)
    # #iommu-cells is part of the actual SID table interpretation.
    call("-pc", dt, "/sid-provider")
    cells("/sid-provider", "phandle", 0x737)
    cells("/sid-provider", "#iommu-cells", 2)
    m = [int(x, 16) for x in get(rc, "iommu-map")]
    m[1] = m[6] = 0x737
    cells(rc, "iommu-map", *m)
    if case == "bad-reset":
        text(phy, "reset-names", "wrong")
    if case == "bad-pipe":
        text(phy, "clock-names", "aux", "cfg_ahb", "ref", "refgen", "wrong")
    if case == "bad-rc":
        text(rc, "phy-names", "wrong")
    cells("/", "lab," + case)
    # The phone's DBI, ELBI, iATU and CFG windows fall within virt RAM.
    # Reserve them before boot. PARF, MHI and QMP use separate scratch pages
    # instead of the virtual flash aperture. No real PCI/USB device attached.
    named = sp.check_output(["fdtget", "-ts", board, rc, "reg-names"], text=True).split()
    regs = [int(x,16) for x in get(rc, "reg")]
    regs[named.index("parf")*4+1] = 0x5a000000
    regs[named.index("mhi")*4+1] = 0x5a010000
    cells(rc, "reg", *regs)
    cells(phy, "reg", 0, 0x5a020000, 0, 4096)
    bases = dict(zip(named,regs[1::4]))
    pages = {0x5a020000}
    for base, size in zip(regs[1::4],regs[3::4]):
        assert 0x40000000 <= base < base+size < 0xc0000000
        pages.update(range(base & ~4095,base+size,4096))
    chunks = []
    for page in sorted(pages):
        if chunks and chunks[-1][0]+chunks[-1][1] == page:
            chunks[-1][1] += 4096
        else:
            chunks.append([page,4096])
    for i,(addr,size) in enumerate(chunks):
        name = f"/reserved-memory/pci-fixture-{i}"
        call("-pc",dt,name)
        cells(name,"reg",0,addr,0,size)
        cells(name,"no-map")
    dbi = bases["dbi"]
    # A root PCIe capability, unrolled ATU, negotiated link and endpoint ID.
    status = {"no-link":0, "gen2":0x2012, "wide":0x2021}.get(case,0x2011)
    word = {"ones":0xffffffff,"zero":0,"wrong":0x447614e4}.get(case,0x447514e4)
    if case == "selector":
        cells(phy,"qcom,4ln-config-sel",0x731,0,1)
    return [(dbi+0x34,0x70,1),(dbi+0x70,0x10,1),(dbi+0x82,status,2),
            (dbi+0x900,0xffffffff,4),(bases["config"],word,4)]
