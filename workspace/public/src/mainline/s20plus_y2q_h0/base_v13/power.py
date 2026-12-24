"""Generate a single unbuilt delta for review. No I/O to any hardware.
These source drafts never enter either of the two qualified packages.
"""
from difflib import unified_diff
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TRIALS = ('fabric', 'display-xo', 'cpu1', 'wifi')


def plan(name):
    if name not in TRIALS:
        raise ValueError(f'check=power_case value={name} limit={",".join(TRIALS)}')
    files = {}

    def edit(path, before, after):
        text = files.get(path, (ROOT/path).read_text())
        if text.count(before) != 1:
            raise ValueError(f'check=anchor_{path} value={text.count(before)} limit=1')
        files[path] = text.replace(before, after)

    if name == 'fabric':
        # Measure CPU-side demand separately from fabric floors. Leave L3,
        # all unrelated clients and the little cluster's votes intact.
        edit('init/bandwidth.h', '\tpeak[DDR] = max(peak[DDR], ddr);', '''\tif (domain && khz == d->table[0].frequency) {
\t\tint cpu;
\t\tbool idle = true;

\t\tfor_each_cpu_and(cpu, &d->mask, cpu_online_mask)
\t\t\tif (!idle_cpu(cpu))
\t\t\t\tidle = false;
\t\tif (idle) {
\t\t\tpeak[L3] = max(peak[L3], d->bw[row][1]);
\t\t\treturn 0;
\t\t}
\t}
\tpeak[DDR] = max(peak[DDR], ddr);''')
    elif name == 'display-xo':
        # No global disable. Drop only the originally halted branch for
        # which the panel worker acquired its own reference. Never HF AXI.
        edit('init/panel_clock.h', 'static bool retain_branch', '''static struct clk *trial_xo;
static void trial_drop_xo(struct work_struct *work)
{
\tif (trial_xo && !READ_ONCE(stopped)) {
\t\tpr_info("Y2Q trial dropping held XO reference\\n");
\t\tclk_disable_unprepare(trial_xo);
\t\tpr_info("Y2Q trial XO still enabled=%d\\n", __clk_is_enabled(trial_xo));
\t}
}
static DECLARE_WORK(drop_xo, trial_drop_xo);

static bool retain_branch''')
        edit('init/panel_clock.h', '\treturn panel_safe() && !clk_prepare_enable(clk) && panel_safe() &&\n'
             '\t       __clk_is_enabled(clk) && (prd(GCC_BANK, off) & 0x80000001) == 1;',
             '''\tif (!panel_safe() || clk_prepare_enable(clk) || !panel_safe() ||
\t    !__clk_is_enabled(clk) || (prd(GCC_BANK, off) & 0x80000001) != 1)
\t\treturn false;
\tif (index == GCC_DISP_XO_CLK && old == BIT(31))
\t\ttrial_xo = clk;
\treturn true;''')
        edit('init/extend.h', '\t\t\tlog_panel_pair("dark");', '''\t\t\tlog_panel_pair("dark");
#if !MODEL
\t\t\tif (clocks_held && dpu_quiet && dsi_complete)
\t\t\t\tschedule_work(&drop_xo);
#endif''')
    elif name == 'cpu1':
        # Only CPU1 can try its domain state. Keep the return CPU, big
        # cores, prime, other little cores and cluster out of collapse.
        edit('y2q.dts','rdinit=/init cpuidle.off=1','rdinit=/init')
        files['y2q.dts'] += '\n' + ''.join(
            '&{/psci/power-domain-cpu'+n+'} { /delete-property/ domain-idle-states; };\n'
            for n in ('0','2','3','4','5','6','7','-cluster0'))
    else:
        # Reverse the observed station setting once, after the stress
        # suite. Re-read after changing. No firmware or association edits.
        edit('guest/periodic','step=@INTERVAL@','''initial=$(iw dev wlan0 get power_save 2>/dev/null)
case "$initial" in
    *": on") target=off ;;
    *": off") target=on ;;
    *) target=unknown ;;
esac
if [ "$target" = unknown ] || ! iw dev wlan0 set power_save "$target"; then
    echo "check=wifi_power value=unavailable limit=on_or_off" >>/run/ct2.errors
else
    after=$(iw dev wlan0 get power_save)
    echo "wifi_previous=$initial wifi_after=$after" >>"$table"
    [ "$after" = "Power save: $target" ] || echo "check=wifi_power value=$after limit=$target" >>/run/ct2.errors
fi
step=@INTERVAL@''')
    return ''.join(line for path,text in files.items() for line in unified_diff(
        (ROOT/path).read_text().splitlines(True),text.splitlines(True),'a/'+path,'b/'+path))
