"""S20+ 7.2.11-only overlay. Single-purpose, immutable RAM kernels C and W."""
from pathlib import Path
import hashlib
import json
import re
import subprocess as sp
from u6 import reference

here = Path(__file__).resolve().parent


def inputs(src, capture):
    reference(src,capture)
    # Populate all four sparse VM fixtures with only the existing, verified
    # partition sectors. No firmware, payload or partition data in source.
    disks = json.loads((capture/'inventory.json').read_text())['disks']
    out = src.parent/'tables'
    out.mkdir(exist_ok=True)
    for name,disk in disks.items():
        assert name == 'sd' + chr(97+disk['lun'])
        for kind in ('headers','arrays'):
            span = disk['gpt']['spans'][kind]
            raw = (capture/(name+'-'+kind+'.stdout.bin')).read_bytes()
            assert hashlib.sha256(raw).hexdigest() == span['sha256']
            for start,count in span['ranges']:
                assert 0 <= start < start+count <= disk['blocks'] and count <= 4
                assert len(raw) >= count*4096
                (out/f"{disk['lun']}-{start}").write_bytes(raw[:count*4096])
                raw = raw[count*4096:]
            assert not raw


def install(src, mode, modify, once, capture, cold, trial=7):
    inputs(src,Path(capture))
    for name in ('reply.inc','reply_log.inc','reply_model.inc'):
        (src/'init'/name).write_bytes((here/name).read_bytes())
    # Build on U5's pre-probe checks and real cold retirement. Unlike U6,
    # C enters from a firmware-owned RUN list, never a stopped warm trial.
    file = src/'init/y2q-read.c'
    s = file.read_text()
    prefix = s[:s.index('enum step {')]
    prefix = prefix.replace('#include "pure.h"\n#include "policy.h"\n','').replace('#include "header-sha.h"\n','')
    prefix = once(prefix,'#if IS_ENABLED(CONFIG_BLK_DEV_SD) ||', '''#if !IS_ENABLED(CONFIG_BLK_DEV_SD) || IS_ENABLED(CONFIG_BLK_DEV_BSG) || \\
    IS_ENABLED(CONFIG_CHR_DEV_SG) || IS_ENABLED(CONFIG_SCSI_UFS_CRYPTO) || \\
    IS_ENABLED(CONFIG_DEBUG_FS) || IS_ENABLED(CONFIG_SCSI_UFSHCD_PCI) ||''')
    prefix = once(prefix,'/* One owned list after cold link. No host parameters, disk or discovery. */',
                  '/* Gated UFSHCD discovery and read-only disk transport. */')
    prefix += '#define Y7_COLD '+str(int(cold))+'\nstatic struct y2q_swap x;\n'
    prefix += s[s.index('#if FIXTURE'):s.index('/* Check the complete wire')]
    prefix += s[s.index('/* The generic core'):s.index('/* A failed warm link')]
    warm = s[s.index('int y4_warm(struct device *dev'):s.index('    rc=sequence();')]
    warm = once(warm,'u32 val, run;', 'u32 run;')
    warm = once(warm,'if (atomic_xchg(&once,1)', 'if (Y7_COLD || atomic_xchg(&once,1)')
    warm = warm[:warm.index('    if (dma_set_mask')] + '''    rc = y7_alloc(dev);
    if (rc) return rc;
''' + warm[warm.index('    if (y5_stage("swap"))'):]
    warm += '    return link_rc = y7_init_link();\n}\n'
    tail = s[s.index('/* Publish the next stage'):]
    tail = once(tail,'    return launch();','    return y7_observe();')
    body = prefix + (here/'transport7.inc').read_text() + (here/'host7.inc').read_text()
    probe = (here/'probe7.inc').read_text()
    j = probe.index('#if FIXTURE')
    body += probe[:j]+warm+probe[j:]+tail
    file.write_text(body.replace('arm5','arm7').replace('U5 ','U7 ').replace('Y5_NEXT','Y7_NEXT'))
    (src/'init/gate7.inc').write_bytes((here/'gate7.inc').read_bytes())

    def core(raw):
        raw = once(raw,'static const struct scsi_host_template ufshcd_driver_template = {',
                   '''extern const struct scsi_host_template y7_template;
static const struct scsi_host_template ufshcd_driver_template __maybe_unused = {''')
        raw = once(raw,'scsi_host_alloc(&ufshcd_driver_template,','scsi_host_alloc(&y7_template,')
        if mode == 'model':
            for tag,kind in [('tag','TRANSFER'),('task_tag','TASK')]:
                raw = once(raw,f'ufshcd_writel(hba, 1 << {tag}, REG_UTP_{kind}_REQ_DOOR_BELL);',
                           'dev_err(hba->dev, "y2q generic issue refused\\n");')
            return raw
        raw = once(raw,'extern int y4_warm(', 'extern int y7_select(struct ufs_hba *);\nextern int y4_warm(')
        i = raw.index('\terr = y4_warm(dev, mmio_base);')
        j = raw.index('\tif (y5_stage("cold-retire"))',i)
        raw = raw[:i]+'''	err = y7_select(hba);
	if (err)
		return err;
	if (!Y7_COLD) {
		err = y4_warm(dev, mmio_base);
		y2q_ufs_note("warm_rc=%d\\n", err);
		return 0;
	}
	if (y5_stage("streams"))
		return -ECANCELED;
'''.replace('Y7_COLD',str(int(cold))) + raw[j:]
        raw = once(raw,'if (powered && rc >= 0 && !y3_timeout) {',
                   'if (powered && rc >= 0 && !y3_timeout) {\n\t\t\tif (y5_stage("cold-pa")) return -ECANCELED;')
        return raw.replace('U5 ','U7 ')

    path = 'drivers/ufs/core/ufshcd.c'
    if mode == 'model':
        modify(src,path,core)
    else:
        (src/path).write_text(core((src/path).read_text()))
        for name in ('ufs/host/ufs-qcom.c','phy/qualcomm/phy-qcom-qmp-ufs.c','soc/qcom/rpmh-rsc.c'):
            f = src/'drivers'/name
            f.write_text(f.read_text().replace('U5 ','U7 ').replace('No SCSI host, W-LU','No W-LU'))

    # This dedicated RAM kernel has no other block backend. Deny before
    # flush normalization, both ioctl ABIs, and at sd command preparation.
    def block(s):
        i = s.index('void submit_bio_noacct(struct bio *bio)')
        j = s.index('might_sleep();',i)
        return s[:j]+'''if (bio_op(bio) != REQ_OP_READ || (bio->bi_opf & (REQ_PREFLUSH | REQ_FUA)))
		goto end_io;

	''' + s[j:]

    def ioctl(s):
        for entry in ('long blkdev_ioctl(', 'long compat_blkdev_ioctl('):
            i = s.index('switch (cmd) {',s.index(entry))
            s = s[:i]+'''if (cmd != BLKROGET && cmd != BLKGETSIZE64 && cmd != BLKSSZGET &&
	    cmd != BLKPBSZGET && cmd != BLKGETSIZE && cmd != BLKBSZGET)
		return -EPERM;

	''' + s[i:]
        return s

    def disk(s):
        s = once(s,'sdkp->write_prot = 0;', 'sdkp->write_prot = 1;\n\tset_disk_ro(gd, true);')
        s = once(s,'set_disk_ro(sdkp->disk, 0);','set_disk_ro(sdkp->disk, true);')
        s = once(s,'sdkp->write_prot = ((data.device_specific & 0x80) != 0);','sdkp->write_prot = 1;')
        s = once(s,'sd_spinup_disk(sdkp);','sdkp->write_prot = 1;\n\tset_disk_ro(disk, true);\n\tsd_spinup_disk(sdkp);')
        # No VPD, mode pages, security protocol, cache or write-same probe.
        i = s.index('\t\tsd_read_write_protect_flag(sdkp, buffer);')
        j = s.index('\t\tsd_config_protection(sdkp, lim);',i)
        s = s[:i]+'''		sdkp->WCE = sdkp->DPOFUA = 0;
		lim->max_write_zeroes_sectors = 0;
		lim->max_hw_discard_sectors = 0;
''' + s[j:]
        s = once(s,'sd_config_write_same(sdkp, lim);','lim->max_write_zeroes_sectors = 0;')
        s = once(s,'if (sd_try_rc16_first(sdp)) {','if (sdp->host->max_cmd_len >= 16) {')
        s = once(s,'sdkp->max_retries = SD_MAX_RETRIES;', 'sdkp->max_retries = 0;')
        s = once(s,'PROBE_PREFER_ASYNCHRONOUS','PROBE_FORCE_SYNCHRONOUS,\n\t\t.suppress_bind_attrs = true')
        i = s.index('switch (req_op(rq))',s.index('static blk_status_t sd_init_command('))
        s = s[:i]+'''if (req_op(rq) != REQ_OP_READ || (rq->cmd_flags & (REQ_PREFLUSH | REQ_FUA)))
		return BLK_STS_IOERR;
	''' + s[i:]
        s = once(s,'ATTRIBUTE_GROUPS(sd_disk);','''static umode_t y7_sd_visible(struct kobject *k, struct attribute *a, int i)
{
	return a->mode & 0444;
}
static const struct attribute_group y7_sd_group = {
	.attrs = sd_disk_attrs, .is_visible = y7_sd_visible,
};
static const struct attribute_group *sd_disk_groups[] = { &y7_sd_group, NULL };''')
        for name in ('sd_try_rc16_first','sd_read_security','sd_read_write_same','sd_read_app_tag_own',
                     'sd_read_io_hints','sd_read_cache_type','sd_read_write_protect_flag'):
            s,n = re.subn(r'(?m)^static (int|void)(\s+)'+name+r'\(',
                          r'static __maybe_unused \1\2'+name+'(',s)
            assert n == 1,name
        return s

    def sysfs(s):
        s = once(s,'static const struct attribute_group scsi_shost_attr_group = {',
                 '''static umode_t y7_host_visible(struct kobject *k, struct attribute *a, int i)
{
	return a->mode & 0444;
}
static const struct attribute_group scsi_shost_attr_group = {
	.is_visible = y7_host_visible,''')
        i = s.index('return attr->mode;',s.index('static umode_t scsi_sdev_attr_is_visible('))
        return s[:i] + 'return attr->mode & 0444;' + s[i+len('return attr->mode;'):]
    modify(src,'drivers/scsi/sd.c',disk)
    modify(src,'drivers/scsi/scsi_sysfs.c',sysfs)
    modify(src,'block/blk-core.c',block)
    modify(src,'block/ioctl.c',ioctl)
    if trial>=8:
        import u8
        u8.install(src,mode,once)
        if trial==9:
            import u9
            u9.install(src,mode,once)


