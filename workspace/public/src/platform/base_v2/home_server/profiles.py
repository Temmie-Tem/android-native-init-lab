"""Shared server7 limits. No device actions."""
from dataclasses import dataclass
from server_profiles import SERVERS, SERVER7_BLOCKS, SERVER7_SECOND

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
    loader: str = SERVER7_SECOND
    seconds: int = GATE.seconds
    blocks: int = SERVER7_BLOCKS
    flushes: int = 16384
    lease_seconds: int = 180
    renew_seconds: int = 45
    fresh_ms: int = 12000
    lease_drain_ms: int = 35000
    close_blocks: int = 131072
    reserve_blocks: int = 262144
    reserve_flushes: int = 2048


MODEL=Model()

from server_profiles import Profile

STAYS = {name: Profile(name, MODEL.seconds, GATE.study, MODEL.blocks, job)
         for job, name in enumerate((MODEL.loader, 'server7-cut'), 6)}

SCOPE=("server7-30 g0q LU0 entry 41 native_data ext4 only, stage one .diskroot/.s7-* "
       "generation from verified A and publish .diskroot/server7.live or resume it. "
       "C files for sudo, apt, services and home, server7.keys, server7.active, "
       "necessary metadata, journal including internal replay and LU0 flushes for "
       "1800s. No A/B changes, repair, cleanup, reset test or retry.")
IMPORT_NAME=MODEL.loader+"-r176"
STORAGE=dict(scope=SCOPE,blocks=MODEL.blocks,flushes=MODEL.flushes)


def lease_policy():
    from hashlib import sha256
    return dict(scope=sha256(SCOPE.encode()).hexdigest(),blocks=MODEL.blocks,flushes=MODEL.flushes,
                fresh_ms=MODEL.fresh_ms,duration_ms=MODEL.lease_seconds*1000,drain_ms=MODEL.lease_drain_ms)
