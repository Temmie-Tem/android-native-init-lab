"""Validate offline build inputs and replay the limited VM session receipts."""
import json
from pathlib import Path
import re
import sys

from build import LONG, TEN_METER, TEN_UFS, DTB, session_kernel, METER, checked, sha
from mainline.s22plus_wdt_h0 import watchdog_owner as owner
import s22plus_autonomous_cycle_v1 as cycle
import s22plus_autonomous_inspect_v1 as inspect
from s22plus_native_records_v3 import SessionError

CASES = ('normal', 'deny', 'drop', 'few', 'stop', 'loss', 'disconnect', 'service-stop')


def read(p):
    return json.loads(p.read_bytes())


def board_check(base):
    build = read(base/'board/build.json')
    model = read(base/'vm/build.json')
    assert not build['vm'] and model['vm']
    assert build['components']['transport'] == model['components']['transport']
    for key in ('kernel', 'board_dtb'):
        assert build[key] == model[key]
    image = checked(session_kernel(build), build['kernel'])
    assert build.get('idle_mode') == model.get('idle_mode')
    assert build.get('performance') == model.get('performance')
    cpu=build.get('cpu')
    assert cpu==model.get('cpu')
    if cpu is not None:
        import cpu_report
        assert (cpu in cpu_report.CASES or cpu in LONG) and build['performance']=='current' and not build.get('panel_power')
    power = build.get('panel_power')
    assert power == model.get('panel_power')
    if power is not None:
        assert power in owner.PANEL_POWER and build['performance']=='current'
        assert build['idle_mode']=='deep' and build['panel_window']==82
    checked(DTB, build['board_dtb'])
    config = inspect.config_values(inspect.ikconfig(image))
    expect = dict(SMP='y', GUNYAH_WATCHDOG='m', WATCHDOG_CORE='y', WATCHDOG_NOWAYOUT='n',
                  MODULES='y', EXT4_FS='y')
    for key, value in expect.items():
        assert config['CONFIG_'+key] == value
    entries, _ = inspect.initramfs_entries(checked(base/'board/init.cpio.gz',build['initramfs']))
    members = {e['name']: e['data'] for e in entries}
    assert len(members) == len(entries) and not inspect.block_nodes(entries)
    assert not {'stall.ko','disk.ko','station-fixture','identity/client.key'} & set(members)
    for name, digest in build['components'].items():
        assert sha(members[name]) == digest
    assert members['init'] == (base/'board/init').read_bytes()
    assert members['transport'] == (base/'board/transport').read_bytes()
    modules = {}
    for name, data in members.items():
        for _, blob in inspect.elf_modules(data):
            names, unresolved = cycle.modinfo_names(blob)
            assert len(names)==1 and not unresolved
            module = names.pop()
            assert module not in modules and blob == data
            modules[module] = sha(blob)
    assert build.get('panel_window') == model.get('panel_window')
    if build.get('panel_window'):
        expected = owner.PANEL_POWER[power] if power else owner.PANEL_R4
        assert modules['g0q_dsi0_panel_off'] == expected and 'model-panel-result' not in members
        if 'idle_mode' in build:
            assert build['panel_window']==(LONG[cpu]+32 if cpu in LONG else 82) and config['CONFIG_CPU_IDLE']=='y'
            assert config['CONFIG_ARM_PSCI_CPUIDLE']=='y' and 'cpuidle.off=' not in config['CONFIG_CMDLINE']
            assert all(sha(members['pc-power/'+k])==v for k,v in (TEN_METER if cpu in LONG else METER).items())
        else:
            assert build['panel_window'] in (30,45)
    assert modules['g0q_ml030'] in ({TEN_UFS} if cpu in LONG else cycle.UFS_ADMISSION_SHA256)
    assert modules['gunyah_wdt'] in cycle.WATCHDOG_MODULES['gunyah_wdt']
    assert modules['g0q_wdt_lifecycle'] == build['components']['reg.ko']
    missing = sorted(k for k, pins in cycle.WATCHDOG_MODULES.items() if modules.get(k) not in pins)
    return dict(kernel=build['kernel'], board_dtb=build['board_dtb'], initramfs=build['initramfs'],
                config=expect, entries=len(entries), modules=modules, runner_missing=missing,
                vm_initramfs=model['initramfs'], transport=build['components']['transport'])