def user(d, script, rows, once, trial=7):
    prefix = f"u{trial}"
    for name,flags in [('u7-observe',[]),('u7-test',['-DU7_VM'])]:
        if trial==9: flags += ['-DU9']
        target = d/'tmp'/name.replace('u7',prefix)
        if trial>=8: flags += ['-DU8']
        sp.run(['aarch64-linux-gnu-gcc','-Wall','-Wextra','-Werror','-static','-s','-Os','-pthread',
                *flags,here/'observe7.c','-o',target],check=True)
        sp.run(['file',target],check=True)
    rows[f'usr/bin/{prefix}-observe'] = ((d/f'tmp/{prefix}-observe').read_bytes(),0o100700,0,0,0)
    script = once(script,'            cat y2q_ufs\n            exit 0','''            cat y2q_ufs
            cat y2q_replies 2>/dev/null || true
            for job in partitions identify qd1 qd4; do
                if [ -r "/run/u7-$job" ]; then cat "/run/u7-$job"; fi
            done
            klog 2000
            exit 0''')
    client = (here/'u6-client.py').read_text().replace('U6','U7').replace('u6-','u7-')
    client = client[:client.index('summary =')] + """summary = ('variant=', 'launch=', 'geometry=', 'job=', 'offline=', 'worker=',
           'unconfirmed=', 'lu=', 'a=', 'bench=', 'result=', 'disk=', 'probe=')
""" + client[client.index('\n\ndef waiting'):]
    if trial>=8:
        script = script.replace('/run/u7-', '/run/u8-')
        client = client.replace('U7','U8').replace('u7-','u8-')
        client = client.replace("'variant=',", "'completion=', 'completions=', 'refuse=', 'pm=', 'pm_sent=', 'pa=', 'timing ', 'pacp=', 'hash=', 'gpt=', 'variant=',")
    if trial==9:
        import u9
        script,client=u9.user(script,client,once)
    (d/f'{prefix}-client.py').write_text(client)
    return script
