"""Bounded attended FYG8 server goal. No device transport or autonomous launcher."""
import argparse
from dataclasses import dataclass
from pathlib import Path
import re
from typing import Callable

from s22plus_mainline_profile_v1 import (BASE_V1_TOPIC, GOAL_TOPICS as TOPICS, NETWORK_TOPICS, SMP_TOPIC,
                                        goal_topic as topic_of, goal_review, integrated_network)

from s22plus_native_records_v3 import (Journal, SessionError, canonical, clock, host_boot, pin,
                                       private_path, publish, read, require, sync_dir, verify)

SCHEMA = 's22plus-attended-mainline-server-goal-v1'
POLICY = 'docs/operations/S22PLUS_MAINLINE_SERVER_GOAL_V1.md'
SELECTOR = 'workspace/public/src/device-action/bindings/s22plus_approved_terminal_persistent_current.json'
BASELINE = 'workspace/private/outputs/s22plus-ro-pid1-h0-20261202-1/task-1/closed.json'
BASELINE_HASH = 'ff65aff61adda9aa100a78e6e6bfe4e5a1bc311e65a9208e60457be14c641406'
SMP_CLOSED_SHA256 = '3426073d95f9df9a7fdacc32b68022ad12a3e1228704dc67ce784c831bc87381'
M3_CLOSED_SHA256 = 'c4d8773c9cf4c59110a8b067012e281a9aab3afa3476607dda4abc01dd43f33b'
CHAIN = 'workspace/private/runs/s22plus-mainline-server-goal-v1'
NS = 1_000_000_000
SECONDS = 1800


@dataclass(frozen=True)
class Adapter:
    # The validator checks the immutable image, the admitted effects/changes
    # and membership in the exact reviewed capability, including at the effect.
    policy_path: str
    sources: tuple[str, ...]
    bind_image: Callable
    validate: Callable
    # The classifier rederives this child's same-boot functional proof and
    # authorized original return from raw bytes. Unknown results must raise.
    classify: Callable


# Add an entry only when its actual candidate, observer and recovery have
# passed independent execution review. Historical exact APs do not opt in.
import s22plus_mainline_installed_pid1_v1 as pid1

import s22plus_mainline_installed_network_v1 as network
import s22plus_mainline_base_v1 as base_v1
import s22plus_mainline_smp_v1 as smp_v1
import s22plus_mainline_m2_v1 as m2_owner
import s22plus_mainline_m3_v1 as m3_owner
import s22plus_mainline_wifi_ten_v1 as wifi_ten_owner
import s22plus_mainline_profile_v1 as profile

NETWORK = Adapter(network.POLICY, network.SOURCES, network.binding, network.validate, network.classify)
ADAPTERS: dict[str, Adapter] = {
    'installed-wifi': NETWORK,
    'installed-lan-ssh': NETWORK,
    'installed-pid1': Adapter(pid1.POLICY, pid1.SOURCES, pid1.binding, pid1.validate, pid1.classify),
}


def reviewed(root, path, owner):
    """Return an owner only for a complete current independent review."""
    try:
        review = read(root / path)
        if (set(review) == {'schema', 'verdict', 'scope', 'sources', 'reviewer', 'findings'}
                and review['schema'] == profile.REVIEW_SCHEMA
                and review['verdict'] == 'PASS_GO' and review['scope'] == owner.SCOPE
                and review['findings'] == []
                and isinstance(review['reviewer'], str) and review['reviewer'].strip()
                and review['sources'] == owner.source_pins(root)):
            return Adapter(owner.POLICY, owner.SOURCES, owner.binding, owner.validate, owner.classify)
    except (OSError, ValueError, TypeError, KeyError):
        pass
    return None


def reviewed_base_v1(root):
    return reviewed(root, profile.BASE_V1_REVIEW, base_v1)


def reviewed_smp_v1(root):
    if smp_v1.IMAGE_SHA is None:
        return None
    return reviewed(root, profile.SMP_REVIEW, smp_v1)


