"""Host-only finalizer for the single December 1 pre-USB rejection and manual Android return."""
import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[5]
sys.path[:0] = [str(ROOT/'workspace/public/src/scripts/revalidation'), str(ROOT/'workspace/public/src/scripts/host_tools')]
import consumed_candidate_registry_v1 as registry
import device_action_raw_capture_v1 as raw
import s22plus_approved_terminal_tasks_v1 as bridge
from device_action_f1_v2 import classify_odin_output
from s22plus_mainline_close_h0_v2 import raw_index, retain
from s22plus_native_records_v3 import Journal, pin, read, require, verify
from s22plus_native_target_io_v3 import health_projection

BASE = ROOT/'workspace/private/outputs/s22plus-wifi-enumeration-h0-20261201-1'
REPORT = ROOT/'workspace/private/analysis/s22plus-wifi-20261129/followup/attended-wifi-prep/manual-return-d0-yqan6cv9'
REVIEW = ROOT/'workspace/public/src/device-action/bindings/s22plus_wifi_md5_incident_close_review.json'
TASK = '65442a46d718697406ab2fa3c1e621bd5d7dbfa6b73fbb01a78c57dcd70c57b8'
OP = '66ded7975931af7c2d26c4d1c7f54c45ff5ad0b8dee4d64bfe881d6f0c418197'
TAIL = '134da48bc8b5a4d87ad327fcbab41b806c76a75769b4f05e5c35c9f5f95f70c1'


def exact(path, sha):
    receipt = pin(path)
    require(receipt['sha256'] == sha, 'unexpected incident evidence: '+path.name)
    return receipt


def derive():
    td = BASE/'task-1'
    op = td/'operation-0001'
    task_ref = exact(td/'task.json', TASK)
    op_ref = exact(op/'operation.json', OP)
    grant = exact(td/'grant.json', '4fa4ffb909600e8c3810ac0d0ef83e89223644313d986dab6455769bb9bcf654')
    task = read(verify(task_ref))
    request = read(verify(op_ref))
    require(request['task'] == task_ref and request['grant'] == grant and request['N'] == task['N']
            and request['A'] == task['A'], 'operation binding differs')
    receipt = exact(op/'consumed.json','dc9b835e3cfdb7d74d07a2c57be38adc8768cf629e0b8d506012ba6b23c9023f')
    require(read(verify(receipt))['operation_sha256'] == OP, 'original operation was not consumed')
    claim = read(verify(exact(op/'claim-N.json','d81faaaf758df205b6f3443aca106f1efef5064d496f5e9bef4b18fe6ae52157')))
    require(registry.active_claim(ROOT,claim['candidate_key']) == claim['record'], 'candidate claim changed')
    exited = read(verify(exact(BASE/bridge.DISPATCH/'result.json','f5c42b65c3316a03550c313e068f8aaf60ab0620d5f67bc37dd46b638ab5057f')))
    require(exited['state']=='PROCESS_EXITED' and not bridge.process_alive(exited['process']) and
            all(not (BASE/folder/'intent.json').exists() for folder,_ in bridge.CONTINUATIONS.values()),
            'executor or continuation outstanding')
    rows = Journal(op/'journal').rows()
    require(len(rows)==7, 'unexpected original-owner journal length')
    tail = exact(op/'journal/0006.json', TAIL)
    launch = rows[5]['data']['detail']['launch']
    candidate = read(verify(launch))
    require(candidate['ap']==task['N']['ap'] and candidate['role']=='N', 'wrong candidate launch')
    failed = rows[6]['data']['transfer_failure']
    failure = read(verify(failed))
    require(failure['stage']=='transport-result' and failure['message']=='Odin producer did not complete',
            'unexpected Odin failure')
    handle_ref = exact(verify(launch).parent/'odin.capture.json','7b40340689672f02ce5832543885c16ee43d25bd7128971091c512afca9d7656')
    h = raw.load_handle(verify(handle_ref))
    stdout = raw.read_stdout(h,maximum=65536)
    stderr = raw.read_stderr(h,maximum=65536)
    require(h.returncode==1 and not h.timed_out and not h.output_exceeded and h.producer_error_type is None
            and not stderr and b'md5 fail' in stdout and classify_odin_output(h.returncode,stdout,stderr)=='odin_local_parse_failure',
            'local pre-connection rejection unproved')
    automatic = exact(op/'io-mainline-auto-recovery/observation.json','4ba8aece54eba87003d6a456a12753e3bd5ab6d54d239c96dee259aa6018ab4f')
    observation = read(verify(automatic))
    window = read(verify(observation['window']))
    require(observation['status']=='DOWNLOAD_NOT_OBSERVED' and window['basis']==launch and window['operation']==op_ref,
            'automatic return window differs')
    before = exact(op/'io-preflight/health.json','533d9ce0f08a54e366eff5ed324c4b723e9e0ef8a0b3b6aac2d1c84654c32a71')
    after = exact(REPORT/'health.json','e8ec3148d46fbd1a91cdc20a4001cb80d44068fb767f8fb7cb72a8ed8eca9a7c')
    for health in (before,after):
        value = read(verify(health))
        require(value == health_projection(value['captures'],task['target'],task['A']), 'Android health raw mismatch')
    require(read(verify(before))['boot_id_sha256'] != read(verify(after))['boot_id_sha256'], 'manual return boot unchanged')
    report = read(verify(exact(REPORT/'verified.json','34c68e0558fab995a6a650a3c6dc2c5e89e1ef5a9918627379be1d714172a949')))
    require(report['health']==after and report['original_A_transfers']==0, 'manual return evidence differs')
    terminal = dict(schema='s22plus-wifi-preusb-incident-terminal-v1',terminal_state='ANDROID_CLOSED_HEALTHY',
                    status='NO_PROOF_WIFI_ENUMERATION_ODIN_LOCAL_PARSE_FAILURE',task=task_ref,operation_sha256=OP,
                    grant=grant,research_closed=True,candidate_launches=1,candidate_transfers=0,original_a_transfers=0,
                    manual_android_return=True,automatic_recovery_proved=False,rooted_android_health=True,
                    health=after,preflight_health=before,launch=launch,failure=failed,odin_capture=handle_ref,
                    automatic_observation=automatic,journal_tail=tail,claim=pin(op/'claim-N.json'))
    timeline = [dict(event=row['event'],step=row['data'].get('step'),boottime_ns=row['boottime_ns'],
                     journal=pin(op/'journal'/f"{row['sequence']:04d}.json")) for row in rows]
    timeline.extend([dict(event='automatic_download_window_ended',boottime_ns=observation['observed_ns'],receipt=automatic),
                     dict(event='manual_return_raw_health_verified',observed_at=report['verified'],receipt=after)])
    return td,op,terminal,timeline


