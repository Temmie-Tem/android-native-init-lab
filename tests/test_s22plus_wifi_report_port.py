import subprocess
import tempfile
import unittest
from pathlib import Path


SELECTOR = (Path(__file__).resolve().parents[1] /
            'workspace/public/src/mainline/s22plus_wifi_h0/host/select-report-net')


class ReportPortTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        # Redirect the fixed sysfs paths only in this test copy.
        self.command = self.root / 'select'
        self.command.write_text(SELECTOR.read_text().replace('/sys/', str(self.root) + '/'))
        self.usb = self.root / 'bus/usb/devices'
        self.net = self.root / 'class/net'
        self.driver = self.root / 'bus/usb/drivers/cdc_ncm'
        for folder in (self.usb, self.net, self.driver):
            folder.mkdir(parents=True)

    def attach(self, port, name, number, speed):
        dev = self.root / 'devices' / port
        ctrl = dev / (port + ':1.0')
        iface = ctrl / 'net' / name
        iface.mkdir(parents=True)
        (self.usb / port).symlink_to(dev)
        (self.net / name).symlink_to(iface)
        (iface / 'device').symlink_to(ctrl)
        (ctrl / 'driver').symlink_to(self.driver)
        for key, value in dict(busnum=port.split('-')[0], devnum=number, speed=speed,
                               product='G0Q Wi-Fi report', idVendor='1d6b', idProduct='0104').items():
            (dev / key).write_text(f'{value}\n')
        for key, value in dict(bInterfaceClass='02', bInterfaceSubClass='0d',
                               bInterfaceProtocol='00').items():
            (ctrl / key).write_text(value + '\n')
        (iface / 'ifindex').write_text(f'{number + 5}\n')
        return ctrl

    def check(self, port, code, output=''):
        result = subprocess.run(['sh', self.command, port], capture_output=True, text=True)
        self.assertEqual((result.returncode, result.stdout), (code, output), result.stderr)

    def test_port_selects_one_of_two_identical_products(self):
        self.attach('1-1', 'usb0', 2, 480)
        self.attach('1-2.3', 'usb1', 7, 12)
        self.check('1-2.3', 0, 'usb1 12 7\n')
        self.check('1-1', 0, 'usb0 7 2\n')
        self.check('1-2.4', 75)
        self.check('../1-1', 64)

    def test_ambiguity_driver_and_interface_parent(self):
        ctrl = self.attach('1-2.3', 'usb1', 7, 480)
        other = self.attach('1-1', 'usb0', 2, 480)
        extra = ctrl / 'net/extra'
        extra.mkdir()
        self.check('1-2.3', 75)
        extra.rmdir()
        driver = ctrl / 'driver'
        driver.unlink()
        driver.symlink_to(self.driver.parent / 'cdc_mbim')
        self.check('1-2.3', 75)
        driver.unlink()
        driver.symlink_to(self.driver)
        parent = ctrl / 'net/usb1/device'
        parent.unlink()
        parent.symlink_to(other)
        self.check('1-2.3', 75)

    def test_incompatible_speed_and_protocol(self):
        ctrl = self.attach('1-1', 'usb0', 2, 480)
        speed = ctrl.parent / 'speed'
        speed.write_text('unknown\n')
        self.check('1-1', 75)
        speed.write_text('480\n')
        (ctrl / 'bInterfaceProtocol').write_text('07\n')
        self.check('1-1', 75)


if __name__ == '__main__':
    unittest.main()
