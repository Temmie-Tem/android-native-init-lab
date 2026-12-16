"""Keep owner-only ingest permissions. Export just the fixed inert candidate once."""
import json
from pathlib import Path
from collect import URL
from honeypot.malware_collector import candidates_from_record


def publish():
    target = Path("/run/hdfeed/fixture.active.jsonl")
    if target.exists():
        return
    for path in Path("storage/logs/ingest").glob("*.jsonl"):
        try:
            with path.open() as stream:
                for line in stream:
                    if URL not in line or not line.endswith("\n"):
                        continue
                    if any(c.url == URL for c in candidates_from_record(json.loads(line))):
                        record = {"path": "/action/setremoteaccesscfg", "c2_urls": [URL]}
                        tmp = target.with_suffix(".tmp")
                        tmp.write_text(json.dumps(record) + "\n")
                        tmp.chmod(0o640)
                        tmp.replace(target)
                        return
        except FileNotFoundError:
            continue


if __name__ == "__main__":
    publish()