if (base_adapter := reviewed_base_v1(profile.ROOT)) is not None:
    ADAPTERS[BASE_V1_TOPIC] = base_adapter
if (smp_adapter := reviewed_smp_v1(profile.ROOT)) is not None:
    ADAPTERS[SMP_TOPIC] = smp_adapter

# Completed predecessors keep their decoder after shared sources move on, as
# Only load the physical M2 module when its independently published review exists.
if (profile.ROOT/profile.M2_REVIEW).is_file():
    if (m2_adapter := reviewed(profile.ROOT, profile.M2_REVIEW, m2_owner)) is not None:
        ADAPTERS[profile.M2_TOPIC] = m2_adapter

# installed-pid1 and the network child do. This only rederives a closed
# owner's verdict from its sealed captures. It never admits a new operation:
# prepare/select/guard and task creation still require ADAPTERS.
if (m3_adapter := reviewed(profile.ROOT, profile.M3_REVIEW, m3_owner)) is not None:
    ADAPTERS[profile.M3_TOPIC] = m3_adapter


if (wifi_adapter := reviewed(profile.ROOT, profile.LONG_REVIEW, wifi_ten_owner)) is not None:
    ADAPTERS[profile.LONG_TOPIC] = wifi_adapter


COMPLETED: dict[str, Adapter] = {
    profile.LONG_TOPIC: Adapter(wifi_ten_owner.POLICY, wifi_ten_owner.SOURCES, wifi_ten_owner.binding, wifi_ten_owner.validate, wifi_ten_owner.classify),
    profile.M3_TOPIC: Adapter(m3_owner.POLICY, m3_owner.SOURCES, m3_owner.binding, m3_owner.validate, m3_owner.classify),
    profile.M2_TOPIC: Adapter(m2_owner.POLICY, m2_owner.SOURCES, m2_owner.binding, m2_owner.validate, m2_owner.classify),
    BASE_V1_TOPIC: Adapter(base_v1.POLICY, base_v1.SOURCES, base_v1.binding, base_v1.validate, base_v1.classify),
    SMP_TOPIC: Adapter(smp_v1.POLICY, smp_v1.SOURCES, smp_v1.binding, smp_v1.validate, smp_v1.classify),
}


def decoder(topic):
    """The reviewed adapter, else the completed-predecessor decoder."""
    require(topic in TOPICS and (topic in ADAPTERS or topic in COMPLETED), 'no reviewed topic decoder')
    return ADAPTERS.get(topic) or COMPLETED[topic]


def enrolled(topic):
    require(topic in TOPICS and topic in ADAPTERS, 'no reviewed physical topic adapter')
    return ADAPTERS[topic]


def next_topic(completed):
    require(type(completed) is int and 0 <= completed <= len(TOPICS), 'invalid goal progress')
    return TOPICS[completed] if completed < len(TOPICS) else None


def advance(completed, topic, verdict):
    require(topic == next_topic(completed) and topic is not None, 'unproved goal prerequisite')
    if topic == 'installed-wifi' and verdict == 'proved-both-network-topics':
        return completed + len(NETWORK_TOPICS)
    require(verdict in ('proved', 'expected-negative'), 'unresolved device outcome')
    return completed + int(verdict == 'proved')


def _unproved_recovery_claims(*records):
    # For SMP negatives, dispatch and arrival observations can survive. Proof
    # fields for the mechanism or trigger may only report false.
    for record in records:
        for name, value in record.items():
            words = set(name.split('_'))
            if words & {'proof', 'proved', 'proven'} and (
                    words & {'fallback', 'trigger'} or
                    'automatic' in words and words & {'recovery', 'download', 'return'}):
                if value is not False:
                    return False
    return True


