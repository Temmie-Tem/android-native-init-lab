"""Optional s22 entry for a future approved S4. Never starts or changes a run."""
import contextlib
from ipaddress import IPv4Address,IPv4Interface
import os
from pathlib import Path
import subprocess as sp
import sys
import tempfile
from slots.mirror import relay

WORK=Path(__file__).resolve().parents[5]/'private'
HONEY=WORK.parents[1].parent/'android-native-init-lab-honey/workspace/public/src/platform/base_v2/resident_ram'
PROFILES={'s4-short':(1800,'BV2-ARMED-FINISH-30M'),'s4-long':(21600,'BV2-SERVER5-6H')}


@contextlib.contextmanager
def session(profile):
    sys.path.insert(0,str(HONEY))
    import server5_pc as server
    server.first.base.WORK=server.PRIVATE/'scratch/server5'
    from exercise import station,host_key
    from s22plus_native_records_v3 import read,verify
    pc=server.pc
    seconds,study=PROFILES[profile]
    name='diskroot-'+profile
    value=read(server.IMAGES/name/'delivery.json')
    sealed=read(WORK/'outputs'/name/'delivery.json')
    pc.check(value['ap']['sha256']==sealed['ap']['sha256'] and
             value['boot']['sha256']==sealed['boot']['sha256'] and
             value['duration']==seconds and value['study']==study)
    binding=verify(value['binding']).read_bytes()
    run=pc.current(server.RUNS,binding,duration=seconds)
    trace=run/'station'
    owner=read(trace/'consumed.json')['owner']
    task=read(run/'task.json')
    pc.check(read(verify(task['station']))==value and task['ap']==value['ap'] and
             owner['run']==run.name and owner['study']==study and owner['duration']==seconds)
    report=station.decode(trace,value,owner)
    pc.check(report['send_accepted'] and len(report['events'])==27)
    lan=IPv4Interface(value['lan_plan']['host'])
    peer=IPv4Address(read(verify(report['packet_received']))['source'])
    pc.check(peer in lan.network and peer!=lan.ip and peer.is_private and lan.ip.is_private)
    secret=verify(value['wifi_key']).read_bytes()
    def live():
        return not (trace/'shutdown.json').exists() and not (run/'result.json').exists()
    def proof():
        pc.check(live() and pc.current(server.RUNS,binding,duration=seconds)==run)
        public=host_key(pc.get(str(peer),8081,'/host',str(lan.ip)),report['boot'],secret)
        pc.check(public==server.HOST.with_suffix('.pub').read_bytes())
        return public
    work=WORK/'diskroot5'/profile
    with tempfile.TemporaryDirectory(dir=work) as folder:
        known=Path(folder)/'known_hosts'
        known.write_bytes(b'ram '+proof())
        ssh=['ssh','-F','/dev/null','-oBatchMode=yes','-oIdentitiesOnly=yes','-oIdentityAgent=none',
             '-oHostKeyAlias=ram','-oStrictHostKeyChecking=yes','-oConnectTimeout=6',
             '-oServerAliveInterval=15','-oServerAliveCountMax=2',f'-oUserKnownHostsFile={known}',
             '-i',str(server.IMAGES/'debian/lab-client'),'-b',str(lan.ip),'-p','2222','lab@'+str(peer)]
        yield server,ssh,work,seconds,proof,lan.ip,peer,live


def main(args):
    profile=os.environ.get('S22_SLOT','s4-short')
    if profile not in PROFILES or args not in ([],['watch'],['ram'],['resume']):
        raise SystemExit('S22_SLOT=s4-short|s4-long s22 [watch|ram|resume]')
    with session(profile) as (server,ssh,work,seconds,proof,ip,peer,live):
        if args==['watch']:
            return server.watch(ssh,work,seconds,False,proof)
        if args==['ram']:
            return sp.call(
                [ssh[0],'-tt',*ssh[1:],'exec bash --noprofile --norc -i'])
        with relay(ip,peer,live):
            command=['exec /usr/bin/slot-enter resume'] if args==['resume'] else []
            return sp.call([ssh[0],'-tt',*ssh[1:],*command])


if __name__=='__main__':
    os.umask(0o077)
    sys.exit(main(sys.argv[1:]))
