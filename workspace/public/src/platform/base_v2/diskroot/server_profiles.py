"""Carrier, build and client names. Keep the station's established study IDs."""
from typing import NamedTuple


class Profile(NamedTuple):
    slot: str
    seconds: int
    study: str
    blocks: int
    job: int


SERVER7_BLOCKS=524288
SERVER7_SECOND="server7-30b"

SERVERS={
    'server6-short':Profile('s4-short',1800,'BV2-ARMED-FINISH-30M',1048576,4),
    'server6':Profile('s4-long',21600,'BV2-SERVER5-6H',2097152,5),
}