def _check_smp_pre_permit_recovery(root, op, operation, terminal, closed, rows, stops):
    """Validate the recovered SMP negative as a predecessor."""
    unresolved = 'previous journal is unresolved'
    require(topic_of(operation['N']) == SMP_TOPIC and operation['operation'] == profile.OPERATION
            and terminal.get('operation_record') == closed['operation'] and len(stops) == 1
            and stops[0]['data'].get('error_type') == 'SmpPrePermitStop'
            and closed['recovered'] is terminal['recovered'] is True
            and _unproved_recovery_claims(closed, terminal, terminal['mainline']), unresolved)

    from s22plus_mainline_ufs_access_v1 import RETURN_EVENT, rederive_smp_close
    from s22plus_native_adapter_v3 import Adapter
    from s22plus_native_session_v3 import Step

    effects = [row for row in rows if row['event'] == 'effect-intent']
    require([(row['data']['step'], row['data']['action'], row['data']['role']) for row in effects] ==
            [('android-download', 'download', 'A'), ('install-native-first', 'transfer', 'N'),
             ('recover-android', 'transfer', 'A')]
            and not any(row['event'] == RETURN_EVENT or
                        row['event'] == 'step-complete' and row['data'].get('step') == profile.SELECTION
                        for row in rows), unresolved)
    download, native, android = effects
    stop = stops[0]
    require(native['sequence'] < stop['sequence'] < android['sequence']
            and download['data']['recovery'] is native['data']['recovery'] is False
            and android['data']['recovery'] is True, unresolved)

    adapter = Adapter(root, op)
    facts = terminal['mainline']
    require(not (adapter.folder(profile.SELECTION)/'control-intent.json').exists(), unresolved)
    smp = rederive_smp_close(adapter, operation)
    cpu_result = smp['cpu']['cpu_result']
    require(facts.get('smp_pre_permit_close') == smp['close']
            and facts.get('smp_cpu') == dict(cpu=smp['cpu'], complete=smp['complete'])
            and facts.get('smp_cpu_result') == cpu_result and cpu_result in smp_v1.NEGATIVE
            and closed['scientific_status'] == 'SMP_' + cpu_result
            and native['boottime_ns'] <= read(verify(smp['close']))['finished_ns'] <= stop['boottime_ns'],
            unresolved)
    rollback = adapter.recover_transfer_result(Step('recover-android', 'transfer', 'A'), operation)
    completed = [row for row in rows if row['event'] == 'step-complete' and
                 (row['sequence'] > stop['sequence'] or row['data'].get('step') in ('recover-android', 'recovery-health'))]
    require(terminal['terminal_step'] == 'recovery-health'
            and terminal['terminal_result'] == pin(op/'recovery-health.json')
            and [row['data'] for row in completed] ==
                [dict(step='recover-android', result=pin(op/'recover-android.json')),
                 dict(step='recovery-health', result=terminal['terminal_result'])]
            and completed[0]['sequence'] > android['sequence']
            and read(op/'recover-android.json') == rollback, unresolved)
    # The dispatch path is recorded on the A launch. It says nothing about
    # which mechanism brought the handset into Download.
    return 'automatic-owner' if 'recovery_window' in read(verify(rollback['launch'])) else 'attended-recover'


