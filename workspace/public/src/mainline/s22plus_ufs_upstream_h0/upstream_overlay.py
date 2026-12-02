"""Roadmap step 4a: the late overlay that hands g0q UFS to the upstream drivers.

Applied after the permit by the stage module; nothing in the boot DT changes. It follows the upstream
SM8450 QRD/HDK wiring, which matches every rail the fixed module measured on g0q:
  - one more ordinary PM8350 ("b") rpmh-regulator device under apps RSC with only smps12, ldo6, ldo7,
    ldo9; fixed voltages (min = max), so the regulator core refuses any other voltage from any context;
    S12B is the parent of L6B/L9B (vdd-l6-l9-l10) at the stock initial 1.256 V; L7B gets no Linux parent,
    so no vote reaches the shared BOB rail;
  - the existing ufshc@1d84000 and phy@1d87000 nodes set "okay" with the QRD supplies and loads;
    vdda-phy stays the existing USB-held L5B node (0.88 V range, unchanged).
No reset-gpios: the route DT keeps TLMM disabled, so ufs-qcom runs without a device reset (its
-EOPNOTSUPP path) instead of enabling the generic pinctrl driver. qcom,ice stays in the dtsi node, but
the gated build has SCSI_UFS_CRYPTO=n and no ICE driver, so it is never used.

usage: python3 -I upstream_overlay.py <output dir> [<baseline dtb>]
"""
import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "scripts/analysis"))
sys.path.insert(0, str(HERE.parents[1] / "scripts/revalidation"))
import s22plus_mainline_ufs_h0 as study  # noqa: E402
from s22plus_fyg8_p241_dtbo_role_contract import parse_fdt  # noqa: E402

ROOT = HERE.parents[4]
ROUTE_DTB = ROOT / "workspace/private/analysis/s22plus-max77705-observe-h0.2QtaVD7S/g0q-ml053-i2c5.dtb"
ROUTE_DTB_SHA256 = "51b58a406d00297bf5b91537864f8768ed8ac14825f328032c4406cd1a118235"
STATION_DTB_SHA256 = "2c9f4152421d4dd3be316aa7224b8daa85d1bfdb5ac5ea1b3059171b618e7e19"
RSC = "/soc@0/rsc@17a00000"
BANK = RSC + "/regulators-9"   # binding: ^regulators(-[0-9])?$; route DT uses -0 and -1
HOST, PHY = study.MAIN["host"], study.MAIN["phy"]
L5 = study.RPMH + "/ldo5"
# name: (label, microvolts, ldo?)  -- values = stock FYG8 declarations / module-measured votes
RAILS = {"smps12": ("g0q_ufs_s12b", 1256000, False), "ldo6": ("g0q_ufs_l6b", 1200000, True),
         "ldo7": ("g0q_ufs_l7b", 2504000, True), "ldo9": ("g0q_ufs_l9b", 1200000, True)}
HOST_PROPS = {"vcc-supply": "ldo7", "vccq-supply": "ldo9", "vdd-hba-supply": "ldo9"}
LOADS = {"vcc-max-microamp": 1100000, "vccq-max-microamp": 1200000}


