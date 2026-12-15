"""Data-only FYG8 LAN180 registrations. The reviewed catalog is fixed for an owner's lifetime."""
import ipaddress
import json
from pathlib import Path
import re
from s22plus_native_records_v3 import pin, read, verify, require, read_bytes, digest

CATALOG='workspace/public/src/device-action/bindings/s22plus_v2_attended_catalog.json'
SOURCES=(CATALOG, 'workspace/public/src/scripts/revalidation/s22plus_v2_attended_registry.py',
         'workspace/public/src/scripts/revalidation/s22plus_d0_receipt.py')
SCOPE='S22PLUS_FYG8_V2_ATTENDED_LAN180'
INIT='96d4e5f54400525afe2a8a7dbadd196d241633e5ad0eb8980e6c003a06560edf'
ORIGIN='87fb32a4e3790975a3ca0bcdfceac8a223ff9ea7313545732d8410b3d970e624'
TEMPLATE='fyg8-attended-lan180-1'
TARGET='SM-S906N/g0q/S906NKSS7FYG8'
ROOT=Path(__file__).resolve().parents[5]


def compile_catalog(data, release, legacy, checksum):
    require(set(data)=={'schema','target','entries'} and data['schema']==TEMPLATE and
            data['target']==TARGET and type(data['entries']) is list and 1<=len(data['entries'])<=128,
            'invalid V2 catalog')
    prev=legacy[-1]
    seen={v for r in legacy for v in (r.ap,r.seal,r.previous)}
    result={}
    for i,row in enumerate(data['entries'],1):
        require(type(row) is dict and set(row)=={'id','ap','seal','previous','after'} and
                type(row['id']) is str and re.fullmatch(r'lan-[0-9]{8}-[1-9][0-9]{0,2}',row['id'])
                and row['id'] not in result and row['after']==prev.ap,'wrong attended chain')
        for key in ('ap','seal','previous'):
            value=row[key]
            require(type(value) is str and re.fullmatch('[0-9a-f]{64}',value) and value not in seen,
                    'duplicate or malformed V2 digest')
            seen.add(value)
        require(i!=1 or row['previous']==ORIGIN,'wrong initial closure')
        name=row['id']
        _,date,seq=name.split('-')
        prefix='workspace/private/outputs/s22plus-v2-lan-'
        prev=release('s22plus-mainline-v2-attended-'+name,row['ap'],row['seal'],
            prefix+'qualification-'+date+'/'+seq.zfill(2)+'/delivery.json',
            prefix+'attended-h0-'+date+'-'+seq,row['previous'],prev.owner,SCOPE,
            'workspace/public/src/device-action/bindings/s22plus_v2_attended_'+checksum+'_review.json',
            'AUTHENTICATED_SESSION_CANDIDATE')
        result[name]=prev
    return result


def load(release, legacy):
    ref=pin(ROOT/CATALOG)
    return compile_catalog(read(verify(ref)),release,legacy,ref['sha256']),ref['sha256']


def address(rows, plan, *, remeasure=False):
    host=ipaddress.IPv4Interface(plan['host'])
    matches=[v for v in rows if v.get('ifname')==plan['interface']]
    require(len(matches)==1,'ambiguous LAN adapter')
    row=matches[0]
    require(type(row['ifindex']) is int and row['ifindex']>0 and
            (remeasure or row['ifindex']==plan['ifindex']) and row['operstate']=='UP' and
            row['link_type']=='ether' and 'LOWER_UP' in row['flags'] and
            re.fullmatch(r'(?:[a-f0-9]{2}:){5}[a-f0-9]{2}',row['address']) and
            [str(ipaddress.IPv4Interface(str(a['local'])+'/'+str(a['prefixlen'])))
             for a in row['addr_info'] if a['family']=='inet']==[str(host)], 'LAN address or link drift')
    return row['ifindex'],row['address']


def observe(access_plan, folder, plan, peer, mac, *, remeasure=False):
    """Local kernel address and route lookups only. No test connection."""
    import s22plus_mainline_access_v1 as access
    from mainline.s22plus_installed_network_h0.lan import direct_route
    args=['-j','addr','show','dev',plan['interface']]
    endpoint=str(ipaddress.IPv4Address(peer))
    def capture(name, argv):
        result=access.host_command(access_plan,'ip',argv,folder,name)
        access.require_host(result)
        return pin(result.receipt_path),access.raw.read_stdout(result,maximum=262144)
    first,rows=capture('v2-lan-address',args)
    index,seen=address(json.loads(rows),plan,remeasure=remeasure)
    require(seen==mac,'LAN hardware address changed')
    selected=dict(plan,ifindex=index)
    second,route=capture('v2-lan-route',['-j','-4','route','get',endpoint])
    direct_route(dict(station=endpoint,listening=True),selected,route)
    return dict(plan=selected,station=endpoint,mac=seen,address=first,route=second)


def validate(value, version, *, artifacts):
    require(value['ap']['sha256']==version.ap and value['variant']=='SESSION' and
            value['runtime_sources']['init']['sha256']==INIT and value['device_actions']==0 and
            value['authority'] is False and value['lan_seconds']==180 and value['performance']=='current'
            and value['idle_mode']=='deep' and value['lan_diagnostics']=='stages-1'
            and value['predecessor']['sha256']==version.previous,'registered envelope differs')
    if not artifacts:
        return
    proof=read(verify(value['qualification']))
    link=read(verify(value['lan_identity']))
    require(link['plan']==value['lan_plan'] and proof['schema']==TEMPLATE and proof['authority'] is False
            and proof['device_actions']==0 and proof['status']=='H0_ONLY' and proof['ap']==value['ap']
            and proof['predecessor']==value['predecessor'] and proof['lan_identity']==value['lan_identity']
            and proof['owner_source']==pin(ROOT/'workspace/public/src/mainline/s22plus_wdt_h0/watchdog_owner.py')
            and set(proof['records'])=={'normal','lan-cut','service-stop','loss','disconnect','few','stop','drop','deny'}
            and sorted(v['sha256'] for v in proof['records'].values())==sorted(v['sha256'] for v in value['qemu'])
            and proof['virtual']['normal']['lan_s']==170 and proof['virtual']['normal']['status']=='DISARMED'
            and proof['virtual']['lan-cut']['lan']['status']=='INCOMPLETE'
            and proof['virtual']['lan-cut']['status']=='DISARMED'
            and proof['virtual']['service-stop']['stop'] is True, 'LAN qualification differs')
    for ref in [link['address'],link['route'],*proof['loader'],*proof['input_sources']]:
        verify(ref)