def checked_closure(root, receipt):
    """Reopen the original owner's closure and project derived mainline facts."""
    path = private_path(root, receipt['path'])
    require(path.name == 'closed.json' and path.parent.name == 'task-1' and
            path.parent.parent.parent == root/'workspace/private/outputs', 'foreign closure directory')
    closed = read(verify(receipt))
    task_pin = pin(path.parent/'task.json')
    task = read(verify(task_pin))
    op = path.parent/'operation-0001'
    require(closed['task'] == task_pin and closed['operation'] == pin(op/'operation.json') and
            closed['current_android_terminal'] == pin(op/'terminal.json'), 'closure/task/owner mismatch')
    terminal = read(op/'terminal.json')
    operation = read(op/'operation.json')
    before_transfer = receipt['sha256'] == m2_owner.PRETRANSFER_CLOSED
    require(operation['task'] == task_pin and operation['grant'] == closed['grant'] == terminal['grant']
            and operation['N'] == task['N'] and operation['A'] == task['A']
            and closed['terminal_state'] == terminal['terminal_state'] == 'ANDROID_CLOSED_HEALTHY'
            and terminal['research_closed'] is True and closed['original_N_transfers_total'] == (0 if before_transfer else 1)
            and closed['original_A_transfers_total'] == 1 and closed['scientific_status'] == terminal['mainline']['status']
            and terminal['mainline']['original_a_return_proved'] is True, 'previous child or original A unproved')
    require((op/'journal').is_dir(), 'previous journal missing')
    rows = Journal(op/'journal').rows()
    require(len(rows) == closed['journal_rows'] and
            pin(op/'journal'/f'{len(rows)-1:04d}.json') == closed['journal_tail'], 'previous journal is unresolved')
    stops = [row for row in rows if row['event'] == 'stopped']
    facts = terminal['mainline']
    smp_negative = (
        facts['status'] in smp_v1.NEGATIVE_STATUSES or facts.get('smp_cpu_result') in smp_v1.NEGATIVE)
    check_recovery = bool(stops) or smp_negative
    from device_action_raw_capture_v1 import RawCaptureError
    from s22plus_native_target_io_v3 import health_projection
    try:
        if before_transfer:
            require(check_recovery, 'missing pre-transfer stop')
            attribution = m2_owner.check_pretransfer_recovery(root, op, operation, terminal, closed, rows)
        elif receipt['sha256'] == m2_owner.FIRST_CLOSED:
            require(check_recovery, 'missing historical M2 stop')
            attribution = m2_owner.check_first_recovery(root, op, operation, terminal, closed, rows)
        elif receipt['sha256'] == wifi_ten_owner.WARM_CLOSED:
            require(check_recovery, 'missing historical Wi-Fi stop')
            attribution = wifi_ten_owner.check_warm_recovery(root, op, operation, terminal, rows)
        elif check_recovery:
            attribution = _check_smp_pre_permit_recovery(root, op, operation, terminal, closed, rows, stops)
        final = read(verify(terminal['terminal_result']))
        health = read(verify(final['health']))
        require(Path(terminal['terminal_result']['path']).parent == op and
                Path(final['health']['path']).is_relative_to(op) and health['rooted_android_health'] is True
                and health_projection(health['captures'], task['target'], task['A']) == health,
                'final health does not belong to this owner')
        if check_recovery:
            health_path = Path(final['health']['path'])
            require(health_path.is_relative_to(op/'io-recovery-health') and
                    all(Path(capture['path']).parent == health_path.parent for capture in health['captures']) and
                    health['boot_id_sha256'] != read(op/'io-preflight'/'health.json')['boot_id_sha256'],
                    'final health is foreign or reused the initial Android boot')
            terminal = dict(terminal, mainline=dict(terminal['mainline'], recovery_attribution=attribution))
    except (OSError, ValueError, KeyError, TypeError, RawCaptureError) as error:
        if check_recovery:
            raise SessionError('previous journal is unresolved') from error
        raise
    return task, operation, terminal


def baseline(root):
    receipt = pin(root/BASELINE)
    require(receipt['sha256'] == BASELINE_HASH, 'read-only PID 1 baseline changed')
    return receipt


def edge_path(root, previous):
    require(re.fullmatch('[0-9a-f]{64}',previous['sha256']), 'invalid predecessor digest')
    return private_path(root,root/CHAIN/previous['sha256'],exists=False)


def tip(root):
    previous=baseline(root)
    visited=set()
    while edge_path(root,previous).exists():
        require(previous['sha256'] not in visited,'cyclic goal chain')
        visited.add(previous['sha256'])
        edge=read(edge_path(root,previous))
        require(edge['previous']==previous,'goal chain edge mismatch')
        child=private_path(root,edge['task']['path'])
        require(pin(child)==edge['task'],'goal child changed')
        closed=child.parent/'closed.json'
        require(closed.is_file(),'reserved goal child has no healthy closure; continue host work only')
        previous=pin(closed)
    return previous


