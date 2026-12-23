# Debian3 offline reproduction

Run from this worktree root with the retained Debian2 inputs. This makes a fresh
private output with different identities and hashes. Keep both source copies
until packaging compares the generated headers. The two builds run in series.
Each fixture takes `vm3.lock`. A second process may use `Y2Q_VM_LOCK=vm5.lock`
for a separate case directory. SSH tests use local Unix sockets only.

```bash
set -eu
umask 077
D=workspace/public/src/mainline/s20plus_y2q_h0/debian3
O=$PWD/workspace/private/analysis/s20-debian2
P=$(mktemp -d "$PWD/workspace/private/analysis/s20-debian3.XXXXXXXX")
mkdir "$P/tmp"
export TMPDIR="$P/tmp" PYTHONDONTWRITEBYTECODE=1
J=$PWD/../android-native-init-lab-s20port/workspace/private/analysis/s20plus-y2q-7-rc0-id-20261223
E=$PWD/../android-native-init-lab-usbeth/workspace/private/analysis/s20plus-y2q-7-station2-20261223
A=$PWD/../android-native-init-lab-resident/workspace/private/scratch/ram30-armed
M=$PWD/../android-native-init-lab/workspace/private
for step in root model board package; do
  python3 -B "$D/build.py" "$step" "$P" "$O" "$J" "$E" "$A" "$M" >"$P/$step.log" 2>&1
done
rm -r -- "$P/linux-board" "$P/linux-model"
for t in loaders observed read-only spin attach late noadmit live steady expire gauge adc-hot adc-old idle \
  no-vote hold-failed pstate ccf ahb clocks xo-loss gcc-read gdsc xo byte busy dual ar drain \
  loss timeout error stale blind normal crash freeze init-hang no-udc no-enumeration stuck wet \
  throttle mismatch p-entry-off hot missing never p-readback p-changed no-pon write-fail lost-write \
  hot-lost ssh absent unit wifi-fail lan radio; do
  python3 -B "$D/test.py" "$P" "$E" "$A" "$M" "$t" >"$P/$t.log" 2>&1
done
python3 -B "$D/audit.py" "$P" "$O" "$E" "$A" >"$P/audit.log" 2>&1
(cd "$P" && sha256sum -c SHA256SUMS)
```

The model has a synthetic display and supply. It cannot establish the phone's
NoC response, MMCX voltage, DSI reception or successful physical return. See
the [panel report](../../../../../../docs/reports/S20PLUS_G986N_PANEL_OFF_H0_2026-12-23.md)
for the command order and limits.
