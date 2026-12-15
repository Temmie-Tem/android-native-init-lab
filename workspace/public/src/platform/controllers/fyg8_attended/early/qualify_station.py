"""Independent re-derivation for one RAM-only STA1 candidate. No F1 tool or grant."""
import hashlib,os,re,sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from build_station import HERE,PILOT,OUT,ROOT,sha,generate,archive,inputs,USB,unpack,MEMBERS,SRC
from station_vm import CASES,config,summarize
sys.path.insert(0,str(HERE.parent))
from qualify import tls_test,member_receipt,health_projection
from s22plus_native_records_v3 import require,publish,read,pin,verify
from s22plus_wifi_odin_preflight_v1 import verify_evidence
from s22plus_autonomous_inspect_v1 import unpack_boot
from s22plus_autonomous_cycle_v1 import Cycle
from s22plus_v2_attended_registry import observe
from mainline.s22plus_wdt_h0.watchdog_owner import require_wifi_interface
from s22plus_early_station_v1 import MODULES
PARENT=OUT/'s22plus-v2-observed-attended-h0-20261216-2/task-1'
CLOSED='ba8c260ce714f5405284a7144d3eb909ba66b35688236b6a590620c7e417dc96'

def predecessor():
    ref=pin(PARENT/'closed.json')
    require(ref['sha256']==CLOSED,'wrong station parent')
    closed=read(verify(ref))
    task=read(verify(closed['task']))
    end=read(verify(closed['current_android_terminal']))
    h=read(verify(read(verify(end['terminal_result']))['health']))
    require(closed['task']==pin(PARENT/'task.json') and end['research_closed'] and
            closed['terminal_state']==end['terminal_state']=='ANDROID_CLOSED_HEALTHY' and
            closed['original_A_transfers_total']==closed['original_N_transfers_total']==1 and
            end['mainline']['original_a_return_proved'] and not end['mainline']['replay_authorized'] and
            closed['scientific_status']==end['mainline']['status']=='NO_PROOF' and
            h==health_projection(h['captures'],task['target'],task['A']) and h['rooted_android_health'],
            'parent not the recovered negative')
    return ref,task,read(verify(task['N']['qualification']))

def capture(q):
    _,task,last=predecessor()
    link=read(verify(last['lan_identity']))
    record=observe(task['mainline_access'],q/'build/board',last['lan_plan'],link['station'],link['mac'],remeasure=True)
    publish(q/'build/board/lan_plan.json',record)

def rebuilt(folder,vm):
    meta=read(folder/'build.json')
    require(meta['vm'] is vm and meta['device_actions']==0 and meta['authority'] is False and
            meta['initramfs']==sha(folder/'init.cpio.gz'),'unexpected build')
    with tempfile.TemporaryDirectory(dir=folder.parent) as scratch:
        dest=Path(scratch)
        generate(dest,vm)
        for n in ('board.inc','init.c','transport.go','init','transport','peer_constants.h','phase_peer.h'):
            require(sha(dest/n)==sha(folder/n),'independent build differs')
    blob=(folder/'init.cpio.gz').read_bytes()
    require(archive(folder,vm)==blob,'unbound archive')
    entries=unpack(blob)
    if not vm:
        require({k for k in entries if k.endswith('.ko')}=={'network/modules/'+n+'.ko' for n in MODULES}
                and all(k not in entries for k in ('newroot','inittab','tool','diag','setup','network/virtio-model')),
                'unexpected guest member')
    tls_test(folder/'keys',config(folder)['credentials'])
    return entries

