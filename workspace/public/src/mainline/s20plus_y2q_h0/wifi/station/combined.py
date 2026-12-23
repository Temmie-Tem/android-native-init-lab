"""Exercise the real USB SSH client, broker, firmware, passive scan and off together."""
from pathlib import Path
import os,sys,subprocess as sp,time,json
from test_usb import run,exercise,vm
os.umask(0o077)
d,j=(Path(x).resolve() for x in sys.argv[1:])
o=d/'usb-combined'
o.mkdir()
env=dict(os.environ,WIFI_H0_SIGNAL='pin',WIFI_H0_CAUSE='level')
cmd=['timeout','-k','2','140',d/'endpoint/peer','ep','good',j/'bcmdhd_sta.bin_b1',d/'endpoint/frame',j/'bcmdhd_clm.blob']
q=vm.usb.vm.qemu()
q[q.index('-machine')+1]+=',memory-backend=mem'
dev={'driver':'vfio-user-pci','socket':{'path':'ep','type':'unix'},'bus':'rp','addr':'0'}
q+=['-object','memory-backend-memfd,id=mem,size=2048M,share=on',
    '-device','pcie-root-port,id=rp,bus=pcie.0,addr=1,chassis=1','-device',json.dumps(dev)]
vm.usb.vm.qemu=lambda:q
with (o/'endpoint.log').open('wb') as log:
    ep=sp.Popen(cmd,cwd=o,env=env,stdout=log,stderr=sp.STDOUT)
    try:
        for i in range(100):
            if (o/'ep').exists():break
            if ep.poll()!=None:raise RuntimeError('peer start')
            time.sleep(.02)
        run(d,'combined')
    finally:
        try:ep.wait(timeout=2)
        except sp.TimeoutExpired:
            ep.terminate()
            ep.wait(timeout=5)
        (o/'ep').unlink(missing_ok=True)
raw=(o/'console.log').read_bytes()
assert raw.index(b'stage=ARMED')<raw.index(b'H0_CHANNEL 7')<raw.index(b'Y2Q model_dma=1')
assert b'Y2Q master=0 pending=0 irq_off=1 retained=1' in raw
