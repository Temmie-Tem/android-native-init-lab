"""Compare local 7.2.11 SM8250 G3/B tables with the actual IYC2 writes.
Run with the pristine Linux and vendor source roots. No generated data needed.
"""
from pathlib import Path
import re
import sys
from u4 import initial_table

root,vendor=map(Path,sys.argv[1:])
q=root/'drivers/phy/qualcomm'
source=(q/'phy-qcom-qmp-ufs.c').read_text()
cfg=source.split('static const struct qmp_phy_cfg sm8250_ufsphy_cfg = {')[1].split('\n};')[0]
assert '.max_supported_gear' in cfg and cfg.count('.max_gear')==1
assert re.search(r'\.max_gear\s*=\s*UFS_HS_G4',cfg)
assert 'max_gear < floor_max_gear' in source
assert re.search(r'\.offsets\s*=\s*&qmp_ufs_offsets,',cfg)
offsets=source.split(' qmp_ufs_offsets = {')[1].split('\n};')[0]
macros={}
for h in q.glob('*.h'):
    for name,value in re.findall(r'^#define\s+((?:QSERDES|QPHY)_V4_\w+)\s+(0x\w+)',h.read_text(),re.M):
        assert macros.setdefault(name,int(value,16))==int(value,16)
upstream={}
for field,table in [('serdes','serdes'),('tx','tx'),('rx','rx'),('tx2','tx'),('rx2','rx'),
                    ('pcs','pcs'),('serdes','hs_b_serdes')]:
    assert 'sm8150_ufsphy_'+table+',' in cfg
    base=int(re.search(r'\.'+field+r'\s*=\s*(0x\w+|0)',offsets)[1],16)
    init=source.split(' sm8150_ufsphy_'+table+'[] = {')[1].split('\n};')[0]
    rows=re.findall(r'QMP_PHY_INIT_CFG\((\w+),\s*(0x\w+)\)',init)
    assert rows and len(rows)==init.count('QMP_PHY_INIT')
    for name,value in rows:
        upstream[base+macros[name]]=int(value,16)
stock={int(a,16):int(v,16) for a,v in re.findall(r'{ (0x\w+), (0x\w+) }',initial_table(vendor))}
common=stock.keys() & upstream.keys()
diff={a for a in common if stock[a]!=upstream[a]}
print('same',len(common)-len(diff),'different',len(diff),
      'stock only',len(stock.keys()-common),'upstream only',len(upstream.keys()-common))
for a in sorted((stock.keys() | upstream.keys()) - (common-diff)):
    print(f'+{a:03x}',f'{upstream[a]:02x}' if a in upstream else '--',
          f'{stock[a]:02x}' if a in stock else '--')
