"""Offline, single UFS VM per test. Production helper and real PTY, no NIC."""
import json
import os
from pathlib import Path
import re
import stat
import subprocess as sp
import sys
import tempfile
from slot_crash import launch,model,record,require,WORK,ROOT
from service_vm import policy,SLOTS
from slot_packages import STORE,mirror
D=SLOTS.parent
BASE=Path((ROOT/'s3-final.log').read_text().splitlines()[0])
LAB=ROOT/'media'
SERVER6=None
LINKS=('refuse-links','after-refuse','stuck-seed','stuck-boot','stuck-fixed')
REFUSAL={'missing':'slots_parent','dirty':'gate_9','mismatch':'first_S3_map','bad-keys':'operator_auth'}
PACKAGES='nano tree curl bash-completion htop strace cpio iw iputils-ping dbus-bin dbus-daemon dbus-session-bus-common dbus-system-bus-common libffi8 libatomic1 libjansson4 libexpat1 libbrotli1 libqrtr1 libqrtr-dev'


def build(out,profile,kind):
    seed=json.loads((ROOT/'post.json').read_text())['census']
    facts=seed|json.loads((LAB/'model.json').read_text())
    facts['map_sha256']=(BASE/'map').read_text()
    if kind in REFUSAL:
        (out/'refusal').touch()
        if kind=='mismatch':facts['map_sha256']='00'*32
    (out/'fixture.json').write_text(json.dumps(facts))
    nonce=(LAB/'nonce').read_bytes()
    (out/'nonce').write_bytes(nonce)
    lan=kind in ('nginx','lan','restore','disabled','stop')
    if SERVER6:(out/'server6').touch()
    if kind=='heat-seal':(out/'heat-seal').touch()
    if lan:(out/'lan').touch()
    if kind=='nginx':(out/'web').touch()
    if kind in ('resume','after-refuse'):(out/'resume').touch()
    if kind in LINKS:(out/'banner').touch()
    if kind in ('refuse-links','stuck-seed','stuck-boot','after-refuse'):(out/'tiny').touch()
    if kind=='stuck-seed':(out/'legacy').touch()
    if kind=='stuck-boot':(out/'rescue').touch()
    sp.run([sys.executable,'-B',D/'pair_fixture.py',out,profile,'suite'],check=True)
    sp.run(['aarch64-linux-gnu-gcc','-Os','-Wall','-Werror','-static','-s',SLOTS/'client.c','-o',out/'client'],check=True)
    sp.run(['file',out/'client'],check=True)
    _,files=policy((ROOT/'server5.l1').read_text())
    files['debian.sources']=b'Types: deb\nURIs: file:/run/s4/mirror\nSuites: trixie\nComponents: main\nArchitectures: arm64\nSigned-By: /run/s4/archive.gpg\n'
    if kind in ('one','heat','heat-seal','batch','cut','firmware','again','upgrade','reject'):
        files.update(mirror())
    if kind in ('upgrade','reject'):
        # Exercise a real version transition without reaching beyond the cached pool.
        # The VM only holds the other installed packages at their current versions.
        status=sp.check_output(['debugfs','-R','cat /var/lib/dpkg/status',LAB/'clean.ext4'],
                               stderr=sp.DEVNULL,text=True)
        held=[n for n in re.findall('^Package: (.*)$',status,re.M) if n!='zlib1g']
        files['preferences']+=('\nPackage: '+' '.join(held)+'\nPin: version *\nPin-Priority: -1\n').encode()
    if kind=='failure':
        fixture=out/'fixture/DEBIAN'
        fixture.mkdir(parents=True)
        fixture.chmod(0o755)
        (fixture/'control').write_text("Package: s4-fixture\nVersion: 1\nArchitecture: arm64\nMaintainer: VM fixture\nDescription: VM negative case\n")
        (fixture/'postinst').write_bytes((SLOTS/'fail-postinst').read_bytes())
        (fixture/'postinst').chmod(0o755)
        sp.run(['dpkg-deb','--root-owner-group','--build',fixture.parent,out/'failed.deb'],check=True)
        files['failing.deb']=(out/'failed.deb').read_bytes()
        files['inside']=files['inside'].replace(b'case "$op" in',(SLOTS/'negative.sh').read_bytes()+b'case "$op" in')
    if kind in ('nginx','again'):
        from hashlib import sha256
        nginx=(STORE/'retained-nginx').read_bytes()
        require(sha256(nginx).hexdigest()=='632d83707a73313aafc85c80d8560ea4c945e26d6bd39cb91ff3011603151e1c','nginx')
        files['retained-nginx']=nginx
    if kind=='nginx':
        # Deliberately send a valid RAM-only wire opcode over the disk
        # socket, without relying on the friendly client's CLI parser.
        src=(SLOTS/'client.c').read_text().replace('struct package_request req={.op=op};',
                "op='O'; struct package_request req={.op=op};").replace('"/slot/control"','"/run/packages"')
        (out/'wrong.c').write_text(src)
        sp.run(['aarch64-linux-gnu-gcc','-I',SLOTS,'-Wall','-Werror','-Os','-static','-s',
                out/'wrong.c','-o',out/'wrong'],check=True)
        sp.run(['file',out/'wrong'],check=True)
        files['wrong']=(out/'wrong').read_bytes()
    files['apt']=(out/'client').read_bytes()
    files['suite']=(SLOTS/'suite.sh').read_bytes().replace(b'@PACKAGES@',PACKAGES.encode()).replace(b'@MODE@',kind.encode())
    blobs={'init':(out/'write').read_bytes(),'inventory':(ROOT/'inventory').read_bytes(),
           'sd_mod.ko':(WORK/'sd/sd_mod.ko').read_bytes(),'wifi.key':bytes(32),
           'g0q_ml030.ko':(STORE/profile/'pci/g0q_ml030.ko').read_bytes(),
           'l2.gpt':(LAB/'pair').read_bytes(),'l2.uuid':(LAB/'uuid').read_bytes(),'nonce':nonce,
           'slot.key':bytes(32),'slot-enter':files['apt']}
    if SERVER6:
        blobs.update({'operator.seed':b'', 'test.pub':(SERVER6/'test.pub').read_bytes(),kind:b''})
        if kind=='cut-remove':blobs['remove-test']=b''
    if lan:
        from slot_lan import network
        blobs.update(network(out))
        blobs[kind]=b''
    blobs.update({'s4/'+k:v for k,v in files.items()})
    dirs={'dev','proc','sys','l2','run'}
    for k in blobs:dirs.update(str(p) for p in Path(k).parents if p!=Path('.'))
    entries=[(k,stat.S_IFDIR|0o755,b'',0,0) for k in sorted(dirs)]
    entries.append(('dev/console',stat.S_IFCHR|0o600,b'',5,1))
    entries+= [(k,stat.S_IFREG|(0o555 if k.startswith('s4/') or k=='slot-enter' else 0o500),d,0,0) for k,d in blobs.items()]
    (out/'job.gz').write_bytes(model.vm.archive(entries))