def close():
    review = read(REVIEW)
    require(review['verdict']=='PASS_GO' and review['scope']=='H0_SINGLE_WIFI_PREUSB_CLOSE' and
            review['operation_sha256']==OP and review['source_sha256']==pin(Path(__file__).resolve())['sha256'],
            'one-incident close review missing or changed')
    with bridge.AdmissionLock(ROOT), registry.target_session_lease(ROOT):
        td,op,terminal,events = derive()
        owner = ROOT/registry.F1_OWNER
        if owner.exists() or owner.is_symlink():
            registry.require_f1_owner(ROOT,op,OP)
        else:
            require((td/'closed.json').is_file() and (op/'terminal.json').is_file(), 'live incident owner missing')
        index,_ = raw_index(td,write=True)
        timeline = retain(td/'timeline.json',dict(schema='s22plus-wifi-md5-incident-timeline-v1',events=events))
        source = Path(__file__).resolve()
        proof = retain(op/'terminal.json',dict(terminal,review=pin(REVIEW),closing_source=pin(source)))
        value = dict(schema='s22plus-mainline-incident-close-v1',task=terminal['task'],current_android_terminal=proof,
                     terminal_state=terminal['terminal_state'],scientific_status=terminal['status'],timeline=timeline,
                     raw_index=index,recovery_health=terminal['health'],candidate_launches=1,candidate_transfers=0,
                     original_a_transfers=0,device_actions_by_closure=0,source_snapshot=pin(td/'source-snapshot.json'))
        closed = retain(td/'closed.json',value)
        registry.retire_f1_owner(ROOT,op,OP)
        return closed


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--close',action='store_true')
    if parser.parse_args().close:
        print(close()['sha256'])
    else:
        print(derive()[2]['status'])
