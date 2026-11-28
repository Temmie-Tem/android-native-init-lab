#!/usr/bin/env python3
"""One attended USB2 ACM observation and original SuperSpeed Magisk return."""
from dataclasses import asdict
from functools import cache
import hashlib
import json
from pathlib import Path
import sys

import s20plus_g986n_mainline_stage_f1 as stage

SCRIPT = Path(__file__).resolve()
ACTIVE = True
PREVIOUS = SCRIPT.with_name("s20plus_g986n_tlmm_replug_f1.py")
PREVIOUS_SHA = "bd0bfe7e122a63cb34a23e139ee758e88251f20fde3642afd13332f00a440e5e"
prior = stage.load(PREVIOUS, "_s20_connector_replug", PREVIOUS_SHA)
RECEIVER = SCRIPT.with_name("s20plus_g986n_connector_acm.py")
RECEIVER_SHA = "babb82746e8620b46f55ce971482e774f2eda8f9725e98b00af8223fbebfc8ec"
routes = stage.load(RECEIVER, "_s20_connector_receiver", RECEIVER_SHA)
base, owner, require = prior.base, prior.owner, prior.require
OLD_PROFILE, OLD_HEADING = prior.PROFILE, prior.HEADING
PROFILE = "s20plus-g986n-tlmm-connector-f1"
PREFIX = "S20PLUS-G986N-TLMM-CONNECTOR-F1-APPROVE:"
HEADING = "## S20+ USB2 ACM and SuperSpeed original return attended trial\n"
RUN_ROOT = prior.RUN_ROOT.with_name(PROFILE)
LAST = prior.RUN_ROOT / "run-1795899052269619646"
EXP = prior.EXP.with_name("s20plus-y2q-tlmm-connector-h0-20261129")
PAIR, STAGE = EXP / "packaged/pair.json", EXP / "candidate/stage.json"
QUAL = EXP / "physical-preparation/qualification.json"
HEADER, INIT_ELF = EXP / "candidate/build-id.h", EXP / "candidate/ramfs/init"
BOARD, INITRD = EXP / "candidate/handoff/bound-board.dtb", EXP / "candidate/handoff/bound-initrd.gz"
TEST = READER_TEST = prior.live.parent.ROOT / "tests/test_s20plus_g986n_tlmm_connector_f1.py"
USB, TYPEC, TTY = Path("/sys/bus/usb/devices"), Path("/sys/class/typec"), Path("/sys/class/tty")
# Artifact pins
MAPPING_SHA = "10cb8fda494bc5b89619e4c08de389bcfa4df58b729c3a0f892f1f8b3e760510"
PAIR_SHA = "1c18a011dae1886cc713cd610fc333bb53e4c021013b76871597d81b1c195947"
STAGE_SHA = "1fa8c6595b6d53759d9b4539764c89300afb13daffd0236648f5e4a7e1da6626"
HEADER_SHA = "f95866a3d2ea419b16798157d7509cc79bdbad94cbcd26a26949badba5cce092"
INIT_ELF_SHA = "84e668e765eb83cf0254f0a7bb03e8a40cb517bb55e751d850275e758b489dc8"
BOARD_SHA = "9b8ea2ea75290134a0af4611f8873c2131246af0f7d3a70d7ced004754245019"
INITRD_SHA = "9eb3dc314589b976e37513484c3d60c4b75c6db86e9952dadb9dcb1be0dc8850"
READER_TEST_SHA = "5f25088374c90a5adc0b0884abea1a538d968750a9d4b11b96a29b1f6a2d27c3"
QUAL_SHA = "fd83bd799761a03ad44b5cdc11906b8c0e6afb9b47db84da12d477fdf48c9ea1"
CANDIDATE = "d6065c4293d60429a2b11697b9267dd260c5159d60abd1b8619cabf864346d32"
RAW = "6deb74b0405c0421eb6eb116a159a4bc1b3bbce4251ff3aa3918d00d4438bfad"
SOURCE_PINS = {
    LAST / "terminal.json": "7ebbe3f51f9fd3478615cbfa5f5bddd3c942cb72ebc80d3c0d22f28f2fe24f54",
    LAST / "final-health.json": "0b8563f869a676767eec4103411a8cc136226259633033f24985cef1628b38b7",
    LAST / "rollback-result.json": "2d82e14f1ea34ed42b264e303bbaeb64d5c887362f53355bbf99b24f6216640c",
}
# End artifact pins
old_bind, old_review, old_scope = prior.bind, prior.review, prior.scope
old_setup, old_observer = prior.setup, prior.observer


