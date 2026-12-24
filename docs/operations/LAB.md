# Lab command · host trial only

The live launchers are unchanged. Read [CURRENT](CURRENT.md) and the
selected lean contract first. Run from the repository root. Only `start`
and `queue` can call a runner. They run in the foreground. Keep the launch
terminal available for cues. The examples show separate operations.

```sh
lab=workspace/public/src/scripts/lab/lab.py
python3 "$lab" status
python3 "$lab" import s20plus "$delivery" "$name" --base "$base" --seconds "$window"
python3 "$lab" import s22plus "$bundle" "$label" --base "$reference" --battery "$minimum"
python3 "$lab" start s20plus "$name" --attended
python3 "$lab" follow "$job"
python3 "$lab" wait "$job" --timeout 900
python3 "$lab" queue s20plus "$next" "$job" --away
python3 "$lab" replay "$recorded_log" "$another_log"
```

Use `--attended` only on the operator's word for that run, including a
queued run. For `--away`, first check the return evidence, exclusions and
reviews in the contract. Import with `--reason TEXT` for a checked mixed
session image change. Never infer presence or reuse a previous explanation.
Only the runner can admit a run. No command creates a grant or resumes
recovery. Leave any interrupted owner with its original recovery procedure.

## Delivery

Use a fresh name under `workspace/private/outputs/<target>-lean-images/`.
Supply a direct directory containing a sealed S20+ `pair.json` alongside
`AP.tar.md5`, or a self-contained S22+ BV21 `delivery.json` with its
pinned files. Include `task.json` or use `--base` to take the target, scope,
recovery and budgets from a local same-target task. Check the window for
this image. S22+ also reserves the delivery margin. The runner checks both
APs and recovery again. A partial copy has no final `lab.json`.

An optional `client.json` alongside the delivery or supplied with `--client`
describes a fixed SSH client. Put the private SSH identity in `key` and the
pinned host entry in `known_hosts` beside that JSON. Each file field is an
object containing its byte `size` and `sha256`. Include `target`, `ap_sha256`,
`alias` (the pinned host alias), numeric `port` and ordered `steps`. Both
targets accept `uptime`, `memory`, `version`, `status`, `panel` and `storage`
where the guest provides them. The SSH user is `lab`. No shell text,
image-name dispatch, panel commands or storage triggers are accepted.

S22+ uses the station's network after its authenticated handshake. S20+
also needs `host_mac`, `host_ip` and `device_ip` for its private USB /30.
Its optional last step `heartbeat` waits for the guest to report an
operator-confirmed dark panel and admission. Arrange that separately.
Explicit cooling delays the next attempt. A lost reply stops pulses.
The temporary host profile stays until USB departure. If the runner ends
while the guest is still present, inspect the retained `profile.json`.

## Records

The printed job path is under `workspace/private/ops/YYYYMMDD/` (KST).
Follow shows events and physical cues. Raw client output and the report
draft stay private. The runner still owns `workspace/private/runs/`.
Status reads local records only. A wait timeout leaves the job alone.
Queue waits for one named job, verifies its original healthy result and
claims the successor once. A failed observation can coexist with a healthy
close. Replay compares old log decisions with archived results and cannot
feed the queue. Review the draft and redact it before updating a public log.