def verify_run(base, case, image):
    folder = base.parent/'vm'/(base.name+'-'+case)
    row = read(folder/'result.json')
    assert row['case']==case and row['vm'] and not row['physical']
    assert row['kernel']==image['kernel'] and row['initramfs']==image['vm_initramfs']
    serial = checked(folder/'serial.log',row['serial_sha256']).decode(errors='replace')
    active = re.findall(r'BASE_CHECK stage=12 step=(\d+) ok=1 errno=0 ms=(\d+) value=0 (\d+) (\d+) 0',serial)
    assert len(active)==row['active_checks']
    for i, (step, ms, flags, age) in enumerate(active):
        assert int(step)==i and int(flags) in (1, 0x80000001) and int(age)<1000
        if i:
            assert 4000<=int(ms)-int(active[i-1][1])<15000
    assert row['done']==(case=='normal')==((folder/'done.json').is_file())
    long_case = read(base/'board/build.json').get('cpu') in LONG
    mode = read(base/'board/build.json').get('idle_mode')
    panel = 'g0q_dsi0_panel_off' in image['modules']
    if case in ('normal','disconnect'):
        grant = read(folder/'switch-consumed.json')
        permit = read(folder/'consumed.json')
        assert grant['boot']==permit['boot'] and grant['task']==permit['task']
        assert grant['image']==permit['image']==image['vm_initramfs']
        # The runner sees a synthetic route in QEMU. Exercise only the
        # step/terminal decoder, never the handset route acceptance rule.
        try:
            facts = owner._session_proof(folder,dict(end_ns=grant['at']+(780 if long_case else 240)*10**9,panel_r4=panel,idle_mode=mode),
                                         permit,grant,[],permit['route'])
        except SessionError as error:
            assert case=='disconnect' and str(error)=='session loss record differs'
            row['proof']='NO_PROOF'
        else:
            assert case=='normal' and facts['session_end']=='DISARMED'
            assert len(facts['progress_acknowledgements'])==len(active)
            assert row['service_window_ms']>=30000 and row['read_only_seal'] and row['ssh_http_verified']
            if panel:
                from mainline.s22plus_root_handoff_h0 import panel_off
                frame = read(folder/'panel-r4.json')
                assert facts['panel_report']['sha256']==sha((folder/'panel-r4.json').read_bytes())
                power = read(base/'board/build.json').get('panel_power')
                if power:
                    import panel_power
                    assert panel_power.decode(bytes.fromhex(frame['raw']),power)['status']=='VERIFIED'
                else:
                    assert panel_off.decode(bytes.fromhex(frame['raw']),1)['outcome']=='DONE'
                assert row['service_window_ms']>=read(base/'board/build.json')['panel_window']*1000
            if mode:
                from idle_report import decode
                record = read(folder/'idle.json')
                assert facts['idle_report']['sha256']==sha((folder/'idle.json').read_bytes())
                profile=read(base/'board/build.json').get('performance')
                if profile:
                    from idle_report import decode_performance
                    cpu=read(base/'board/build.json').get('cpu')
                    if cpu:
                        import cpu_report
                        measured=cpu_report.measurement(bytes.fromhex(record['raw']),cpu,len(active))
                    else:
                        measured=decode_performance(bytes.fromhex(record['raw']),profile,len(active))
                    assert measured['status']=='MEASURED'
                    if long_case:
                        import sustain
                        row['lan']=sustain.lan(folder, measured)
                        result=None
                    else:
                        assert len(measured['rows'])==5 and all(r['read_errno']==0 for r in measured['rows'])
                        result=measured['idle']
                    assert read(folder/'perf-start.json')['step']==(measured['first_step'] if long_case else result['first_step'])+1
                    probes=sorted(folder.glob('perf-ssh-*/result.json'))
                    assert len(probes)==5 and all(read(p)['status']=='VERIFIED' for p in probes)
                    row['performance']=measured
                else:
                    result = decode(bytes.fromhex(record['raw']),mode,len(active))
                if not long_case:
                    assert result['deep_cpus']==(8 if mode=='deep' else 0)
                    row['modeled_idle']=result
            row['proof']='VM_DISARMED'
    return row


if __name__=='__main__':
    base = Path(sys.argv[1]).resolve()
    image = board_check(base)
    results = [verify_run(base,case,image) for case in CASES]
    print(json.dumps(dict(scope='H0 only',target='SM-S906N/g0q/FYG8',device_actions=0,
                          board=image,virtual_cases=results),indent=2))