def source(station=False):
    rails = []
    for name, (label, uv, ldo) in late_rails(station).items():
        extra = ("regulator-initial-mode = <3>;\n\t\t\t\tregulator-allowed-modes = <1 3>;\n"
                 "\t\t\t\tregulator-allow-set-load;\n" if ldo else "")
        rails.append(f"""
			{label}: {name} {{
				regulator-name = "{label}";
				regulator-min-microvolt = <{uv}>;
				regulator-max-microvolt = <{uv}>;
				{extra}			}};""")
    host = "\n".join(f"\t\t\t{k} = <&{RAILS[v][0]}>;" for k, v in HOST_PROPS.items())
    loads = "\n".join(f"\t\t\t{k} = <{v}>;" for k, v in LOADS.items())
    parent = "wifi_s12b" if station else "g0q_ufs_s12b"
    pll = "wifi_l6b" if station else "g0q_ufs_l6b"
    vph = "" if station else '\t\t\t\tvdd-s12-supply = <&vph_pwr>;\n'
    return f"""/dts-v1/;
/plugin/;
/ {{
	fragment@0 {{
		target-path = "{RSC}";
		__overlay__ {{
			regulators-9 {{
				compatible = "qcom,pm8350-rpmh-regulators";
				qcom,pmic-id = "b";
{vph}				vdd-l6-l9-l10-supply = <&{parent}>;
{"".join(rails)}
			}};
		}};
	}};
	fragment@1 {{
		target-path = "{PHY}";
		__overlay__ {{
			status = "okay";
			vdda-phy-supply = <&vreg_l5b_0p88>;
			vdda-pll-supply = <&{pll}>;
		}};
	}};
	fragment@2 {{
		target-path = "{HOST}";
		__overlay__ {{
			status = "okay";
{host}
{loads}
		}};
	}};
}};
"""


def late_rails(station):
    return {name: RAILS[name] for name in ("ldo7", "ldo9")} if station else RAILS


def enabled(tree, path):
    while path:
        if study.texts(tree[path].get("status", b"okay\0")) not in (["okay"], ["ok"]):
            return False
        path = path.rpartition("/")[0]
    return True


def rpmh_resources(tree, kernel):
    """Inventory Command DB names from the selected SM8450 driver tables."""
    def table(source, pattern):
        match = re.search(pattern + r"\s*=\s*\{(.*?)\n\};", source, re.S)
        study.require(match is not None, "missing RPMh driver table: " + pattern)
        return match[1]

    regulator = (kernel / "drivers/regulator/qcom-rpmh-regulator.c").read_text()
    regulators = dict(re.findall(r'\.compatible = "([^"]+-rpmh-regulators)",\s*\.data = (\w+)', regulator))
    formats = {kind: fmt for kind, fmt in re.findall(r'\[(\w+)\]\s*= \{"[^"]+", "([^"]+)"\}', regulator)}
    clock = (kernel / "drivers/clk/qcom/clk-rpmh.c").read_text()
    clock_names = {}
    for kind, name, args in re.findall(r'^DEFINE_CLK_RPMH_(ARC|VRM|BCM)\((\w+), ([^\n]+)\);', clock, re.M):
        args = args.split(", ")
        suffix = {"ARC": "_div" + args[-1], "VRM": args[0], "BCM": ""}[kind]
        clock_names[name + suffix] = next(a.strip('"') for a in args if a.startswith('"'))
    clocks = {clock_names[name.removesuffix("_ao")] for name in re.findall(
        r'&clk_rpmh_(\w+)\.hw', table(clock, r'sm8450_rpmh_clocks\[\]'))}
    pd = (kernel / "drivers/pmdomain/qcom/rpmhpd.c").read_text()
    power = {re.search(r'\.res_name = "([^"]+)"', table(pd, name))[1]
             for name in re.findall(r'&([a-z]\w*)', table(pd, r'sm8450_rpmhpds\[\]'))}
    icc = (kernel / "drivers/interconnect/qcom/sm8450.c").read_text()
    fabrics = dict(re.findall(r'\.compatible = "([^"]+)",\s*\.data = &(sm8450_\w+)', icc))
    phandles = study.providers(tree)
    resources = {}

    def register(name, path, rsc):
        study.require(name not in resources, f"duplicate RPMh resource {name}: {resources.get(name)} and {path}")
        resources[name] = {"provider": path, "rsc": rsc}

    def controller(path):
        node = path
        while node and b"qcom,rpmh-rsc\0" not in tree[node].get("compatible", b""):
            node = node.rpartition("/")[0]
        study.require(bool(node) and enabled(tree, node), "RPMh provider without enabled RSC: " + path)
        return node

    for path, props in tree.items():
        if not enabled(tree, path) or "compatible" not in props:
            continue
        for compat in study.texts(props["compatible"]):
            if compat.endswith("-rpmh-regulators"):
                pmic, = study.texts(props["qcom,pmic-id"])
                study.require(re.fullmatch(r"[a-z]", pmic), "unselected PMIC ID format")
                names = {name: formats[kind] % (pmic, int(index)) for name, kind, index in re.findall(
                    r'RPMH_VREG\("(\w+)",\s*(\w+),\s*(\d+),', table(regulator, regulators[compat] + r"\[\]"))}
                for child in tree:
                    if child.rpartition("/")[0] == path and enabled(tree, child):
                        register(names[child.rpartition("/")[2].split("@")[0]], child, controller(path))
            elif compat == "qcom,sm8450-rpmh-clk" or compat == "qcom,sm8450-rpmhpd":
                for name in sorted(clocks if compat.endswith("-clk") else power):
                    register(name, path, controller(path))
            elif compat in fabrics:
                voter, = study.cells(props["qcom,bcm-voters"])
                voter = phandles[voter]
                study.require(enabled(tree, voter) and tree[voter]["compatible"] == b"qcom,bcm-voter\0",
                              "unselected BCM voter")
                array = re.search(r'\.bcms = (\w+)', table(icc, fabrics[compat]))[1]
                for bcm in re.findall(r'&(bcm_\w+)', table(icc, array + r"\[\]")):
                    name = re.search(r'\.name = "([^"]+)"', table(icc, bcm))[1]
                    register(name, path, controller(voter))
            else:
                study.require(not ("qcom,bcm-voters" in props or compat.endswith(("-rpmh-clk", "-rpmhpd"))),
                              "unselected RPMh compatible: " + compat)
    return resources


