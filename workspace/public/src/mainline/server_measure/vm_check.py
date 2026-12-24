"""H0 adapters to the two real Debian SSH fixtures. No live transport or phone client."""
import json
import os
from pathlib import Path
import sys

import client

here = Path(__file__).resolve().parent
src = here.parents[1]


def measure(folder, ssh, profile, seconds):
    raw = client.collect(ssh, client.BIN, profile, seconds)
    (folder/'meter.log').write_text(raw)
    summary = client.parse(raw)
    (folder/'meter.json').write_text(json.dumps(summary,indent=2)+'\n')
    assert summary['uid']==1000 and summary['profile']==profile
    assert all(summary[k]['n']==256 for k in ('wake_pipe_us','sleep_20ms_lateness_us','ssh_echo_us'))
    assert 'ctxt' in summary['per_second'] and summary['cpu_idle_percent']
    if profile=='y2q':
        assert summary['y2q_valid_gauge'] and summary['y2q_cache']['input_uA']
    else:
        assert summary['probe_work_ms'] and summary['history_slots_seen']
    print('meter PASS',profile,summary['release'],summary['seconds'],flush=True)


def prepare(out):
    import gzip
    import subprocess as sp
    sys.path.insert(0,str(src/'platform/base_v2/resident_ram'))
    import server5 as s
    image = out/'s22/capped/vm-short'/s.INITRD
    assert s.sha(image)==(image.parent/'public.sha256').read_text()
    ram = s.sk.unpack(gzip.compress(s.base.unpack_initrd(image),mtime=0))
    module = (out/'kernel/src/lab/model/g0q_wdt_lifecycle.ko').read_bytes()
    assert ram['reg.ko'][0]==(Path(os.environ['D'])/'s22/vm-modules/g0q_wdt_lifecycle.ko').read_bytes()
    ram['reg.ko'] = (module,*ram['reg.ko'][1:])
    probe,*meta = ram['debian/probe.sh']
    assert probe==(s.HERE/'probe.sh').read_bytes()
    probe = probe.decode()
    def mark(label):
        return 'read stamp rest < /proc/uptime; echo '+label+' "$stamp" >> /run/measure-phases\n'
    for label,anchor in [('start','test "$(readlink'),('ssh','test "$(ssh '),('http','wget -q')]:
        assert probe.count(anchor)==1
        probe = probe.replace(anchor,mark(label)+anchor)
    ram['debian/probe.sh'] = ((probe+'\n'+mark('end')).encode(),*meta)
    raw = gzip.decompress(s.sk.archive(ram))
    image.write_bytes(sp.check_output(['zstd','-T1','-5','-c'],input=raw))
    assert raw==s.base.unpack_initrd(image)
    (image.parent/'public.sha256').write_text(s.sha(image))


def g0q():
    # Dedicated SSH smoke test. The full timing qualification is a separate suite.
    from concurrent.futures import ThreadPoolExecutor
    import subprocess
    sys.path.insert(0,str(src/'platform/base_v2/resident_ram'))
    import server5_vm as lab
    vm = lab.vm
    dest = lab.WORK/sys.argv[2]
    def observer(folder,ports,boot,key,due):
        public = vm.host_key(lab.pc.get(vm.LOCAL,ports[4],'/host'),boot,key)
        (folder/'known_hosts').write_bytes(b'ram '+public)
        assert (folder/'known_hosts').read_bytes()==b'ram '+(lab.WORK/'model/host.pub').read_bytes()
        ssh = lab.ssh(folder,ports[5],lab.WORK/'vm-client')
        measure(folder,ssh,'g0q',12)
        with (dest/'phases.log').open('xb') as log:
            subprocess.run(ssh+['cat /run/measure-phases'],stdout=log,timeout=12,check=True)
    jobs = []
    with ThreadPoolExecutor(max_workers=1) as pool:
        def launch(*args):
            if not jobs:
                jobs.append(pool.submit(observer,*args))
        vm.services = launch
        def command(*args):
            cmd, net, ip = lab.harness.command(*args)
            cmd[cmd.index("-m")+1] = "1536"
            return cmd, net, ip
        vm.command = command
        vm.probe.observe_slot = vm.classify.observe_slot = lab.slot
        vm.classify.verdict = lab.repaired
        try:
            vm.run(lab.WORK/'vm-short',dest,'normal',duration=300)
        finally:
            for job in jobs:
                job.result()
        assert len(jobs)==1
        vm.validate(dest,'normal',duration=300)


def y2q():
    # Same two-vCPU DT, original SSH argv and single-use UNIX channel as guest.py.
    # This independent meter test consumes channel 1 in place of the panel exercise.
    base = src/'mainline/s20plus_y2q_h0/base_v1'
    sys.path[:0] = [str(base),str(base/'tests')]
    path = base/'tests/guest.py'
    sys.argv[:] = [str(path),sys.argv[2],'ssh']
    code = path.read_text().split('exec(compile(fixture,')[0]
    space = dict(__file__=str(path),__name__='__main__')
    code = code.replace('from slot import acquire\nslot = acquire()', '')  # caller holds vm3
    exec(compile(code,str(path),'exec'),space)
    program = space['fixture']
    a = program.index("    with (o/'ssh.out')")
    b = program.index('    if case!=',a)
    ssh = program[program.index("['ssh',",a):program.index(',script]',a)]+']'
    program = program[:a]+f"""    os.chdir(o)
    measure(o,{ssh},'y2q',10)
""" + program[b:]
    # This is a separate meter fixture, so verify its receipt on this channel.
    report = next(line for line in program.splitlines() if "assert (o/'ssh.out').read_bytes().startswith" in line)
    program = space['once'](program,report,"            assert (o/'meter.json').is_file()")
    exec(compile(program,str(base/'tests/fixture.py'),'exec'),dict(measure=measure))


if __name__=='__main__':
    if sys.argv[1]=='prepare':
        prepare(Path(sys.argv[2]))
    elif sys.argv[1]=='short':
        g0q()
    elif sys.argv[1]=='y2q':
        y2q()
