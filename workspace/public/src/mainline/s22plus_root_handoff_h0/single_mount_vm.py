"""Build the VM observer from the handset owner's late exchange and selected module."""
import hashlib

from handset_build import replace
from vm_trial import HERE, runtime


def prepare(out, handset, disk, case, *, virtio, base_v1=False):
    product = (handset/'init/observer.c').read_text()
    source = runtime.observer_source()
    start = product.index('/* ---- rendered dwell.h ---- */')
    end = product.index('static int serve(void) {', start)
    late = product[start:end]
    media = (HERE/'media.c.inc').read_text()
    if case != 'wrong-board':
        # Virtio exposes its dev_t in sysfs. Geometry checks, held-FD mount,
        # installed tree/exe and the entire post+return exchange remain real.
        target = '/sys/module/g0q_ml030/parameters/handoff_partition'
        late = replace(late, target, '/sys/class/block/vda/dev')
        media = replace(media, target, '/sys/class/block/vda/dev')
        a = media.index('static const uint8_t block[] = {')
        b = media.index('};', a) + 2
        with disk.open('rb') as stream:
            block = hashlib.sha256(stream.read(4096)).digest()
        media = media[:a] + 'static const uint8_t block[] = {' + ','.join(map(str,block)) + '};' + media[b:]
    (out/'media.c.inc').write_text(media)
    late = replace(late, '#include "media.c.inc"', (out/'media.c.inc').read_text())
    source = replace(source, '#include "dwell.h"', late)
    anchor = '    if(!error)error=ml030_dwell(client,response);'
    a = product.index(anchor)
    b = product.index('#ifdef CANARY_DOWNLOAD_RAM', a)
    source = replace(source, anchor, product[a:b])
    (out/'observer.c').write_text(source)
    module_path = handset/('station-ufs/module/g0q_ml030.ko' if base_v1 else 'module/g0q_ml030.ko')
    module = (module_path if case == 'wrong-board' else virtio).read_bytes()
    with (out/'seal.h').open('a') as seal:
        seal.write('\n#define ML030_MODULE_SIZE '+str(len(module))+'\n')
        seal.write('static const unsigned char ml030_module_sha256[32]={'+
                   ','.join(map(str,hashlib.sha256(module).digest()))+'};\n')
    return module