def progress(root, previous):
    """Follow exact predecessor links across sessions. A renewal buys time,
    never a fresh milestone or a reusable AP."""
    first = baseline(root)
    chain = []
    seen = set()
    while previous != first:
        require(previous['sha256'] not in seen, 'cyclic predecessor chain')
        seen.add(previous['sha256'])
        task, op, terminal = checked_closure(root, previous)
        topic = topic_of(task['N'])
        if topic==profile.LONG_TOPIC and topic not in ADAPTERS:
            require(previous['sha256'] in (wifi_ten_owner.WARM.predecessor, wifi_ten_owner.WARM_CLOSED),
                    'unknown historical ten-minute closure')
        if topic == profile.M3_TOPIC and topic not in ADAPTERS:
            require(previous['sha256'] == M3_CLOSED_SHA256, 'unknown completed M3 predecessor')
        if topic == SMP_TOPIC and topic not in ADAPTERS:
            require(previous['sha256'] == SMP_CLOSED_SHA256, 'unknown completed SMP predecessor')
        require(topic in ADAPTERS or topic in COMPLETED, 'previous topic lacks a reviewed decoder')
        if topic == profile.M2_TOPIC and topic not in ADAPTERS:
            require(previous['sha256'] in (m2_owner.FIRST_CLOSED,m2_owner.PRETRANSFER_CLOSED,m3_owner.PREDECESSOR),
                    'unknown completed M2 predecessor')
        grant = read(verify(op['grant']))
        claim = read(verify(grant['goal_claim']))
        require(claim['task'] == op['task'] and claim['topic'] == topic and
                read(edge_path(root,claim['previous']))==claim, 'claim/child chain mismatch')
        child = Path(previous['path']).parent.parent
        link = read(child/'connector-preparation.json')
        require(link['task'] == op['task'] and link['preceding_closed'] == claim['previous'],
                'predecessor differs from the execution owner')
        if previous['sha256']==wifi_ten_owner.WARM.predecessor:
            require(topic==profile.LONG_TOPIC and claim['previous']['sha256']==M3_CLOSED_SHA256,
                    'wrong original thermal-stop predecessor')
        if previous['sha256'] == wifi_ten_owner.WARM_CLOSED:
            require(topic == profile.LONG_TOPIC and claim['previous']['sha256'] == wifi_ten_owner.WARM.predecessor,
                    'wrong pre-send stop predecessor')
            verdict = 'expected-negative'
        elif previous['sha256'] == m2_owner.PRETRANSFER_CLOSED:
            require(topic == profile.M2_TOPIC and claim['previous']['sha256'] == m2_owner.FIRST_CLOSED,
                    'different M2 pre-transfer predecessor')
            verdict = 'recovered-no-proof'
        elif previous['sha256'] == m2_owner.FIRST_CLOSED:
            require(topic == profile.M2_TOPIC and claim['previous']['sha256'] == SMP_CLOSED_SHA256,
                    'first M2 incident has a different predecessor')
            verdict = 'recovered-no-proof'
        else:
            verdict = decoder(topic).classify(root, op, terminal)
        if verdict == 'proved-both-network-topics':
            scope = read(verify(claim['goal']))
            require(integrated_network(task['N']) and all(t in scope['topics'] for t in NETWORK_TOPICS),
                    'combined network result outside its original scope')
        chain.append((topic, verdict))
        previous = claim['previous']
    checked_closure(root, first)
    done = 0
    for topic, outcome in reversed(chain):
        if outcome == 'recovered-no-proof':
            require(topic == next_topic(done) == profile.M2_TOPIC, 'wrong milestone for recovered M2')
        else:
            done = advance(done, topic, outcome)
    return done


def boundary(root, topics):
    return dict(policy=pin(root/POLICY), bridge=pin(root/SELECTOR),
                controller=pin(root/'workspace/public/src/scripts/revalidation/s22plus_mainline_goal_v1.py'),
                reviews={topic:pin(root/goal_review(topic)) for topic in topics})


def expected_approval(parent, receipt):
    return (f"APPROVE S22PLUS MAINLINE GOAL V1 {receipt['sha256']} "
            f"{parent['attempts']}operations {parent['seconds']}s attended")


