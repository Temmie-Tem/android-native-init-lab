"""Offline BV21 overlay. Only copied, private inputs. No transport or device actions."""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess as sp
import sys

HERE = Path(__file__).resolve().parent
SRC = HERE.parents[3]
LAB = SRC.parents[2]
WORK = LAB/'workspace/private/l2ro'
DONOR = WORK/'donor'
BOARD = WORK/'board'
KERNEL = WORK/'kbuild'
MOD = WORK/'ufs'
sys.path[:0] = [str(HERE.parents[1]), str(SRC), str(SRC/'scripts/revalidation'), str(SRC/'scripts/host_tools')]
from build_l1 import sk, sha, read, only, require
from acm_early.build_early import compile_init


def kbuild(folder):
    sp.run(['make', '-s', '-j3', '-C', WORK/'src', f'O={KERNEL}', f'M={folder}',
            'ARCH=arm64', 'CROSS_COMPILE=aarch64-linux-gnu-', 'modules'], check=True)


def module():
    require(sha(DONOR/'ufs.json') == 'da6fd6ac74391b4d0444ba9c039d05a13644f41a70c1cdc40b60d0b756f5ad7b'
            and sha(DONOR/'last.json') == '6c93b1bf5a255141c5239fce3e53bb88bcbfbeb5fda5f568483174ab3024466e',
            'SMP composite or installed Debian baseline changed')
    for name, expected in read(DONOR/'ufs.json')['rendered'].items():
        src = DONOR/'ufs'/name
        require(src.name == name and sha(src) == expected, 'driver drift '+name)
        shutil.copyfile(src, MOD/name)
    require('G0Q_NATIVE_WRITE' not in (MOD/'Kbuild').read_text(), 'unexpected write branch')
    shutil.copyfile(SRC/'mainline/s22plus_native_data_backup_h0/backup_cdb.h', MOD/'backup_cdb.h')
    shutil.copyfile(HERE/'policy.h', MOD/'policy.h')
    gate = MOD/'g0q_ufs_gate.h'
    text = only(gate.read_text(), '#ifdef __KERNEL__', '#include "policy.h"\n#ifdef __KERNEL__')
    text = only(text, 'if (g0q_gate_scsi_allowed(cmd->cmnd, cmd->cmd_len, lun))',
        '''if (g0q_gate_scsi_allowed(cmd->cmnd, cmd->cmd_len, lun) &&
        ro_scsi(cmd->cmnd, cmd->cmd_len, lun, cmd->sc_data_direction == DMA_FROM_DEVICE,
                cmd->sc_data_direction == DMA_NONE, scsi_bufflen(cmd)))''')
    gate.write_text(only(text, 'if (g0q_gate_devman_allowed(upiu))',
                         'if (g0q_gate_devman_allowed(upiu) && ro_query(upiu))'))

    core = MOD/'ufshcd.c'
    text = only(core.read_text(), 'sdev->use_10_for_ms = 1;', '''sdev->use_10_for_ms = 1;
    /* No sd partition scans of other data LUs. Preserve the device W-LU. */
    if (sdev->lun && sdev->lun < 128) sdev->no_uld_attach = 1;''')
    # The two paths into ufshcd_send_command. Check the composed command
    # before mapping, and recheck the reserved UPIU at queue submission.
    require(text.count('ufshcd_send_command(hba, cmd, hwq);') == 2, 'submission paths')
    text = only(text, 'err = ufshcd_map_sg(hba, cmd);', '''{
        const struct utp_upiu_req *u = ((struct ufshcd_lrb *)scsi_cmd_priv(cmd))->ucd_req_ptr;
        if (u->header.transaction_code != UPIU_TRANSACTION_COMMAND ||
            u->header.lun != ufshcd_scsi_to_upiu_lun(cmd->device->lun) ||
            u->header.flags & UPIU_CMD_FLAGS_WRITE ||
            be32_to_cpu(u->sc.exp_data_transfer_len) != scsi_bufflen(cmd) ||
            memcmp(u->sc.cdb, cmd->cmnd, cmd->cmd_len)) {
            atomic_inc(&g0q_gate.scsi_refused);
            ufshcd_release(hba);
            scsi_build_sense(cmd, 0, ILLEGAL_REQUEST, 0x20, 0);
            scsi_done(cmd);
            return 0;
        }
    }
    err = ufshcd_map_sg(hba, cmd);''')
    anchor = 'ufshcd_add_query_upiu_trace(hba, UFS_QUERY_SEND, lrbp->ucd_req_ptr);'
    core.write_text(only(text, anchor, '''if (!ro_query((const u8 *)lrbp->ucd_req_ptr)) {
        atomic_inc(&g0q_gate.devman_refused);
        cmd->result = DID_ERROR << 16;
        scsi_done(cmd);
        return 0;
    }
    '''+anchor))

    h = MOD/'g0q_handover.c'
    text = only(h.read_text(), '150ULL * NSEC_PER_SEC','8ULL * NSEC_PER_SEC')
    text = only(text, 'work.gpt_rc = read_digest(file, 1, 3 * G0Q_BLOCK, work.gpt, until);',
        '''set_disk_ro(disk, true);
    if (!bdev_read_only(file_bdev(file)) || work.lu0_block != 4096 ||
        get_capacity(disk) != 62305280ULL * 8) {
        fput(file);
        rc = -ESTALE;
        goto out_host;
    }
    work.gpt_rc = read_digest(file, 1, 3 * G0Q_BLOCK, work.gpt, until);''')
    # No access to the historical ML060 gap. Require both complete GPT regions.
    def array(data):
        return '{'+','.join(map(str,data))+'}'
    checks = []
    for lba, count, name, digest in [(0,6,'primary-six','23c956672132ef42709a7e3c76ebcdb4900c3e9c453dc077c52046409b4327e4'),
                                    (62305271,9,'backup-nine','cd59cb9e07c3a7c6dd5940f72912d7e36e7ea4b11f1c455d2eed451376c36a4a')]:
        path = WORK.parent/'l2'/(name+'-proposed.bin')
        require(sha(path)==digest, 'private GPT copy')
        checks.append(f'''if (!work.block_rc) {{
        const u8 expected[32] = {array(bytes.fromhex(digest))};
        work.block_rc = read_digest(file, {lba}, {count} * G0Q_BLOCK, work.block, until);
        if (!work.block_rc && memcmp(work.block, expected, 32)) work.block_rc = -ESTALE;
    }}''')
    text = only(text, 'work.block_rc = read_digest(file, G0Q_TEST_LBA, G0Q_BLOCK, work.block, until);',
                'work.block_rc = work.gpt_rc;\n    '+'\n    '.join(checks))
    text = only(text, 'if (n == bytes)\n\t\tsha256(buf, bytes, digest);',
        '''if (n == bytes && digest == work.sb && (get_unaligned_le32(buf+1120) & 4))
        n = -EUCLEAN;
    if (n == bytes) sha256(buf, bytes, digest);''')
    h.write_text(text)
    part = MOD/'partition_receipt.h'
    part.write_text(only(part.read_text(), 'dev_t dev = 0;', '''dev_t dev = 0;
    if (READ_ONCE(out.sb_rc) == -EUCLEAN) return -EUCLEAN;'''))
    header = MOD/'g0q_native_mount.h'
    tx = header.read_text()
    uuid = bytes(int(x,16) for x in re.findall('0x(..)',tx.split('g0q_native_uuid[16] = {')[1].split('};')[0]))
    require(len(uuid)==16, 'fs UUID')
    (WORK/'uuid').write_bytes(uuid)
    pin = bytes.fromhex(read(DONOR/'last.json')['proof']['post_block'])
    require(len(pin)==32, 'superblock')
    start = tx.index('static const u8 g0q_super_pinned')
    header.write_text(tx[:start]+'static const u8 g0q_super_pinned[32] = '+array(pin)+';\n'+tx[tx.index('};',start)+3:])
    kbuild(MOD)
    ko = MOD/'g0q_ml030.ko'
    symbols = sp.check_output(['aarch64-linux-gnu-nm',ko], text=True)
    require('__param_handoff_final_gate' in symbols and '__param_handoff_partition' in symbols and
            not re.search(r'g0q_(native_write|gate_write_window|m4_open)', symbols), 'driver symbols')
    sp.run(['file',ko],check=True)


