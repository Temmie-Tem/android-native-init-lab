"""Roadmap step 4a: the deny-by-default UFS write gate (policy table, ufshcd.c rendering) and the upstream overlay."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import unittest.mock
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CODE = ROOT / "workspace/public/src/mainline/s22plus_ufs_upstream_h0"
sys.path.insert(0, str(CODE))
import gate_render  # noqa: E402

KERNEL_UFSHCD = ROOT / ("workspace/private/outputs/s22plus-ufs-route-h0-20261127-1/"
                        "transport-build-floor/kernel-source/drivers/ufs/core/ufshcd.c")
LUNS = (0x00, 0x01, 0x1f, 0x81, 0xb0, 0xc4, 0xd0)

FIXTURE = r"""
#include <stdio.h>
#include "g0q_ufs_gate.h"
static const unsigned char luns[] = {0x00, 0x01, 0x1f, 0x81, 0xb0, 0xc4, 0xd0};
int main(void)
{
	unsigned char cdb[16] = {0}, upiu[32] = {0};
	for (int op = 0; op < 256; op++)
		for (int sa = 0; sa < 32; sa++)
			for (unsigned l = 0; l < sizeof(luns); l++) {
				cdb[0] = op; cdb[1] = 0xe0 | sa;
				printf("S %d %d %d %d\n", op, sa, luns[l], g0q_gate_scsi_allowed(cdb, 16, luns[l]));
			}
	cdb[0] = 0x9e; cdb[1] = 0x10;
	printf("SHORT %d\n", g0q_gate_scsi_allowed(cdb, 1, 0));
	for (int type = 0; type < 64; type++)
		for (int opc = 0; opc < 16; opc++)
			for (int idn = 0; idn < 0x40; idn++) {
				upiu[0] = type; upiu[12] = opc; upiu[13] = idn;
				printf("D %d %d %d %d\n", type, opc, idn, g0q_gate_devman_allowed(upiu));
			}
	return 0;
}
"""

READ_ONLY = {0x00, 0x03, 0x12, 0xA0, 0x25, 0x1A, 0x5A, 0x08, 0x28, 0x88, 0x35, 0x91}
WRITES = {0x0A, 0x2A, 0x8A, 0xAA, 0x2E, 0x8E, 0x41, 0x93, 0x42, 0x04, 0x3B, 0x15, 0x55, 0xB5, 0x07,
          0x48, 0x9F, 0x3F, 0x9D, 0xA4, 0x8C, 0x2F, 0x94}


def expected_scsi(op, sa, lun):
    if op in READ_ONLY:
        return 1
    if op == 0x9E:
        return int(sa == 0x10)
    if op == 0x1B:
        return int(lun == 0xD0)
    return 0


def expected_devman(type_, opc, idn):
    if type_ == 0x00:
        return 1
    if type_ != 0x16:
        return 0
    return int(opc in (1, 3, 5) or (opc == 6 and idn == 1))


@unittest.skipUnless(shutil.which("cc"), "host C compiler required")
class GatePolicyTable(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "fixture.c"
            exe = Path(tmp) / "fixture"
            src.write_text(FIXTURE)
            subprocess.run(["cc", "-std=c11", "-Wall", "-Werror", "-I", str(CODE), str(src), "-o", str(exe)],
                           check=True)
            cls.lines = subprocess.run([str(exe)], check=True, capture_output=True, text=True).stdout.splitlines()

    def test_every_scsi_opcode_service_action_and_lun(self):
        rows = [l.split() for l in self.lines if l.startswith("S ")]
        self.assertEqual(len(rows), 256 * 32 * len(LUNS))
        for _, op, sa, lun, got in rows:
            self.assertEqual(int(got), expected_scsi(int(op), int(sa), int(lun)), (op, sa, lun))

    def test_no_write_like_opcode_is_allowed_anywhere(self):
        allowed = {int(l.split()[1]) for l in self.lines if l.startswith("S ") and l.endswith(" 1")}
        self.assertFalse(allowed & WRITES)
        self.assertNotIn(0x1B, {int(l.split()[1]) for l in self.lines
                                if l.startswith("S ") and l.endswith(" 1") and l.split()[3] != str(0xD0)})

    def test_short_service_action_cdb_is_refused(self):
        self.assertIn("SHORT 0", self.lines)

    def test_every_devman_type_query_opcode_and_idn(self):
        rows = [l.split() for l in self.lines if l.startswith("D ")]
        self.assertEqual(len(rows), 64 * 16 * 0x40)
        for _, type_, opc, idn, got in rows:
            self.assertEqual(int(got), expected_devman(int(type_), int(opc), int(idn)), (type_, opc, idn))

    def test_query_writes_upstream_issues_are_refused(self):
        # (opcode, idn): bRefClkFreq, bActiveICCLevel, bMaxNumOfRTT, qTimestamp, dSecondsPassed,
        # wExceptionEventControl, fBackgroundOpsEn set/clear, WriteBooster enable, TX EQ settings.
        for opc, idn in ((4, 0x0A), (4, 0x03), (4, 0x2B), (4, 0x30), (4, 0x34), (4, 0x0D), (6, 0x04),
                         (7, 0x04), (6, 0x0E), (7, 0x0E), (8, 0x01), (2, 0x01), (7, 0x01)):
            self.assertIn(f"D 22 {opc} {idn} 0", self.lines)


@unittest.skipUnless(KERNEL_UFSHCD.exists(), "pinned private kernel source required")
class GateRendering(unittest.TestCase):
    def setUp(self):
        self.source = KERNEL_UFSHCD.read_text()
        self.text = gate_render.render(self.source)

    def test_each_hook_is_inserted_once(self):
        for needle in ('#include "g0q_ufs_gate.h"', "if (!g0q_gate_scsi(hba, cmd))",
                       "if (!g0q_gate_devman((const u8 *)lrbp->ucd_req_ptr))", "\tg0q_gate_caps(hba);\n",
                       "\thba->ahit = 0;\n", "g0q_gate.wlun_rpm_kept = 1;"):
            self.assertEqual(self.text.count(needle), 1, needle)

    def test_scsi_gate_precedes_every_issue_path_in_queuecommand(self):
        start = self.text.index("static enum scsi_qc_status ufshcd_queuecommand(")
        body = self.text[start:self.text.index("\n}\n", start)]
        self.assertLess(body.index("g0q_gate_scsi"), body.index("switch (hba->ufshcd_state)"))
        self.assertLess(body.index("g0q_gate_scsi"), body.index("ufshcd_send_command"))

    def test_devman_gate_precedes_execution(self):
        start = self.text.index("static int ufshcd_issue_dev_cmd(")
        body = self.text[start:self.text.index("\n}\n", start)]
        self.assertLess(body.index("g0q_gate_devman"), body.index("blk_execute_rq"))
        # Every device-management execution goes through ufshcd_issue_dev_cmd: one blk_execute_rq,
        # and each of the three reserved-command users (query/NOP, raw UPIU, advanced RPMB) calls it.
        self.assertEqual(self.text.count("blk_execute_rq("), 1)
        users = [i for i in range(len(self.text)) if self.text.startswith("ufshcd_get_dev_mgmt_cmd(hba);", i)]
        self.assertEqual(len(users), 3)
        for at in users:
            body = self.text[at:self.text.index("\n}\n", at)]
            self.assertIn("ufshcd_issue_dev_cmd(hba, cmd, tag,", body)
        start = self.text.index("static enum scsi_qc_status ufshcd_queue_reserved_command(")
        self.assertNotIn("scsi_get_internal_cmd", self.text[self.text.index("\n}\n", 3 + self.text.index(
            "return scsi_get_internal_cmd(")):])
        self.assertGreater(start, 0)

    def test_runtime_pm_is_never_allowed(self):
        self.assertNotIn("pm_runtime_allow(", self.text)

    def test_drifted_source_is_refused(self):
        with self.assertRaises(ValueError):
            gate_render.render(self.source.replace("pm_runtime_allow(dev);", "pm_runtime_allow(dev); "))


if __name__ == "__main__":
    unittest.main()


import upstream_overlay  # noqa: E402


@unittest.skipUnless(upstream_overlay.ROUTE_DTB.exists() and shutil.which("fdtoverlay"), "route DT + dtc required")
class UpstreamOverlay(unittest.TestCase):
    def test_overlay_enables_only_the_upstream_nodes_with_fixed_rails(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = upstream_overlay.build(Path(tmp) / "out")
        self.assertEqual(result["status"], "PASS_H0_G0Q_UPSTREAM_UFS_OVERLAY")
        self.assertEqual(result["rails"], {"smps12": 1256000, "ldo6": 1200000, "ldo7": 2504000, "ldo9": 1200000})
        self.assertFalse(result["reset_gpio"])

    def test_overlay_text_has_no_reset_gpio_bob_parent_or_ice_change(self):
        text = upstream_overlay.source()
        for banned in ("reset-gpios", "vdd-l2-l7-supply", "qcom,ice", "tlmm", "pinctrl"):
            self.assertNotIn(banned, text)


STATION_DTB = (upstream_overlay.ROOT / "workspace/private/analysis/s22plus-wifi-20261129/followup/"
               "station-pool-reserve/build/extracted/dtb")
STATION_KERNEL = upstream_overlay.ROOT / "workspace/private/analysis/s22plus-base1-tree/src"


@unittest.skipUnless(STATION_DTB.exists() and STATION_KERNEL.is_dir() and shutil.which("fdtoverlay"),
                     "station DTB, clean station source and dtc required")
class StationSharedRailOverlay(unittest.TestCase):
    def build(self, tmp):
        return upstream_overlay.build(Path(tmp) / "out", STATION_DTB, station_kernel=STATION_KERNEL)

    def test_shared_s12b_l6b_and_only_missing_late_rails(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = self.build(tmp)
            audit = json.loads((Path(tmp) / "out/rpmh-providers.json").read_text())
            text = (Path(tmp) / "out/upstream.dts").read_text()
        self.assertEqual(result["branch"], "station")
        self.assertEqual(set(audit["applied"]) - set(audit["base"]), {"ldob7", "ldob9"})
        # The audit itself refuses a resource name seen twice; each regulator node is also one rail.
        rails = [v["provider"] for v in audit["applied"].values() if "/regulators-" in v["provider"]]
        self.assertEqual(len(rails), len(set(rails)))
        rsc = upstream_overlay.RSC
        self.assertEqual(audit["applied"]["smpb12"]["provider"], rsc + "/regulators-0/smps12")
        self.assertEqual(audit["applied"]["ldob6"]["provider"], rsc + "/regulators-0/ldo6")
        self.assertEqual(audit["supplies"]["/soc@0/phy@1d87000:vdda-pll-supply"], rsc + "/regulators-0/ldo6")
        self.assertEqual(audit["supplies"][rsc + "/regulators-9:vdd-l6-l9-l10-supply"], rsc + "/regulators-0/smps12")
        for banned in ("smps12 {", "ldo6 {", "vdd-s12-supply", "vdd-l2-l7-supply", "reset-gpios"):
            self.assertNotIn(banned, text)

    def test_second_provider_of_one_rpmh_resource_is_refused(self):
        # Negative: a late bank that re-declares S12B/L6B gives those resources two providers.
        with tempfile.TemporaryDirectory() as tmp, \
                unittest.mock.patch.object(upstream_overlay, "late_rails", lambda station: upstream_overlay.RAILS):
            with self.assertRaisesRegex(ValueError, "duplicate RPMh resource (smpb12|ldob6)"):
                self.build(tmp)

    def test_route_baseline_is_not_accepted_as_station(self):
        if not upstream_overlay.ROUTE_DTB.exists():
            self.skipTest("route DT required")
        with tempfile.TemporaryDirectory() as tmp, self.assertRaisesRegex(ValueError, "baseline does not match"):
            upstream_overlay.build(Path(tmp) / "out", upstream_overlay.ROUTE_DTB, station_kernel=STATION_KERNEL)


import phy_render  # noqa: E402

KERNEL_QMP = KERNEL_UFSHCD.parents[2] / "phy/qualcomm/phy-qcom-qmp-ufs.c"


@unittest.skipUnless(KERNEL_QMP.exists(), "pinned private kernel source required")
class PhyRendering(unittest.TestCase):
    def test_only_the_three_board_values_change(self):
        source = KERNEL_QMP.read_text()
        text = phy_render.render(source)
        removed = [l for l in source.splitlines() if l not in text.splitlines()]
        added = [l for l in text.splitlines() if l not in source.splitlines()]
        self.assertEqual(len(removed), 2)
        self.assertEqual(sorted(a.split("\t/*")[0].strip() for a in added), [
            "QMP_PHY_INIT_CFG(QSERDES_V5_RX_GM_CAL, 0x0f),",
            "QMP_PHY_INIT_CFG(QSERDES_V5_TX_RES_CODE_LANE_OFFSET_RX, 0x06),",
            "QMP_PHY_INIT_CFG(QSERDES_V5_TX_RES_CODE_LANE_OFFSET_TX, 0x03),"])

    def test_drifted_source_is_refused(self):
        with self.assertRaises(ValueError):
            phy_render.render(KERNEL_QMP.read_text() + "\n")


sys.path.insert(0, str(ROOT / "workspace/public/src/scripts/revalidation"))
from s22plus_fyg8_p241_dtbo_role_contract import parse_fdt  # noqa: E402

BASE1_UFS = ROOT / "workspace/private/base1-out/rebuild/candidate/station-ufs"
BASE1_DTBO_SHA256 = "33f29234c5457acc1c449212774bcf0ef5d7e48cb5732cf4407723c3c1458fb0"
BASE1_APPLIED_SHA256 = "d523f7caa516a38bd21b1888ba7ec3ddf7f0c5862aac5c9fb9c599c34bc58e72"
BASE1_MODULE_SHA256 = "479a2fa0480b0d05cfedfdd4640b582e069e9f414c7e976ecb2e2b2336669b2a"


def _strings(value):
    return [s for s in value.decode().split("\0") if s]


class _Tree:
    """Independent of upstream_overlay's own audit: phandles and banks read from the FDT bytes."""

    def __init__(self, blob):
        self.nodes = {n.path: n.properties for n in parse_fdt(blob)}
        self.by_phandle = {int.from_bytes(p["phandle"], "big"): path
                           for path, p in self.nodes.items() if "phandle" in p}

    def enabled(self, path):
        while path:
            if _strings(self.nodes[path].get("status", b"okay\0")) not in (["okay"], ["ok"]):
                return False
            path = path.rpartition("/")[0]
        return True

    def children(self, path):
        return sorted(p for p in self.nodes if p.rpartition("/")[0] == path)

    def banks(self):
        return sorted(p for p, props in self.nodes.items() if self.enabled(p)
                      and any(c.endswith("-rpmh-regulators") for c in _strings(props.get("compatible", b""))))

    def providers(self):
        """(pmic-id, rail) -> every enabled regulator node that votes that RPMh resource."""
        out = {}
        for bank in self.banks():
            pmic = _strings(self.nodes[bank]["qcom,pmic-id"])[0]
            for child in self.children(bank):
                if self.enabled(child):
                    out.setdefault((pmic, child.rpartition("/")[2].split("@")[0]), []).append(child)
        return out

    def supply(self, path, name):
        value = self.nodes[path][name]
        assert len(value) == 4, (path, name)
        return self.by_phandle[int.from_bytes(value, "big")]

    def consumers(self, target):
        return sorted(f"{p}:{n}" for p, props in self.nodes.items() for n, v in props.items()
                      if n.endswith("-supply") and len(v) == 4 and
                      self.by_phandle.get(int.from_bytes(v, "big")) == target)


