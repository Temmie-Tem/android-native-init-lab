"""Check power, reset, clocks, SIDs and status on all retained composed DTBs."""
from pathlib import Path
import hashlib
import json
import re
import subprocess as sp
import sys
import tarfile

here = Path(__file__).resolve().parent
d = Path(sys.argv[1]).resolve(strict=True)
assert __debug__ and d.parent==here.parents[4]/'private/analysis' and d.name in ('s20-u1','s20-u2','s20-u3','s20-u4','s20-u5','s20-u6','s20-u7c','s20-u7w','s20-u6b','s20-u7bc','s20-u7bw','s20-u6c','s20-u7cc','s20-u7cw','s20-u8','s20-u9','s20-c1')
expected = {
    's20-u8':'c1b5e0de5446dbf1d10ee76b8fb7cc2df577d075950a6a45d6a319c60525c564',
    's20-u1':'6e60ef866ea81774ee16bf6bde0ee9c36c444c4a9c976dfa8c34fd06f9b50b4a',
    's20-u4':'49586a661d1f1463f8bd035e7424c89e6a80422ec5fd65d37d65d733298ea750',
    's20-u2':'bc8e0bbe0be2974b1bd55cb4ccf29434452f97cb4dab71046be316eeb988623a',
}
sha=lambda b:hashlib.sha256(b).hexdigest()
source=(d/'candidate/board.dtb').read_bytes()
assert sha(source)==expected[{'s20-u9':'s20-u8','s20-u3':'s20-u2','s20-u5':'s20-u4','s20-u6':'s20-u4','s20-u7c':'s20-u4','s20-u7w':'s20-u4','s20-u6b':'s20-u4','s20-u7bc':'s20-u4','s20-u7bw':'s20-u4','s20-u6c':'s20-u4','s20-u7cc':'s20-u4','s20-u7cw':'s20-u4','s20-c1':'s20-u4'}.get(d.name,d.name)]
status = 'disabled' if d.name=='s20-u1' else 'okay'


def sections(b):
    text=sp.check_output(['dtc','-q','-I','dtb','-O','dts','-'],input=b).decode()
    def one(name):
        rows=list(re.finditer(r'^(\t+)'+name+r' \{$',text,re.M))
        assert len(rows)==1,name
        x=rows[0]
        return text[x.start():text.index('\n'+x[1]+'};',x.start())]
    host,phy,hold,rails,parent = map(one,['ufshc@1d84000','phy@1d87000','ufs-hold',
                                        'regulators-0','regulators-2'])
    assert all('status = "'+status+'";' in s for s in (host,phy))
    assert 'reset-gpios' not in host and 'resets = <0x30 0x21>;' in host
    assert 'iommus = <0x31 0xe0 0x00 0x31 0x4e0 0x00>;' in host
    assert 'lanes-per-direction = <0x02>;' in host
    if d.name in ('s20-u8','s20-u9'):
        assert 'limit-gear-rate = "rate-b";' in host and 'limit-hs-gear = <0x03>;' in host
    else:
        assert ('limit-gear-rate = "rate-a";' in host)==(status=='okay')
    return host,phy,hold,rails,parent


ref=sections(source)
receipts={}
def check(name,blob):
    assert name not in receipts and sections(blob)==ref,name
    receipts[name]=sha(blob)


archive = d/'trees.tar.gz'
if archive.exists():
    with tarfile.open(archive) as f:
        for item in f:
            if item.name.endswith('/output.dtb'):
                assert item.isfile() and item.size<2**20
                check(item.name,f.extractfile(item).read())
else:
    for path in sorted(d.glob('boards-*/*/output.dtb')):
        check(str(path.relative_to(d)),path.read_bytes())
for i in range(5):
    folder='boards-'+str(i)
    for row in json.loads((d/folder/'cases.json').read_text()):
        key=folder+'/'+row['case']+'/output.dtb'
        assert (key in receipts)==row['unflatten_returned'],key
assert len(receipts)==(22 if d.name in ('s20-u3','s20-u4','s20-u5','s20-u6','s20-u7c','s20-u7w','s20-u6b','s20-u7bc','s20-u7bw','s20-u6c','s20-u7cc','s20-u7cw','s20-u8','s20-u9','s20-c1') else 394)
(d/'trees.json').write_text(json.dumps(receipts,indent=2,sort_keys=True)+'\n')
print('DT validation',len(receipts))
