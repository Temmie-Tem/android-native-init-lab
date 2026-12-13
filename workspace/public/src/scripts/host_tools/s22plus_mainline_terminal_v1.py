"""Fixed mainline bundle and entry for the approved ordinary-terminal connector."""
import os
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[5]
ENTRY='workspace/public/src/scripts/host_tools/s22plus_mainline_terminal_v1.py'
sys.path.insert(0,str(ROOT/'workspace/public/src/scripts/revalidation'))
import s22plus_mainline_task_v1 as mainline
from s22plus_native_records_v3 import canonical,pin,private_path,publish,read,require,verify


def bundle(root,base,*,current=False,approval=False,recovery=False):
    root=Path(root);base=Path(base)
    declaration_pin=pin(base/'connector-preparation.json');declaration=read(verify(declaration_pin))
    require(set(declaration)=={'schema','status','task','proposal','review','preceding_closed'} and
        declaration['schema']=='s22plus-mainline-connector-preparation-v1' and
        declaration['status']=='PREPARED_H0_NOT_RUN_APPROVAL','mainline connector preparation differs')
    directory=base/'task-1';task_pin=pin(directory/'task.json');task=read(verify(task_pin))
    selected=mainline.selected_profile(task['N'])
    require(declaration['task']==task_pin and declaration['review']==task['review'] and
        task['schema']==selected.TASK_SCHEMA and task['N']['profile']==selected.PROFILE and
        task['N']['namespace']==selected.NAMESPACE and task['N']['version']==selected.VERSION and
        task['operations']==[selected.OPERATION] and task['seconds']==mainline.task_seconds(task['N'],selected) and
        task['operation_budget']==1 and task['recovery_mode'] in mainline.RECOVERY_MODES and task['E'] is None,
        'mainline connector scope differs')
    proposal_pin=pin(directory/'proposal.json');proposal=read(verify(proposal_pin))
    require(declaration['proposal']==proposal_pin and proposal['task']==task_pin and
        proposal['approval']==mainline.tasks.approval_text(task,task_pin) and
        proposal['grants_device_authority'] is False,'mainline proposal differs')
    previous_pin=declaration['preceding_closed'];private_path(root,Path(previous_pin['path']))
    previous=read(verify(previous_pin))
    private_path(root,Path(previous['task']['path']))
    private_path(root,Path(previous['current_android_terminal']['path']))
    previous_task=read(verify(previous['task']));terminal=read(verify(previous['current_android_terminal']))
    require(previous['terminal_state']==terminal['terminal_state']=='ANDROID_CLOSED_HEALTHY' and
        terminal['research_closed'] is True and previous_task['target']==task['target'] and
        previous_task['A']==task['A'],'mainline predecessor target/Android closure differs')
    if mainline.profile.m4_image(task['N']):
        from s22plus_mainline_m4_v1 import release
        version = release(task['N'])
        require(base == root/version.owner and previous_pin['sha256'] == version.previous and previous_task['lane'] == task['lane'],
                'wrong M4 owner or predecessor')
    import s22plus_mainline_series_v1 as series
    if mainline.profile.backup_image(task['N']):
        from s22plus_mainline_backup_v1 import release
        owner,previous_sha,_,_=release(task['N']['ap']['sha256'])
        require(base==root/owner and previous_pin['sha256']==previous_sha and previous_task['lane']==task['lane'],
                'wrong backup owner or predecessor')
    if mainline.profile.ro_pid1(task['N']):
        require(base==mainline.profile.RO_PID1_OWNER and previous_pin['path']==str(mainline.profile.RO_PID1_PREDECESSOR)
                and previous_pin['sha256']==mainline.profile.RO_PID1_PREDECESSOR_SHA and previous_task['lane']==task['lane'],
                'wrong PID1 owner or V22 predecessor')
    if series.write_image(task['N']):
        # A readback mismatch or foreign content stops every later V17 run, series or not.
        require(series.write_outcome(terminal) not in series.STOP_WRITE,
            'the preceding V17 run stopped on a mismatch or foreign content; no further write run')
    entry_pin=pin(root/ENTRY)
    if current:
        completed=False
        if recovery and (directory/'operation-0001/operation.json').exists():
            from s22plus_native_adapter_v3 import Adapter
            adapter=Adapter(root,directory/'operation-0001')
            completed=adapter.android_transfer_completed(read(directory/'operation-0001/operation.json'))
        mainline.validate_task(root,task,live=True,recovery=recovery or completed,require_android=not completed)
    approved=None
    if approval and task['recovery_mode']=='automatic':
        # A session run carries the cycle's session approval, never an attended record.
        import s22plus_autonomous_cycle_v1 as cycle
        require(not (base/'operator-approval.json').exists(),'an automatic task has no attended approval record')
        live=not recovery and not (directory/'grant.json').exists()
        value=cycle.validate_session_approval(root,base,live=live)
        approved=pin(base/'session-approval.json')
        require(value['task']==task_pin and value['entry']==entry_pin and value['preceding_closed']==previous_pin and
                value['proposal']==proposal_pin,'session approval does not bind this exact task')
    elif approval:
        approved=pin(base/'operator-approval.json');value=read(verify(approved))
        keys={'task','entry','preceding_closed','selected_returned_approval','actual_user_text','attended'}
        goal_child=mainline.profile.goal_topic(task['N']) is not None
        require(('goal' in value)==goal_child and set(value) in (keys,keys|{'series','step'},keys|{'goal','step'}) and
            value['task']==task_pin and value['entry']==entry_pin and value['preceding_closed']==previous_pin and
            (goal_child or value['selected_returned_approval']==proposal['approval']) and value['attended'] is True and
            type(value['actual_user_text']) is str and 0<len(value['actual_user_text'].strip())<=4096,
            'actual finite attended mainline approval is absent or differs')
        if mainline.profile.backup_image(task['N']) or mainline.profile.m4_image(task['N']):
            require(set(value)==keys and value['actual_user_text']==proposal['approval'],'exact attended backup approval required')
        if mainline.profile.ro_pid1(task['N']):
            require('series' not in value and value['actual_user_text'].strip()==proposal['approval'],
                    'exact returned single-operation PID1 approval required')
        if goal_child:
            if recovery or (directory/'grant.json').exists():
                grant=read(directory/'grant.json')
                claim=read(verify(grant['goal_claim']))
                require(claim['task']==task_pin and claim['goal']==value['goal'] and claim['ordinal']==value['step']
                        and claim['previous']==previous_pin, 'recovery belongs to a different goal child')
                statement=claim['actual_user_text']
            else:
                import s22plus_mainline_goal_v1 as goal
                statement=goal.select(root,value['goal'],value['step'],task_pin,previous_pin)['actual_user_text']
            require(value['actual_user_text']==value['selected_returned_approval']==statement,
                    'actual returned goal approval differs')
        elif 'series' in value:
            # One returned series approval covers this exact task as its named step.
            import s22plus_mainline_series_v1 as series
            _,_,returned=series.bind_step(root,value['series'],value['step'],kind='mainline',task=task,
                task_pin=task_pin,preceding_closed=previous_pin)
            require(value['actual_user_text']==returned['actual_user_text'],'series approval text differs')
        else:
            # A series approval never stands in for a single-run approval.
            require(not mainline.profile.station_board(task['N']),
                    'MAC station candidates need their attended series approval')
            require('MAINLINE GOAL' not in value['actual_user_text'].upper() and
                    'MAINLINE SERIES' not in value['actual_user_text'].upper(),
                'a series approval is not a single-run mainline approval')
    return dict(base=base,directory=directory,task=task_pin,task_value=task,entry=entry_pin,
        entry_args=['start',str(directory/'task.json')],review=declaration_pin,approval=approved,
        preceding_closed=previous_pin,namespace=selected.NAMESPACE,operation=selected.OPERATION)