def link_checks(kind,text,r):
    """Banner, selector and rescue expectations of the clone-limit cases."""
    live=re.findall(r'VM LIVE (.*)',text)
    final=re.findall(r'VM FINAL (.*)',text)
    require(live and final,'banner lines')
    if kind=='refuse-links':
        # Preflight in the live session, then the checkpoint refuses at close.
        require('LIVE_CHECK_REFUSED' in text and re.search(r'check=clone_links measured=(6[5-9]|[7-9]\d) limit=64',text) and
                'file=home/lab/links/' in text,'live preflight')
        require('checkpoint refused' in live[-1] and 'check=clone_links' in live[-1] and
                'file=home/lab/links/' in live[-1] and 'limit=64' in live[-1],'live banner '+live[-1])
        require('VM shell PASS' in text,'live session must go on')
        require('RAM fallback' in final[-1] and 'check=clone_links' in final[-1] and
                re.search(r'measured=(6[5-9]|[7-9]\d) limit=64',final[-1]) and 'file=home/lab/links/' in final[-1],'final banner '+final[-1])
        require(r['check']=='clone_links','refusal check')
    elif kind in ('after-refuse','stuck-seed','stuck-fixed'):
        require('VM shell PASS' in text and not r['errno'],'session')
        require({'after-refuse':'CLEAN_AFTER_REFUSAL','stuck-seed':'LINKS_SEALED','stuck-fixed':'FIXED_CLONE_OK'}[kind] in text,'marker')
    else:
        require('RESCUE_READONLY_OK' in text and 'VM shell PASS' in text,'rescue session')
        require(r['check']=='clone_links' and r['errno'],'recorded refusal')
        require('read-only rescue' in live[-1] and 'check=clone_links' in live[-1],'rescue banner '+live[-1])
        require('file=home/lab/links/' in final[-1] and 'limit=64' in final[-1],'final banner '+final[-1])


