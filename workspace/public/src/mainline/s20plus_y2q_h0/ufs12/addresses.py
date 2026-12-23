"""Build-time address audit. Reject physical addresses the DT does not own.

Every literal passed to an ioremap-style call must lie wholly inside a `reg`
range of a node under the SoC bus. Offsets read through a literal mapping must
fit its size. Non-literal addresses must be on a short, justified allowlist.
Usage: addresses.py TREE BOARD.dtb
"""
from pathlib import Path
import re
import subprocess as sp
import sys

SCAN = ('init/*.h', 'init/*.inc', 'init/y2q-*.c', 'init/base.c', 'drivers/ufs/**/*.[ch]', 'drivers/phy/qualcomm/phy-qcom-qmp-ufs.c',
        'drivers/clk/qcom/*sm8250.c', 'drivers/clk/qcom/reset.c', 'drivers/pinctrl/qcom/pinctrl-msm.c',
        'drivers/soc/qcom/rpmh*.[ch]', 'drivers/regulator/qcom-rpmh-regulator.c',
        'drivers/power/reset/qcom-pon.c', 'drivers/power/reset/y2q-*', 'drivers/iommu/arm/arm-smmu/*.inc',
        'drivers/iommu/arm/arm-smmu/arm-smmu.c', 'drivers/pci/controller/dwc/station.inc',
        'kernel/reboot.c', 'drivers/scsi/sd.c', 'drivers/scsi/scsi_sysfs.c', 'block/blk-core.c', 'block/ioctl.c')
CALL = re.compile(r'\b(?:devm_)?ioremap(?!_resource)\w*\s*\(|\bmemremap\s*\(|\bphys_to_virt\s*\(|\b__va\s*\(')
# (file suffix, first-argument expression): why a computed address is acceptable.
DYNAMIC = {
    ('init/pon-board.h', 'channel'): 'obsrvr window checked by y2q_pon_region() against DT',
    ('init/y2q-progress.c', 'LOG_BASE'): 'Samsung sec_log ring, not in DT; used by earlier healthy runs; runtime nomap check',
    ('init/y2q-progress.c', 'LOG_BASE + HEADER_SIZE + start'): 'inside the same sec_log window',
    ('init/heap.h', 'r->base'): 'DT reserved-memory lookup, size and base checked at runtime',
}
# Mapped bases whose size is fixed by an earlier DT resource check.
BASES = {('init/y2q-read.c', 'b'): 0x3000}


def dt_ranges(dtb):
    """(path, start, size, status) for every node whose parent uses 2+2 cells."""
    text = sp.check_output(['dtc', '-I', 'dtb', '-O', 'dts', '-q', str(dtb)], text=True,
                           stderr=sp.DEVNULL)
    stack, rows = [], []
    for line in text.splitlines():
        s = line.strip()
        if s.endswith('{'):
            name = s[:-1].strip()
            stack.append(dict(name=name, props={}))
        elif s == '};':
            node = stack.pop()
            parent = stack[-1] if stack else None
            reg = node['props'].get('reg')
            cells = (parent['props'].get('#address-cells'), parent['props'].get('#size-cells')) if parent else None
            if reg and cells == ([2], [2]) and len(reg) % 4 == 0:
                path = '/'.join(n['name'] for n in stack[1:] + [node])
                for i in range(0, len(reg), 4):
                    rows.append(('/' + path, reg[i] << 32 | reg[i + 1], reg[i + 2] << 32 | reg[i + 3],
                                 node['props'].get('status')))
        elif s.endswith(';') and stack:
            m = re.match(r'([#\w,.+-]+)\s*=\s*(.*);$', s)
            if m:
                key, val = m.groups()
                nums = re.findall(r'0x[0-9a-f]+|\b\d+\b', val) if val.startswith('<') else val
                stack[-1]['props'][key] = [int(x, 0) for x in nums] if isinstance(nums, list) else nums
    return rows


def split_args(text, i):
    """Return top-level arguments of the call whose '(' precedes index i."""
    depth, args, cur = 1, [], ''
    while depth:
        ch = text[i]
        depth += ch == '('
        depth -= ch == ')'
        if depth and not (ch == ',' and depth == 1):
            cur += ch
        elif ch == ',' and depth == 1:
            args.append(cur.strip()); cur = ''
        i += 1
    args.append(cur.strip())
    return args


def num(x):
    return int(x.rstrip('uUlL'), 0) if re.fullmatch(r'(0x[0-9a-fA-F]+|\d+)[uUlL]*', x) else None


def check(src, dtb, quiet=False):
    src = Path(src)
    rows = dt_ranges(dtb)
    assert rows, 'no DT ranges'
    files = sorted({f for pat in SCAN for f in src.glob(pat) if f.is_file() and f.suffix in ('.c', '.h', '.inc')})
    problems, ok, dyn = [], [], []
    for f in files:
        rel = str(f.relative_to(src))
        text = f.read_text()
        sizes = {}
        for m in CALL.finditer(text):
            args = split_args(text, m.end())
            line = text.count('\n', 0, m.start()) + 1
            name = text[m.start():m.end()].rstrip('( ').strip()
            addr = num(args[0])
            if addr is None:
                if any(rel.endswith(k[0]) and args[0] == k[1] for k in DYNAMIC):
                    dyn.append(f'{rel}:{line}: {name}({args[0]}) allowlisted')
                    continue
                problems.append(f'{rel}:{line}: {name}({args[0]}) is not a literal and not allowlisted')
                continue
            size = num(args[1]) if len(args) > 1 else None
            if size is None:
                problems.append(f'{rel}:{line}: {name}({args[0]}) has no literal size'); continue
            hit = [r for r in rows if r[1] <= addr and addr + size <= r[1] + r[2]]
            if not hit:
                problems.append(f'{rel}:{line}: {name}({hex(addr)},{hex(size)}) is outside every DT reg range')
            elif hit[0][3] not in (None, '"okay"', '"ok"'):
                problems.append(f'{rel}:{line}: {hex(addr)} belongs to disabled node {hit[0][0]}')
            else:
                ok.append(f'{rel}:{line}: {hex(addr)}+{hex(size)} in {hit[0][0]}')
            var = re.search(r'(\w+)\s*=\s*[^=;]*$', text[max(0, m.start() - 80):m.start()])
            if var:
                sizes[var.group(1)] = size
        for (suffix, var), size in BASES.items():
            if rel == suffix:
                sizes[var] = size
        for var, size in sizes.items():
            for m in re.finditer(r'\b(?:read|write)[bwlq](?:_relaxed)?\s*\((?:[^;]*?,\s*)?' + re.escape(var) + r'\s*\+\s*(0x[0-9a-fA-F]+|\d+)\b', text):
                off = int(m.group(1), 0)
                if off + 4 > size:
                    problems.append(f'{rel}: {var}+{hex(off)} exceeds mapped size {hex(size)}')
    if not quiet:
        print('\n'.join(ok + dyn))
        print(f'{len(ok)} literal mappings inside DT ranges, {len(dyn)} allowlisted, {len(files)} files scanned')
    assert not problems, 'ADDRESS CHECK FAILED\n' + '\n'.join(problems)
    return ok


if __name__ == '__main__':
    check(sys.argv[1], sys.argv[2])