@unittest.skipUnless(STATION_DTB.exists() and shutil.which("fdtoverlay"), "station DTB and dtc required")
class StationRegulatorRefcount(unittest.TestCase):
    """B1: one regulator_dev per shared PMIC-b RPMh resource, so S12B/L6B consumers share one use count."""

    def compose(self, dtbo):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "o.dtbo").write_bytes(dtbo)
            subprocess.run(["fdtoverlay", "-i", STATION_DTB, "-o", Path(tmp, "a.dtb"), Path(tmp, "o.dtbo")],
                           check=True, capture_output=True)
            return Path(tmp, "a.dtb").read_bytes()

    def check(self, dtbo):
        import hashlib
        station = STATION_DTB.read_bytes()
        self.assertEqual(hashlib.sha256(station).hexdigest(), upstream_overlay.STATION_DTB_SHA256)
        applied = self.compose(dtbo)
        base, tree = _Tree(station), _Tree(applied)
        rsc = upstream_overlay.RSC
        shared = {"smps12": rsc + "/regulators-0/smps12", "ldo6": rsc + "/regulators-0/ldo6"}
        # The overlay never targets an existing regulator bank; every fragment lands outside them.
        overlay = _Tree(dtbo)
        targets = [_strings(p["target-path"])[0] for p in overlay.nodes.values() if "target-path" in p]
        self.assertTrue(targets)
        for target in targets:
            self.assertFalse(any(target == b or target.startswith(b + "/") for b in base.banks()), target)
        # No RPMh regulator resource has a second provider; pmic-b S12/L6/L7/L9 have exactly one each.
        providers = tree.providers()
        self.assertEqual({k: v for k, v in providers.items() if len(v) > 1}, {})
        for rail, path in shared.items():
            self.assertEqual(providers[("b", rail)], [path])
            self.assertEqual(base.providers()[("b", rail)], [path])
        # The late bank is the only new bank: pmic b, children exactly L7B/L9B, absent from the station base.
        late, = sorted(set(tree.banks()) - set(base.banks()))
        self.assertNotIn(late, base.nodes)
        self.assertEqual(_strings(tree.nodes[late]["qcom,pmic-id"]), ["b"])
        self.assertEqual([c.rpartition("/")[2] for c in tree.children(late)], ["ldo7", "ldo9"])
        self.assertEqual(providers[("b", "ldo7")], [late + "/ldo7"])
        self.assertEqual(providers[("b", "ldo9")], [late + "/ldo9"])
        self.assertNotIn(("b", "ldo7"), base.providers())
        self.assertNotIn(("b", "ldo9"), base.providers())
        # Every late-bank parent supply resolves by phandle to an existing station regulators-0 node.
        supplies = {n: tree.supply(late, n) for n in tree.nodes[late] if n.endswith("-supply")}
        self.assertEqual(supplies, {"vdd-l6-l9-l10-supply": shared["smps12"]})
        for target in supplies.values():
            self.assertIn(target, base.nodes)
        phy, host = "/soc@0/phy@1d87000", "/soc@0/ufshc@1d84000"
        self.assertEqual(tree.supply(phy, "vdda-pll-supply"), shared["ldo6"])
        self.assertTrue(tree.supply(phy, "vdda-phy-supply").startswith(rsc + "/regulators-0/"))
        self.assertEqual({n: tree.supply(host, n) for n in ("vcc-supply", "vccq-supply", "vdd-hba-supply")},
                         {"vcc-supply": late + "/ldo7", "vccq-supply": late + "/ldo9", "vdd-hba-supply": late + "/ldo9"})
        # Shared station nodes are untouched, and their consumers only grow by the two UFS-side references.
        for path in base.nodes:
            if path.startswith(rsc + "/regulators-0"):
                self.assertEqual(tree.nodes[path], base.nodes[path], path)
        self.assertEqual(sorted(set(tree.consumers(shared["smps12"])) - set(base.consumers(shared["smps12"]))),
                         [late + ":vdd-l6-l9-l10-supply"])
        self.assertTrue(set(base.consumers(shared["smps12"])) <= set(tree.consumers(shared["smps12"])))
        self.assertEqual(sorted(set(tree.consumers(shared["ldo6"])) - set(base.consumers(shared["ldo6"]))),
                         [phy + ":vdda-pll-supply"])
        self.assertTrue(set(base.consumers(shared["ldo6"])) <= set(tree.consumers(shared["ldo6"])))
        return applied

    @unittest.skipUnless(STATION_KERNEL.is_dir(), "clean station source required")
    def test_fresh_overlay_composition(self):
        with tempfile.TemporaryDirectory() as tmp:
            upstream_overlay.build(Path(tmp) / "out", STATION_DTB, station_kernel=STATION_KERNEL)
            self.check((Path(tmp) / "out/upstream.dtbo").read_bytes())

    @unittest.skipUnless((BASE1_UFS / "module/g0q_ml030.ko").is_file(), "private base-v1 build required")
    def test_built_module_overlay_composition(self):
        import hashlib
        dtbo = (BASE1_UFS / "overlay/upstream.dtbo").read_bytes()
        module = (BASE1_UFS / "module/g0q_ml030.ko").read_bytes()
        self.assertEqual(hashlib.sha256(dtbo).hexdigest(), BASE1_DTBO_SHA256)
        self.assertEqual(hashlib.sha256(module).hexdigest(), BASE1_MODULE_SHA256)
        self.assertEqual(module.count(dtbo), 1)
        applied = self.check(dtbo)
        self.assertEqual(hashlib.sha256(applied).hexdigest(), BASE1_APPLIED_SHA256)

    def test_second_s12b_provider_is_detected_independently(self):
        # Negative: a late bank re-declaring S12B (the pre-fix four-rail bank) is caught by this census.
        source = (BASE1_UFS / "overlay/upstream.dts")
        if not source.is_file():
            self.skipTest("private base-v1 overlay source required")
        text = source.read_text()
        self.assertIn("ldo7 {", text)
        bad = text.replace("ldo7 {", "smps12 {\n\t\t\t\t\tregulator-name = \"dup_s12b\";\n\t\t\t\t};\n\t\t\t\tldo7 {", 1)
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "bad.dts").write_text(bad)
            subprocess.run(["dtc", "-q", "-@", "-I", "dts", "-O", "dtb", "-o", Path(tmp, "bad.dtbo"), Path(tmp, "bad.dts")],
                           check=True, capture_output=True)
            with self.assertRaises(AssertionError) as caught:
                self.check(Path(tmp, "bad.dtbo").read_bytes())
        # Exactly the duplicate-provider assertion, naming both S12B voters.
        message = str(caught.exception)
        self.assertTrue(message.splitlines()[0].endswith("!= {}"), message)
        for part in ("('b', 'smps12')", "'/soc@0/rsc@17a00000/regulators-0/smps12'",
                     "'/soc@0/rsc@17a00000/regulators-9/smps12'"):
            self.assertIn(part, message)
