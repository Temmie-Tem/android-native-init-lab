"""Run the S4 negative cases against a new sparse, disposable two-LU model."""
import json
import os
from pathlib import Path
import re
import runpy
import sys
import tempfile

M, V, D = [Path(os.environ[k]) for k in ('M','V','D')]
disk = M.with_name(M.name+'-diskroot')/'workspace/private'
here = V/'diskroot'
sys.path.insert(0,str(here))
import virtual
sys.modules.pop("build",None)
import s1
import slot_driver
import slot_read
import service_vm

root = disk/'diskroot4'
w = D/'s22'
slot_driver.ROOT = service_vm.ROOT = root
s1.BOARD = disk/'diskroot/board-final'
virtual.model.HOME = disk/'l2'
virtual.model.vm.QEMU = M/'workspace/private/tools/qemu-arm64-10.2.1/root'
# Use the existing QEMU command, disk extent comparisons and command accounting.
source = (here/'virtual.py').read_text().replace('vm7.lock','vm3.lock').replace('VM7_LOCK','VM3_LOCK')
os.environ['VM3_LOCK'] = '/tmp/claude-1000/s/771088834033/scratchpad/vm3.lock'
namespace = dict(virtual.__dict__)
exec(compile(source,str(here/'virtual.py'),'exec'),namespace)
namespace['WORK'] = w
profile = 's4-short'
with tempfile.TemporaryDirectory(dir=w) as scratch:
    top = Path(scratch)
    s1.WORK = top/'diskroot'
    out = top/'diskroot4'
    out.mkdir()
    base,pins = virtual.fixture(out)
    facts = json.loads((root/'post.json').read_text())['census']
    facts.update(map_sha256='0'*64,lib_inode=int.from_bytes(pins['dir'],'little'))
    (out/'fixture.json').write_text(json.dumps(facts))
    (out/'nonce').write_bytes(pins['nonce'])
    sys.argv = [str(here/'pair_fixture.py'),str(out),profile]
    runpy.run_path(sys.argv[0],run_name='__main__')
    blobs = {'init':(out/'write').read_bytes(),'inventory':(root/'inventory').read_bytes(),
             'sd_mod.ko':(w/'storage/sd/sd_mod.ko').read_bytes(),'wifi.key':bytes(32),
             'g0q_ml030.ko':(w/'storage/pci/g0q_ml030.ko').read_bytes(),
             'l2.gpt':pins['pair'],'l2.uuid':pins['uuid'],'nonce':pins['nonce']}
    blobs.update(service_vm.overlay('wrong'))
    for mode in ['wrong','bad-inventory','bad-nonce']:
        data = dict(blobs)
        if mode=='bad-inventory':
            data['inventory'] = bytes(len(data['inventory']))
        if mode=='bad-nonce':
            data['nonce'] = os.urandom(64)
        _,log,trace = namespace['boot'](out,mode,base,{},'s2','R',fixture_blobs=data,timeout=130)
        for suffix in ('.log','.trace'):
            (out/(mode+suffix)).rename(w/'storage'/(mode+suffix))
        if mode=='bad-nonce':
            s1.require('ufs_exec_' not in trace and 'blk_co_pwritev' not in trace,'nonce reached media')
        else:
            s1.require(virtual.verify_trace(trace,False)==(0,0,0),'unexpected media activity')
        result = slot_read.record(log,bytes(32),re.search('VM id=(.*)',log)[1],facts,pins['nonce'],profile,vm=True)
        print(mode,result)
        s1.require(result['errno']!=0,'expected refusal')
