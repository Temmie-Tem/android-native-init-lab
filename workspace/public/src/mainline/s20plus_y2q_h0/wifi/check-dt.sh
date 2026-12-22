#!/bin/bash
# SPDX-License-Identifier: GPL-2.0-only
# Compile the H0 board both ways. Do not change the boot candidate.
set -euo pipefail
umask 077
y=workspace/public/src/mainline/s20plus_y2q_h0
d=$PWD/workspace/private/scratch/y2q-wifi-h0
k=$d/linux
export TMPDIR=$d
w=$(mktemp -d "$d/dt.XXXXXX")
printf '#include "sm8250-samsung-y2q-h0.dts"\n' > "$w/base.dts"
cp "$w/base.dts" "$w/wifi.dts"
printf '#include "wifi/y2q-wifi.dtsi"\n' >> "$w/wifi.dts"
cp "$y/wifi/rc0/rc0-id.dts" "$w/id.dts"
for b in base wifi id; do
    timeout 20 aarch64-linux-gnu-gcc -E -nostdinc -undef -D__DTS__ -x assembler-with-cpp \
        -I "$y" -I "$k/scripts/dtc/include-prefixes" -I "$k/arch/arm64/boot/dts/qcom" \
        "$w/$b.dts" -o "$w/$b.pp"
    timeout 20 "$d/out/scripts/dtc/dtc" -@ -I dts -O dtb -o "$w/$b.dtb" \
        "$w/$b.pp" 2> "$w/$b.log" || { cat "$w/$b.log"; exit 1; }
done
diff -u "$w/base.log" "$w/wifi.log"
diff -u "$w/base.log" "$w/id.log"
dtb=$w/wifi.dtb
get() { timeout 3 fdtget -t "$1" "$dtb" "$2" "$3"; }
node() { get s /__symbols__ "$1"; }
ref() { get u "$(node "$1")" phandle; }
n=0
expect() {
    local actual
    actual=$(get "$1" "$2" "$3")
    [[ "$actual" == "$4" ]] || { echo "$2 $3 expected '$4', got '$actual'"; exit 1; }
    ((++n))
}
rc=$(node pcie0)
phy=$(node pcie0_phy)
port=$(node pcieport0)
wifi=$(node y2q_wlan)
en=$(node y2q_wlan_enable)
pins=$(node pcie0_default_state)
gcc=$(ref gcc)
smmu=$(ref apps_smmu)
for path in "$rc" "$phy" "$port" "$wifi" "$en" "$(node ufs_mem_hc)" "$(node ufs_mem_phy)"; do
    expect s "$path" status disabled
done
expect s / compatible "samsung,y2q qcom,sm8250"
expect u "$rc" linux,pci-domain 0
expect u "$rc" num-lanes 1
expect u "$rc" max-link-speed 1
expect u "$rc" phys "$(ref pcie0_phy)"
expect u "$rc" power-domains "$gcc 0"
expect u "$rc" perst-gpios "$(ref tlmm) 79 1"
expect s "$pins/perst-pins" pins gpio79
expect s "$pins/clkreq-pins" pins gpio80
expect s "$pins/clkreq-pins" function pci_e0
expect s "$rc" interrupt-names "msi0 msi1 msi2 msi3 msi4 msi5 msi6 msi7 global"
expect u "$rc" interrupts "0 141 4 0 142 4 0 143 4 0 144 4 0 145 4 0 146 4 0 147 4 0 148 4 0 140 4"
expect u "$rc" iommu-map "0 $smmu 7168 0 1 256 $smmu 7169 0 1"
expect u "$rc" clocks "$gcc 53 $gcc 49 $gcc 51 $gcc 52 $gcc 54 $gcc 55 $gcc 4 $gcc 22"
expect s "$phy" compatible qcom,sm8250-qmp-gen3x1-pcie-phy
expect u "$phy" clocks "$gcc 71 $gcc 51 $gcc 73 $gcc 46 $gcc 53"
expect u "$phy" assigned-clock-rates 100000000
expect u "$phy" vdda-phy-supply "$(ref vreg_l5a_0p88)"
expect u "$phy" vdda-pll-supply "$(ref vreg_l9a_1p2)"
for limit in min max; do
    expect u "$(node vreg_l5a_0p88)" "regulator-$limit-microvolt" 880000
    expect u "$(node vreg_l9a_1p2)" "regulator-$limit-microvolt" 1200000
done
expect s "$port" compatible pciclass,0604
expect u "$port" wlan-enable-supply "$(ref y2q_wlan_enable)"
expect u "$en" gpio "$(ref tlmm) 90 0"
expect u "$en" enable-active-high ""
expect u "$en" startup-delay-us 200000
expect s "$port/wifi@0" compatible pci14e4,4475
expect u "$wifi" reg "65536 0 0 0 0"
expect u "$wifi" interrupt-parent "$(ref tlmm)"
expect u "$wifi" interrupts "150 4"
absent() {
    local list
    list=$(timeout 3 fdtget "$1" "$dtb" "$2")
    if grep -Fxq "$3" <<< "$list"; then echo "unexpected $2 $3"; exit 1; fi
    ((++n))
}
absent -p "$rc" samsung,y2q-rc0-id-only
absent -p "$rc" wake-gpios
absent -l "$pins" wake-pins
expect s "$wifi" brcm,board-type samsung,y2q-semco_sem_e43_cs53
expect s "$rc" pinctrl-names "default sleep"
expect u "$rc" pinctrl-0 "$(ref pcie0_default_state)"
expect u "$rc" pinctrl-1 "$(ref y2q_clkreq_sleep)"
expect s "$(node y2q_clkreq_sleep)" pins gpio80
expect s "$(node y2q_clkreq_sleep)" function gpio
expect u "$(node y2q_clkreq_sleep)" bias-pull-up ""
expect u "$(node y2q_clkreq_sleep)" input-enable ""
# The ID-only DTS powers the switch directly. It never publishes a slot.
dtb=$w/id.dtb
for path in "$rc" "$phy" "$en"; do expect s "$path" status okay; done
for path in "$port" "$wifi" "$(node pcie1)" "$(node pcie2)" "$(node ufs_mem_hc)" "$(node ufs_mem_phy)"; do
    expect s "$path" status disabled
done
expect u "$rc" samsung,y2q-rc0-id-only ""
expect u "$rc" wlan-enable-supply "$(ref y2q_wlan_enable)"
expect u "$rc" phys "$(ref pcie0_phy)"
expect u "$rc" perst-gpios "$(ref tlmm) 79 1"
expect u "$rc" max-link-speed 1
expect u "$(node tlmm)" gpio-reserved-ranges "20 4 40 4"
expect s /chosen bootargs "rdinit=/init cpuidle.off=1"
expect s "$(node usb_1_dwc3)" dr_mode peripheral
expect s "$(node usb_1_dwc3)" maximum-speed high-speed
echo "$n DT checks passed, identical compiler diagnostics ($(wc -l < "$w/wifi.log") lines)"