def location(root, path):
    path = private_path(root,path,exists=False)
    require(path.parent == root/'workspace/private/outputs' and
            re.fullmatch(r's22plus-server-goal-[0-9]{8}-[0-9]+',path.name), 'wrong goal directory')
    return path


def m2_parent_scope(topics, attempts):
    if profile.LONG_TOPIC in topics:
        require(tuple(topics)==(profile.LONG_TOPIC,) and type(attempts) is int and attempts==1,
                'Wi-Fi ten-minute parent must be one dedicated operation')
    if profile.M3_TOPIC in topics:
        require(tuple(topics) == (profile.M3_TOPIC,) and type(attempts) is int and attempts == 1,
                'M3 requires a separately returned one-operation parent')
    if profile.M2_TOPIC in topics:
        require(tuple(topics) == (profile.M2_TOPIC,) and type(attempts) is int and attempts == 1,
                'M2 requires a separately returned one-operation parent')


def prepare(root, directory, previous, topics, attempts, seconds):
    root = Path(root).resolve(strict=True)
    directory = location(root,directory)
    require(previous==tip(root),'stale goal predecessor')
    done = progress(root,previous)
    require(topics and tuple(topics)==TOPICS[done:done+len(topics)] and all(t in ADAPTERS for t in topics),
            'selected topic capability is not enrolled')
    if ADAPTERS.get('installed-wifi') is NETWORK and set(topics).intersection(NETWORK_TOPICS):
        require(all(t in topics for t in NETWORK_TOPICS), 'both stages belong to the single integrated child')
    require(type(attempts) is int and 0 < attempts and type(seconds) is int and SECONDS < seconds,
            'positive finite count and full recovery window required')
    m2_parent_scope(topics,attempts)
    if profile.LONG_TOPIC in topics:
        require(previous['sha256']==wifi_ten_owner.PREDECESSOR, 'Wi-Fi successor requires the exact recovered pre-send stop')
    if profile.M3_TOPIC in topics:
        require(previous['sha256'] == m3_owner.PREDECESSOR, 'M3 requires healthy M2 PASS')
    if profile.M2_TOPIC in topics:
        require(previous['sha256'] == m2_owner.PRETRANSFER_CLOSED, 'fresh M2 requires recovered pre-transfer stop')
    task, _, _ = checked_closure(root,previous)
    now = clock()
    parent = dict(schema=SCHEMA, topics=list(topics), boundary=boundary(root,topics), target=task['target'],
                  lane=task['lane'], A=task['A'], first=previous, host_boot=host_boot(), created=now,
                  expires=now+seconds*NS, seconds=seconds, attempts=attempts)
    directory.mkdir(mode=0o700)
    receipt=publish(directory/'goal.json',parent)
    return dict(goal=receipt,approval=expected_approval(parent,receipt),grants_device_authority=False)


def authorized(root, receipt):
    file = verify(receipt)
    directory = location(root,file.parent)
    require(file == directory/'goal.json','invalid parent filename')
    parent = read(file)
    ts = parent['topics']
    require(parent['schema']==SCHEMA and type(ts) is list and ts and ts[0] in TOPICS and
            tuple(ts)==TOPICS[TOPICS.index(ts[0]):TOPICS.index(ts[0])+len(ts)] and
            all(t in ADAPTERS for t in ts) and parent['boundary']==boundary(root,ts),
            'parent capabilities or execution boundary changed')
    require(type(parent['attempts']) is int and parent['attempts']>0 and type(parent['seconds']) is int
            and parent['seconds'] > SECONDS and parent['expires']==parent['created']+parent['seconds']*NS
            and host_boot()==parent['host_boot'] and parent['created'] <= clock() < parent['expires']
            and not (directory/'withdrawn.json').exists(),'goal exhausted, expired or withdrawn')
    m2_parent_scope(ts,parent['attempts'])
    if profile.LONG_TOPIC in ts:
        require(parent['first']['sha256']==wifi_ten_owner.PREDECESSOR, 'ten-minute Wi-Fi parent predecessor differs')
    if profile.M3_TOPIC in ts:
        require(parent['first']['sha256'] == m3_owner.PREDECESSOR, 'wrong M3 parent predecessor')
    if profile.M2_TOPIC in ts:
        require(parent['first']['sha256'] == m2_owner.PRETRANSFER_CLOSED, 'wrong fresh M2 parent predecessor')
    approval=read(directory/'operator-approval.json')
    statement=expected_approval(parent,receipt)
    require(approval==dict(goal=receipt,actual_user_text=statement,attended=True),'actual attended parent approval required')
    return parent, directory, statement


