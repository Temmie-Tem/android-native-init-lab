"""Apply one host-side overlay to the armed board. Keep all FDT bytes private."""
import hashlib
from pathlib import Path
import struct
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / 'mainline/s22plus_canary_h0'))
from prepare import nodes


def require(condition, why):
    if not condition:
        raise ValueError(why)


def cells(data):
    return struct.unpack(f'>{len(data) // 4}I', data)


def symbol(tree, key):
    return tree['/__symbols__'][key][:-1].decode()


def reservations(path):
    data = path.read_bytes()
    pos, = struct.unpack_from('>I', data, 16)
    start = pos
    while struct.unpack_from('>QQ', data, pos) != (0, 0):
        pos += 16
    return data[start:pos]


def resources(stock, domain, version):
    p, = [p for p in stock if p.startswith('/soc/qcom,bwmon-' + domain + '@')]
    mon = stock[p]
    target = stock['/soc/qcom,dcvs/' + domain]
    table = stock['/soc/' + domain + '-freq-table']
    require(mon['compatible'] == f'qcom,bwmon{version}\0'.encode()
            and cells(mon['qcom,count-unit']) == (65536,)
            and cells(mon['qcom,hw-timer-hz']) == (19200000,)
            and mon['qcom,target-dev'] == target['phandle']
            and target['qcom,freq-tbl'] == table['phandle'], 'stock monitor mismatch')
    width, = cells(target['qcom,bus-width'])
    rates = cells(table['qcom,freq-tbl'])
    peaks = [khz * width * 1000 // (1 << 20) * 1000 for khz in rates]
    require(len(peaks) == (6 if version == 4 else 7)
            and peaks == sorted(set(peaks))
            and peaks[-1] <= max(rates) * width, 'stock OPP range')
    # v4 global IRQ fields are inside the first window in the unified layout.
    base, size, *tail = cells(mon['reg'])
    if version == 4:
        require(tail == [base - 256, 512] and size == 768, 'v4 layout')
    else:
        require(not tail and size == 4096, 'v5 layout')
    return (0, base, 0, size), mon['interrupts'], peaks


def validate(before, after, expected):
    gic = after[symbol(after, 'intc')]
    require(after['/']['interrupt-parent'] == gic['phandle']
            and 'interrupt-parent' not in after[symbol(after, 'soc')]
            and cells(gic['#interrupt-cells']) == (3,), 'interrupt routing')
    for p, props in before.items():
        if p == '/__symbols__':
            require(props.items() <= after[p].items(), 'symbol changed')
        else:
            require(props == after[p], 'existing node changed')
    added = set()
    for kind, (reg, irq, peaks) in expected.items():
        cpu = kind == 'cpu'
        provider, src, dst = ('gem_noc', 2, 12) if cpu else ('mc_virt', 0, 1)
        ph, = cells(before[symbol(before, provider)]['phandle'])
        p = symbol(before, 'soc') + f'/pmu@{reg[1]:x}'
        tab = p + '/opp-table'
        added.update((p, tab))
        props = after[p]
        fallback = 'sdm845-bwmon' if cpu else 'sc7280-llcc-bwmon'
        require(props['compatible'] == f'qcom,sm8450-{kind}-bwmon\0qcom,{fallback}\0'.encode()
                and 'interrupt-parent' not in props and 'status' not in props
                and cells(props['reg']) == reg and props['interrupts'] == irq
                and cells(props['interconnects']) == (ph, src, 3, ph, dst, 3)
                and props['operating-points-v2'] == after[tab]['phandle']
                and after[tab]['compatible'] == b'operating-points-v2\0', 'monitor binding')
        for i, peak in enumerate(peaks):
            child = f'{tab}/opp-{i}'
            added.add(child)
            require(after[child] == {'opp-peak-kBps': struct.pack('>I', peak)}, 'OPP mismatch')
    require(set(after) - set(before) == added, 'unexpected DT delta')


def build(kernel, base, live, out):
    for path, sha in [(base, '2c9f4152421d4dd3be316aa7224b8daa85d1bfdb5ac5ea1b3059171b618e7e19'), (live, '75593f93beef0fe659d595bc1eb23e515bcea8023b38256e808e5528bf891560')]:
        require(hashlib.sha256(path.read_bytes()).hexdigest() == sha, 'unexpected board input')
    before, stock = nodes(base), nodes(live)
    expected = {'cpu': resources(stock, 'llcc', 4), 'llcc': resources(stock, 'ddr', 5)}
    source = (HERE / 'g0q-bwmon.dtso').read_text()
    for kind, (reg, _, _) in expected.items():
        source = source.replace(kind.upper() + '_UNIT', f'{reg[1]:x}')
        source = source.replace(kind.upper() + '_REG', ' '.join(map(str, reg)))
    dtbo = out / 'bwmon.dtbo'
    merged = out / 'g0q-bwmon.dtb'
    cpp = subprocess.run(['cpp', '-P', '-nostdinc', '-undef', '-D__DTS__', '-I',
                          kernel / 'include', '-x', 'assembler-with-cpp', '-'],
                         input=source.encode(), capture_output=True, check=True)
    subprocess.run(['dtc', '-@', '-I', 'dts', '-O', 'dtb', '-o', dtbo],
                   input=cpp.stdout, capture_output=True, check=True)
    subprocess.run(['fdtoverlay', '-i', base, '-o', merged, dtbo], capture_output=True, check=True)
    require(reservations(base) == reservations(merged), 'reservation map changed')
    validate(before, nodes(merged), expected)
    print('DT checked against stock: 6 LLCC and 7 DDR peaks, existing properties preserved')


if __name__ == '__main__':
    build(*map(Path, sys.argv[1:]))
