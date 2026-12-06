"""One exact attended stock-Android, mountless read of the post-APT native_data."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import re
import shlex
import sys

ROOT=Path(__file__).resolve().parents[5]
SRC=ROOT/'workspace/public/src'
sys.path[:0]=[str(SRC),str(SRC/'scripts/host_tools'),str(SRC/'scripts/revalidation')]

import consumed_candidate_registry_v1 as registry
import device_action_raw_capture_v1 as raw
import s22plus_boot_only_f1_transport as transport
import s22plus_native_android_storage_v1 as census
import s22plus_native_target_io_v3 as target
from s22plus_native_records_v3 import canonical, clock, host_boot, pin, publish, read, verify, require

OUTPUT=Path('workspace/private/outputs')
ART=OUTPUT/'s22plus-apt-cold-inspect-TzyAAcsl'
OWNER=OUTPUT/'s22plus-apt-cold-inspection-attended-20261206-1'
PREVIOUS=OUTPUT/'s22plus-apt-stage8-result-attended-h0-20261206-1/task-1'
DONOR=OUTPUT/'s22plus-apt-stage8-result-F3Cc7EFV'
SOURCE=Path('workspace/public/src/mainline/s22plus_root_handoff_h0/apt_inspect')
REVIEW=Path('workspace/public/src/device-action/bindings/s22plus_apt_cold_inspection_v1_review.json')
PREVIOUS_SHA='ae6db41f32f29689ce8be6d76774e29fe29406558df772d6e3334fb6ec47dc74'
SCOPE='S22PLUS_FYG8_MOUNTLESS_APT_INSPECTION_V1'
def source_paths(root):
    from s22plus_approved_terminal_tasks_v1 import review_sources
    paths=set(review_sources(root))|{root/SOURCE/'reader.c',root/SOURCE/'inner.sh',
             root/'workspace/public/src/native-init/s22plus_fyg8_max77705_result_parser.inc.c',
             root/'workspace/public/src/scripts/revalidation/s22plus_apt_cold_inspection_v1.py',
             root/'workspace/public/src/scripts/revalidation/s22plus_native_android_storage_v1.py'}
    # The task's own review is verified separately.
    return sorted(paths-{root/REVIEW})

def declaration(root):
    root=root.resolve()
    from s22plus_approved_terminal_tasks_v1 import verify_bridge
    verify_bridge(root)
    review=read(root/REVIEW)
    require(review['scope']==SCOPE and review['verdict']=='PASS_GO' and review['findings']==[],
            'independent scope review required')
    require(review['sources']==[dict(pin(p),path=str(p.relative_to(root))) for p in source_paths(root)],
            'reviewed code or contract changed')
    verified={k:verify(z,maximum=8<<20) for k,z in review['artifacts'].items()}
    require(verified=={'reader':root/ART/'reader','qemu':root/ART/'qemu.json','stock':root/ART/'stock-h0/qualification.json',
                       'reference':root/DONOR/'handset-readback-reference.json'},'wrong artifact set')
    closure=pin(root/PREVIOUS/'closed.json');require(closure['sha256']==PREVIOUS_SHA,'wrong predecessor')
    prev=read(verify(closure));t=read(verify(prev['task']));term=read(verify(prev['current_android_terminal']))
    health=read(verify(read(verify(term['terminal_result']))['health']))
    require(prev['terminal_state']==term['terminal_state']=='ANDROID_CLOSED_HEALTHY' and term['research_closed'] and
            prev['scientific_status']=='NO_PROOF' and prev['original_A_transfers_total']==prev['original_N_transfers_total']==1 and
            health==target.health_projection(health['captures'],t['target'],t['A']) and health['rooted_android_health'],'invalid prior Android closure')
    reference=read(verified['reference']);require(reference['target_task']==prev['task'],'reference belongs to another run')
    require(pin(root/DONOR/'delivery.json')['sha256']=='5b1768b4d214567c1a053df00ad8fd17653ed18cd73c0c41dcf70828df38ef44','foreign media')
    return dict(scope=SCOPE,review=pin(root/REVIEW),preceding_closed=closure,previous_task=prev['task'],
                reference=review['artifacts']['reference'],reader=review['artifacts']['reader'],
                operation_budget=1,seconds=300,attended=True)

def approval(task_pin):
    return f'APPROVE S22PLUS APT READBACK V1 {task_pin["sha256"]} 300s 1operation attended'

def prepare(root):
    return prepare_inspection(root/OWNER,declaration(root),approval)

def prepare_inspection(folder,t,approval):
    folder.mkdir(mode=0o700,exist_ok=True)
    require(not (folder/'run').exists(),'inspection already consumed')
    path=folder/'task.json'
    if not path.exists():publish(path,t)
    require(read(path)==t,'existing task differs')
    tp=pin(path);p=dict(task=tp,approval=approval(tp),grants_device_authority=False)
    if not (folder/'proposal.json').exists():publish(folder/'proposal.json',p)
    require(read(folder/'proposal.json')==p,'proposal differs')
    return p

def ready(root):
    return ready_inspection(root,root/OWNER,declaration(root))

def ready_inspection(root,folder,t):
    require(read(folder/'task.json')==t and not (folder/'run').exists(),'task changed or consumed')
    prev=read(verify(t['previous_task']))
    with registry.target_session_lease(root):
        registry.require_no_f1_owner(root)
        directory=folder/f'ready-{clock()}';directory.mkdir(mode=0o700)
        android=target.Android(prev['adb'],prev['target'],prev['A'],directory,guard=lambda:registry.require_no_f1_owner(root))
        android.health()
        snap=read(directory/'health.json')
        require(snap==target.health_projection(snap['captures'],prev['target'],prev['A']) and snap['rooted_android_health'],
                'original Android readiness incomplete')
        return pin(directory/'health.json')

def decode(text,reference):
    lines=text.splitlines()
    require(lines[-2:]==['READ_COMPLETE','BOUND_END'],'remote inspection incomplete')
    keys=[line.partition('=')[0] for line in lines[:-2]]
    facts=dict(line.split('=',1) for line in lines[:-2])
    require(re.fullmatch('[0-9a-f]{64}',facts.get('SUPER','')),'missing observed superblock')
    if facts.get('STATE')=='needs-recovery':
        require(keys==['STATE','SUPER'],'dirty volume supplied unexpected evidence')
        return dict(filesystem='needs-recovery',classification='journal-or-filesystem-check-required',superblock_sha256=facts['SUPER'])
    require(facts.get('STATE')=='clean' and keys==['STATE','SUPER','STATUS','VERSION','ARCH','UPDATES','LINK','CONFIG','BODY'],'unexpected file report')
    require(facts['LINK'] in ('absent','different','match') and re.fullmatch('[0-9]{1,10}',facts['UPDATES']),'invalid link or updates')
    for field in ('STATUS','VERSION','ARCH'):
        require(re.fullmatch('[a-zA-Z0-9 .:+~_-]{0,95}',facts[field]) is not None,'invalid package field')
    def artifact(name,expected):
        kind,size,sha=facts[name].split(' ')
        require(kind in ('regular','absent','wrong-type','oversize') and re.fullmatch('[0-9]{1,20}',size),'invalid file record')
        require((kind=='regular' and int(size)<=65536 and re.fullmatch('[0-9a-f]{64}',sha)) or
                (kind!='regular' and not sha and (int(size)>65536 if kind=='oversize' else int(size)==0)),'invalid file size or digest')
        return dict(kind=kind,bytes=int(size),sha256=sha or None,matches=kind=='regular' and sha==expected)
    body=artifact('BODY',reference['file_sha256']);config=artifact('CONFIG',reference['config_sha256'])
    body['matches']=body['matches'] and body['bytes']==65
    pkg=(facts['STATUS'],facts['VERSION'],facts['ARCH'])
    matches=pkg==('install ok installed','1.4.79-2','arm64') and facts['LINK']=='match' and body['matches'] and config['matches']
    absent=pkg==('','','') and facts['LINK']=='absent' and body['kind']==config['kind']=='absent'
    classification='partial-or-different'
    if facts['UPDATES']=='0':
        if matches:classification='matches-installed-reference'
        elif absent:classification='absent-in-inspected-fields'
    return dict(filesystem='clean',classification=classification,dpkg_status=pkg[0] or None,version=pkg[1] or None,
                architecture=pkg[2] or None,pending_updates=int(facts['UPDATES']),startup_link=facts['LINK'],
                config=config,saved_file=body,superblock_sha256=facts['SUPER'])

def android_script(root,t,properties):
    inner=(root/SOURCE/'inner.sh').read_text()
    fs_uuid=t['fs_uuid'] if 'fs_uuid' in t else read(root/DONOR/'delivery.json')['media']['fs_uuid']
    require(re.fullmatch('[0-9a-f-]{36}',properties['boot_id']) and properties['device']=='g0q' and
            properties['bootloader']=='S906NKSS7FYG8','unbound Android boot')
    before=('set -eu; B=/system/bin/toybox; '
            '[ "$($B cat /proc/sys/kernel/random/boot_id)" = '+shlex.quote(properties['boot_id'])+' ]; '
            '[ "$(/system/bin/getprop ro.bootloader)" = S906NKSS7FYG8 ]; '
            'tb=$($B sha256sum /system/bin/toybox); '
            '[ "${tb%% *}" = e6ca4e10b9654fa392a64301cddd00a40fca9efb5586f94f7f1e99432406284f ]; '
            'ns=$($B readlink /proc/self/ns/mnt); [ -n "$ns" ]; ')
    cmd=['/system/bin/toybox','timeout','-k','2','65','/system/bin/toybox','unshare','-m',
         '/system/bin/sh','-c',inner,'inspect']
    return 'su -c '+shlex.quote(before+'exec '+shlex.join(cmd)+' "$ns" '+
                                shlex.join([str(t['reader']['size']),t['reader']['sha256'],fs_uuid]))

def run(root,returned):
    def inspect(text,t,out):
        return decode(text,read(verify(t['reference']))['expected_handset'])
    return run_inspection(root,root/OWNER,returned,declaration(root),approval,inspect)

def run_inspection(root,base,returned,t,approval,inspect):
    tp=pin(base/'task.json');proposal=read(base/'proposal.json')
    require(read(verify(tp))==t and proposal==dict(task=tp,approval=approval(tp),grants_device_authority=False)
            and returned==proposal['approval'],'exact returned attended approval required')
    old=read(verify(t['previous_task']))
    with registry.target_session_lease(root):
        registry.require_no_f1_owner(root)
        out=base/'run';out.mkdir(mode=0o700)
        end=clock()+300*10**9;epoch=host_boot()
        def guard():
            require(clock()<end and epoch==host_boot(),'inspection expired')
            registry.require_no_f1_owner(root)
        publish(out/'open.json',dict(task=tp,actual_user_text=returned,deadline_ns=end,host_boot=epoch))
        class TimedAndroid(target.Android):
            def command(self,arguments,name,*,timeout,before_launch=None):
                self.guard()
                with transport.pin_regular_file(Path(self.tool['path']),label='ADB',expected_size=self.tool['size'],
                                                expected_sha256=self.tool['sha256']) as tool:
                    return raw.acquire_command([str(tool.path),*arguments],self.directory,name,timeout=timeout,
                        stdout_maximum=16384,stderr_maximum=16384,before_spawn=guard,boottime_deadline_ns=end)
        def android(folder):
            return TimedAndroid(old['adb'],old['target'],old['A'],out/folder,guard=guard)
        initial=android('before');initial.health()
        before=read(out/'before/health.json')
        reader=android('read');error=None;facts=None
        try:
            features=reader.command(['-s',old['target']['serial'],'features'],'shell-features',timeout=10)
            census.require_shell_v2(pin(features.receipt_path))
            script=android_script(root,t,before['properties'])
            publish(out/'read/intent.json',dict(task=tp,command_sha256=hashlib.sha256(script.encode()).hexdigest(),reader=t['reader']))
            with transport.pin_regular_file(Path(old['adb']['path']),label='ADB',expected_size=old['adb']['size'],expected_sha256=old['adb']['sha256']) as adb:
                image=verify(t['reader'])
                handle=raw.acquire_command(['/bin/sh','-c','exec "$1" -s "$2" shell -T "$3" < "$4"','stream',
                    str(adb.path),old['target']['serial'],script,str(image)],out/'read','inspection',timeout=80,
                    stdout_maximum=4096,stderr_maximum=4096,before_spawn=guard,boottime_deadline_ns=end)
                require(not raw.read_stderr(handle,maximum=4096),'inspection emitted diagnostics')
                facts=inspect(raw.decode_success_stdout(handle,maximum=4096),t,out)
        except Exception as exc:error=type(exc).__name__+': '+str(exc)[:200]
        after=android('after');after.health();guard();final=read(out/'after/health.json')
        require(final['rooted_android_health'] and final['boot_id_sha256']==before['boot_id_sha256'] and
                final['partition_sha256']==before['partition_sha256'],'Android boot or protected partition changed')
        evidence=out/'read/inspection.capture.json'
        return publish(out/'result.json',dict(task=tp,inspection=facts,error=error,
                       raw=pin(evidence) if evidence.exists() else None,before=pin(out/'before/health.json'),
                       after=pin(out/'after/health.json'),native_data_write_operations=0,boot_transfers=0))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['prepare','ready','run']);p.add_argument('--returned-approval')
    args=p.parse_args()
    if args.action=='prepare':print(prepare(ROOT)['approval'])
    elif args.action=='ready':print(json.dumps(ready(ROOT)))
    else:print(json.dumps(run(ROOT,args.returned_approval)))
