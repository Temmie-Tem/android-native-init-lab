"""Check the offline station logs. Never echo endpoint, kernel or SSH text."""
import json,re,sys
from pathlib import Path

cases='good late rings teartx tearrx bad lost zero notready attachonly negative negative-clean testlease'.split()
def verify(d):
    facts={}
    def safe(log):
        text=log.read_bytes().replace(b'\r',b'')
        assert not any(s in text for s in (b'WARNING:',b'Kernel panic',b'Oops:',b'BUG:',b'UNEXPECTED',b'H0_ERROR'))
        return text
    for name in cases:
        o=d/('test-'+name)
        raw=safe(o/'console')
        peer=(o/'endpoint.log').read_bytes()
        assert b'MODEL_DONE' in raw and b'Power down' in raw
        assert b'image=1 params=1 vector=1 footer=1 seed=1' in peer
        assert b'rejected' in raw
        if name in ('bad','teartx','tearrx','lost','zero','notready'):
            assert b'held=1' in raw and b'attach failed code=13' in raw
            assert b'first_control=1' not in raw and b'master=0' not in raw
            if name in ('bad','teartx','tearrx'):
                ring=('bad','teartx','tearrx').index(name)
                assert f'ring={ring} bad_xor=1 epoch_mismatch=0 consumed=0'.encode() in raw
            if name=='zero':
                assert b'events=8 replies=0' in raw and b'commands=0' in peer
            if name=='lost':
                assert b'commands=1' in peer and b'deliveries=0' in peer and b'irq_count=0' in raw
            if name=='notready':assert b'setup_error=-19' in raw and b'commands=0' in peer
            facts[name]='held'
            continue
        for line in (b'flow=40 submit=43 complete=5',b'raw_rx=511 stride=4 hostready=1 xor=1',
                     b'Y2Q local_address=1',b'irq=INTx pin=1',b'clm=accepted clmver=1 country=KR revision=0',
                     b'first_control=1 ack=1',b'attach ok code=0',b'registered=1',b'scan_ver status=0 len=6 major=2'):
            assert line in raw,(name,line)
        assert b'acks=21 bytes=28436' in peer
        if name=='rings':assert b'tx=1 rx=1' in raw
        if name=='late':assert re.search(rb'ring=0 late=[1-9]',raw)
        if name=='attachonly':assert b'scans=0' in peer
        else:
            assert b'escan status=8 bytes=179 version=2' in raw and b'scan_end=1' in raw
            assert b'scan ok count=1 band2=0 band5=1 min_dBm=-51 max_dBm=-51' in raw
            if not name.startswith('negative'):assert b'scans=1 joins=0 events=2' in peer
        if name=='testlease':
            assert b'MODEL_LEASE' in raw and b'MODEL_WRONG_LINK_DENIED' in raw
        if name.startswith('negative'):
            assert b'MODEL_STATUS_REPLY' in raw and b'join failed' in raw
            if name=='negative':
                assert b'off failed code=44' in raw and b'master=0' not in raw
                facts[name]='join control timeout, held'
                continue
            assert b'join failed code=35' in raw
            assert int(re.search(rb'drained ctl=(\d+)',raw)[1])>253
        assert b'master=0 pending=0 irq_off=1 retained=1' in raw and b'off ok code=0' in raw
        facts[name]='off'
    timers={}
    for name in 'routed failed hang late already wet no-udc stuck no-enumeration'.split():
        raw=safe(d/('usb-'+name)/'console.log')
        stamp,=re.findall(rb'\[\s*([\d.]+)\] Y2Q_MODEL write 88f 2b',raw)
        assert raw.count(b'Y2Q_MODEL write ')==raw.count(b'Restarting system')==1
        assert abs(float(stamp)-{'wet':546,'no-udc':360,'stuck':354,'no-enumeration':474}.get(name,552))<.2
        assert (b'station mappings retained' in raw)==(name in ('hang','failed'))
        timers[name]=float(stamp)
    for name in ('login','combined'):
        assert all(json.loads((d/f'usb-{name}/ssh.json').read_bytes()).values())
    assert (d/'usb-combined/ssh6.out').read_bytes().strip()==b'attach ok code=0'
    assert re.fullmatch(rb'scan ok count=1 band2=0 band5=1 min_dBm=-51 max_dBm=-51\noff ok code=0\n',
                        (d/'usb-combined/ssh7.out').read_bytes())
    return dict(endpoint=facts,usb_timers=timers,combined_ssh=True)
if __name__=='__main__':
    assert __debug__
    print(json.dumps(verify(Path(sys.argv[1])),indent=2))
