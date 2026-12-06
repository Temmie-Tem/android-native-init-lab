"""One attended read-only FYG8 inspection of the installed boot dependency file."""
from pathlib import Path
import argparse
import json
import os

import s22plus_apt_cold_inspection_v1 as prior
from mainline.s22plus_root_handoff_h0 import apt_release_owner
from mainline.s22plus_root_handoff_h0.apt_inspect import dependencies
from s22plus_native_adapter_v3 import Adapter
from s22plus_native_records_v3 import pin, read, require, verify
import s22plus_mainline_m4_v1 as m4

ROOT = prior.ROOT
ART = prior.OUTPUT/'s22plus-depend-boot-h0-20261206'
OWNER = prior.OUTPUT/'s22plus-depend-boot-attended-20261206-1'
REVIEW = Path('workspace/public/src/device-action/bindings/s22plus_depend_boot_inspection_v1_review.json')
SCOPE = 'S22PLUS_FYG8_MOUNTLESS_DEPEND_BOOT_READ_V1'
CLOSED = 'f93df2ec980413d2e72af85abedabcd64a994942e6a30c2a214839ba86ed98eb'


def source_paths(root):
    # The owner reuses the earlier fixed stock shell and physical read transport.
    from s22plus_approved_terminal_tasks_v1 import review_sources
    paths = set(review_sources(root)) | set(prior.source_paths(root))
    paths.update(root/name for name in (*m4.APT_SOURCES, m4.APT_STAGE_SOURCE))
    return sorted(paths - {root/REVIEW})


def declaration(root):
    from s22plus_approved_terminal_tasks_v1 import verify_bridge
    root = root.resolve()
    verify_bridge(root)
    review = read(root/REVIEW)
    require(review['scope']==SCOPE and review['verdict']=='PASS_GO' and review['findings']==[], 'missing dependency inspection review')
    require(review['sources']==[dict(pin(p),path=str(p.relative_to(root))) for p in source_paths(root)], 'reviewed source changed')
    artifacts = review['artifacts']
    expected = dict(reader='reader', qemu='qualification.json', reference='reference.boot')
    require(set(artifacts)==set(expected) and all(verify(artifacts[k])==root/ART/name for k,name in expected.items()), 'wrong inspected artifacts')
    reference = artifacts['reference']
    require(reference['size']==781 and reference['sha256']==dependencies.REFERENCE_HASH, 'wrong PC reference')
    op_dir = root/m4.TREE_VERDICT.owner/'task-1'
    closure = pin(op_dir/'closed.json')
    require(closure['sha256']==CLOSED, 'wrong preceding closure')
    closed = read(verify(closure))
    terminal = read(verify(closed['current_android_terminal']))
    task = read(verify(closed['task']))
    health = read(verify(read(verify(terminal['terminal_result']))['health']))
    require(closed['terminal_state']==terminal['terminal_state']=='ANDROID_CLOSED_HEALTHY' and terminal['research_closed'] and
            closed['scientific_status']=='NO_PROOF' and closed['original_N_transfers_total']==closed['original_A_transfers_total']==1 and
            health==prior.target.health_projection(health['captures'],task['target'],task['A']) and health['rooted_android_health'],
            'previous Android health or closure differs')
    request = read(verify(closed['operation']))
    op = verify(closed['operation']).parent
    require(request['task']==closed['task'] and request['N']==task['N']==m4.image_for(root,m4.TREE_VERDICT), 'wrong preceding task')
    value = m4.delivery(root,m4.TREE_VERDICT)[1]
    rule = read(verify(value['rules']))['etc/init.d/.depend.boot']['expected']
    require(rule['Bytes']==reference['size'] and rule['Content']==reference['sha256'], 'reference differs from handset comparison')
    failure = {}
    stages = apt_release_owner.rederive(Adapter(root,op),request,value,op/'io-mainline-evidence',staged=True,
                                        prefix=True,cold=apt_release_owner.cold_binding(value),failure=failure)
    require(stages==['join-accepted','ufs-bound','mounted-ro'] and failure==terminal['mainline']['tree_failure'] and
            failure['operation']=='comparator' and failure['outcome']=='fields' and failure['exit_code']==65 and
            failure['reference_index']==114 and failure['reference_path']=='etc/init.d/.depend.boot' and failure['fields']==['content'],
            'wrong prior physical mismatch')
    expected_media = read(root/prior.DONOR/'delivery.json')['media']
    require(value['media']==expected_media, 'reader media differs from preceding owner')
    return dict(scope=SCOPE,review=pin(root/REVIEW),preceding_closed=closure,previous_task=closed['task'],
                reference=reference,reader=artifacts['reader'],fs_uuid=value['media']['fs_uuid'],seconds=300,operation_budget=1,attended=True)


def approval(task):
    return f'APPROVE S22PLUS DEPEND BOOT READBACK V1 {task["sha256"]} 300s 1operation attended'


def recover_file(text, task, out):
    report, actual = dependencies.decode(text,verify(task['reference']).read_bytes())
    if actual is not None:
        path = out/'depend.boot'
        with path.open('xb') as f:
            os.fchmod(f.fileno(),0o600)
            f.write(actual)
            f.flush()
            os.fsync(f.fileno())
        report['retrieved_file'] = pin(path)
        require(report['retrieved_file']['size']==report['bytes'] and report['retrieved_file']['sha256']==report['sha256'],
                'private copy differs')
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['prepare','ready','run'])
    parser.add_argument('--returned-approval')
    args = parser.parse_args()
    os.umask(0o077)
    task = declaration(ROOT)
    base = ROOT/OWNER
    if args.action=='prepare':
        print(prior.prepare_inspection(base,task,approval)['approval'])
    elif args.action=='ready':
        print(json.dumps(prior.ready_inspection(ROOT,base,task)))
    else:
        print(json.dumps(prior.run_inspection(ROOT,base,args.returned_approval,task,approval,recover_file)))


if __name__=='__main__':
    main()
