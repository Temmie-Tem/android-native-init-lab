"""Pinned H0 station kernel for the uncapped successor."""
import hashlib
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[5]
OUT = ROOT/'workspace/private/smp-out'
BUILD = OUT/'kernel'
IMAGE = BUILD/'arch/arm64/boot/Image'
IMAGE_SHA256 = '5daebb16ce2c79d2138bd0c17e60f60c1ee84653a7b17c4d520ca8ce6a6eb8ec'
CONFIG_SHA256 = 'e382dd2b8bd0dc9bca801d554ebb0c6174d0e44fd4d1e30606be18862dcabe4c'
DTB_SHA256 = '2c9f4152421d4dd3be316aa7224b8daa85d1bfdb5ac5ea1b3059171b618e7e19'
OVERLAY_SHA256 = '33f29234c5457acc1c449212774bcf0ef5d7e48cb5732cf4407723c3c1458fb0'
WLAN_GATE_SHA256 = '02e34a6f77fff7e98fd0977127ef4be2cb7e20a27c1fac4d16715cd4357de2d9'
VMLINUX_EXPORTS_SHA256 = 'fb83fba46721393b3614af9d2284e7f874019ef91cf3ef1f3977888d48e77040'
SCHEMA = 's22plus-installed-smp-v1'
COMPONENT_SCHEMA = 's22plus-smp-v1-component'


def digest(path):
    with path.open('rb') as data:
        return hashlib.file_digest(data, 'sha256').hexdigest()


def uncapped_config(config):
    lines = re.findall(rb'^CONFIG_CMDLINE="([^"\r\n]*)"$', config, re.MULTILINE)
    if len(lines) != 1 or lines[0].split(b' ').count(b'maxcpus=1') != 1:
        raise ValueError('expected exactly one capped command-line token')
    cmdline = lines[0]
    uncapped = b' '.join(token for token in cmdline.split(b' ') if token != b'maxcpus=1')
    return config.replace(b'CONFIG_CMDLINE="' + cmdline + b'"', b'CONFIG_CMDLINE="' + uncapped + b'"')


def validate(station_tree, station_config_sha256, station_exports_sha256):
    seed = station_tree/'out/.config'
    config = BUILD/'.config'
    if digest(seed) != station_config_sha256 or config.read_bytes() != uncapped_config(seed.read_bytes()):
        raise ValueError('SMP .config differs by more than maxcpus=1')
    selected = {IMAGE: IMAGE_SHA256, config: CONFIG_SHA256,
                BUILD/'Module.symvers': station_exports_sha256,
                BUILD/'vmlinux.symvers': VMLINUX_EXPORTS_SHA256}
    if any(digest(path) != expected for path, expected in selected.items()):
        raise ValueError('SMP Image, config or exports differ')
    return selected


def verify_component(component, module_pin, selected):
    if (component['schema'] != COMPONENT_SCHEMA or component['module'] != module_pin or
            any(component['inputs'].get(str(path)) != sha for path, sha in selected.items()) or
            component['overlay']['overlay_sha256'] != OVERLAY_SHA256):
        raise ValueError('SMP module, kernel exports or overlay binding differs')
