"""Shared S2 source transform. No S2 carrier or board activation."""
from s1 import WORK, L2, HERE, only, pair, require, shutil, hashlib


def apply(out):
    from server_profiles import SERVERS
    six=out.parent.parent
    seven=WORK.parent/'server7-image/modules'
    require((out.resolve()==out and six==seven and out.parent.name.startswith('kmod-')
             and out.name in ('board','pci')) or
            (out.resolve()==out and six.parent==WORK.parent/'server6' and
             six.name.startswith('kmod-') and out in {six/p.slot/'driver' for p in SERVERS.values()}) or
            out in (WORK/'pci-s2',WORK/'pci-faults',WORK/'s2-objects',
                    WORK.parent/'diskroot3/write/driver',WORK.parent/'diskroot3/pci-write') or
            ((out.parent.parent,out.parent.name) in ((WORK.parent/'diskroot4','s3'),
                (WORK.parent/'diskroot5','s4-short'),(WORK.parent/'diskroot5','s4-long'))
             and out.name in ('driver','pci')),'wrong S2 directory')
    table=pair()
    (out/'pair.h').write_text(''.join('static const u8 '+name+'[32]={'+
        ','.join(map(str,hashlib.sha256(data).digest()))+'};\n'
        for name,data in [('primary',table[:24576]),('secondary',table[24576:])]))
    shutil.copyfile(HERE/'window.inc',out/'window.inc')
    shutil.copyfile(L2/'gate.h',out/'gate.h')
    core=out/'ufshcd.c'
    c=only(core.read_text(),'#include "g0q_ufs_gate.h"',
           '#include "g0q_ufs_gate.h"\n#include "window.inc"')
    c=only(c,'if (sdev->lun && sdev->lun < 128) sdev->no_uld_attach = 1;',
           '''if (!sdev->lun && !s2_lu && !strcmp(hba->vops->name, "qemu-pci"))
        s2_lu = sdev;
    if (sdev->lun && sdev->lun < 128) sdev->no_uld_attach = 1;''')
    c=only(c,'if (!g0q_gate_scsi(hba, cmd)) {',
           'if (!(s2_candidate(cmd) && !hba->mcq_enabled) && !g0q_gate_scsi(hba, cmd)) {')
    c=only(c,'u->header.flags & UPIU_CMD_FLAGS_WRITE ||',
           '(!s2_candidate(cmd) && (u->header.flags & UPIU_CMD_FLAGS_WRITE)) ||')
    c=only(c,'static inline void ufshcd_send_command(', 'static inline bool ufshcd_send_command(')
    c=only(c,'__set_bit(tag, &hba->outstanding_reqs);','''if (ufshcd_is_scsi_cmd(cmd) && s2_candidate(cmd)) {
            bool admitted = s2_ring(hba, cmd);
            spin_unlock_irqrestore(&hba->outstanding_lock, flags);
            return admitted;
        }
        __set_bit(tag, &hba->outstanding_reqs);''')
    c=only(c,'ufshcd_writel(hba, 1 << tag, REG_UTP_TRANSFER_REQ_DOOR_BELL);\n\t\tspin_unlock_irqrestore(&hba->outstanding_lock, flags);\n\t}',
           '''ufshcd_writel(hba, 1 << tag, REG_UTP_TRANSFER_REQ_DOOR_BELL);
        spin_unlock_irqrestore(&hba->outstanding_lock, flags);
    }
    return true;''')
    c=only(c,'ufshcd_send_command(hba, cmd, hwq);\n\nout:', '''if (!ufshcd_send_command(hba, cmd, hwq)) {
        ufshcd_release_scsi_cmd(hba, cmd);
        scsi_build_sense(cmd, 0, ILLEGAL_REQUEST, 0x20, 0);
        scsi_done(cmd);
        return 0;
    }

out:''')
    c=only(c,'cmd->result = ufshcd_transfer_rsp_status(hba, cmd, cqe);',
           'cmd->result = ufshcd_transfer_rsp_status(hba, cmd, cqe);\n        s2_complete(cmd);')
    for signature in (
        'static enum scsi_timeout_action ufshcd_eh_timed_out(struct scsi_cmnd *scmd)',
        'static int ufshcd_abort(struct scsi_cmnd *cmd)',
        'static int ufshcd_eh_device_reset_handler(struct scsi_cmnd *cmd)',
        'static int ufshcd_eh_host_reset_handler(struct scsi_cmnd *cmd)',
        'static int ufshcd_reset_and_restore(struct ufs_hba *hba)',
        'static void ufshcd_device_reset(struct ufs_hba *hba)',
        'void ufshcd_schedule_eh_work(struct ufs_hba *hba)',
    ):
        anchor=signature+'\n{'
        c=only(c,anchor,anchor+'\n    s2_stop();')
    core.write_text(c)


def faults(out):
    # Test-only driver. X changes an otherwise legitimate WRITE(10) to
    # cross the upper boundary after block-layer remapping.
    require(out==WORK/'pci-faults','test adapter path')
    core=out/'ufshcd.c'
    text=only(core.read_text(),'#include "window.inc"','#include <linux/unaligned.h>\n#include "window.inc"')
    text=only(text,'ufshcd_setup_scsi_cmd(hba, cmd,', '''if (cmd->cmnd[0] == 0x2a && cmd->cmnd[8] == 2 && s2_cross)
        put_unaligned_be32(G0Q_GATE_NATIVE_LAST, cmd->cmnd+2);
    ufshcd_setup_scsi_cmd(hba, cmd,''')
    core.write_text(text)
    p=out/'window.inc'
    text=only(p.read_text(),'static int s2_control(', (HERE/'faults.inc').read_text()+
              '\nstatic bool s2_cross;\nstatic int s2_control(')
    p.write_text(only(text,'if (current->pid != 1) return rc;', '''if (current->pid != 1) return rc;
    if (s2_part && val[0] && !val[1]) {
        if (val[0]=='T') { s2_stop(); return 0; }
        if (val[0]=='X') { s2_cross = true; return 0; }
        return s2_test(val[0]);
    }'''))
