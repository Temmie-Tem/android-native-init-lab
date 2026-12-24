"""Shared server7 limits. No device actions."""
from dataclasses import dataclass
from server_profiles import SERVERS

GATE=SERVERS["server6-short"]


@dataclass(frozen=True)
class Model:
    ram_mib: int = 1536
    disk_mib: int = 384
    tasks: int = 192
    map_base: int = 65536
    ids: int = 65536
    feed_ms: int = 1000
    max_boot_s: int = 300
    return_s: int = 12
    drain_s: int = 8
    max_late_ms: int = 1000
    loader: str = "server7-30"
    seconds: int = GATE.seconds
    blocks: int = SERVERS["server6"].blocks
    flushes: int = 16384
    reserve_blocks: int = 262144
    reserve_flushes: int = 2048


MODEL=Model()

from server_profiles import Profile

STAYS = {name: Profile(name, MODEL.seconds, GATE.study, MODEL.blocks, job)
         for job, name in enumerate(('server7-30', 'server7-cut'), 6)}
# Replace only with the shared heat implementation after it lands.
HEAT_STOP_MC = 65000
