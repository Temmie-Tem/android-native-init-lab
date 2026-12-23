"""Rebase only the U7cw hunks displaced in 7.3. Keep VM and physical probes distinct."""
from pathlib import Path
import re
import os
import subprocess as sp
from stage import apply, L


def once(s, before, after):
    if s.count(before)!=1:
        raise ValueError(f'check=warm_anchor_{before[:30]} value={s.count(before)} limit=1')
    return s.replace(before,after)


def rebase(mode,patch,rel):
    src = Path(os.environ['D'])/'warm'/('port-'+mode)
    f = src/rel
    # GENI and RC are byte-identical on v1.2 and U7cw before the port.
    # OSM has the lower Debian1 ceiling and a different model LUT.
    if f.name in ('i2c-qcom-geni.c','pcie-qcom.c','osm-l3.c'):
        folder = Path(os.environ['A'])/('series' if mode=='board' else 'model-series')
        for p in sorted(folder.glob('*.patch')):
            for diff in re.split(rb'(?=^--- (?:a/|/dev/null))',p.read_bytes(),flags=re.M)[1:]:
                if diff.splitlines()[1]==b'+++ b/'+rel.encode():
                    apply(src,diff)
        text = f.read_text()
        if f.name=='osm-l3.c':
            text = once(text,'1612800000UL','1382400000UL')
            text = once(text,'.max_state = 4, .lut_tables = { 300000000, 614400000, 1228800000, 1612800000 }',
                        '.max_state = 3, .lut_tables = { 300000000, 614400000, 1228800000 }')
    else:
        skip = {'dd.c':[121], 'cpuidle-psci-domain.c':[161], 'qcom-pdc.c':[435],
                'qcom-rpmh-regulator.c':[60], 'ufs-qcom.c':[736],
                'rpmh-rsc.c':[451,493,513] if mode=='board' else []}.get(f.name)
        if not skip:
            return patch.read_bytes()
        head,*parts = re.split(rb'(?=^@@ -)',patch.read_bytes(),flags=re.M)
        parts = [x for x in parts if int(x.split(b',')[0][4:]) not in skip]
        apply(src,head+b''.join(parts))
        text = f.read_text()
        if f.name=='dd.c':
            text = once(text,'\t\tbus_probe_device_deferred(dev);',
                        '\t\ty2q_deferred_worker(dev,1);\n\t\tbus_probe_device_deferred(dev);\n\t\ty2q_deferred_worker(dev,2);')
            text = once(text,'}\nstatic DECLARE_WORK(deferred_probe_work,',
                        '\ty2q_flush(work, Y_WORK_EXIT);\n}\nstatic DECLARE_WORK(deferred_probe_work,')
        if f.name=='cpuidle-psci-domain.c':
            # The 7.3 code already avoids setting OSI mode on PC systems.
            text = once(text,'\tpr_info("Initialized CPU PM','\ty2q_provider_progress(0,0);\n\tpr_info("Initialized CPU PM')
        if f.name=='qcom-pdc.c':
            anchor = 'irq_domain_update_bus_token(pdc_domain, DOMAIN_BUS_WAKEUP);'
            text = once(text,anchor,anchor+'\n\ty2q_pdc_ready();')
        if f.name=='qcom-rpmh-regulator.c':
            anchor = '#define RPMH_REGULATOR_REG_VRM_VOLTAGE'
            text = once(text,anchor,'extern void y4_ldoa17(struct device *, u32, bool);\n'+anchor)
        if f.name=='ufs-qcom.c':
            anchor = 'err = ufshcd_disable_host_tx_lcc(hba);'
            text = once(text,anchor,anchor+'''
		y4_trace(hba->mmio_base, "pre-link");
		pr_info("U7 release_settled_to_prelink_us=%lld\\n", ktime_us_delta(ktime_get(), released));''')
        if f.name=='rpmh-rsc.c':
            # Keep the static request lifetime and timeout. Upstream now owns
            # both command formatting and response capture through is_read.
            text = text[:text.index('static bool y4_is_read(')]+text[text.index('void y4_ldoa17('):]
            text = once(text,'req->msg.num_cmds = 1;', 'req->msg.is_read = true;\n\treq->msg.num_cmds = 1;')
    f.write_text(text)
    r = sp.run(['diff','-u','--label','a/'+rel,'--label','b/'+rel,L/rel,f],stdout=sp.PIPE)
    if r.returncode!=1:
        raise ValueError(f'check=warm_delta_{rel} value={r.returncode} limit=1')
    return r.stdout
