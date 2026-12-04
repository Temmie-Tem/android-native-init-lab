"""Build a separate FYG8 backup composite from the retained read-only SMP source."""
from pathlib import Path
import hashlib
import json
import shutil
import subprocess

def only(text, old, new):
    if text.count(old) != 1:
        raise ValueError('retained source layout differs')
    return text.replace(old, new)

def build(root, out):
    donor=root/'workspace/private/outputs/s22plus-smp-v1-20261203/candidate/station-ufs'
    src=donor/'module'
    receipt=json.loads((donor/'result.json').read_bytes())
    module=out/'module'
    module.mkdir()
    for pattern in ('*.h','*.c','Kbuild'):
        for p in src.glob(pattern):
            if not p.name.endswith('.mod.c'): shutil.copyfile(p,module/p.name)
    if 'DG0Q_NATIVE_WRITE' in (module/'Kbuild').read_text():raise ValueError('writable module configuration')
    shutil.copyfile(Path(__file__).with_name('backup_cdb.h'),module/'backup_cdb.h')
    p=module/'g0q_ufs_gate.h'
    s=only(p.read_text(),'static inline int g0q_gate_scsi_allowed', '#include "backup_cdb.h"\nstatic inline int g0q_gate_scsi_allowed')
    a=s.index('\tcase 0x08:');b=s.index('\tcase 0x35:',a)
    reads=s[a:b]
    s=s[:a]+s[b:]
    anchor='\tcase 0x9e:'
    p.write_text(only(s,anchor,reads+'\t\treturn backup_media_read(cdb,cdb_len,upiu_lun);\n'+anchor))
    p=module/'g0q_handover.c'
    s=p.read_text();a=s.index('\twork.block_rc = read_digest(file, G0Q_TEST_LBA');b=s.index('\tfput(file);',a)
    p.write_text(s[:a]+'\trc = work.gpt_rc;\n\tif (!rc) rc = g0q_native(file, until);\n'+s[b:])
    p=module/'partition_receipt.h'
    s=only(p.read_text(),'!out.gpt_rc && !out.block_rc && !out.part_rc','!out.gpt_rc && !out.part_rc')
    p.write_text(only(s,'module_param_cb(handoff_partition','module_param_cb(backup_partition'))
    cmd=[receipt['command'][0],'-C',str(root/'workspace/private/analysis/s22plus-base1-tree/src'),
         'O='+str(out/'kbuild'),'ARCH=arm64','CROSS_COMPILE=aarch64-linux-gnu-','M='+str(module),'-j8','modules']
    subprocess.run(cmd,check=True)
    obj=module/'g0q_ml030.ko'
    symbols=subprocess.check_output(['aarch64-linux-gnu-nm',obj],text=True)
    if 'g0q_gate_write_window' in symbols or '__param_backup_partition' not in symbols:raise ValueError('unexpected gate symbols')
    return hashlib.sha256(obj.read_bytes()).hexdigest()
