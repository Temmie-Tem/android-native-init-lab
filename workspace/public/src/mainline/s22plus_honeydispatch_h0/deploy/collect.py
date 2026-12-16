"""VM-only transport. No arbitrary candidates, redirects, DNS or exec."""
from honeypot import malware_collector as collector

URL = "http://fixture.invalid/fixture.txt"


def fixture_only(url):
    return (True, "") if url == URL else (False, "outside VM fixture")


if __name__ == "__main__":
    # The production validator intentionally refuses non-global addresses.
    # Pin the sole destination on every hop instead, also enforced by nft and QEMU.
    collector.is_safe_fetch_url = fixture_only
    raise SystemExit(collector.main())
