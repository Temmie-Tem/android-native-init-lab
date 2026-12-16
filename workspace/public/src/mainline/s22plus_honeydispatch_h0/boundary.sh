# Capture cumulative application records without emitting their contents.
date +%s.%N
find /srv/HoneyDispatch/storage/logs/ingest /srv/HoneyDispatch/storage/logs/archive \
    -name '*.jsonl' -exec cat {} + | wc -l
python3 /run/sample.py
