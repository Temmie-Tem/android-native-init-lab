"""Use v1.2's immutable-input packer. No runner staging."""
import os
import sys
import hashlib
import ipaddress
import re
from pathlib import Path

b, out = (Path(os.environ[k]) for k in ('B','A'))
base = b/'base_v1'
sys.path.insert(0,str(base))
from loader.package import package

if os.environ.get('KERNEL73_COMPARE30')=='1':
    patch = Path(__file__).with_name('52-compare30.patch')
    expected = hashlib.sha256(patch.read_bytes()).hexdigest()
    for group in ('series','model-series'):
        actual = hashlib.sha256((out/group/patch.name).read_bytes()).hexdigest()
        if actual != expected:
            raise ValueError(f'check={group}_duration_patch value={actual} limit={expected}')

c = out/'candidate'
(c/'kernel-build').symlink_to('../obj-board')
host = re.search(r'WIFI_PC (\d+)U',(c/'peers.h').read_text())
link = out/'connect.sh'
link.write_text((base/'client.in').read_text().replace('BOUND_HOST',str(ipaddress.IPv4Address(int(host[1])))))
link.chmod(0o700)
package(out)
