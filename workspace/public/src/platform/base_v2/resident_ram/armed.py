"""Compose the FYG8 early owner and armed finish with the RAM systemd handoff."""
import shutil
import sys

from ram_build import ARMED, HERE, LAB, RAM, WORK, require, sha

sys.path.insert(0, str(HERE.parent/'acm_early/watchdog'))
import early_build
import armed_finish
from early_build import edit


def retain():
    from delivery import prepare_reader
    require(ARMED and WORK != RAM, 'select separate armed scratch')
    for name in ('board','vm','trixie','qemu'):
        if not (WORK/name).exists():
            shutil.copytree(RAM/name,WORK/name,symlinks=True)
    for name,digest in {
        'Image':'3ba97f7c218a4fcea2b1268e144c752b80ef7ce31aaca11c348b604744d86bca',
        'dtb':'2c9f4152421d4dd3be316aa7224b8daa85d1bfdb5ac5ea1b3059171b618e7e19',
        'delivery.json':'de62bca04db72530bc3b40c8d9f354d675a8a0a1c5eff1adc0146ec57d6dc648',
        'board-client.pub':sha(RAM/'board-client.pub'),
        'vm-client.pub':sha(RAM/'board-client.pub'),
        'vm-client':sha(RAM/'board-client'),
    }.items():
        if not (WORK/name).exists():
            shutil.copyfile(RAM/name.replace('vm-client','board-client'),WORK/name)
        require(sha(WORK/name)==digest, 'wrong retained '+name)
    prepare_reader()


def model(ram):
    # The W12 fixture uses the same module ABI on the storage-disabled Image.
    src=LAB.parent/'android-native-init-lab-earlywdt/workspace/private/outputs/s22plus-armed-finish-h0-20261223/vm2'
    for name,file,digest in [
        ('reg.ko','g0q_wdt_lifecycle.ko','98ab154c056fb29913772768afe3f4f73e4c5d5db36979e4ec0ae669e9a1c4ae'),
        ('driver.ko','gunyah_wdt.ko','966256e681b4281f4baf197983dc986dd1c308aa79eb64b46d9361e7dd9a8604')]:
        dst=WORK/file
        if not dst.exists():
            shutil.copyfile(src/file,dst)
        require(sha(dst)==digest,'wrong VM module')
        ram[name]=(dst.read_bytes(),*ram[name][1:])


def overlay(folder, virtual):
    early_build.overlay(folder)
    armed_finish.render(folder,edit)
    if virtual:
        from fixture import instrument
        instrument(folder,True)

    # PID 1 must relinquish the file before close_range, mount moves and exec.
    # Acknowledge receipt only. No service credit or feed until Debian proves
    # progress and the original meter, contact and guardian gates all pass.
    edit(folder/'init.c', ('if(life->permitted && guardian_alive()',
         'if(life->handover==TAKEN && life->permitted && guardian_alive()'))
    edit(folder/'early_wdt.inc',
         ('pid_t wire, pid_t ssh','pid_t wire'),
         ('waitpid(wire,NULL,WNOHANG) ||\n                                       waitpid(ssh,NULL,WNOHANG)',
          'waitpid(wire,NULL,WNOHANG)'),
         ('take_watchdog(const struct meter *m, uint64_t *previous)','take_watchdog(uint64_t *previous)'),
         ('get_nprocs()!=8 || !within_limits(m,NULL)','get_nprocs()!=8 || !life->permitted'),
         ('close(take_socket) || !within_limits(m,NULL)',
          'close(take_socket) || !early_safe() || !fresh(sent,now_ms(),1200)'))
    edit(folder/'init.c', ('bootstrap_wait(32000,0,0)','bootstrap_wait(32000,0)'))
    live=folder/'board_live.inc'
    edit(live,
         ('bootstrap_wait(60000,wire,ssh)','bootstrap_wait(60000,wire)'),
         ('            life->handover=TAKEN;', ''),
         ('    if (battery<0) return 66;', '''    if (battery<0) return 66;
    uint64_t previous;
    int fd=take_watchdog(&previous);
    if (fd<0) return 69;
    life->armed=1;
    life->handover=TAKEN;
    while (!life->health || !life->gauge_end) {
        if (!early_safe() || !in_window(previous,now_ms()) ||
            (!life->health && now_ms()>=103000) || now_ms()>=104000 ||
            waitpid(wire,NULL,WNOHANG) || waitpid(battery,NULL,WNOHANG))
            stop_armed(78);
        usleep(10000);
    }'''),
         ('    while (!life->gauge_end && !life->failed && now_ms()<104000) usleep(10000);',''),
         ('    if (!battery) { helper(parent); gauge(); _exit(54); }','''    if (!battery) {
        helper(parent);
        /* Anchor the 30 s sample schedule to actual service readiness. */
        while (!life->health && !life->stopped && now_ms()<103000) usleep(10000);
        if (!fresh(life->health,now_ms(),5000) || life->stopped) fail_helper();
        gauge();
        _exit(54);
    }'''),
         ('return 67;', 'stop_armed(67);'), ('return 68;', 'stop_armed(68);'),
         ('''    uint64_t previous;
    if (!policies() || !guardian_alive() || !within_limits(&m,&previous)) return 69;
    int fd=take_watchdog(&m,&previous);
    if (fd<0) return 69;
    life->armed=1;''',
          '    if (!policies() || !guardian_alive() || !within_limits(&m,NULL)) stop_armed(69);'),
         ('if (result || !life->armed', 'if (result || life->health<=life->usb || !life->armed'))