def checked_connector(topology):
    connector = routes.Connector.bind(topology, USB, TYPEC)
    record = json.dumps(asdict(connector), sort_keys=True, separators=(",", ":"), default=str).encode()
    require(hashlib.sha256(record).hexdigest() == MAPPING_SHA, "prepared host connector mapping differs")
    return connector


def setup(run, approval):
    cue, validate, claim, show = old_setup(run, approval)
    topology = prior.calibrated_identity()["topology_sha256"]
    checked_connector(topology)

    def both_vacant():
        if not validate():
            return False
        pair = checked_connector(topology)
        return pair.superspeed.vacant() and pair.usb2.vacant() and validate()

    return cue, both_vacant, claim, show


@cache
def observer():
    module = old_observer()
    legacy_lookup = module.lookup
    original_policy = module.host_serial_policy

    @cache
    def bound(topology):
        return checked_connector(topology)

    def lookup(topology, serial):
        return bound(topology).lookup(topology, serial, usb=USB, typec=TYPEC, tty=TTY,
                                       lookup_acm=legacy_lookup)

    def policy():
        # The retained prepare and pre-effect checks invoke this in the source
        # view. Recovery does not depend on candidate observer availability.
        original_policy()
        checked_connector(prior.calibrated_identity()["topology_sha256"])

    module.lookup, module.host_serial_policy = lookup, policy
    return module


def review():
    record = old_review()
    section = base.view.read_file(owner.CONTRACT).decode().split(OLD_HEADING, 1)[1].split("\n## ", 1)[0]
    record["inherited_target_sections"][OLD_HEADING.strip()] = hashlib.sha256(section.encode()).hexdigest()
    record["frozen"].update({str(PREVIOUS): PREVIOUS_SHA, str(RECEIVER): RECEIVER_SHA})
    record["schema"] = "s20plus_connector_acm_attended_v1"
    return record


def scope():
    return {**old_scope(), "acm_connector_mapping": MAPPING_SHA,
            "acm_route": "paired USB2 High-Speed only", "download_route": "original SuperSpeed only"}


def _configure_runtime(module):
    prior._configure_runtime(module)


def bind():
    for name in ("ACTIVE", "SCRIPT", "PROFILE", "PREFIX", "HEADING", "RUN_ROOT", "EXP", "LAST", "PAIR", "STAGE",
                 "QUAL", "TEST", "READER_TEST", "HEADER", "INIT_ELF", "INITRD", "BOARD", "PAIR_SHA", "STAGE_SHA",
                 "QUAL_SHA", "READER_TEST_SHA", "HEADER_SHA", "INIT_ELF_SHA", "INITRD_SHA", "BOARD_SHA",
                 "CANDIDATE", "RAW", "SOURCE_PINS", "scope", "review", "setup", "observer"):
        setattr(prior, name, globals()[name])
    prior.OLD_PROFILE = OLD_PROFILE
    old_bind()
    stage._configure_runtime = _configure_runtime
    stage.APPROVAL = "S20PLUS-G986N-TLMM-CONNECTOR-BOUND:"
    stage.CONFIRM = "S20PLUS-G986N-TLMM-CONNECTOR-ARRIVAL:"


def main(argv):
    prior.ACTIVE, prior.bind = ACTIVE, bind
    prior.main(argv)


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except Exception as error:
        if "--validate-host" in sys.argv:
            import traceback
            traceback.print_exc()
        print(json.dumps(dict(status="STOP_TLMM_CONNECTOR", error=type(error).__name__,
                              reason=str(error)[:180] if isinstance(error, (owner.Stop, ValueError)) else "")))
        raise SystemExit(2)
