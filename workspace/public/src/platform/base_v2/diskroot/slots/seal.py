"""Seal the immutable S3 input and its two VM re-exports. Never a phone AP."""
from cuts import backup, digest, manifest, require, W, HERE, L
import json
import os
import shutil


def seal():
    src=backup()
    rows=manifest(src)
    facts=json.loads((W.parent/'pair.json').read_text())['census']
    for item,k in [('usr/lib/os-release','os_release'),('usr/bin/dpkg','dpkg'),('var/lib/dpkg/status','status')]:
        require(rows['./'+item][-2]==facts[k+'_sha256'],'S1 drift')
    require(len(rows)==9191 and './.diskroot/' not in rows and
            './var/lib/.s22-l2-nonce' not in rows,'unexpected inventory')
    target=W/'source-seal'
    target.mkdir(mode=0o700)
    items={}
    for p in (src,src.with_name('manifest.signed'),L/'l2armed/keys/server.crt',
              W/'install.gz',HERE/'init.c'):
        data=target/p.name
        shutil.copyfile(p,data)
        data.chmod(0o400)
        require(digest(data)==digest(p),'staged copy changed')
        items[p.name]=dict(size=p.stat().st_size,sha256=digest(data))
    for role in 'AB':
        p=W/f'slot-{role}.tar'
        require(digest(p)==digest(src) and manifest(p)==rows,'failed readback')
    require('RELEASED' in (W/'restore.log').read_text(),'unreleased')
    plan=dict(type='offline-restore-fixture-v1',payload=items,entries=len(rows),
              target=['.diskroot/A','.diskroot/B'],selector=None,source_only=True,
              vm_reexports_equal=True,requires_new_post_s2_identity=True)
    dest=target/'seal.json'
    dest.write_text(json.dumps(plan,sort_keys=True,indent=2)+'\n')
    dest.chmod(0o400)
    print('S3 source seal',digest(dest),len(rows),items['files.tar']['size'])


if __name__=='__main__':
    os.umask(0o077)
    seal()