def claim_path(base, index):
    require(type(index) is int and index >= 0,'invalid goal ordinal')
    return base/f'claim-{index:06d}.json'


def select(root, receipt, index, task_pin, previous):
    parent, base, statement = authorized(root,receipt)
    path=claim_path(base,index)
    require(index < parent['attempts'] and not path.exists() and clock()+SECONDS*NS<=parent['expires'],
            'goal slot unavailable or insufficient recovery time')
    expected=parent['first']
    if index:
        prior=read(claim_path(base,index-1))
        require(prior['ordinal']==index-1 and prior['goal']==receipt,'prior goal ordinal mismatch')
        expected=pin(Path(prior['task']['path']).parent/'closed.json')
    require(previous==expected==tip(root),'wrong predecessor for goal ordinal or current device chain')
    prior_task, _, _ = checked_closure(root,previous)
    task_path=private_path(root,task_pin['path'])
    task=read(verify(task_pin))
    require(task_path.name=='task.json' and task_path.parent.name=='task-1' and
            task_path.parent.parent.parent==root/'workspace/private/outputs','wrong child directory')
    topic=topic_of(task['N'])
    if integrated_network(task['N']):
        require(all(t in parent['topics'] for t in NETWORK_TOPICS), 'combined child requires both network effects')
    require(topic in parent['topics'] and topic==next_topic(progress(root,previous)) and
            task['A']==prior_task['A']==parent['A'] and task['target']==prior_task['target']==parent['target']
            and task['lane']==prior_task['lane']==parent['lane'] and task['review']==parent['boundary']['reviews'][topic]
            and task['seconds']==SECONDS and task['operation_budget']==1 and task['recovery_mode']=='attended',
            'topic, capability, target or recovery differs')
    ADAPTERS[topic].validate(root,task)
    return dict(goal=receipt,ordinal=index,task=task_pin,previous=previous,topic=topic,actual_user_text=statement)


def bind_child(root, receipt, index, directory):
    """Materialize the existing parent's actual statement for the ordinary connector."""
    from s22plus_mainline_terminal_v1 import bundle
    bound = bundle(root, directory, current=False, approval=False)
    admission = select(root, receipt, index, bound['task'], bound['preceding_closed'])
    statement = admission['actual_user_text']
    record = dict(task=bound['task'], entry=bound['entry'], preceding_closed=bound['preceding_closed'],
                  selected_returned_approval=statement, actual_user_text=statement,
                  attended=True, goal=receipt, step=index)
    path = directory/'operator-approval.json'
    if path.exists():
        require(read(path) == record, 'child already bound to a different approval')
        return pin(path)
    return publish(path, record)


def reserve(root, receipt, index, task_pin, previous):
    import consumed_candidate_registry_v1 as registry
    with registry.target_session_lease(root):
        registry.require_no_f1_owner(root)
        claim=select(root,receipt,index,task_pin,previous)
        parent,base,_=authorized(root,receipt)
        now=clock()
        require(now+SECONDS*NS<=parent['expires'],'insufficient original recovery window')
        record=dict(claim,claimed_ns=now)
        chain=root/CHAIN
        chain.mkdir(mode=0o700,exist_ok=True)
        sync_dir(chain.parent)
        # One global successor per predecessor, even across overlapping parent
        # grants. A crash between these publications leaves a visible pending
        # edge and prevents a different branch or another launch.
        publish(edge_path(root,previous),record)
        return publish(claim_path(base,index),record)


