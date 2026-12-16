"""H0 check of the sealed station derivative, keeping earlier verifiers immutable."""
import hashlib, os, re, sys, tempfile
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parent))
from build_listener import generate, INIT, RELAY, REFERENCE as DONOR, parent
import qualify_station as sta
from qualify_station import (sha, archive, unpack, MODULES, tls_test, config, ROOT,
                             verify_evidence, MEMBERS, Cycle, unpack_boot, require_wifi_interface,
                             USB, member_receipt, observe)
import usb_identity
import s22plus_mainline_access_v1 as access
from s22plus_native_records_v3 import pin, publish, read, require, verify
from s22plus_v2_attended_registry import network_digest

REFERENCE = sta.OUT/"s22plus-v2-mountns-attended-h0-20261216-2/task-1"
CLOSURE = "c97073d093aac3fdbf5a8c439d8b53ed4131169cd6e3a7e8bb68e958e2fc8daa"


def predecessor():
    base = REFERENCE
    ref = pin(base/"closed.json")
    require(ref["sha256"] == CLOSURE, "mountns-02 closure changed")
    closed = read(verify(ref))
    task = read(verify(closed["task"]))
    end = read(verify(closed["current_android_terminal"]))
    main = end["mainline"]
    health = read(verify(read(verify(end["terminal_result"]))["health"]))
    value = read(verify(task["N"]["qualification"]))
    require(closed["task"] == pin(base/"task.json") and task["N"]["ap"] == value["ap"]
            and closed["original_N_transfers_total"] == closed["original_A_transfers_total"] == 1
            and closed["terminal_state"] == end["terminal_state"] == "ANDROID_CLOSED_HEALTHY"
            and end["research_closed"] is True and main["original_a_return_proved"] is True
            and main["replay_authorized"] is False and closed["scientific_status"] == main["status"] == "AUTHENTICATED_STATION_TRACE"
            and main["authenticated_usb"] is True and health["rooted_android_health"] is True
            and len(health["captures"]) == 7 and health == sta.health_projection(health["captures"],task["target"],task["A"]),
            "wrong comparison or return")
    proof = main["observation"]["proof"]
    require(value["variant"] == "STA1" and proof["virtual"] is False and len(proof["events"]) == 27
            and proof["send_accepted"] is True and proof["packet_received"]
            and proof["next_unconfirmed"] is None
            and value["runtime_sources"]["init"]["sha256"] == INIT[False]
            and value["runtime_sources"]["transport"]["sha256"] == RELAY, "incomplete mountns-02")
    return ref, task, value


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
    prior = unpack((DONOR/
                    ("vm" if vm else "board")/"init.cpio.gz").read_bytes())
    require(list(prior) == list(entries) and
            {k for k in entries if entries[k]!=prior[k]} == set(MEMBERS)|{"init"} and
            all(prior[k][1:]==entries[k][1:] for k in prior), "changed derivative archive layout")
    require(entries["control"][1] == 0o40700 and not any(k.startswith("control/") for k in entries),
            "listener needs the original empty private control directory")
    if not vm:
        fw = {n:entry for n,entry in entries.items() if n.startswith("network/fw/")}
        require(fw and fw=={n:entry for n,entry in prior.items() if n.startswith("network/fw/")}
                and all(not n.startswith("run/net/") for n in entries), "firmware backing changed")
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
    prev, _, control = predecessor()
    # Public keys must be new across both builds and their retained predecessors.
    from cryptography import x509
    from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
    pubs = set()
    for folder in (DONOR, q/"build"):
        for mode in ("board","vm"):
            for name in ("client.crt","server.crt"):
                cert = x509.load_pem_x509_certificate((folder/mode/"keys"/name).read_bytes())
                pubs.add(cert.public_key().public_bytes(Encoding.DER, PublicFormat.SubjectPublicKeyInfo))
    require(len(pubs)==8, "overlapping station keys")
    rebuilt(q/"build/vm",True)
    records = {}
    for name in sorted([*sta.CASES, "disconnect", "deny", "hang"]):
        ref = pin(q/"build/tests"/name/"result.json")
        require(read(verify(ref)) == sta.summarize(q/"build",name), "wrong VM case")
        records[name] = ref
    value, tests = board(q)
    require(value["predecessor"] == prev, "wrong station base")
    reference = prev
    runtime = value["runtime_sources"]
    baseline = control["runtime_sources"]
    require(set(runtime) == set(baseline) and
            {k for k in runtime if runtime[k]["sha256"] != baseline[k]["sha256"]} == {"initramfs","init"}
            and runtime["transport"]["sha256"] == sta.sha(q/"build/vm/transport"), "executable drift")
    def ram(sources):
        return sta.unpack(verify(sources["initramfs"],maximum=128<<20).read_bytes())
    before, after = ram(baseline), ram(runtime)
    require(list(before) == list(after) and
            {k for k in before if before[k] != after[k]} == set(sta.MEMBERS)|{"init"}
            and all(before[k][1:] == after[k][1:] for k in before), "RAM layout or credential drift")
    require(all(value["network"][k] == control["network"][k] for k in value["network"])
            and len(value["network"]) == 7, "station network changed")
    def credentials(v):
        return {p["sha256"] for p in [*v["credentials"].values(),v["binding"],v["wifi_key"]]}
    require(not credentials(value) & credentials(control), "reused credential")
    header = q/"build/board/board.inc"
    peer = usb_identity.packaged_inputs(value, header.read_text())
    for plan in (value["network"], control["network"]):
        usb_identity.require_match(peer,plan)
    file = REFERENCE/"operation-0001/io-mainline-evidence/station/network/usb-tls.capture.json"
    capture = pin(file)
    index = read(verify(read(verify(reference))["raw_captures"]))["captures"]
    require(any(r["receipt"] == capture for r in index) and
            access.endpoint(access.raw.load_handle(verify(capture)),
                            dict(network=peer,candidate_id=value["ap"]["sha256"],port=value["port"])),
            "successful station identity rejected")
    evidence = dict(reference=reference,capture=capture,header=pin(header),
                    network_digest=network_digest(peer))
    modules = [p for p in sta.HERE.iterdir() if p.suffix in (".py",".inc",".sh")]
    sources = [pin(p) for p in sorted(modules)]+[pin(p,maximum=128<<20) for p in sta.inputs]
    sources.extend(pin(Path(module.__file__).resolve()) for module in (parent.pair, parent, usb_identity))
    sources.extend([pin(Path(__file__).with_name("build_listener.py")), pin(Path(__file__).resolve())])
    proof = dict(schema="STA1",status="H0_ONLY",authority=False,device_actions=0,ap=value["ap"],
                 predecessor=prev,lan_identity=value["lan_identity"],loader=tests,records=records,
                 sources=sources,observer=pin(sta.SRC/"scripts/revalidation/s22plus_early_station_v1.py"),
                 usb_identity=evidence)
    result = publish(q/"qualification.json",proof)
    print(publish(q/"delivery.json",dict(value,qualification=result,qemu=list(records.values())))["sha256"])


if __name__=="__main__":
    os.umask(0o077)
    q=Path(sys.argv[2]).absolute()
    require(__debug__ and q.resolve()==q and q.is_relative_to(sta.OUT), "private H0 path only")
    {"capture":capture,"seal":seal}[sys.argv[1]](q)