def board(q):
    ref,task,last=predecessor()
    b=q/'build/board'
    image=read(b/'image.json')
    ap=verify(image["ap"],maximum=128<<20)
    require(ap==b/"AP.tar.md5" and image["physical"] is image["authority"] is False and
            image["ap"]["sha256"]!=last["ap"]["sha256"] and image['variant']=='STA1' and
            all(sha(q/"pack-scratch/package"/x/"odin4/AP.tar.md5")==sha(ap) for x in ("pack-a","pack-b")),
            "not a fresh reproducible package")
    odin=read(q/"odin/result.json")
    verify_evidence(ROOT,image["ap"],odin)
    require(odin["device_actions"]==0 and odin["status"]=="ODIN_ACCEPTED_AP_NO_DEVICE","parse")
    sources=dict(image["runtime"],**{k:image[k] for k in ("dtb","kernel","initramfs")})
    require(set(sources)=={'init','transport','initramfs','kernel','dtb'} and
            all(sources[k]==last['runtime_sources'][k] for k in ('dtb','kernel')),'kernel or DT drift')
    for r in sources.values():verify(r,maximum=128<<20)
    actual=rebuilt(b,False)
    for name in ('init','transport','initramfs'):
        require(sources[name]['sha256']==sha(b/(name if name!='initramfs' else 'init.cpio.gz')),'input')
    keys=b/'keys'
    ids=config(b)
    for k,name in MEMBERS.items():
        require(actual[k][0]==(keys/name).read_bytes(),'wrong rekey')
    require(all(ids['credentials'][k]['sha256']!=last['credentials'][k]['sha256'] for k in ids['credentials']) and
            all(ids[k]['sha256']!=last[k]['sha256'] for k in ('wifi_key','binding')),'reused credential')
    data=Cycle().inspect(dict(_ap=ap,ap_sha256=sha(ap),
        **{"_"+key:Path(sources[key]["path"]) for key in ("init","kernel","dtb","initramfs")}))
    require(not data["payload"] and not data["binding"] and data["facts"]["boot_ramdisk"]=="RETAINED_BASE_RAMDISK"
            and len(data["entries"])==len(actual) and all((item["data"],item["mode"])==actual[item["name"]][:2]
            for item in data["entries"]) and {item["name"] for item in data["entries"]}==set(actual),"AP ramdisk")
    flashed=hashlib.sha256(unpack_boot(ap.read_bytes())["kernel"]).hexdigest()
    tests=[]
    for name,status,n in (("entry-tests","PASS_H0_QEMU_ACTUAL_EXCEPTION_LEVELS",3),
                          ("loader-tests","PASS_H0_ACTUAL_ARM64_LOADER",20)):
        r=pin(b/name/"result.json")
        v=read(verify(r))
        require(v["status"]==status and v["device_actions"]==0 and len(v["cases"])==n and
                v["loader_sha256"]==flashed==read(q/"pack-scratch/loader/result.json")["loader"]["sha256"],
                "wrong loader tests")
        tests.append(r)
    link=pin(b/"lan_plan.json")
    plan=read(verify(link))["plan"]
    require(last["lan_plan"]==dict(plan,ifindex=last["lan_plan"]["ifindex"]),"LAN plan changed")
    require_wifi_interface(plan)
    network=dict(re.findall(r'static const char canary_(\w+)\[\]="([^"]+)";',USB.read_text()))
    require(last['network']==dict(network,serial=last['network']['serial']),'USB configuration')
    require(('#define APT_HOST_IP "'+plan['host'].split('/')[0]+'"') in (b/'peer_constants.h').read_text(),'peer mismatch')
    return dict(schema='s22plus-attended-station-v1',variant='STA1',ap=image['ap'],member=member_receipt(image['ap']),
                odin=pin(q/'odin/result.json'),image=pin(b/'image.json'),runtime_sources=sources,predecessor=ref,
                lan_identity=link,lan_plan=plan,authority=False,device_actions=0,
                network=network,port=47649,control_port=48479,**ids),tests

def seal(q):
    v=q/'build/vm'
    rebuilt(v,True)
    records={}
    for k in sorted([*CASES,'disconnect','deny','hang']):
        record=pin(v.parent/'tests'/k/'result.json')
        require(read(verify(record))==summarize(v.parent,k),'wrong case '+k)
        records[k]=record
    delivery,tests=board(q)
    require(sha(v/'transport')==sha(q/'build/board/transport'),'different relay')
    modules=[p for p in HERE.iterdir() if p.suffix in ('.py','.inc','.sh')]
    sources=[pin(p) for p in sorted(modules)]+[pin(p,maximum=128<<20) for p in inputs]
    proof=dict(schema='STA1',status='H0_ONLY',authority=False,device_actions=0,ap=delivery['ap'],
               predecessor=delivery['predecessor'],lan_identity=delivery['lan_identity'],loader=tests,records=records,
               sources=sources,observer=pin(SRC/'scripts/revalidation/s22plus_early_station_v1.py'))
    result=publish(q/'qualification.json',proof)
    print(publish(q/'delivery.json',dict(delivery,qualification=result,qemu=list(records.values())))['sha256'])

if __name__=='__main__':
    os.umask(0o077)
    q=Path(sys.argv[2]).absolute()
    require(__debug__ and q.is_relative_to(OUT) and q.resolve()==q,'H0 only')
    {'capture':capture,'seal':seal,'board':lambda p:print(board(p)[0]['ap']['sha256'])}[sys.argv[1]](q)
