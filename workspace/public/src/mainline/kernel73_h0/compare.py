"""Retain full host comparisons privately. Report aggregates only."""
import os
from pathlib import Path
import hashlib
from names import names
import subprocess as sp

D, L, F, M, Y, A, U = [Path(os.environ[k]) for k in ('D','L','F','M','Y','A','U')]
acm = M.with_name(M.name+'-acm')/'workspace/private/outputs/acm/kernel'


def compare(label,old,new,reference=None):
    data = (new/'arch/arm64/boot/Image').read_bytes()
    if label=='s22':
        boot = (F.parents[1]/'outputs/server4/boot.img').read_bytes()
        idx = boot.index(bytes.fromhex('28b52ffd'))
        before = boot[idx-44453888:idx-144896]
    else:
        before = (old/'arch/arm64/boot/Image').read_bytes()
    print(label,len(before),len(data),len(data)-len(before),
          hashlib.sha256(before).hexdigest(),hashlib.sha256(data).hexdigest())
    if label=='s22':
        a,b = names(before),names(data)
        print('Image names old,new,lost,gained',len(a),len(b),len(a-b),len(b-a))
        (D/'s22-Image.delta').write_text(''.join(k+s+'\n' for k,items in
            (('-',a-b),('+',b-a)) for s in sorted(items)))
    diff = sp.check_output([L/'scripts/diffconfig',old/'.config',new/'.config'],text=True)
    (D/(label+'.diffconfig')).write_text(diff)
    print('config removed,added,changed',*[sum(s.startswith(c) for s in diff.splitlines()) for c in '-+ '])
    for name,col in [('System.map',2),('vmlinux.symvers',1)]:
        if not (new/name).exists():
            continue
        def symbols(p):
            return {line.split()[col] for line in (p/name).read_text().splitlines() if len(line.split())>col}
        a,b = symbols(reference or old),symbols(new)
        print(name,'old,new,lost,gained',len(a),len(b),len(a-b),len(b-a))
        (D/(label+'-'+name+'.delta')).write_text(''.join(k+s+'\n' for k,items in
            (('-',a-b),('+',b-a)) for s in sorted(items)))


compare('s22',F/'kernel-build',D/'s22/kernel-build',acm)
for mode in ['board','model']:
    compare('s20-'+mode,Y/('obj-'+mode),A/('obj-'+mode))
    if (D/'warm'/('obj-'+mode)/'arch/arm64/boot/Image').exists():
        compare('warm-'+mode,U/('obj-'+mode),D/'warm'/('obj-'+mode))
