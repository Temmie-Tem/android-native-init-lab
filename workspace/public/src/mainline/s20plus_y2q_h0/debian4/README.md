# Debian4 offline reproduction

**Superseded as an image.** These pieces moved into `base_v1`. Build base v1.1 instead:
copy `base_v1`, apply [base-v1.1.patch](base-v1.1.patch) with `patch -p1` inside the copy,
then follow the base README with a new output directory. Of `audit.py` only the source and
RAM filesystem half ever ran. The loader cases and its guest-log half did not.

Debian3 plus a working battery sampler, a readable kernel log and no
`clk_ignore_unused`. Needs the retained Debian3 output. Each guest takes `vm3.lock`.

| File | Change |
|---|---|
| `battery.h` | Replaces the generated `adc.h` and the old sampler loop |
| `debian4.patch` | Uses it in `extend.h`, names the refusal reason, adds `panel sense` |
| `adc_model.h` | Register model for the guest, never compiled into the board image |
| `klog` | Newest kernel lines for the lab user, at most 2000 lines and 128 KiB |
| `panel` | Accepts `sense` |

```bash
set -eu
umask 077
D=$PWD/workspace/public/src/mainline/s20plus_y2q_h0/debian4
O=$PWD/workspace/private/analysis/s20-debian3
P=$(mktemp -d "$PWD/workspace/private/analysis/s20-debian4.XXXXXXXX")
mkdir "$P/tmp"
export TMPDIR="$P/tmp" PYTHONDONTWRITEBYTECODE=1
J=$PWD/../android-native-init-lab-s20port/workspace/private/analysis/s20plus-y2q-7-rc0-id-20261223
E=$PWD/../android-native-init-lab-usbeth/workspace/private/analysis/s20plus-y2q-7-station2-20261223
A=$PWD/../android-native-init-lab-resident/workspace/private/scratch/ram30-armed
M=$PWD/../android-native-init-lab/workspace/private
for step in root model board package; do
  python3 -B "$D/build.py" "$step" "$P" "$O" "$J" "$E" "$A" "$M" >"$P/$step.log" 2>&1
done
for t in loaders ssh live adc-old adc-quiet adc-slow adc-glitch adc-stuck adc-open adc-cold adc-sid \
  adc-fault adc-warm adc-hot adc-lost sense noadmit blind steady expire gauge observed read-only spin \
  attach late idle no-vote hold-failed pstate ccf ahb clocks xo-loss gcc-read gdsc xo byte busy dual \
  ar drain loss timeout error stale normal crash freeze init-hang no-udc no-enumeration stuck wet \
  throttle mismatch p-entry-off hot missing never p-readback p-changed no-pon write-fail lost-write \
  hot-lost absent unit wifi-fail lan radio; do
  python3 -B "$D/test.py" "$P" "$E" "$A" "$M" "$t" >"$P/$t.log" 2>&1
done
python3 -B "$D/audit.py" "$P" "$O" "$E" "$A" >"$P/audit.log" 2>&1
rm -r -- "$P/linux-board" "$P/linux-model"
```

To package again after a source change, remove `$P/packaged` and `$P/candidate/handoff` first.
The model cannot show how the real PMIC status register behaves. See the
[panel report](../../../../../../docs/reports/S20PLUS_G986N_PANEL_OFF_H0_2026-12-23.md#debian4).
