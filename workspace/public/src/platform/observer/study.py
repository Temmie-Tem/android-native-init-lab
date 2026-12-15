"""Immutable V2 VM units, independent of approved handset entries."""
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import secrets
import subprocess
import sys

from common import (HERE, HEX, FIELDS, SIZE, SCOPE, SCHEMA, fingerprint, label, load, machine, mkdir,
                    publish, read, require, sha)
from virt import HOME, build, sources

STORE = HOME/'observer'
CASES = {'disabled', 'normal', 'sender', 'blackhole', 'collision', 'eof', 'observer-loss',
         'flood', 'invalid', 'missing-final', 'late-close', 'frozen', 'control-loss', 'common-loss'}
CUTS = {'sender', 'blackhole', 'collision', 'frozen'}


def plan(recipe):
    require(type(recipe) is dict and set(recipe)=={'schema','cases'} and
            recipe['schema']=='v2-observer-lab-1' and type(recipe['cases']) is list and
            1<=len(recipe['cases'])<=24, 'unknown experiment')
    result = []
    seen = set()
    for item in recipe['cases']:
        require(type(item) is dict and {'case','id'}<=set(item)<={'id','case','request','cut','seconds'},
                'unknown instruction')
        key, case = label(item['id']), item['case']
        require(key not in seen and type(case) is str and case in CASES, 'unknown or reused case')
        seen.add(key)
        n = item.get('request',8)
        seconds = item.get('seconds',12)
        cut = item.get('cut',SIZE)
        require(type(n) is int and 1<=n<=8 and type(seconds) is int and
                (seconds==8 if case=='late-close' else 12<=seconds<=40) and type(cut) is int
                and (0<=cut<SIZE if case in CUTS else 'cut' not in item), 'invalid case parameters')
        result.append(dict(id=key,case=case,request=n,seconds=seconds,cut=cut))
    return result


def versions():
    # Deliberately separate lab machinery from verifier-only changes and recipes.
    source = {str(p.relative_to(HERE)):sha(load(p)) for p in
              [HERE/n for n in ('common.py','virt.py','identity.py','transport.py','study.py','__main__.py',
               'guest/layout.c')]+sources(HERE/'guest')}
    for name in ('machine.py','files.py','plan.py'):
        source['lab/'+name] = sha(load(HERE.parent/'v2/lab'/name))
    return fingerprint(dict(code=source,wire=SCHEMA,fields=FIELDS,assets=machine.inventory()))


def describe(recipe):
    cases = plan(recipe)
    return dict(SCOPE,capability=versions(),recipe=fingerprint(recipe),cases=cases,
                max_boots=len(cases),case_budget_s=63)


def run_one(root, unit, manifest):
    folder = root/unit['id']
    mkdir(folder)
    intent = dict(unit,assets=manifest['assets'],binary=manifest['binary'],
                  study=fingerprint(manifest),run=secrets.token_hex(16))
    publish(folder/'intent.json',intent)
    require(versions()==manifest['study']['capability'], 'producer drift')
    env = dict(OUTER_NET=os.readlink('/proc/self/ns/net'),LANG='C',PATH='/usr/bin:/usr/sbin:/bin')
    # All networking is created only inside the isolated child.
    with (folder/'runner.log').open('xb') as out:
        result = subprocess.run(['/usr/bin/unshare','--user','--map-root-user','--net','--mount',
                                '--pid','--fork','--kill-child','--mount-proc',sys.executable,
                                '-I','-B',HERE/'virt.py',folder],env=env,
                                stdin=subprocess.DEVNULL,stdout=out,stderr=subprocess.STDOUT,timeout=85)
    require(result.returncode==0,'incomplete VM '+unit['id'])
    require(versions()==manifest['study']['capability'],'producer changed')
    publish(folder/'closed.json',dict(intent=fingerprint(intent),launch=fingerprint(read(folder/'launch.json')),
                                     end=fingerprint(read(folder/'exit.json'))))
    print('VM evidence closed',unit['id'],flush=True)


def start(name, recipe):
    data = describe(recipe)
    assets = machine.assets(HOME)
    STORE.mkdir(mode=0o700,exist_ok=True)
    root = STORE/label(name)
    mkdir(root)
    binary = build(root/'init')
    manifest = dict(name=name,study=data,assets=assets,binary=binary,nonce=secrets.token_hex(16))
    publish(root/'recipe.json',recipe)
    publish(root/'manifest.json',manifest)
    with ThreadPoolExecutor(max_workers=3) as pool:
        list(pool.map(lambda u:run_one(root,u,manifest),data['cases']))
    return root
