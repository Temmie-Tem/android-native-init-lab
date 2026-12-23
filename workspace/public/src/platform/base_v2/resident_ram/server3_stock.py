"""Render stock-only FYG8 peak requests and the single private period word."""
from pathlib import Path
import hashlib
import re
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[3]/'mainline/s22plus_canary_h0'))
from prepare import nodes, require


def cells(value):
    return [v for v, in struct.iter_unpack('>I', value)]


def render(live, vendor, board, output):
    scratch=Path(__file__).resolve().parents[5]/'private/scratch'
    require(output.resolve() in {scratch/name/'stock.h' for name in ('server3','server4')},
            'private header required')
    lines = []
    require(hashlib.sha256(live.read_bytes()).hexdigest() ==
            '75593f93beef0fe659d595bc1eb23e515bcea8023b38256e808e5528bf891560', 'FYG8 FDT')
    require(hashlib.sha256(board.read_bytes()).hexdigest() ==
            '72dd97150211a4bd2f7fedeba2513d77630c987136c751745429000a0aba818e', 'server2 B')
    stock, tree = nodes(live), nodes(board)
    require(tree['/']['compatible'] == b'samsung,g0q\0qcom,sm8450\0', 'wrong target')
    for kind, width, rates in [('llcc',16,[300,466,600,806,933,1066]),
                               ('ddr',4,[547,768,1555,1708,2092,2736,3196])]:
        dcvs = stock['/soc/qcom,dcvs/'+kind]
        table = stock['/soc/'+kind+'-freq-table']
        require(dcvs['qcom,freq-tbl']==table['phandle'] and cells(dcvs['qcom,bus-width'])==[width]
                and cells(table['qcom,freq-tbl'])==[r*1000 for r in rates], 'stock table changed')
        # dcvs_icc.c uses kHz times width for its peak argument, no channel factor.
        for level, mhz in [('MEDIUM',rates[2]),('MAX',rates[-1])]:
            lines.append(f'#define S3_{kind.upper()}_{level} {mhz*1000*width}U')
    debug, = [v for v in stock.values() if 'qcom,mccc' in v]
    syscon, = [v for v in stock.values() if v.get('phandle')==debug['qcom,mccc']]
    require(debug['compatible']==b'qcom,waipio-debugcc\0' and debug['status']==b'okay\0'
            and syscon['compatible']==b'syscon\0' and set(syscon)=={'compatible','reg','phandle'}
            and hashlib.sha256(syscon['reg']).hexdigest() ==
            '5a1f5d953f2807832b2e1a54104f8bedbcd88bf8dddab84acd331d3e847e0c99','MCCC syscon')
    base, size = cells(syscon['reg'])
    dtsi = (vendor.parent/'qcom/proprietary/devicetree/qcom/waipio-clock.dtsi').read_text()
    pair = re.search(r'clock_mccc: syscon@\w+\s*\{[^}]+reg = <(\w+) (\w+)>;',dtsi)
    debugcc = (vendor/'drivers/clk/qcom/debugcc-waipio.c').read_text()
    off, = re.findall(r'mc_cc_debug_mux = \{\s*\.period_offset = (\w+),',debugcc)
    offset = int(off,0)
    require(pair and [int(v,0) for v in pair.groups()]==[base,size] and offset==80 and
            size==offset+4 and base%4==0 and 'qcom,mccc = <&clock_mccc>;' in dtsi,'period layout')
    for name, node in tree.items():
        if name.count('/')!=2 or not name.startswith(('/soc@0/', '/reserved-memory/')):
            continue
        for start, length in struct.iter_unpack('>QQ',node.get('reg',b'')):
            require(start+length<=base+offset or start>=base+size,'MCCC collision')
    lines.append(f'#define S3_PERIOD_WORD {base+offset:#x}ULL')
    output.write_text('\n'.join(lines)+'\n')


if __name__=='__main__':
    render(*map(Path,sys.argv[1:]))