def build(output, baseline=ROUTE_DTB, *, station_kernel=None):
    station = station_kernel is not None
    study.require(study.sha(baseline) == (STATION_DTB_SHA256 if station else ROUTE_DTB_SHA256),
                  "baseline does not match the selected overlay")
    def nodes(path):
        if not station:
            return study.nodes(path)
        entries = parse_fdt(path.read_bytes())
        result = {node.path: node.properties for node in entries}
        study.require(len(entries) == len(result), "duplicate FDT node")
        return result

    main = nodes(baseline)
    study.require(study.texts(main[HOST]["status"]) == study.texts(main[PHY]["status"]) == ["disabled"]
                  and enabled(main, "/soc@0/pinctrl@f100000") == station
                  and BANK not in main and "reset-gpios" not in main[HOST], "baseline UFS/TLMM state differs")
    symbols = {k: v.decode().rstrip("\0") for k, v in main["/__symbols__"].items()}
    study.require(symbols["vreg_l5b_0p88"] == L5 and symbols["vph_pwr"] == "/regulator-vph-pwr"
                  and study.texts(main[study.RPMH]["qcom,pmic-id"]) == ["b"], "provider symbols differ")
    if station:
        study.require(not enabled(main, "/wifi-lab-enable") and
                      symbols["wifi_l6b"] == study.RPMH + "/ldo6" and
                      symbols["wifi_s12b"] == study.RPMH + "/smps12", "station suppliers differ")
    output.mkdir(mode=0o700)
    dts, overlay, applied = output / "upstream.dts", output / "upstream.dtbo", output / "applied.dtb"
    dts.write_text(source(station))
    subprocess.run(["dtc", "-@", "-q", "-I", "dts", "-O", "dtb", "-o", overlay, dts], check=True)
    subprocess.run(["fdtoverlay", "-i", baseline, "-o", applied, overlay], check=True)
    staged = nodes(applied)
    added = {k for k in set(staged) - set(main) if k != "/__symbols__"}
    study.require(added == {BANK, *(BANK + "/" + n for n in late_rails(station))}, f"unexpected nodes {added}")
    for path, props in main.items():   # only the two UFS nodes change, and only by additions + status
        if path in ("/__symbols__", HOST, PHY):
            continue
        study.require(staged[path] == props, "overlay changed " + path)
    for path in (HOST, PHY):
        for k, v in main[path].items():
            study.require(k == "status" or staged[path][k] == v, f"{path} {k} changed")
        study.require(study.texts(staged[path]["status"]) == ["okay"], path + " not enabled")
    wired = study.providers(staged)
    supplies = {f"{HOST}:{k}": BANK + "/" + v for k, v in HOST_PROPS.items()}
    shared = study.RPMH if station else BANK
    l6_parent = shared + ":vdd-l6-l9-l10-supply"
    supplies.update({f"{PHY}:vdda-phy-supply": L5, f"{PHY}:vdda-pll-supply": shared + "/ldo6",
                     f"{BANK}:vdd-l6-l9-l10-supply": shared + "/smps12",
                     f"{shared}:vdd-s12-supply": "/regulator-vph-pwr",
                     l6_parent: shared + "/smps12"})
    for key, want in supplies.items():
        node, prop = key.split(":")
        phandle, = study.cells(staged[node][prop])
        study.require(wired[phandle] == want and enabled(staged, want), key + " wired wrong")
    for prop, load in LOADS.items():
        study.require(study.cells(staged[HOST][prop]) == [load], prop + " differs")
    for name, (label, uv, ldo) in RAILS.items():
        props = staged[(BANK if name in late_rails(station) else shared) + "/" + name]
        study.require(study.cells(props["regulator-min-microvolt"]) == study.cells(
            props["regulator-max-microvolt"]) == [uv], name + " voltage not fixed")
        if ldo:
            study.require(study.cells(props["regulator-initial-mode"]) == [3] and
                          study.cells(props["regulator-allowed-modes"]) == [1, 3] and
                          props.get("regulator-allow-set-load") == b"", name + " load or mode constraint differs")
    study.require("vdd-l2-l7-supply" not in staged[BANK], "BOB parent must not be wired")
    study.require(not any(k.startswith("reset") and k != "resets" and k != "reset-names"
                          for k in staged[HOST]), "device reset GPIO must stay absent")
    result = dict(status="PASS_H0_G0Q_UPSTREAM_UFS_OVERLAY", baseline_sha256=study.sha(baseline),
                  overlay_sha256=study.sha(overlay), applied_sha256=study.sha(applied),
                  dts_sha256=study.sha(dts), rails={k: v[1] for k, v in RAILS.items()},
                  host_supplies=HOST_PROPS, loads=LOADS, reset_gpio=False, device_actions=0)
    if station:
        base_providers = rpmh_resources(main, station_kernel)
        staged_providers = rpmh_resources(staged, station_kernel)
        expected = {f"ldob{n}": {"provider": f"{BANK}/ldo{n}", "rsc": RSC} for n in (7, 9)}
        study.require(not base_providers.keys() & expected.keys() and staged_providers == base_providers | expected,
                      "unexpected change in enabled RPMh providers")
        audit = output / "rpmh-providers.json"
        audit.write_text(json.dumps(dict(base=base_providers, applied=staged_providers, supplies=supplies),
                                    sort_keys=True, indent=2) + "\n")
        result.update(branch="station", provider_audit_sha256=study.sha(audit))
    (output / "result.json").write_text(json.dumps(result, indent=1) + "\n")
    return result


if __name__ == "__main__":
    os.umask(0o077)
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("output", type=Path)
    cli.add_argument("baseline", type=Path, nargs="?", default=ROUTE_DTB)
    cli.add_argument("--station-kernel", type=Path, help="station source tree for the RPMh audit")
    a = cli.parse_args()
    print(json.dumps(build(a.output, a.baseline, station_kernel=a.station_kernel), indent=1))
