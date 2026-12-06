"""One attended FYG8 readback of the installed start and stop dependency files."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory

import s22plus_depend_boot_inspection_v1 as boot
from mainline.s22plus_root_handoff_h0.apt_inspect import dependencies
from s22plus_native_records_v3 import pin, read, require, sync_dir, verify

ART = boot.prior.OUTPUT/'s22plus-depend-pair-h0-20261206'
OWNER = boot.prior.OUTPUT/'s22plus-depend-pair-attended-20261206-1'
REVIEW = Path('workspace/public/src/device-action/bindings/s22plus_depend_pair_inspection_v1_review.json')
SCOPE = 'S22PLUS_FYG8_MOUNTLESS_DEPEND_PAIR_READ_V1'
CLOSED = 'fb9b8590a5704460f652c81d6103e3141cecf3e2af8582a8a43b1b8263c95520'


def source_paths(root):
    return boot.source_paths(root, REVIEW)


def declaration(root):
    expected = dict(reader='reader', qemu='qualification.json', start='reference.start', stop='reference.stop')
    artifacts = boot.reviewed_artifacts(root, REVIEW, SCOPE, ART, expected)
    closure, closed, value = boot.preceding_mismatch(root, boot.m4.DEPEND_SERVICE, CLOSED, 115, 'etc/init.d/.depend.start')
    rules = read(verify(value['rules']))
    references = {}
    for name, identity in dependencies.PAIR_REFERENCES.items():
        reference = artifacts[name]
        row = rules['etc/init.d/.depend.'+name]['expected']
        require((row['Bytes'],row['Content'])==(reference['size'],reference['sha256'])==identity, 'wrong reference for '+name)
        references[name] = reference
    return dict(scope=SCOPE,review=pin(root/REVIEW),preceding_closed=closure,previous_task=closed['task'],
                references=references,reader=artifacts['reader'],fs_uuid=value['media']['fs_uuid'],
                seconds=300,operation_budget=1,attended=True)


def approval(task):
    return f'APPROVE S22PLUS DEPEND PAIR READBACK V1 {task["sha256"]} 300s 1operation attended'


def recover_files(text, task, out):
    references = {name:verify(receipt).read_bytes() for name,receipt in task['references'].items()}
    report, copies = dependencies.decode_pair(text,references)
    if copies:
        destination = out/'files'
        require(not destination.exists(),'private file evidence already exists')
        with TemporaryDirectory(dir=out) as temporary:
            staging = Path(temporary)/'files'
            staging.mkdir(mode=0o700)
            for name, data in copies.items():
                path = staging/('depend.'+name)
                with path.open('xb') as stream:
                    os.fchmod(stream.fileno(),0o600)
                    stream.write(data)
                    stream.flush()
                    os.fsync(stream.fileno())
                require(path.read_bytes()==data,'private copy differs')
                report['files'][name]['saved_path'] = str(destination/path.name)
            sync_dir(staging)
            staging.rename(destination)
            sync_dir(out)
    return report


if __name__=='__main__':
    boot.inspection_cli(__doc__, OWNER, declaration, approval, recover_files)
