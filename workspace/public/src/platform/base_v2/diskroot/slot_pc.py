"""Single operator entry for a running RAM or disk server. Never starts a run."""
import contextlib
import hmac
from ipaddress import IPv4Address,IPv4Interface
import os
from pathlib import Path
import subprocess as sp
import sys
import tempfile
from server_profiles import SERVERS
from slots.mirror import relay,web_site,SITE

HERE=Path(__file__).resolve().parent
WORK=HERE.parents[4]/'private'
HOST=WORK.parents[1].parent/'android-native-init-lab-honey/workspace/private/keys-server/s22.pub'
RAM_PROFILES=('server5','server5-73','server5-73m','server5-73k-30','server5-73k')
HELP="""s22 [--profile server6-short|server6|server5|server5-73|server5-73m|server5-73k-30|server5-73k] [wifi|usb] [command]
  server5 profiles use the RAM client (shell, show, watch, export, add/remove)
  no command       interactive disk shell, RAM rescue on failure
  show | slots | apt status | watch | export | ram | resume
  publish lighttpd|nginx 80|81 | ports | unpublish
  add PUBLIC_FILE | remove PUBLIC_FILE | web HOST
Default is server6-short over Wi-Fi. The package relay needs the home network."""


def check(ok,name,value='mismatch',limit='bound'):
    if not ok:raise ValueError(f'check={name} value={value} limit={limit}')


def verified_host(body,boot,secret,public):
    packet=b'RAMSSH01'+boot.encode()+b'\n'+public
    check(hmac.compare_digest(body,packet+hmac.digest(secret,packet,'sha256')),'boot_host_key')
    return public


@contextlib.contextmanager
def session(profile,link,*,home_server=False,lease=False):
    sys.path.insert(0,str(HERE.parent/'resident_ram'))
    import server5_pc as server
    import s22plus_early_station_v1 as station
    from s22plus_native_records_v3 import read,verify
    from slot_read import portable
    pc=server.pc
    host_key=HOST
    port=2222
    if home_server:
        from profiles import STAYS
        from route import RESCUE
        check(link=='wifi' or (lease and link=='usb'),'station_transport')
        spec=STAYS[profile]
        host_key=WORK/'server7-image/host-rescue.pub'
        port=RESCUE if link=="wifi" else 2222
    else:
        spec=SERVERS[profile]
    if lease:
        from profiles import MODEL,STORAGE
        check(home_server and profile==MODEL.loader,'lease_profile')
    import_name=profile
    if home_server:
        from profiles import IMPORT_NAME
        import_name=IMPORT_NAME
    value=read(server.IMAGES/import_name/'delivery.json')
    sealed=read(WORK/'outputs'/profile/'delivery.json')
    check(portable(value)==portable(sealed),'delivery')
    check(value['duration']==spec.seconds,'duration',value['duration'],spec.seconds)
    check(value['study']==spec.study,'study')
    binding=verify(value['binding']).read_bytes()
    run=pc.current(server.RUNS,binding,duration=spec.seconds)
    trace=run/'station'
    owner=read(trace/'consumed.json')['owner']
    task=read(run/'task.json')
    check(read(verify(task['station']))==value and task['ap']==value['ap'] and
          task['boot_sha256']==value['boot']['sha256'] and owner['run']==run.name and
          owner['study']==spec.study and owner['duration']==spec.seconds,'owner')
    if lease:
        check(value.get('storage')==STORAGE==task.get('storage') and
              task['ap']['sha256']==sealed['ap']['sha256'],'storage_declaration')
    report=station.decode(trace,value,owner)
    check(report['send_accepted'],'station_ack',0,1)
    check(len(report['events'])==27,'station_events',len(report['events']),27)
    lan=IPv4Interface(value['lan_plan']['host'])
    peer=IPv4Address(read(verify(report['packet_received']))['source'])
    check(peer in lan.network and peer!=lan.ip and peer.is_private and lan.ip.is_private,'home_peer')
    secret=verify(value['wifi_key']).read_bytes()
    host,src=((value['network']['device_ip'],value['network']['host_ip'])
              if link=='usb' else (str(peer),str(lan.ip)))
    def live():
        return not (trace/'shutdown.json').exists() and not (run/'result.json').exists()
    def proof():
        check(live() and pc.current(server.RUNS,binding,duration=spec.seconds)==run,'live_owner')
        return verified_host(pc.get(host,8081,'/host',src),report['boot'],secret,host_key.read_bytes())
    work=WORK/('server7-image' if home_server else 'server6')/profile
    work.mkdir(parents=True,exist_ok=True,mode=0o700)
    with tempfile.TemporaryDirectory(dir=work) as folder:
        known=Path(folder)/'known_hosts'
        known.write_bytes(b'ram '+proof())
        ssh=['ssh','-F','/dev/null','-oBatchMode=yes','-oIdentitiesOnly=yes','-oIdentityAgent=none',
             '-oHostKeyAlias=ram','-oStrictHostKeyChecking=yes','-oConnectTimeout=6',
             '-oServerAliveInterval=15','-oServerAliveCountMax=2',f'-oUserKnownHostsFile={known}',
             '-i',str(server.IMAGES/'debian/lab-client'),'-b',src,'-p',str(port),'lab@'+host]
        result=server,ssh,work,spec.seconds,proof,lan.ip,peer,live,secret
        yield (*result,run,report['boot']) if lease else result


