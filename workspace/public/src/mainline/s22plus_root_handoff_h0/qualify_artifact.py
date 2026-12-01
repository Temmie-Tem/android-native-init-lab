"""Reconstruct the exact retained handoff candidate and check its offline Odin receipts."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import sys

from build import ROOT
from exec_seal import debian_ram
sys.path.insert(0,str(ROOT/'workspace/public/src/scripts/revalidation'))
import s22plus_boot_verify as boot
from s22plus_native_records_v3 import pin, read, require
from s22plus_wifi_odin_preflight_v1 import verify_evidence

CANDIDATE_AP = 'dc6587a27d1bde89feccf4ce9d020b54c471321732a14f52acad5fcc240c7b60'
CANDIDATE_MODULE = 'e4b66d51d767cc31e626f8ee192abc4ef7c167d1a0fa261b059fd8004c1bbdb9'
CANDIDATE_IR = '9987b0f67a7acd2a29b8c0357dc767fa896a31bd20f9bf8f5a7821b64cef24db'


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()


def qualify(folder, *, single_mount=False):
    if single_mount:
        module_sha = '4c7f1ee3ba85517140d54207267c2450f8f3f869669a491f01b3e0ed0616e6c9'
        archive_sha = '6834fd7488c2cd8148456221fc9899c981b97704970b6545e48c624b651cf369'
        ap_sha = '00c48a97b2b86179702f10a1b238819c783d7a3cd44849231c6cd4d96d6b30f9'
        package_sha = 'a651600c652a58de2b395dad54b8a8b80e23aec130570999dd2be5c6ed866e51'
        schema = 's22plus-installed-single-mount-v1'
    else:
        module_sha, archive_sha, ap_sha = CANDIDATE_MODULE, CANDIDATE_IR, CANDIDATE_AP
        package_sha = 'a4b7e6cc9d2bc7af9d79043aba3820f49a0b8ceeabc89de4036491a2d03d899f'
        schema = 's22plus-installed-ro-pid1-v1'
    folder = folder.resolve()
    require(folder.is_relative_to(ROOT/'workspace/private/outputs'),'private immutable candidate required')
    init = folder/'init'
    ir = read(init/'result.json')
    package = read(folder/'package/result.json')
    loader = read(folder/'loader/result.json')
    board = read(ROOT/'workspace/public/src/device-action/profiles/s22plus_fyg8.json')
    require(ir['vm'] is False and ir['physical_admitted'] is False and ir['device_actions']==0 and
            ir['schema']==schema and package['activation'] is False,'prospective schema')
    tree = init/'tree'
    components = ('root_admission','exec_view','coordinator','pid1_transition','witness')
    members = {'handoff/'+n for n in components} | {'usr/lib/g0q_ml030.ko'}
    require(set(ir['handoff_members']) == members,'unexpected handoff member')
    files = {}
    for name, (pkg, sha) in debian_ram.MEMBERS.items():
        data=(tree/name).read_bytes()
        require(hashlib.sha256(data).hexdigest()==sha,'Debian ELF differs from signed package')
        files[name]=data
    for name in members:
        require(pin(tree/name,maximum=8<<20)==ir['handoff_members'][name], 'changed handoff member')
        files[name]=(tree/name).read_bytes()
    require(hashlib.sha256(files['usr/lib/g0q_ml030.ko']).hexdigest()==module_sha,'different physical UFS module')
    files[debian_ram.OBSERVER]=(tree/debian_ram.OBSERVER).read_bytes()
    require(files[debian_ram.OBSERVER]==(init/'observer').read_bytes(),'observer differs')
    files['etc/inittab']=(tree/'etc/inittab').read_bytes()
    spec=(debian_ram.MEMBERS | dict.fromkeys(members),debian_ram.INITTAB,
          (*debian_ram.DIRS,'handoff','newroot'),debian_ram.LINKS,{'etc/inittab':0o644,'usr/lib/g0q_ml030.ko':0o400})
    archive=init/'initramfs.cpio.gz'
    require(ir['initramfs']==pin(archive,maximum=8<<20) and digest(archive)==archive_sha and
            gzip.decompress(archive.read_bytes())==debian_ram.pack(files,False,specification=spec),
            'noncanonical CPIO, member, owner, symlink, node or mode')
    for item in ir['inputs']:
        original = Path(item['path'])
        if original.is_relative_to(ROOT/'workspace/public'):
            source = folder/'source-snapshot'/original.relative_to(ROOT)
            require(digest(source)==item['sha256'] and source.stat().st_size==item['size'],
                    'retained source provenance differs')
        else:
            require(pin(original,maximum=128<<20)==item,'retained build input differs')
    require(loader['initramfs_manifest']==str(init/'result.json') and loader['loader']['sha256']==package['loader_sha256'],
            'loader and package inputs disagree')
    blob=Path(loader['loader']['path']).read_bytes()
    require(hashlib.sha256(blob).hexdigest()==package['loader_sha256'] and
            blob.count(archive.read_bytes())==1, 'exact RAM archive missing from loader')
    require(digest(folder/'package/result.json')==package_sha,
            'exact independent packaging receipt changed')
    for name, field, success in [('loader-tests','qualification_sha256','PASS_H0_ACTUAL_ARM64_LOADER'),
                                 ('entry-tests','entry_vm_sha256','PASS_H0_QEMU_ACTUAL_EXCEPTION_LEVELS')]:
        receipt=folder/name/'result.json'
        result=read(receipt)
        require(digest(receipt)==package[field] and result['loader_sha256']==package['loader_sha256'] and
                result['status']==success and result['device_actions']==0 and result['cases'],
                'wrong qualification evidence')
    lz4=ROOT/'workspace/private/tools/lz4/root/usr/bin/lz4'
    require(digest(lz4)==package['lz4_sha256'],'different LZ4 decoder')
    for label,copy in zip(('pack-a','pack-b'),package['copies'],strict=True):
        ap=Path(copy['ap']['path'])
        require(digest(ap)==ap_sha and pin(ap,maximum=128<<20)==copy['ap'],'candidate AP changed')
        metadata,frame=boot.parse_ap_tar_md5(ap.read_bytes())
        part=Path(copy['boot']['path'])
        require(part==folder/'package'/label/'boot.img' and ap==part.parent/'odin4/AP.tar.md5',
                'packaging outputs do not come from the distinct declared copies')
        require(boot.decompress_lz4(lz4,frame,96<<20)==part.read_bytes(),'AP decodes to a different boot')
        require(metadata['member']['name']=='boot.img.lz4' and frame==(part.parent/'boot.img.lz4').read_bytes()
                and digest(part)==copy['boot']['sha256'] and boot.parse_boot_v4(part.read_bytes()).kernel==blob,
                'boot-only AP disagrees with qualified loader')
    require(len(package['copies'])==2, 'missing independent packaging result')
    original=board['rollback']['ap']
    rollback=pin(ROOT/original['path'],maximum=128<<20)
    require(rollback['sha256']==original['sha256'] and rollback['size']==original['size'],'original A differs')
    for name,artifact in [('candidate',package['copies'][0]['ap']),('android',rollback)]:
        verify_evidence(ROOT,artifact,read(folder/('odin-'+name)/'verified.json'))
    return dict(status='QUALIFIED_H0_ONLY',ap=ap_sha,initramfs=archive_sha,module=module_sha,
                rollback=rollback['sha256'],device_actions=0)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('folder',type=Path)
    cli.add_argument('--single-mount', action='store_true')
    args=cli.parse_args()
    print(json.dumps(qualify(args.folder,single_mount=args.single_mount),indent=2))
