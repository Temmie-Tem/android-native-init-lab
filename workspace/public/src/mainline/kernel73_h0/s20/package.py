"""Use v1.2's immutable-input packer. No runner staging."""
import os
import sys
import ipaddress
import re
from pathlib import Path

b, out = (Path(os.environ[k]) for k in ('B','A'))
base = b/'base_v1'
sys.path.insert(0,str(base))
from loader.package import package

c = out/'candidate'
(c/'kernel-build').symlink_to('../obj-board')
host = re.search(r'WIFI_PC (\d+)U',(c/'peers.h').read_text())
link = out/'connect.sh'
link.write_text((base/'client.in').read_text().replace('BOUND_HOST',str(ipaddress.IPv4Address(int(host[1])))))
link.chmod(0o700)
package(out)