def run(kind,profile,donor):
    require(profile in ('s4-short','s4-long') and (SERVER6 and (kind in REFUSAL or kind in ('heat','heat-seal','cut-remove')) or kind in ('home-test','remove-test','verify-test','one','idle','nginx','lan','restore','disabled','stop','batch','again','failure','cut','rollback','upgrade','firmware','resume','reject')+LINKS),'role')
    require(donor==BASE or (donor.parent==STORE and donor.name.startswith('vm-')),'VM seed')
    out=Path(tempfile.mkdtemp(dir=STORE,prefix='vm-'+kind+'-'))
    print(out,flush=True)
    build(out,profile,kind)
    disk=out/'scratch.raw'
    src=donor/('job.raw' if donor==BASE else 'scratch.raw')
    if kind=='missing':src=LAB/'clean.raw'
    if kind=='dirty':
        ref=out/'dirty.raw'
        model.clone(src,ref)
        with ref.open('r+b') as f:
            off=model.FIRST+1120
            b=os.pread(f.fileno(),1,off)[0]
            require(not b&4 and os.pwrite(f.fileno(),bytes([b|4]),off)==1,'set needs_recovery')
        src=ref
    if kind=='bad-keys':
        ref=out/'bad-keys.raw'
        model.clone(src,ref)
        fs=out/'keys.ext4'
        with fs.open('xb') as f:f.truncate(model.END-model.FIRST)
        model.extent_copy(src,fs,model.FIRST,model.END,0)
        block=int(sp.check_output(['debugfs','-R','blocks /.diskroot/server6.keys',fs],
                                  stderr=sp.DEVNULL).split()[0])
        fs.unlink()
        with ref.open('r+b') as f:
            off=model.FIRST+block*4096
            require(os.pread(f.fileno(),8,off)==b'S6KEYS01','operator record')
            require(os.pwrite(f.fileno(),b'!',off+64)==1,'test changed authenticated bytes')
        src=ref
    model.clone(src,disk)
    target={'cut':'Unpacking nano','cut-remove':'VM OPERATOR restored-remove PASS'}.get(kind)
    text=launch(out/'job.gz',disk,out/'job.log',target)
    model.compare(src,disk,kind in REFUSAL)
    if kind in ('dirty','bad-keys'):src.unlink()
    if target:return out
    if SERVER6 and kind in ('home-test','remove-test','verify-test','resume'):
        expect={'home-test':'add','remove-test':'restored-remove','verify-test':'empty','resume':'empty'}[kind]
        require('VM OPERATOR '+expect+' PASS' in text,'operator persistence')
    if kind in ('nginx','lan','restore','disabled'):
        if kind=='nginx':
            require('VM NGINX PASS' in text and 'check=web_login value=1' in text and
                    'WEB_SHELL_OK' in text,'nginx or web')
        require('VM end 0' in text and 'VM HTTP port=80 peer=home ready=0 expected=0' in text,'shutdown')
        if kind=='lan':require('VM LAN PASS' in text and 'check=lan_bind_filter value=98' in text,'LAN')
        if kind=='restore':require('port=80 active=80' in text,'persist')
        if kind=='disabled':require('configured=off port=0 active=0' in text,'disable')
    r=record(text,bytes(32),re.search('VM id=(.*)',text)[1].strip(),json.loads((out/'fixture.json').read_text()),
             (out/'nonce').read_bytes(),profile,vm=True)
    print({k:v for k,v in r.items() if k!='post'})
    if kind in REFUSAL:
        require(r['check']==REFUSAL[kind] and r['errno'] and r['phase']<4 and
                r['blocks']==r['sent']==r['flushes']==0 and 'VM BANNER server6 RAM fallback' in text and
                ('check='+r['check']+' measured=') in text,'unchanged refusal')
    elif kind in LINKS:
        link_checks(kind,text,r)
    elif kind in ('heat','heat-seal'):
        marker='VM drain notification PASS' if kind=='heat' else 'VM heat before publish'
        require(marker in text and 'Installed tree (arm64)' in text and 'END_TRANSACTION' in text,
                'thermal package transaction')
        if kind=='heat' and r['errno']:
            # Slow TCG may exhaust the reserve during the content walk.
            limit=int(re.search(r"VM drain begin=\d+ limit=(\d+)",text)[1])
            require(r['check']=='cpu_drain_ms' and r['measured']>=r['limit']==limit
                    and r['completed']==3 and r['ro']==[7,4,7] and not (r['pending'] or r['denied'] or r['failed']),
                    'late thermal refusal')
            print('thermal deadline, trial refused')
        else:
            require(r['completed']==7 and not r['errno'],'thermal verified close')
    elif kind=='stop':
        require('VM STOP CLOSED' in text and 'VM HTTP port=80 peer=home ready=0' in text and
                r['check']=='publish_live' and r['pending']==r['denied']==0,'early stop cleanup')
    elif kind in ('failure','firmware','rollback','reject'):
        expected={'failure':'S4_CONFINEMENT_OK','firmware':'forbidden_payload','rollback':'Rollback requested','reject':'UPGRADE_OK'}[kind]
        require(expected in text and r['check']==('rollback' if kind in ('rollback','reject') else 'apt_exit')
                and r['pending']==r['denied']==0 and r['ro']==[7,4,7],'expected negative')
    else:
        require('VM shell PASS' in text and not r['errno'],'failed session')
    print('PASS',flush=True)
    return out


if __name__=='__main__':
    os.umask(0o077)
    run(sys.argv[1],sys.argv[2],Path(sys.argv[3]).resolve() if len(sys.argv)>3 else BASE)