def board():
    src = DONOR/'station'
    info = read(src/'build-sk02.json')
    require(sha(src/'build-sk02.json') == 'b088921ff9b4703f8e7c285b6c4a805e2ed54450e99c1b8758f90862976a7a7c'
            and not info['vm'] and info['credentials']=='PROVISIONED' and info['duration']==1800
            and info['wire']=='BV21' and info['scale']==1 and info['kernel']==sha(WORK/'kernel')
            and info['dtb']==sha(WORK/'dtb') and info['archive']==sha(src/'init.cpio.gz')
            and info['transport']==sha(src/'transport'),'early ACM donor')
    for name, digest in info['generated'].items():
        require(sha(src/name)==digest and Path(name).name==name, name)
        shutil.copyfile(src/name, BOARD/name)
    # Share just the exact GPT/device check. No write window or nonce code.
    identity = (HERE.parent/'mount.inc').read_text().split('/* The qualified profile')[0]
    identity = identity.replace('../../../native-init/', '')
    (BOARD/'identity.inc').write_text(identity)
    shutil.copyfile(HERE/'observe.inc',BOARD/'observe.inc')
    c=(src/'init.c').read_text()
    c=only(c,'static void first_request(void)', '#include "observe.inc"\nstatic void first_request(void)')
    c=only(c,'    memcpy(packet+57,peer.task,32);','''    struct timespec floor={60,0};
    if(clock_nanosleep(CLOCK_BOOTTIME,TIMER_ABSTIME,&floor,NULL)||now_ms()>=93000)_exit(89);
    acm_note("l2-start",1);
    int storage=ro_observe(packet+25);
    memcpy(packet+57,peer.task,32);''')
    c=only(c,"!acknowledged('s'))_exit(91);","!acknowledged('s'))_exit(91);\n    if(storage)_exit(92);")
    (BOARD/'init.c').write_text(c)
    compile_init(BOARD,1800)
    ram=sk.unpack((src/'init.cpio.gz').read_bytes())
    require(ram['init'][0]==(src/'init').read_bytes(),'wrong donor PID1')
    ram['init']=((BOARD/'init').read_bytes(), *ram['init'][1:])
    gpt=b''.join((WORK.parent/'l2'/(n+'-proposed.bin')).read_bytes() for n in ('primary-six','backup-nine'))
    for name,data in [('l2.gpt',gpt),('l2.uuid',(WORK/'uuid').read_bytes()),
                      ('g0q_ml030.ko',(MOD/'g0q_ml030.ko').read_bytes())]:
        require(name not in ram,'collision')
        ram[name]=(data,0o100400,0,0,0)
    (BOARD/'init.cpio.gz').write_bytes(sk.archive(ram))
    require(sk.unpack((BOARD/'init.cpio.gz').read_bytes())==ram,'archive readback')
    print('board',sha(BOARD/'init.cpio.gz'))


if __name__ == '__main__':
    os.umask(0o077)
    {'module':module, 'board':board}[sys.argv[1]]()