def guard(root, task_pin, grant):
    cp=grant['goal_claim']
    claim=read(verify(cp))
    parent,base,statement=authorized(root,claim['goal'])
    task=read(verify(task_pin))
    topic=topic_of(task['N'])
    if integrated_network(task['N']):
        require(all(t in parent['topics'] for t in NETWORK_TOPICS), 'combined effects exceed this parent')
    require(read(edge_path(root,claim['previous']))==claim,'goal reservation lost its device-chain edge')
    enrolled(topic).validate(root,task)
    require(task['A']==parent['A'] and task['target']==parent['target'] and task['lane']==parent['lane']
            and task['review']==parent['boundary']['reviews'].get(topic), 'effect target or capability differs')
    require(Path(cp['path'])==claim_path(base,claim['ordinal']) and claim['ordinal']<parent['attempts']
            and topic in parent['topics'] and topic==claim['topic'] and claim['task']==task_pin==grant['task']
            and grant['returned_approval']==grant['operator_statement']==claim['actual_user_text']==statement
            and parent['host_boot']==grant['host_boot'] and
            parent['created']<=claim['claimed_ns']<=grant['opened_ns'] and grant['deadline_ns']<=parent['expires'],
            'child differs from its actual attended parent reservation')
    require(clock()<min(grant['deadline_ns'],parent['expires']) and not (base/'withdrawn.json').exists(),
            'goal expired or was withdrawn during validation')


def research_status(root, closed=None):
    # Diagnostic output only. Admission always reconstructs the actual chain.
    try:
        previous = pin(closed.resolve()) if closed else tip(root)
        done = progress(root, previous)
    except (OSError, ValueError, KeyError, TypeError) as error:
        return dict(next_topic=None, physical_hold=str(error), device_actions=0,
                    host_work='Check the journal and compare retained USB and VM reports.')
    topic = next_topic(done)
    host_work = {
        'installed-pid1': 'Verify a single read-only mount and installed PID 1 in the VM.',
        'installed-wifi': 'Bind the station and gateway evidence to the installed-root boot.',
        'installed-lan-ssh': 'Bind authenticated LAN SSH and installed root to the same boot.',
        BASE_V1_TOPIC: 'Qualify shared rails, installed-root USB and LAN SSH, and the final UFS gate sample.',
        SMP_TOPIC: 'Qualify the uncapped Image, both CPU witnesses and the pre-permit fallback path.',
        profile.LONG_TOPIC: 'Qualify ten-minute same-boot station continuity, USB controls and original recovery.',
        profile.M3_TOPIC: 'Measure the bounded CPU load and the three wired SSH phases.',
        profile.M2_TOPIC: 'Verify installed service ownership, three signed SSH slots and original-owner recovery.',
        None: 'Assess resident runtime and recovery on the host for the next server milestone.',
    }
    return dict(completed=TOPICS[:done], next_topic=topic, physical_adapter_enrolled=topic in ADAPTERS,
                host_work=host_work[topic], device_actions=0)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[5])
    sub=parser.add_subparsers(dest='command',required=True)
    status=sub.add_parser('next-topic')
    status.add_argument('--closed',type=Path)
    bind=sub.add_parser('bind-child')
    bind.add_argument('goal',type=Path)
    bind.add_argument('step',type=int)
    bind.add_argument('directory',type=Path)
    prep=sub.add_parser('prepare')
    prep.add_argument('directory',type=Path)
    prep.add_argument('--closed',type=Path,required=True)
    prep.add_argument('--topics',nargs='+',required=True,choices=TOPICS)
    prep.add_argument('--attempts',type=int,required=True)
    prep.add_argument('--seconds',type=int,required=True)
    args=parser.parse_args()
    root=args.root.resolve(strict=True)
    if args.command=='next-topic':
        result=research_status(root,args.closed)
    elif args.command=='bind-child':
        import sys
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'host_tools'))
        result=bind_child(root,pin(args.goal.resolve()),args.step,private_path(root,args.directory))
    else:
        result=prepare(root,args.directory,pin(args.closed.resolve()),args.topics,args.attempts,args.seconds)
    print(canonical(result).decode(),end='')


if __name__=='__main__':
    main()