def start(root,task_path):
    from s22plus_approved_terminal_tasks_v1 import verify_bridge,DISPATCH
    from s22plus_native_session_v3 import Session,prepare_operation
    from s22plus_native_adapter_v3 import Adapter
    root=Path(root);task_path=private_path(root,task_path);base=task_path.parent.parent
    require(base.parent==root/'workspace/private/outputs' and task_path==base/'task-1/task.json',
            'mainline entry task path differs')
    bound=bundle(root,base,current=True,approval=True)
    intent=read(base/DISPATCH/'intent.json')
    require(intent['task']==bound['task'] and intent['entry']==bound['entry'] and
        intent['approval']==bound['approval'] and intent['entry_review']==bound['review'] and
        intent['command']==['/usr/bin/python3',str(root/ENTRY),'start',str(task_path)],
        'mainline entry lacks its exact connector dispatch')
    verify_bridge(root,expected=intent['bridge_review'])
    require(not (task_path.parent/'grant.json').exists() and not list(task_path.parent.glob('operation-*')),
            'mainline entry was already attempted')
    approved=read(verify(bound['approval']))
    publish(base/'mainline-entry-intent.json',dict(dispatch=pin(base/DISPATCH/'intent.json'),
        task=bound['task'],entry=bound['entry'],approval=bound['approval']))
    if bound['task_value']['recovery_mode']=='automatic':
        grant=mainline.open_grant(root,task_path,returned_approval=approved['grant_line'],
            operator_statement=approved['grant_line'],session_approval=bound['approval'])
        publish(base/'opened-grant.json',dict(grant=grant,approval=bound['approval'],terminal_entry_point=bound['entry']))
        directory=prepare_operation(root,Path(grant['path']),operation=bound['operation'],
            adapter=Adapter(root,task_path.parent))
        # The reviewed runner's original-A path; a physical-recovery request is a session stop condition.
        return Session(root,directory,Adapter(root,directory)).execute(attended=False)
    goal_claim=None
    if 'goal' in approved:
        import s22plus_mainline_goal_v1 as goal
        goal_claim=goal.reserve(root,approved['goal'],approved['step'],bound['task'],bound['preceding_closed'])
        claimed=None
    elif 'series' in approved:
        # The step is consumed before its grant opens and never released: no grant
        # exists outside a claim, and a failed grant leaves a claimed step unrun.
        import s22plus_mainline_series_v1 as series
        claimed=series.claim(root,approved['series'],approved['step'],subject=bound['task'],
                     closed_path=task_path.parent/'closed.json')
    else:
        claimed=None
    grant=mainline.open_grant(root,task_path,returned_approval=approved['selected_returned_approval'],
        operator_statement=approved['actual_user_text'],series_claim=claimed,goal_claim=goal_claim)
    publish(base/'opened-grant.json',dict(grant=grant,approval=bound['approval'],terminal_entry_point=bound['entry']))
    directory=prepare_operation(root,Path(grant['path']),operation=bound['operation'],
        adapter=Adapter(root,task_path.parent))
    return Session(root,directory,Adapter(root,directory)).execute(attended=True)


def main():
    rows=dict(line.split(':',1) for line in Path('/proc/self/status').read_text().splitlines() if ':' in line)
    require(os.getuid()==os.geteuid()==1000 and rows['NoNewPrivs'].strip()=='0' and
        len(sys.argv)==3 and sys.argv[1]=='start','use the exact reviewed ordinary-terminal entry')
    print(canonical(start(ROOT,Path(sys.argv[2]))).decode(),end='')


if __name__=='__main__':main()
