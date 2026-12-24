"""Build the pin-checked passive RAM subset. Never import the sibling app."""
from pathlib import Path
import hashlib
import sys


def payload(root,python,work,put):
    src=Path(__file__).resolve().parent
    platform=src.parents[2]/'platform'
    sys.path.insert(0,str(platform/'honeydispatch'))
    from install import source_text
    modules='__init__ app canary config log_store masking paths patterns rate_limit tracking utils'.split()
    files=['run.py',*['honeypot/'+name+'.py' for name in modules]]
    pin=hashlib.sha256()
    app={}
    for name in files:
        data=source_text(root.resolve(strict=True),name).encode()
        pin.update(name.encode()+b'\0'+data)
        app[name]=data
    assert pin.hexdigest()=='49a8ffd09d8a3026102463fd1c9d0ea337f65de39c7ed37afb75bb4f5dea15be'
    print('twelve passive application files match ram30')
    # Apply exactly the server's post-close count hook. Journal only counts.
    log='honeypot/log_store.py'
    assert app[log].count(b'        return path\n')==1
    app[log]=app[log].replace(b'        return path\n',b'''        from passive import publish
        publish(config.ingest_dir)
        return path
''')
    app['passive.py']=(platform/'base_v2/resident_ram/passive.py').read_bytes().replace(
        b'    tmp.replace(COUNT)',b'    tmp.replace(COUNT)\n    print("recorded", total, flush=True)')
    for name,data in app.items():
        compile(data,name,'exec')
        put('opt/honeydispatch/'+name,data)
    put('etc/honeydispatch/nginx.conf',(platform/'honeydispatch/nginx.conf').read_bytes())
    for service in ('honey-app','honey-proxy','systemd-journald'):
        name=service+'.service'
        put('etc/systemd/system/'+name,(src/name).read_bytes())
    put('etc/systemd/journald.conf','[Journal]\nStorage=volatile\nReadKMsg=no\nRuntimeMaxUse=4M\nRuntimeMaxFileSize=1M\n')
    put('observe.py',(src/'observe.py').read_bytes())
    for name,path,digest in [
        ('python3.13','usr/bin/python3','273cb29e073b748379ba546affa562283ed795f84ff230349e12ce610e60975c'),
        ('nginx','usr/sbin/nginx','632d83707a73313aafc85c80d8560ea4c945e26d6bd39cb91ff3011603151e1c'),
        ('journalctl','usr/bin/journalctl','9d465583ad3a11090c88c3276f2895a668b58c167e049763c5236133ac3c6bbc'),
        ('libexpat.so.1.13.0','usr/lib/aarch64-linux-gnu/libexpat.so.1','9852d754604063d671c14e66817b2d55d70883ac83208af3d85a8b847e66c522'),
        ('libuuid.so.1.3.0','usr/lib/aarch64-linux-gnu/libuuid.so.1','0d9006452200e01835c6bb4d33bc93da4704410050e87f42475c9b24bcab555c')]:
        data=(work/name).read_bytes()
        assert hashlib.sha256(data).hexdigest()==digest,name
        put(path,data,0o755)
    # Same stdlib closure as honey_ram.py. No caches or sitecustomize link.
    modules='collections email encodings html http importlib json logging pathlib re urllib wsgiref zipfile'.split()
    manifest=hashlib.sha256()
    for f in sorted(python.rglob('*')):
        rel=f.relative_to(python)
        if f.is_symlink() or not f.is_file():
            continue
        if f.suffix=='.py' and (len(rel.parts)==1 or rel.parts[0] in modules):
            mode=0o644
        elif rel.parts[0]=='lib-dynload' and f.suffix=='.so' and f.name.split('.')[0] in (
                '_hashlib','_ssl','_queue','_uuid','_contextvars'):
            mode=0o755
        else:
            continue
        data=f.read_bytes()
        manifest.update(str(rel).encode()+b'\0'+data)
        put('usr/lib/python3.13/'+str(rel),data,mode)
    assert manifest.hexdigest()=='0eb41d381b3fba06676a08fe95e5a83605fb862cbdaf4eb8066e1815c9a5fc54'
