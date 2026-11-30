"""Pass an already connected, USB-interface-bound TCP socket to OpenSSH."""
import array
from pathlib import Path
import re
import socket
import sys
import time


def connect(found, network, deadline):
    interface = found['interface']
    if not re.fullmatch(r'[a-zA-Z0-9_.:-]{1,15}', interface):
        raise ValueError('invalid network interface')
    usb = Path('/sys/bus/usb/devices') / found['topology'].removeprefix('usb:')
    device = Path('/sys/class/net') / interface / 'device'

    def check():
        now = time.clock_gettime_ns(time.CLOCK_BOOTTIME)
        remaining = min(5, (deadline - now) / 1e9)
        parent = usb.resolve(strict=True)
        if (remaining <= 0 or socket.if_nametoindex(interface) != found['ifindex']
                or device.resolve(strict=True).parent != parent
                or (usb / 'devnum').read_text().strip() != found['fields']['devnum']
                or (usb / 'product').read_text().strip() != 'G0Q Wi-Fi report'
                or (device / 'driver').resolve(strict=True).name != 'cdc_ncm'):
            raise ValueError('Wi-Fi report endpoint changed')
        return remaining

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as tcp:
        tcp.settimeout(check())
        tcp.setsockopt(socket.SOL_SOCKET, socket.SO_BINDTODEVICE, interface.encode() + b'\0')
        tcp.bind((network['host_ip'], 0))
        tcp.connect((network['device_ip'], 22))
        check()
        with socket.socket(fileno=1) as ssh:
            ssh.sendmsg([b'\0'], [(socket.SOL_SOCKET, socket.SCM_RIGHTS, array.array('i', [tcp.fileno()]))])


if __name__ == '__main__':
    root = Path(__file__).resolve().parents[5]
    sys.path.insert(0, str(root / 'workspace/public/src/scripts/revalidation'))
    import s22plus_native_target_io_v3 as target
    from s22plus_native_records_v3 import pin, private_path, read, require, verify
    from s22plus_mainline_wifi_enum_v1 import QUALIFICATION

    endpoint, qualification, limit = sys.argv[1:]
    receipt = pin(private_path(root, qualification))
    if receipt['sha256'] != QUALIFICATION:
        from s22plus_mainline_wifi_station_v1 import station_ap
        require(station_ap(root, receipt['sha256']) == read(verify(receipt))['ap']['sha256'],
                'wrong Wi-Fi socket qualification')
    found = read(private_path(root, endpoint))
    require(found['topology'] == target.lane.CANDIDATE_TOPOLOGY, 'wrong Wi-Fi socket lane')
    connect(found, read(verify(receipt))['network'], int(limit))
