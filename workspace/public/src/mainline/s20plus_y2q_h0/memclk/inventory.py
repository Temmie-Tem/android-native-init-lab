"""Print the GCC gates in this build and static references in each final tree.

Arguments are the 6.18 source root, downstream gcc-kona.c, and six output DTBs.
No live device access. Deliberately do not emit node paths or register values.
"""
from collections import defaultdict
from pathlib import Path
import re
import subprocess as sp
import sys


def readers(path, ids):
    raw = sp.check_output(["dtc", "-q", "-q", "-q", "-I", "dtb", "-O", "dts", path], text=True)
    nodes, stack, ph = [], [], {}
    for line in raw.splitlines():
        if line.endswith(" {"):
            parent = stack[-1] if stack else None
            node = dict(parent=parent)
            nodes.append(node)
            stack.append(node)
        elif line.strip() == "};":
            stack.pop()
        elif " = " in line:
            key, val = line.strip().rstrip(";").split(" = ", 1)
            node = stack[-1]
            node[key] = val
            if key == "phandle":
                ph[int(val.strip("<>"), 0)] = node
    gcc, = [n for n in nodes if n.get("compatible") == '"qcom,gcc-sm8250"']
    found = defaultdict(set)
    for n in nodes:
        if "clocks" not in n or not n["clocks"].startswith("<"):
            continue
        ancestor = n
        while ancestor and ancestor.get("status", '"okay"') in ('"okay"', '"ok"'):
            ancestor = ancestor["parent"]
        if ancestor:
            continue
        words = iter(int(x, 0) for x in n["clocks"].strip("<>").split())
        for handle in words:
            if not handle:
                continue
            provider = ph[handle]
            count = int(provider["#clock-cells"].strip("<>"), 0)
            values = [next(words) for _ in range(count)]
            if provider is gcc:
                compat = n.get("compatible", '"child"').split('"')[1].split(",")[-1]
                assert re.fullmatch(r"[a-zA-Z0-9_.+-]+", compat)
                found[ids[values[0]]].add(compat)
    return found


def blocks(src):
    return {m[1]:m[0] for m in re.finditer(
        r"^static struct (?:clk_branch|clk_alpha_pll) (\w+) = \{.*?^\};", src, re.M | re.S)}


def bit(block):
    reg = re.search(r"\.enable_reg\s*=\s*(\w+)", block)
    mask = re.search(r"\.enable_mask\s*=\s*BIT\((\d+)\)", block)
    if reg and mask:
        return int(reg[1], 0), int(mask[1])


def rank(name, desc):
    if "CLK_IS_CRITICAL" in desc:
        return "held"
    if name.startswith(("gpll", "gcc_ddrss_", "gcc_gpu_memnoc_", "gcc_gpu_snoc_", "gcc_cpuss_")):
        return "1"
    if name.endswith("_xo_clk") or name == "gcc_npu_cfg_ahb_clk":
        return "2"
    if any(s in name for s in ["gpll", "axi", "tbu", "dvm", "noc", "bwmon"]):
        return "3"
    return "4"


def table(linux, downstream, *trees):
    assert len(trees) == 6
    src = (linux/"drivers/clk/qcom/gcc-sm8250.c").read_text()
    header = (linux/"include/dt-bindings/clock/qcom,gcc-sm8250.h").read_text().split("/* GCC resets")[0]
    slots = dict(re.findall(r"\[(\w+)\]\s*=\s*&(\w+)\.clkr,", src))
    slots.update({k:k.lower() for k in re.findall(r"qcom_branch_set_clk_en.*? /\* (\w+) \*/", src)})
    ids = {int(i):slots[k] for k,i in re.findall(r"^#define\s+(\w+)\s+(\d+)\s*$", header, re.M) if k in slots}
    users = [readers(t, ids) for t in trees]
    assert all(u == users[0] for u in users)
    native, vendor = blocks(src), blocks(downstream.read_text())
    assert len(native) == 142 and set(native) <= set(ids.values())
    peers = defaultdict(list)
    rows = []
    for name, desc in native.items():
        assert bit(desc) and f'"{name}"' in desc
        peers[bit(desc)].append(name)
        same = vendor.get(name)
        match = "-" if not same else "equal" if bit(desc) == bit(same) else "other"
        if same and "CLK_IS_CRITICAL" in same:
            match += "+critical"
        line = src[:src.index(desc)].count("\n")+1
        rows.append((rank(name, desc), name, str(line), match, ",".join(sorted(users[0][name])) or "-"))
    print("rank","name","line","kona_enable_bit","enabled_DT_references",sep="\t")
    for row in sorted(rows):
        print(*row, sep="\t")
    for group in peers.values():
        if len(group) > 1:
            print("shared bit", *group, file=sys.stderr)


if __name__ == "__main__":
    assert __debug__
    table(*map(Path, sys.argv[1:]))