def arguments(args):
    if args in ([],['watch'],['export'],['show'],['slots'],['apt','status'],
                ['ram'],['resume'],['ports'],['unpublish']):return SITE
    if len(args)==2 and args[0] in ('add','remove'):return SITE
    if len(args)==2 and args[0]=='web':return web_site(args[1])
    if len(args)==3 and args[0]=='publish' and args[1] in ('nginx','lighttpd'):
        if args[2] in ('80','81'):return SITE
        value=args[2] if args[2].isascii() and args[2].isdecimal() and len(args[2])<=5 else 'invalid'
        raise ValueError(f'check=http_port value={value} limit=80,81')
    raise ValueError('check=s22_request value=invalid limit=see_help')


def main(argv):
    args=list(argv)
    if args in (['--help'],['-h']):
        print(HELP)
        return 0
    profile=os.environ.get('S22_PROFILE','server6-short')
    if args[:1]==['--profile'] and len(args)>1:
        profile=args[1]
        del args[:2]
    if profile in RAM_PROFILES:
        # Keep RAM sessions out of the slot protocol, proxy and disk commands.
        sys.path.insert(0,str(HERE.parent/'resident_ram'))
        import server5_pc
        return server5_pc.main(args,profile)
    check(profile in SERVERS,'profile','unknown',','.join(SERVERS))
    link=args.pop(0) if args and args[0] in ('wifi','usb') else 'wifi'
    site=arguments(args)
    with session(profile,link) as (server,ssh,work,seconds,proof,ip,peer,live,secret):
        def tty(*cmd):return sp.call([ssh[0],'-tt',*ssh[1:],*cmd])
        if args in (['watch'],['export']):
            return server.watch(ssh,work,seconds,args==['export'],proof)
        if args==['show']:
            if sys.stdout.isatty():
                print(sp.check_output(['ssh-keygen','-lf',HOST],text=True).split()[1])
                print(f'ssh -p 2222 lab@{peer}')
            return sp.call(ssh+['s22-health welcome && cat /slot/status'])
        if args and args[0] in ('add','remove'):
            public=server.parse(Path(args[1]).read_bytes())
            server.update(ssh,secret,args[0],public)
            print('Operator list committed. Applies to new logins.')
            return 0
        if args==['slots']:
            return tty('if test -S /slot/control; then /usr/bin/slot-enter check; fi; cat /slot/status')
        if args==['apt','status']:return tty('cat /slot/status && exec /usr/bin/slot-enter apt-status')
        if args==['ram']:return tty('cat /slot/status && exec bash --noprofile --norc -i')
        if args and args[0] in ('publish','ports','unpublish'):
            if args[0]=='ports' and sys.stdout.isatty():print(f'Home Wi-Fi host {peer}',flush=True)
            return tty('exec /usr/bin/slot-enter '+' '.join(args))
        with relay(ip,peer,live,site):
            return tty('exec /usr/bin/slot-enter '+args[0]) if args else tty()


if __name__=='__main__':
    os.umask(0o077)
    try:sys.exit(main(sys.argv[1:]))
    except ValueError as error:raise SystemExit(str(error))
