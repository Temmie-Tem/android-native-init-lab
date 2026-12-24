"""Only the short and half-hour profiles are part of this qualification."""
from pathlib import Path

LOCKS = Path('/tmp/claude-1000/s/771088834033/scratchpad')
DURATIONS = {'short': 552, 'half-hour': 1800, 'six-hour': 21600}
RETURN_MARGIN = 108
INTERVAL = 300
IMAGE = 'arch/arm64/boot/Image'
HASH = {'board':'e7c0dbe18fa254a20980e87cfd47672002ff373adcbb5955364445983206bb65',
        'model':'18814d5771ac02374b33c131be931603ff52b74c3542ea559d1917e8a5fce4ac'}
o1=('-e','HIGH_RES_TIMERS','-d','HZ_PERIODIC','-e','NO_HZ_IDLE','-e','CPU_IDLE_GOV_LADDER')
symbols=('USER_NS CFS_BANDWIDTH NET_CORE VETH NF_CONNTRACK NF_NAT NF_TABLES NFT_CT '
         'NFT_MASQ NFT_NAT NF_TABLES_IPV4 '
         'NF_NAT_MASQUERADE NETFILTER_NETLINK').split()
flags=o1+tuple(w for sym in symbols for w in ('-e',sym))
pins={'board':'c22b9c5e813c27ca963db3f7a4da348e14ac4753ac3ff89bb2dff3c68432194b',
      'model':'4c67f88805acc71298b7a06741ea9fc87fbb67dfe39ebe33b1051e3be673630f'}

# First build took the private Debian, firmware and application data from CT4.
# The pinned short AP can now supply all of them by itself.
RUNTIMES = {
    'c0c791a0768406cbf0871d4017e8cc0af66e7cfb7cf87546ab6245758c86a419': (
        '9208e122ebf370c64d29a76454a42bb602b336476cd2199431301beef00bf37f',
        '7f56fe67b313b8212649e484e0ed052238e1a68b5585d5d961badc58cb9d5526'),
    '6b4c8cbd9adb854661e9e953dfd811e3f86ff22e453da8c40d148830ec2adc2a': (
        '19a5802ac3cb567978f729c2c899d640154a76d9b8716f0e033ab09840eb0b28',
        'f884eef6acab12118198936ee4806d75d54eb071f7f03d4aa83ad980ae48fddf')
}
