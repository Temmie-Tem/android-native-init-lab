"""Shared host VM configuration. No phone profile or deployment operation."""
from dataclasses import dataclass
from server_profiles import SERVERS

GATE=SERVERS["server6"]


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
    loader: str = GATE.slot
    seconds: int = GATE.seconds
    blocks: int = GATE.blocks


MODEL=Model()
