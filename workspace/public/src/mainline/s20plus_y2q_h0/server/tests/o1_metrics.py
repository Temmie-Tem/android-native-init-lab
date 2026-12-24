"""Offline comparison of y2q idle record directories. No admission or health verdict."""
import json
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[3]/'server_measure'))
import client


def summarize(folder):
    raw = (folder/'sample.log').read_text()
    summary = client.parse(raw)
    saved = json.loads((folder/'summary.json').read_text())
    seconds = summary['seconds']
    out = dict(seconds=seconds, release=summary['release'],
               different_fields=[k for k in saved if saved[k] != summary.get(k)])
    for name in ('cpu_idle_percent','idle_state_percent','wake_pipe_us','ssh_echo_us',
                 'sleep_20ms_lateness_us','y2q_net_into_cell_mW','y2q_cooling','y2q_panel'):
        out[name] = summary[name]
    out['input_uA'] = summary['y2q_cache']['input_uA']
    out['ctxt_s'] = summary['per_second'].get('ctxt')
    out['irq_s'] = {k:v for k,v in summary['per_second'].items()
                    if k.startswith('interrupts/') and v}
    # Split by CPU to distinguish policy groups. Do not count GIC hardware IDs.
    headers = [line[1:].split() for line in raw.splitlines() if line.startswith(':') and line[1:].lstrip().startswith('CPU0')]
    for kind in ('IPI1','IPI5'):
        pairs = [line.split(':',2)[2].split() for line in raw.splitlines()
                 if line.startswith(':'+kind+':')]
        if len(pairs)==2 and headers and all(h==headers[0] for h in headers):
            out[kind+'_s'] = {cpu:round((int(b)-int(a))/seconds,3)
                              for cpu,a,b in zip(headers[0],*pairs) if a.isdigit() and b.isdigit()}
    for field in ('sample','sweeps','us','failed'):
        values = [int(v) for v in re.findall(r'\b'+field+r'=(\d+)',raw)]
        if values:
            out[field] = dict(first=values[0],last=values[-1],stats=client.distribution(values))
    mem = folder/'memlat.log'
    if mem.exists():
        rows = re.findall(r'^cpu=7 KiB=65536 latency_ns=([\d.]+) stream_MiB_s=([\d.]+) verify=ok$',
                          mem.read_text(),re.M)
        out['cpu7_64MiB'] = [dict(ns=float(ns),MiB_s=float(rate)) for ns,rate in rows]
    return out


if __name__ == '__main__':
    print(json.dumps([summarize(Path(folder)) for folder in sys.argv[1:]],indent=2))
