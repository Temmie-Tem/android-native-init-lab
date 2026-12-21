"""Data-only FYG8 LAN180 registrations. The reviewed catalog is fixed for an owner's lifetime."""
import ipaddress
import json
from pathlib import Path
import re
from typing import NamedTuple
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


def bv2_link(value):
    """The sealed indices describe the build host's registration, not LAN identity."""
    link = read(verify(value['lan_identity']))
    def identity(plan):
        return {key: plan[key] for key in ('interface', 'host')}
    plan = identity(link['plan'])
    require(plan == identity(value['lan_plan']) and
            re.fullmatch(r'[A-Za-z0-9_-]{1,15}', plan['interface']) and plan['interface'] != 'lo' and
            str(ipaddress.IPv4Interface(plan['host'])) == plan['host'] and
            re.fullmatch(r'(?:[a-f0-9]{2}:){5}[a-f0-9]{2}', link['mac']), 'unbound BV2 LAN identity')
    return dict(link, plan=plan)


def bv2_observed_plan(value, observed, folder):
    """Reconstruct the run's registration from its own raw host captures, even offline."""
    import s22plus_mainline_access_v1 as access
    from mainline.s22plus_installed_network_h0.lan import direct_route
    link = bv2_link(value)
    def output(key):
        path = verify(observed[key])
        require(path == folder / ('v2-lan-' + key + '.capture.json'), 'foreign BV2 LAN capture')
        handle = access.raw.load_handle(path)
        access.require_host(handle)
        return access.raw.read_stdout(handle, maximum=262144)
    index, mac = address(json.loads(output('address')), link['plan'], remeasure=True)
    plan = dict(link['plan'], ifindex=index)
    require(mac == link['mac'] == observed['mac'] and observed['station'] == link['station'] and
            observed['plan'] == plan, 'BV2 LAN evidence differs')
    direct_route(dict(station=link['station'], listening=True), plan, output('route'))
    return plan


def validate(value, version, *, artifacts):
    if version.scope==SOAK_SCOPE:
        return validate_soak(value,version,artifacts)
    require(('station_start' in value)==(version.scope==BRIDGE_SCOPE),'unexpected startup mode')
    if version.scope==BRIDGE_SCOPE:
        return validate_observed(value,version,artifacts)
    if version.scope==EARLY_SCOPE:
        return validate_early(value,version,artifacts)
    if version.scope==OBS_SCOPE:
        return validate_observed(value,version,artifacts)
    require('service_observer' not in value and 'observed_keys' not in value,'unexpected observer')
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


OBS_SCOPE='S22PLUS_FYG8_V2_OBSERVED_LAN180'
OBS_CATALOG='workspace/public/src/device-action/bindings/s22plus_v2_observed_catalog.json'
OBS_HOST='workspace/public/src/scripts/revalidation/s22plus_observed_usb.py'
OBS_PREVIOUS='2dcebb12991b91789964d6afb648b4bdb5a0c013611bfa1f7c82d82f42d91020'
OBS_CASES={'normal','early','under-load','meter-edge','first-byte','observe-loss','service-stop','disconnect','loss','stop','deny','drop','few'}


def load_observed(release, predecessor):
    receipt=pin(ROOT/OBS_CATALOG)
    row=read(verify(receipt))
    require(set(row)=={'target','family','id','previous','after','ap','seal','init','transport'} and
            row['family']=='SVO1' and row['target']==TARGET and row['after']==predecessor.ap
            and row['previous']==OBS_PREVIOUS and predecessor.scope==SCOPE,'wrong observer predecessor')
    fields=[row[k] for k in ('previous','after','ap','seal','init','transport')]
    require(all(type(k) is str and re.fullmatch('[0-9a-f]{64}',k) for k in fields) and
            len(set(fields))==len(fields) and row['init']!=INIT,'bad observer identity')
    name=row['id']
    require(type(name) is str and re.fullmatch(r'observed-[0-9]{8}-[1-9][0-9]?',name),'invalid observed id')
    _,date,seq=name.split('-')
    base='workspace/private/outputs/s22plus-v2-observed-'
    review='workspace/public/src/device-action/bindings/s22plus_v2_observed_'+receipt['sha256']+'_review.json'
    version=release('s22plus-mainline-v2-attended-'+name,row['ap'],row['seal'],
        base+'qualification-'+date+'/'+seq.zfill(2)+'/delivery.json',
        base+'attended-h0-'+date+'-'+seq,row['previous'],predecessor.owner,OBS_SCOPE,review,
        'AUTHENTICATED_SESSION_CANDIDATE')
    return {name:version},receipt['sha256']


def validate_observed(value,version,artifacts):
    bridge=version.scope==BRIDGE_SCOPE
    link_trial = bridge and version.schema.startswith(LINK_PREFIX)
    diagnostic = link_trial and version.schema == LINK02_SCHEMA
    if diagnostic:
        row, parent = read(ROOT/LINK02_CATALOG), LINK02_PARENT
    else:
        row=read(ROOT/(LINK_CATALOG if link_trial else BRIDGE_CATALOG if bridge else OBS_CATALOG))
        parent=LINK_PARENT if link_trial else BRIDGE_PARENT if bridge else OBS_PREVIOUS
    if link_trial:
        require(set(value['network'])=={'device_ip','device_mac','host_ip','host_mac','netmask','serial','udc'}
                and network_digest(value['network'])==row['network_sha256'], 'unbound service USB identity')
    if bridge:
        require(value.get('station_start')=='USB1' and value['schema']=='s22plus-mainline-watchdog-delivery-v1'
                and value['steps'] is None and value['port']==47649 and value['control_port']==48479,
                'early service delivery differs')
    require(value['ap']['sha256']==row['ap']==version.ap and value['variant']=='SESSION'
            and value['service_observer']=='SVO1' and value['authority'] is False and value['device_actions']==0
            and value['lan_seconds']==180 and value['performance']=='current' and value['idle_mode']=='deep'
            and value['lan_diagnostics']=='stages-1' and value['predecessor']['sha256']==version.previous==parent
            and all(row[k]==value['runtime_sources'][k]['sha256'] for k in ('init','transport')),
            'observer scope differs')
    if not artifacts:
        return
    from s22plus_observed_usb import contexts
    contexts(value['observed_keys'])
    refs=[value['credentials'],*value['observed_keys'].values()]
    require(len({v['sha256'] for r in refs for v in r.values()})==9,'role key reuse')
    proof=read(verify(value['qualification']))
    link=read(verify(value['lan_identity']))
    require(proof['schema']==('USB1' if bridge else 'SVO1') and proof['status']=='H0_ONLY' and proof['authority'] is False
            and proof['device_actions']==0 and proof['ap']==value['ap'] and proof['predecessor']==value['predecessor']
            and link['plan']==value['lan_plan'] and value['lan_identity']==proof['lan_identity']
            and proof['owner_source']==pin(ROOT/'workspace/public/src/mainline/s22plus_wdt_h0/watchdog_owner.py')
            and proof['observer_source']==pin(ROOT/OBS_HOST)
            and set(proof['records'])==(OBS_CASES|set(PREFIX) if bridge else OBS_CASES) and list(proof['records'].values())==value['qemu']
            and proof['results']['normal']['seconds']==170 and proof['results']['observe-loss']['seconds']==170
            and all(proof['results'][k]['kind']=='EARLY_DISARMED' for k in ('early','under-load','meter-edge','first-byte'))
            and proof['results']['service-stop']['stop'] is True,'observer qualification differs')
    if link_trial:
        identity=proof['usb_identity']
        require(identity['network_digest']==row['network_sha256'] and
                identity['fields']==sorted(value['network']) and
                identity['positive']!=identity['negative'], 'USB identity controls differ')
        for k in ('positive','negative','header'):
            verify(identity[k])
        for ref in value['qemu']:
            verify(ref)
    if diagnostic:
        carrier = read(verify(proof['link02_carrier']))
        require(proof['link02_carrier'] == pin(ROOT/LINK02_BASE/'carrier.json')
                and carrier['status'] == 'H0_CARRIER_ONLY'
                and carrier['ap'] == value['ap'] and carrier['runtime_sources'] == value['runtime_sources']
                and carrier['usb_identity'] == identity and carrier['network'] == value['network']
                and proof['link02_observer'] == [pin(ROOT/path) for path in LINK02_OBSERVER],
                'wrong LINK_02 diagnostic or carrier')
        qualification = read(verify(carrier['qualification']))
        require(qualification['archive']['image'] == value['runtime_sources']['initramfs']
                and qualification['status'] == 'H0_ONLY' and not qualification['authority']
                and not qualification['device_actions'], 'wrong LINK_02 RAM qualification')
        verify(qualification['vm'])
        for ref in carrier['loader']:
            verify(ref)
    if bridge:
        require(proof['start_source']==pin(ROOT/BRIDGE_HOST) and
                set(proof['results'])==set(proof['records']) and
                all(r['start_events']==PREFIX.get(k,28) for k,r in proof['results'].items()),
                'wrong early admission evidence')
    for ref in [link['address'],link['route'],*proof['loader'],*proof['input_sources']]:
        verify(ref)


EARLY_SCOPE='S22PLUS_FYG8_V2_ATTENDED_EARLY_STATION'
EARLY_CATALOG='workspace/public/src/device-action/bindings/s22plus_v2_early_usb_catalog.json'
EARLY_HOST='workspace/public/src/scripts/revalidation/s22plus_early_station_v1.py'
EARLY_PARENT='ba8c260ce714f5405284a7144d3eb909ba66b35688236b6a590620c7e417dc96'
EARLY_CASES={'sent','module-error','no-interface','no-ap','no-dhcp','short-lease','mismatch',
             'no-gateway','send-error','lost-packet','disconnect','deny','hang'}


def load_early(release,parents):
    ref=pin(ROOT/EARLY_CATALOG)
    row=read(verify(ref))
    parent=parents['observed-20261216-2']
    require(set(row)=={'id','family','target','previous','after','seal','ap','init','transport'} and
            row['id']=='station-20261216-2' and row['family']=='STA1' and row['target']==TARGET and
            row['previous']==EARLY_PARENT and row['after']==parent.ap and parent.scope==OBS_SCOPE,
            'wrong early station chain')
    fields=[row[k] for k in ('previous','after','ap','seal','init','transport')]
    require(len(set(fields))==len(fields) and all(type(k) is str and re.fullmatch('[0-9a-f]{64}',k)
            for k in fields),'bad station binding')
    prefix='workspace/private/outputs/s22plus-v2-station-'
    version=release('s22plus-mainline-v2-attended-'+row['id'],row['ap'],row['seal'],
        prefix+'qualification-20261216/02/delivery.json',prefix+'attended-h0-20261216-2',
        EARLY_PARENT,parent.owner,EARLY_SCOPE,
        'workspace/public/src/device-action/bindings/s22plus_v2_early_usb_'+ref['sha256']+'_review.json',
        'AUTHENTICATED_STATION_TRACE')
    return {row['id']:version},ref['sha256']


def validate_early(value,version,artifacts):
    if version.schema.startswith(LISTENER_PREFIX):
        catalog, parent, reference = LISTENER_CATALOG, LISTENER_PARENT, LISTENER_PARENT
    elif version.schema.startswith(MOUNTNS_PREFIX):
        catalog, parent, reference = MOUNTNS_CATALOG, MOUNTNS_PARENT, MOUNTNS_PARENT
    elif version.schema.startswith(REREAD_PREFIX):
        catalog, parent, reference = REREAD_CATALOG, REREAD_PARENT, REREAD_PARENT
    elif version.schema.startswith(READYFD_PREFIX):
        catalog, parent, reference = READYFD_CATALOG, READYFD_PARENT, READYFD_PARENT
    elif version.schema.startswith(CONTROL_PREFIX):
        catalog, parent, reference = CONTROL_CATALOG, CONTROL_PARENT, BRIDGE_PARENT
    else:
        catalog, parent, reference = EARLY_CATALOG, EARLY_PARENT, None
    row=read(ROOT/catalog)
    if reference is not None:
        require(network_digest(value['network'])==row['network_sha256'],
                'station control network mismatch')
    require(value['schema']=='s22plus-attended-station-v1' and value['variant']=='STA1' and
            value['ap']['sha256']==version.ap==row['ap'] and value['predecessor']['sha256']==parent and
            value['authority'] is False and value['device_actions']==0 and value['port']==47649 and
            value['control_port']==48479 and set(value['runtime_sources'])=={'kernel','dtb','init','initramfs','transport'}
            and all(row[k]==value['runtime_sources'][k]['sha256'] for k in ('init','transport')),
            'station profile drift')
    if not artifacts:return
    proof=read(verify(value['qualification']))
    link=read(verify(value['lan_identity']))
    require(proof['status']=='H0_ONLY' and proof['authority'] is False and proof['device_actions']==0
            and proof['schema']=='STA1' and proof['predecessor']==value['predecessor'] and proof['ap']==value['ap']
            and link['plan']==value['lan_plan'] and proof['lan_identity']==value['lan_identity']
            and proof['observer']==pin(ROOT/EARLY_HOST) and set(proof['records'])==EARLY_CASES
            and list(proof['records'].values())==value['qemu'],'station qualification drift')
    if reference is not None:
        identity=proof['usb_identity']
        require(identity['reference']['sha256']==reference and
                identity['network_digest']==row['network_sha256'], 'control reference mismatch')
        for key in ('reference','capture','header'):
            verify(identity[key])
    for name,ref in proof['records'].items():
        case=read(verify(ref))
        require(case['case']==name and case['physical'] is False,'wrong VM case')
        if name in ('sent','lost-packet'):
            require(case['proof']['send_accepted'] and bool(case['proof']['packet_received'])==(name=='sent'),
                    'station send and delivery differ')
    for ref in [link['address'],link['route'],*proof['loader'],*proof['sources']]:
        verify(ref,maximum=128<<20)


BRIDGE_SCOPE='S22PLUS_FYG8_V2_ATTENDED_USB_SERVICE'
BRIDGE_CATALOG='workspace/public/src/device-action/bindings/s22plus_v2_bridge_catalog.json'
BRIDGE_HOST='workspace/public/src/scripts/revalidation/s22plus_v2_service_start.py'
BRIDGE_PARENT='4af9085009ca05487cd961b351b913818aca3bac6c95999e56344bc91fd8ec76'
PREFIX={'deny':27,'no-receipt':27,'no-observer':0,'trace-loss':6,'short-lease':21}


def load_bridge(release,parents):
    receipt=pin(ROOT/BRIDGE_CATALOG)
    row=read(verify(receipt))
    parent=parents['station-20261216-2']
    require(set(row)=={'id','family','target','previous','after','seal','ap','init','transport'}
            and row['family']=='USB1' and row['target']==TARGET and row['after']==parent.ap
            and row['previous']==BRIDGE_PARENT and parent.scope==EARLY_SCOPE,'wrong bridge predecessor')
    fields=[row[k] for k in ('previous','after','ap','seal','init','transport')]
    require(all(type(k) is str and re.fullmatch('[0-9a-f]{64}',k) for k in fields)
            and len(set(fields))==len(fields) and row['init']!=INIT,'bad bridge identity')
    name=row['id']
    require(type(name) is str and re.fullmatch(r'bridge-[0-9]{8}-[1-9][0-9]?',name),'invalid service id')
    _,date,seq=name.split('-')
    base='workspace/private/outputs/s22plus-v2-bridge-'
    review='workspace/public/src/device-action/bindings/s22plus_v2_bridge_'+receipt['sha256']+'_review.json'
    version=release('s22plus-mainline-v2-attended-'+name,row['ap'],row['seal'],
        base+'qualification-'+date+'/'+seq.zfill(2)+'/delivery.json',
        base+'attended-h0-'+date+'-'+seq,row['previous'],parent.owner,BRIDGE_SCOPE,review,
        'AUTHENTICATED_SESSION_CANDIDATE')
    return {name:version},receipt['sha256']


LINK_CATALOG='workspace/public/src/device-action/bindings/s22plus_v2_link_catalog.json'
LINK_PREFIX='s22plus-mainline-v2-attended-link-'
LINK_PARENT='efb15add98ba8a2f21ad77ab06e9188bd2141be5039e81fdd41bb4d3740a5c4e'


def network_digest(network):
    import hashlib
    return hashlib.sha256(json.dumps(network,sort_keys=True,separators=(',',':')).encode()).hexdigest()


def load_link(release, parents):
    receipt=pin(ROOT/LINK_CATALOG)
    row=read(verify(receipt))
    parent=parents['bridge-20261216-2']
    prior=read(ROOT/BRIDGE_CATALOG)
    require(set(row)=={'id','family','target','previous','after','seal','ap','init','transport','network_sha256'}
            and row['family']=='USB1' and row['target']==TARGET and row['after']==parent.ap
            and row['previous']==LINK_PARENT and parent.scope==BRIDGE_SCOPE and
            all(row[k]==prior[k] for k in ('init','transport')), 'wrong link predecessor or executable')
    fields=[row[k] for k in ('previous','after','ap','seal','init','transport','network_sha256')]
    require(all(type(k) is str and re.fullmatch('[0-9a-f]{64}',k) for k in fields)
            and len(set(fields))==len(fields), 'bad link identity')
    name=row['id']
    require(type(name) is str and re.fullmatch(r'link-[0-9]{8}-[1-9][0-9]?',name),'invalid link id')
    _,date,seq=name.split('-')
    base='workspace/private/outputs/s22plus-v2-link-'
    review='workspace/public/src/device-action/bindings/s22plus_v2_link_'+receipt['sha256']+'_review.json'
    version=release(LINK_PREFIX+date+'-'+seq,row['ap'],row['seal'],
        base+'qualification-'+date+'/'+seq.zfill(2)+'/delivery.json',
        base+'attended-h0-'+date+'-'+seq,row['previous'],parent.owner,BRIDGE_SCOPE,review,
        'AUTHENTICATED_SESSION_CANDIDATE')
    return {name:version},receipt['sha256']


CONTROL_CATALOG='workspace/public/src/device-action/bindings/s22plus_v2_control_catalog.json'
CONTROL_PREFIX='s22plus-mainline-v2-attended-control-'
CONTROL_PARENT='8969cc98307a853b9202077ac540f71007d7c7b8ee6edc559a34579deb9a7f5a'


def load_control(release, parents):
    receipt=pin(ROOT/CONTROL_CATALOG)
    row=read(verify(receipt))
    reference=read(ROOT/EARLY_CATALOG)
    parent=parents['link-20261216-1']
    require(set(row)=={'id','family','target','previous','after','seal','ap','init','transport','network_sha256'}
            and row['id']=='control-20261216-1' and row['target']==TARGET and row['family']=='STA1'
            and row['previous']==CONTROL_PARENT and row['after']==parent.ap and parent.scope==BRIDGE_SCOPE
            and all(row[k]==reference[k] for k in ('init','transport')) and row['ap']!=reference['ap'],
            'station control or predecessor drift')
    hashes=[row[k] for k in ('previous','after','seal','ap','init','transport','network_sha256')]
    require(all(type(k) is str and re.fullmatch('[0-9a-f]{64}',k) for k in hashes)
            and len(set(hashes))==len(hashes),'wrong control digests')
    prefix='workspace/private/outputs/s22plus-v2-control-'
    review='workspace/public/src/device-action/bindings/s22plus_v2_control_'+receipt['sha256']+'_review.json'
    version=release(CONTROL_PREFIX+'20261216-1',row['ap'],row['seal'],
        prefix+'qualification-20261216/01/delivery.json',prefix+'attended-h0-20261216-1',
        CONTROL_PARENT,parent.owner,EARLY_SCOPE,review,'AUTHENTICATED_STATION_TRACE')
    return {row['id']:version},receipt['sha256']


READYFD_CATALOG='workspace/public/src/device-action/bindings/s22plus_v2_readyfd_catalog.json'
READYFD_PREFIX='s22plus-mainline-v2-attended-readyfd-'
READYFD_PARENT='2278bbc385706cf840d8adda13274047bf99edcb4344c9e36b59145efedc9077'


def load_readyfd(release, parents):
    receipt=pin(ROOT/READYFD_CATALOG)
    row=read(verify(receipt))
    reference=read(ROOT/CONTROL_CATALOG)
    parent=parents['control-20261216-1']
    require(set(row)=={'id','family','target','previous','after','seal','ap','init','transport','network_sha256'}
            and row['id']=='readyfd-20261216-1' and row['target']==TARGET and row['family']=='STA1'
            and row['previous']==READYFD_PARENT and row['after']==parent.ap==reference['ap']
            and parent.scope==EARLY_SCOPE and row['init']!=reference['init']
            and row['init']=='78126bd0fa338e8d961b63c511d928fdcc2b15bd84a1c901d05d4a30190601c5'
            and all(row[k]==reference[k] for k in ('transport','network_sha256')),
            'ready pair or predecessor drift')
    hashes=[row[k] for k in ('previous','after','seal','ap','init','transport','network_sha256')]
    require(all(type(k) is str and re.fullmatch('[0-9a-f]{64}',k) for k in hashes)
            and len(set(hashes))==len(hashes),'wrong ready pair digests')
    prefix='workspace/private/outputs/s22plus-v2-readyfd-'
    review='workspace/public/src/device-action/bindings/s22plus_v2_readyfd_'+receipt['sha256']+'_review.json'
    version=release(READYFD_PREFIX+'20261216-1',row['ap'],row['seal'],
        prefix+'qualification-20261216/01/delivery.json',prefix+'attended-h0-20261216-1',
        READYFD_PARENT,parent.owner,EARLY_SCOPE,review,'AUTHENTICATED_STATION_TRACE')
    return {row['id']:version},receipt['sha256']


REREAD_CATALOG='workspace/public/src/device-action/bindings/s22plus_v2_reread_catalog.json'
REREAD_PREFIX='s22plus-mainline-v2-attended-reread-'
REREAD_PARENT='2af0241e457da66a465a7b6cbbd3fc78347de4a70d5086a762971ecf345f0d39'


def load_reread(release, parents):
    receipt=pin(ROOT/REREAD_CATALOG)
    row=read(verify(receipt))
    reference=read(ROOT/READYFD_CATALOG)
    parent=parents['readyfd-20261216-1']
    require(set(row)=={'id','family','target','previous','after','seal','ap','init','transport','network_sha256'}
            and row['id']=='reread-20261216-1' and row['target']==TARGET and row['family']=='STA1'
            and row['previous']==REREAD_PARENT and row['after']==parent.ap==reference['ap']
            and parent.scope==EARLY_SCOPE and row['seal']!=parent.seal
            and all(row[k]==reference[k] for k in ('init','transport','network_sha256')),
            'inventory comparison or predecessor drift')
    hashes=[row[k] for k in ('previous','after','seal','ap','init','transport','network_sha256')]
    require(all(type(k) is str and re.fullmatch('[0-9a-f]{64}',k) for k in hashes)
            and len(set(hashes))==len(hashes),'wrong inventory comparison digests')
    prefix='workspace/private/outputs/s22plus-v2-reread-'
    review='workspace/public/src/device-action/bindings/s22plus_v2_reread_'+receipt['sha256']+'_review.json'
    version=release(REREAD_PREFIX+'20261216-1',row['ap'],row['seal'],
        prefix+'qualification-20261216/01/delivery.json',prefix+'attended-h0-20261216-1',
        REREAD_PARENT,parent.owner,EARLY_SCOPE,review,'AUTHENTICATED_STATION_TRACE')
    return {row['id']:version},receipt['sha256']


MOUNTNS_CATALOG='workspace/public/src/device-action/bindings/s22plus_v2_mountns_catalog.json'
MOUNTNS_PREFIX='s22plus-mainline-v2-attended-mountns-'
MOUNTNS_PARENT='4ceb0712dae0da65c0b49c7859ab6cb20b54710ef4cc9081ace9539298ff5b5e'


def load_mountns(release, parents):
    receipt = pin(ROOT/MOUNTNS_CATALOG)
    row = read(verify(receipt))
    reference = read(ROOT/REREAD_CATALOG)
    parent = parents['reread-20261216-1']
    keys = ('previous','after','seal','ap','init','transport','network_sha256')
    require(set(row)=={'id','family','target',*keys} and row['id']=='mountns-20261216-2'
            and row['target']==TARGET and row['family']=='STA1'
            and row['previous']==MOUNTNS_PARENT and row['after']==parent.ap==reference['ap']
            and parent.scope==EARLY_SCOPE and row['seal']!=parent.seal
            and row['init']!=reference['init']
            and all(row[k]==reference[k] for k in ('transport','network_sha256')),
            'mount comparison or predecessor drift')
    hashes = [row[k] for k in keys]
    require(all(type(k) is str and re.fullmatch('[0-9a-f]{64}',k) for k in hashes)
            and len(set(hashes))==len(hashes), 'wrong mount comparison digests')
    prefix = 'workspace/private/outputs/s22plus-v2-mountns-'
    review = 'workspace/public/src/device-action/bindings/s22plus_v2_mountns_'+receipt['sha256']+'_review.json'
    version = release(MOUNTNS_PREFIX+'20261216-2',row['ap'],row['seal'],
        prefix+'qualification-20261216/02/delivery.json',prefix+'attended-h0-20261216-2',
        MOUNTNS_PARENT,parent.owner,EARLY_SCOPE,review,'AUTHENTICATED_STATION_TRACE')
    return {row['id']:version},receipt['sha256']


LISTENER_CATALOG='workspace/public/src/device-action/bindings/s22plus_v2_listener_catalog.json'
LISTENER_PREFIX='s22plus-mainline-v2-attended-listener-'
LISTENER_PARENT='c97073d093aac3fdbf5a8c439d8b53ed4131169cd6e3a7e8bb68e958e2fc8daa'


def load_listener(release, parents):
    receipt = pin(ROOT/LISTENER_CATALOG)
    row = read(verify(receipt))
    reference = read(ROOT/MOUNTNS_CATALOG)
    parent = parents['mountns-20261216-2']
    keys = ('previous','after','seal','ap','init','transport','network_sha256')
    require(set(row)=={'id','family','target',*keys} and row['id']=='listener-20261216-1'
            and row['target']==TARGET and row['family']=='STA1'
            and row['previous']==LISTENER_PARENT and row['after']==parent.ap==reference['ap']
            and parent.scope==EARLY_SCOPE and row['seal']!=parent.seal
            and row['init']!=reference['init']
            and all(row[k]==reference[k] for k in ('transport','network_sha256')),
            'listener comparison or predecessor drift')
    hashes = [row[k] for k in keys]
    require(all(type(k) is str and re.fullmatch('[0-9a-f]{64}',k) for k in hashes)
            and len(set(hashes))==len(hashes), 'wrong listener comparison digests')
    prefix = 'workspace/private/outputs/s22plus-v2-listener-'
    review = 'workspace/public/src/device-action/bindings/s22plus_v2_listener_'+receipt['sha256']+'_review.json'
    version = release(LISTENER_PREFIX+'20261216-1',row['ap'],row['seal'],
        prefix+'qualification-20261216/01/delivery.json',prefix+'attended-h0-20261216-1',
        LISTENER_PARENT,parent.owner,EARLY_SCOPE,review,'AUTHENTICATED_STATION_TRACE')
    return {row['id']:version},receipt['sha256']


LINK02_ID = 'link-20261217-2'
LINK02_SCHEMA = LINK_PREFIX+'20261217-2'
LINK02_CATALOG = 'workspace/public/src/device-action/bindings/s22plus_v2_link02_catalog.json'
LINK02_PARENT = 'a9176c62ca00ecfffb9d194a2b7a9b4b4a82a16297ca5a730e48b63a07fe1e3b'
LINK02_BASE = 'workspace/private/outputs/s22plus-v2-link02-qualification-20261217/02'
LINK02_OWNER = 'workspace/private/outputs/s22plus-v2-link02-attended-h0-20261217-2'
LINK02_OBSERVER = tuple('workspace/public/src/platform/controllers/fyg8_attended/'+name
                        for name in ('link02/observe.py','link02/receiver.py','attended.py','lan/baseline.py')) + (
    'workspace/public/src/mainline/s22plus_wdt_h0/session/build.py',)


def load_link02(release, listeners, links):
    receipt = pin(ROOT/LINK02_CATALOG)
    row = read(verify(receipt))
    parent = listeners['listener-20261216-1']
    ref = read(ROOT/LINK_CATALOG)
    keys = ('previous','after','ap','init','transport','network_sha256')
    require(set(row)=={'id','family','target','seal',*keys} and row['id']==LINK02_ID
            and row['family']=='USB1' and row['target']==TARGET
            and row['previous']==LINK02_PARENT and row['after']==parent.ap and parent.scope==EARLY_SCOPE
            and ref['ap']==links['link-20261216-1'].ap and row['ap']!=ref['ap'] and row['init']!=ref['init']
            and all(row[k]==ref[k] for k in ('network_sha256','transport')), 'wrong LINK_02 lineage')
    hashes = [row[k] for k in keys]
    if row['seal'] is not None:
        hashes.append(row['seal'])
    require(len(set(hashes))==len(hashes) and all(type(k) is str and re.fullmatch('[0-9a-f]{64}',k)
            for k in hashes), 'invalid LINK_02 digests')
    if row['seal'] is None:
        # A packaged AP cannot substitute for the sealed USB1 delivery.
        return {}, receipt['sha256']
    review = 'workspace/public/src/device-action/bindings/s22plus_v2_link02_'+receipt['sha256']+'_review.json'
    version = release(LINK02_SCHEMA, row['ap'], row['seal'], LINK02_BASE+'/receiver-r7/delivery.json',
                      LINK02_OWNER, LINK02_PARENT, parent.owner, BRIDGE_SCOPE, review,
                      'AUTHENTICATED_SESSION_CANDIDATE')
    return {LINK02_ID: version}, receipt['sha256']


SOAK_ID = 'soak12h-20261217-2'
SOAK_PRIOR_OWNER = 'workspace/private/outputs/s22plus-v2-soak12h-attended-h0-20261217-1'
SOAK_PRIOR_CATALOG = 'workspace/public/src/device-action/bindings/s22plus_v2_soak12h_catalog.json'
SOAK_CATALOG = 'workspace/public/src/device-action/bindings/s22plus_v2_soak12h_r2_catalog.json'
SOAK_GRANT = 46500
SOAK_STATUS = 'AUTHENTICATED_SK02_TRACE'
SOAK_SCOPE = 'S22PLUS_FYG8_V2_RAM_SOAK12H'
SOAK_SCHEMA = 's22plus-mainline-v2-soak12h-20261217-2'
# Retain all previous execution-review deliveries in their original directories.
SOAK_BASE = 'workspace/private/outputs/s22plus-v2-soak12h-board-20261217/sealed-run2'
SOAK_OWNER = 'workspace/private/outputs/s22plus-v2-soak12h-attended-h0-20261217-2'
# The station and the SK02 collector both use apt_release_owner.binding.
# Include that import chain in both proposed execution inventories.
SOAK_SOURCES = (SOAK_CATALOG, SOAK_PRIOR_CATALOG, EARLY_HOST,
                *('workspace/public/src/mainline/s22plus_root_handoff_h0/'+name+'.py'
                  for name in ('apt_wire','apt_exchange','apt_tree','apt_http','apt_release_owner')),
                'workspace/public/src/scripts/revalidation/s22plus_soak12h_owner_v1.py',
                'workspace/public/src/platform/soak12h/probe.py',
                'workspace/public/src/platform/soak12h/classify.py',
                'workspace/public/src/platform/controllers/fyg8_attended/attended.py')


def soak_catalog(links, listeners):
    receipt = pin(ROOT/SOAK_CATALOG)
    row = read(verify(receipt))
    predecessor = read(ROOT/SOAK_PRIOR_CATALOG)
    require(predecessor['id']=='soak12h-20261217-1' and predecessor['after']==links[LINK02_ID].ap
            and links[LINK02_ID].scope==BRIDGE_SCOPE, 'wrong consumed SK02 lineage')
    donor = listeners['listener-20261216-1']
    keys = {'id','family','target','state','after','station','previous','ap','seal',
            'grant_seconds','duration_seconds'}
    require(set(row)==keys and row['id']==SOAK_ID and row['target']==TARGET and row['family']=='SK02'
            and row['state']=='PENDING_CONTRACT'
            and donor.scope==EARLY_SCOPE and row['after']==predecessor['ap'] and row['station']==donor.ap
            and predecessor['ap']!=donor.ap and row['previous'] is None
            and type(row['grant_seconds']) is int and row['grant_seconds']==SOAK_GRANT
            and type(row['duration_seconds']) is int and row['duration_seconds']==43200,
            'wrong SK02 lineage, grant or duration')
    if row['seal'] is None:
        require(row['ap'] is None,'unsealed soak package')
    else:
        require(all(type(row[k]) is str and re.fullmatch('[0-9a-f]{64}',row[k]) for k in ('ap','seal'))
                and len({row[k] for k in ('ap','seal','station','after')})==4,'invalid SK02 digests')
    return row,receipt['sha256']


def load_soak(release,links,listeners):
    row,digest=soak_catalog(links,listeners)
    if row['seal'] is None:
        return {},digest
    # The predecessor is prospective. Bind its one fixed owner at task
    # preparation and recheck task, terminal and raw health in M4. A catalog
    # does not substitute the build donor for an unfinished trial.
    path=ROOT/SOAK_PRIOR_OWNER/'task-1/closed.json'
    previous=pin(path)['sha256'] if path.is_file() and not path.is_symlink() else None
    review='workspace/public/src/device-action/bindings/s22plus_v2_soak12h_'+digest+'_review.json'
    version=release(SOAK_SCHEMA,row['ap'],row['seal'],SOAK_BASE+'/delivery.json',SOAK_OWNER,
                    previous,SOAK_PRIOR_OWNER,SOAK_SCOPE,review,SOAK_STATUS)
    return {SOAK_ID:version},digest


def soak_adopted(root):
    details=read_bytes(root/'docs/operations/DEVICE_ACTION_CONTRACT_DETAILS.md')
    target=read_bytes(root/'docs/operations/targets/S22PLUS_FYG8_TARGET_CONTRACT.md')
    return (b'### One FYG8 RAM soak' in details and b'### FYG8 SOAK12H' in target and
            b'#one-fyg8-ram-soak' in target and SOAK_ID.encode() in details and
            SOAK_ID.encode() in target and digest(details).encode() in read_bytes(root/'AGENTS.md'))


def pending_soak(links,listeners):
    row,receipt=soak_catalog(links,listeners)
    missing=[]
    if not row['seal']:
        missing.append('BOOT delivery')
    if not (ROOT/SOAK_PRIOR_OWNER/'task-1/closed.json').is_file():
        missing.append('SK02 run 1 healthy closure')
    if not soak_adopted(ROOT):
        missing.append('contract')
    return dict(study=SOAK_ID,state=row['state'],catalog=receipt,missing=missing,
                authority=False,device_actions=0)


def validate_soak(value,version,artifacts):
    base = version.schema == BV2_SCHEMA
    row = bv2_catalog(ROOT)[0] if base else read(ROOT/SOAK_CATALOG)
    prior = read(ROOT/(BV2_PRIOR_CATALOG if base else SOAK_PRIOR_CATALOG))
    station = read(ROOT/LISTENER_CATALOG)
    owner, parent, family = ((BV2_OWNER, BV2_PRIOR_OWNER, 'BV21') if base else
                             (SOAK_OWNER, SOAK_PRIOR_OWNER, 'SK02'))
    if base:
        require(row['seal']==BV2_ACM_SEAL and version.previous==row['previous'] and value['boot']['sha256']==row['boot']
                and value.get('acm') is True and value['odin'] is None
                and value['previous_task']==BV2_PRIOR_TASK
                and value['reference']==BV2_REFERENCE and value['study']==BV2_ID,
                'unsealed or mismatched BV2 successor')
    require(version.schema in (SOAK_SCHEMA,BV2_SCHEMA) and version.scope==SOAK_SCOPE and version.owner==owner
            and version.previous_owner==parent and version.ap==row['ap']==value['ap']['sha256']
            and version.seal==row['seal'] and value['after']==row['after']==prior['ap']
            and value['station']==row['station']==station['ap']
            and value['variant']==family and value['schema']=='s22plus-ram-soak-v1'
            and value['authority'] is False and value['device_actions']==0 and type(value['duration']) is int
            and value['duration']==row['duration_seconds']
            and value['port']==47649 and value['control_port']==48479 and
            network_digest(value['network'])==station['network_sha256']
            and set(value['runtime_sources'])=={'kernel','dtb','init','initramfs','transport'}
            and value['runtime_sources']['transport']['sha256']==station['transport']
            and value['runtime_sources']['init']['sha256']!=station['init'],'wrong SK02 delivery')
    if not artifacts:
        return
    old_image=read(ROOT/parent/'task-1/task.json')['N']
    require(old_image['qualification']['sha256']==prior['seal'] and old_image['ap']['sha256']==prior['ap'],
            'wrong soak predecessor delivery')
    old=read(verify(old_image['qualification']))
    if base:
        require(pin(ROOT/parent/'task-1/closed.json')['sha256']==version.previous and
                pin(ROOT/parent/'task-1/task.json')['sha256']==BV2_PRIOR_TASK and
                value['lan_identity']==old['lan_identity'] and bv2_link(value)==bv2_link(old),
                'BV21 prior owner or LAN drift')
        # The SK02 closure is the identity donor. The operational predecessor
        # is the spent BV21 image, never a second use of the SK02 release.
        old=identity_donor(ROOT)
        require(value['credentials']==old['credentials'] and value['wifi_key']==old['wifi_key']
                and value['binding']['sha256']!=old['binding']['sha256']
                and verify(value['binding']).read_bytes()==bytes.fromhex(bv2_binding()),
                'wrong BV21 private identity or study binding')
    else:
        for field in ('binding','wifi_key'):
            require(value[field]['sha256']!=old[field]['sha256'], 'reused SK02 '+field)
        require(set(value['credentials'])==set(old['credentials']) and all(
                value['credentials'][k]['sha256']!=item['sha256'] for k,item in old['credentials'].items()),
                'reused SK02 station credential')
    verify_soak_evidence(value, row, old, family)


def verify_soak_evidence(value, row, old, family):
    """Check the sealed artifacts independently of predecessor closure and admission."""
    base = family == 'BV21'
    proof=read(verify(value['qualification']))
    lan=bv2_link(value) if base else read(verify(value['lan_identity']))
    # The delivery cannot hash its own catalog seal. The service and
    # terminal review inventories bind the final catalog separately.
    observer = SOAK_SOURCES[1:] + ((SOAK_CATALOG, *BV2_SOURCES[1:]) if base else ())
    require(proof['schema']==family and proof['status']=='H0_ONLY' and proof['authority'] is False and
            proof['device_actions']==0 and proof['ap']==value['ap'] and
            proof['observer']==[pin(ROOT/n) for n in observer] and
            proof['lan_identity']==value['lan_identity'] and (base or lan['plan']==value['lan_plan']) and
            set(proof['records'])=={'realtime','model'} and
            value['qemu']==[proof['records'][k] for k in ('realtime','model')], 'wrong SK02 proof')
    for key,seconds in (('realtime',1800),('model',43200)):
        raw=read(verify(proof['records'][key]))
        require(raw['vm'] is True and not raw['device_actions'] and not raw['authority'] and
                raw['report']['end']==seconds and raw['report']['samples']==seconds//30+1 and
                raw['report']['verdict']==('HEALTHY_12H' if key=='model' else None) and
                (key=='model' or raw['report']['elapsed_s']>=1800), 'unqualified SK02 schedule')
        if base:
            source=read(verify(raw['source']))
            mux=raw['station']['early_mux']
            require(mux==dict(initial=63,pre_read=63,writes=1,first_stage='fsa00',
                    boot_ms=mux['boot_ms'],required_errors=0,initial_status='ok',decision='write',
                    old_aggregate_veto=True,fsa_mask=7,io_errors=3) and
                    type(mux['boot_ms']) is int and 0<mux['boot_ms']<119000,
                    'missing signed VM FSA comparison')
            require(source['wire']=='BV21' and source['credentials']=='PUBLIC_VM' and
                    source['vm'] is True and source['duration']==seconds and
                    source['scale']==(40 if key=='model' else 1) and source['kernel']==ACM_KERNEL and
                    raw['shutdown']['disabled'] is True and raw['shutdown']['kicks']>0 and
                    raw['report']['elapsed_s']>=seconds/source['scale'] and
                    b'BASE_V2 panel DONE 4/4' in verify(raw['console']).read_bytes(),
                    'wrong BV21 rehearsal')
        verify(raw['trace'])
        verify(raw['console'])
    require(len(proof['ram'])==2,'missing RAM admission qualification')
    for item,mode in zip(proof['ram'],('standalone','user')):
        guard=read(verify(item))
        require(guard['mode']==mode and guard['promotions']==1 and guard['refusals']==21
                and not guard['duplicate_promotion'] and not guard['device_authority']
                and not guard['device_actions'], 'wrong RAM admission qualification')
    carrier=read(verify(proof['carrier']))
    require(all(carrier[k]==value[k] for k in ('ap','member','network','runtime_sources','odin')) and
            read(verify(carrier['build']))['vm'] is False,'unbound soak carrier')
    if base:
        expected = dict(initial=0x3f, pre_read=0x3f, writes=1)
        require(proof['mux_reentry']==dict(first=expected, open=expected,
                usb=dict(initial=9, pre_read=9, writes=0)), 'wrong per-boot mux comparison')
        guest = read(verify(carrier['build']))
        layout=verify_bv2_payload(value, guest)
        require(layout==proof['layout']['board'], 'different BV21 board layout')
        for key in ('realtime','model'):
            raw=read(verify(proof['records'][key]))
            require(proof['layout'][key]==read(verify(raw['source']))['archive'],
                    'different BV21 VM archive')
        verify_bv2_identity(value, old, guest)
        real = read(verify(proof['records']['realtime']))
        boots = {real['station']['boot']}
        for case,result in [('usb','SPENT_REFUSED'),('open','SPENT_REFUSED'),
                            ('panel','UNPROMOTED_ARMED_RETURN')]:
            check=read(verify(proof['refusals'][case]))
            require(check['result']==result and check['vm'] is True and not check['authority']
                    and not check['device_actions'], 'missing BV21 refusal')
            verify(check['console'])
            if case!='panel':
                reentry=read(verify(check['reentry']))
                require(reentry['initial']==case and reentry['boot'] not in boots
                        and reentry['original']==real['shutdown']['route']
                        and reentry['spent']['sha256']==reentry['original']['sha256'],
                        'wrong spent mux fixture')
                boots.add(reentry['boot'])
        require(carrier['boot']==value['boot'] and guest['credentials']=='PROVISIONED'
                and guest['duration']==row['duration_seconds'] and guest['wire']=='BV21'
                and guest['archive']==value['runtime_sources']['initramfs']['sha256']
                and guest['init']==value['runtime_sources']['init']['sha256']
                and guest['kernel']==value['runtime_sources']['kernel']['sha256']
                and guest['dtb']==value['runtime_sources']['dtb']['sha256']
                and guest['files']['network/modules/brcmfmac.ko']==row['wifi']
                and guest['files']['g0q_dsi0_panel_off.ko']=='b1bcb1e661f50f6fa0842539442992a26eda282de558a800e9abb3cf669181a6'
                and guest['files']['pc-power/pc_service_power.ko']=='f270be024bb5b1e0381fda10b2415ecabf0cedd3d9478988a5f9b64f2f1ac09d',
                'wrong BV21 guest or meter')


# Base v2 is a successor, never an alias for the consumed SK02 release.
# Preserve the milestone shape and the original BV21 wire domain. Only the
# feature row has a prospective owner. Grant includes the same return margin.
class BV2Shape(NamedTuple):
    duration_seconds: int
    grant_seconds: int
    attended_seconds: int
    absence: str


BV2_MILESTONE = 'BV2-12H'
BV2_ID = 'BV2-30M'
BV2_SHAPES = {
    BV2_MILESTONE: BV2Shape(43200, SOAK_GRANT, 1800, 'after-attended-start'),
    BV2_ID: BV2Shape(1800, 5100, 1800, 'none'),
}
BV2_SECONDS = BV2_SHAPES[BV2_ID].duration_seconds
BV2_GRANT = BV2_SHAPES[BV2_ID].grant_seconds
BV2_SCHEMA = 's22plus-mainline-v2-bv2-30m'
BV2_PRIOR_SCHEMA = BV2_SCHEMA
BV2_PRIOR_OWNER = 'workspace/private/outputs/s22plus-bv2-early-attended-h0-20261220-1'
BV2_OWNER = 'workspace/private/outputs/s22plus-bv2-early-fsa-attended-h0-20261221-1'
BV2_PRIOR_TASK = 'e60b56cb6c6925258a961133aa76027f195dd7d7990b945224c1939231914137'
BV2_PRIOR_CLOSED = '4d92015deaf226710a4dd80e5a326da532f4c5f5a88e525af75c3d1528acd7f2'
BV2_PRIOR_CATALOG = 'workspace/public/src/device-action/bindings/s22plus_v2_bv2_early_catalog.json'
BV2_CATALOG = 'workspace/public/src/device-action/bindings/s22plus_v2_bv2_fsa_catalog.json'
BV2_BASE = 'workspace/private/outputs/s22plus-bv2-early-fsa-board/sealed'
ACM_COLLECTOR = 'workspace/public/src/platform/base_v2/acm/collect.py'
ACM_KERNEL = 'ac4f605ad97d25cfc7c8358c77dd1e7c53ef184aae87f91b3e9267d138db4591'
BV2_CAPABILITY = 'docs/operations/S22PLUS_BASE_V2_CAPABILITY.md'
BV2_SOURCES = (BV2_CATALOG, BV2_PRIOR_CATALOG, ACM_COLLECTOR,
               'workspace/public/src/scripts/revalidation/s22plus_bv2_layout_v1.py',
               'workspace/public/src/platform/base_v2/battery.py',
               'workspace/public/src/platform/soak12h/bv21.py',
               'workspace/public/src/scripts/revalidation/s22plus_autonomous_inspect_v1.py',
               'workspace/public/src/mainline/s22plus_root_handoff_h0/panel_off.py')
BV2_PREVIOUS = '35ed321ce0a51aed63af3dbefc81405762c428f423f6d3baf6c5c327e5b7f768'
BV2_RUN1_CLOSED = '4ac69581f85fbc9f7bedfcddaa7fc4feb82b74aaab883a5c85d5c2fd07750565'
BV2_PRIOR_SEAL = 'd7b16e38299928c6bd44dfe15e30ecb83b6d8980d43ad75d5f6fa2c7a74c588d'
# Retire the older milestone and superseded pre-skip H0 image as well.
BV2_RETIRED = frozenset((
    'c42051835d2449cda5b84234eee19802681fab794427430b9ecf1085c7dfc9d2',
    'd331951b71a314661a2d8d63c9f88e55aff534921231bd9d7ff79542f40d527a',
    'f958e62ecc4a9d5f9e1aa12180c59fbf3d7e9d07f687cb55016be817dbe44743',
    '5c2cf871814d290d3240ae0bb3b047548b18e900a3c56c0faef954fcfe08b93f',
    '5bda8fdfc1a8a57ff73192c578520d3ebf5676bf0e7272509a3b46ae2a530228',
    '12923727d5114cabca7ea9156d3b82fb051a8647f78f67a8b811af207df2fb4d',
))
BV2_ACM_SEAL = 'de62bca04db72530bc3b40c8d9f354d675a8a0a1c5eff1adc0146ec57d6dc648'
BV2_REFERENCE = dict(
    manifest='43dd972f998efbe969085e5fab5f9c73b4351a4c19ea66a64910a385443bfb9a',
    boot='784d7589ceb26c0c3d06b96d3f7f084403ebf0771764e55ea95737a38f3b95db',
    ap='538cc649151977819fc37fb4a9af6060745f544d628b4c33c26e3ed18c722694')


def bv2_binding():
    # Non-secret BV21 study domain, stable across the loader and ACM comparisons.
    # The AP, closed predecessor, task and per-boot challenge bind each run.
    return digest((BV2_MILESTONE+":"+BV2_PREVIOUS).encode())


def identity_donor(root):
    folder=root/SOAK_OWNER/'task-1'
    ref=pin(folder/'closed.json')
    require(ref['sha256']==BV2_PREVIOUS,'wrong SK02 identity donor')
    closed=read(verify(ref))
    require(closed['task']==pin(folder/'task.json') and closed['terminal_state']=='ANDROID_CLOSED_HEALTHY',
            'wrong SK02 identity owner')
    image=read(verify(closed['task']))['N']
    catalog=read(root/SOAK_CATALOG)
    require(image['qualification']['sha256']==catalog['seal'] and image['ap']['sha256']==catalog['ap'],
            'wrong SK02 identity delivery')
    return read(verify(image['qualification']))


def bv2_prior(root):
    ref=pin(root/BV2_PRIOR_CATALOG)
    require(ref['sha256']=='37486af97a2108b26a9848af6c612802dd9f5c09d7c427bef6bcfb2444469b61',
            'rev169 early ACM catalog changed')
    return read(verify(ref))


def bv2_catalog(root):
    ref = pin(root/BV2_CATALOG)
    row = read(verify(ref))
    prior = bv2_prior(root)
    donor = read(root/SOAK_CATALOG)
    # The prior BV2-30M operation is closed. Keep its catalog immutable.
    fixed = dict(prior, after=prior['ap'], previous_task=BV2_PRIOR_TASK,
                 owner=BV2_OWNER, kernel=ACM_KERNEL, diagnostic='early-acm-fsa',
                 id=BV2_ID, **BV2_SHAPES[BV2_ID]._asdict())
    for field in ('state','boot','ap','seal','previous','parse'):
        del fixed[field]
    require(all(prior[k]==v for k,v in BV2_SHAPES[BV2_ID]._asdict().items()) and
            prior['id']==BV2_ID and prior['owner']==BV2_PRIOR_OWNER and prior['seal']==BV2_PRIOR_SEAL and
            set(row)=={*fixed,'state','boot','ap','seal','previous','parse'} and
            all(type(row[k]) is type(v) and row[k]==v for k,v in fixed.items()),
            'wrong BV2-30M operation or lineage')
    pins = (row['previous'],row['parse'])
    require(pins==(None,None) or (row['state']=='PENDING_CONTRACT' and pins[0]==BV2_PRIOR_CLOSED and
            all(type(k) is str and re.fullmatch('[0-9a-f]{64}', k) and
                k not in (BV2_RUN1_CLOSED,BV2_PREVIOUS,BV2_PRIOR_TASK,
                          prior['parse'],prior['previous'],prior['previous_task']) for k in pins)
            and pins[0]!=pins[1]), 'incomplete or reused BV2 execution evidence')
    fixture = row['h0']
    keys = ('boot','ap','seal')
    if row['state']=='PENDING_DELIVERY':
        require(all(row[k] is None for k in keys), 'unsealed BV2 image')
    else:
        excluded = {*BV2_RETIRED, *BV2_REFERENCE.values(), *fixture.values(), prior['boot'], prior['ap'], prior['seal'],
                    prior['station'],prior['after'],donor['ap'],donor['seal'],
                    '5a00401cf3e422695a8117a10f9ec7ab542cced64b7b3c1607bb597a198a5ff4',
                    '95d5198a4644613563d05d91c242b88e9e63a0088693a75673c36c3be3014bb7'}
        require(row['state']=='PENDING_CONTRACT' and all(type(row[k]) is str and
                re.fullmatch('[a-f0-9]{64}',row[k]) and row[k] not in excluded for k in keys)
                and len({row[k] for k in keys})==3, 'fixture, reused or partial BV2 delivery')
    return row,ref['sha256']


def load_bv2(release):
    row, checksum = bv2_catalog(ROOT)
    if row['seal'] is None:
        return {},checksum
    review = 'workspace/public/src/device-action/bindings/s22plus_v2_bv2_'+checksum+'_review.json'
    delivery = BV2_BASE+'/delivery.json'
    version = release(BV2_SCHEMA,row['ap'],row['seal'],delivery,BV2_OWNER,row['previous'],
                      BV2_PRIOR_OWNER,SOAK_SCOPE,review,'AUTHENTICATED_BV21_TRACE')
    return {BV2_ID:version},checksum


def bv2_adopted(root):
    capability = root/BV2_CAPABILITY
    if not capability.is_file() or capability.is_symlink():
        return False
    details = read_bytes(root/'docs/operations/DEVICE_ACTION_CONTRACT_DETAILS.md')
    target = read_bytes(root/'docs/operations/targets/S22PLUS_FYG8_TARGET_CONTRACT.md')
    agents = read_bytes(root/'AGENTS.md')
    scope = read_bytes(capability)
    row = read(root/BV2_CATALOG)
    return (BV2_ACM_SEAL is not None and row['previous_task']==BV2_PRIOR_TASK and row['seal']==BV2_ACM_SEAL
            and b'Contract-Revision: **170**' in agents and b'### One FYG8 base v2 soak' in details
            and b'at most one COM_USB write per boot' in details
            and b'at most one COM_USB write per boot' in scope
            and all(b'Only the three FSA4480 reads at 0x00, 0x04 and 0x05 are diagnostic' in data
                    for data in (agents,details,scope,target))
            and f'closure SHA-256 `{BV2_PRIOR_CLOSED}`'.encode() in scope
            and b'skip the write' in scope and b'CONTROL1_R' in scope
            and b'one 5,100 s fully attended successor' in details and b'### FYG8 base v2' in target
            and b'#one-fyg8-base-v2-soak' in target and 'revision 170 · L0 and L1 active.'.encode() in scope
            and f'predecessor task SHA-256 `{BV2_PRIOR_TASK}`'.encode() in scope
            and f'delivery seal SHA-256 `{BV2_ACM_SEAL}`'.encode() in scope
            and all(item.encode() in scope for item in (BV2_OWNER,row['boot'],row['ap'],Path(BV2_CATALOG).name))
            and b'## Inactive draft only' in scope and BV2_CAPABILITY.encode() in agents
            and all(BV2_ID.encode() in data for data in (target, details, scope))
            and digest(scope).encode() in details and digest(details).encode() in agents)


def bv2_parse(root):
    row,_ = bv2_catalog(root)
    require(row['parse'] is not None, 'pending isolated ACM archive parse')
    result = pin(root/BV2_BASE/'parse/result.json')
    require(result['sha256']==row['parse'], 'ACM archive parse changed')
    return result


def pending_bv2(root):
    row, receipt = bv2_catalog(root)
    missing = []
    if not row['seal']:
        missing.append('qualified provisioned BV21 BOOT/AP and delivery seal')
    prior = root/SOAK_OWNER/'task-1/closed.json'
    if not prior.is_file() or prior.is_symlink() or pin(prior)['sha256'] != BV2_PREVIOUS:
        missing.append('exact SK02 run 2 healthy closure in execution checkout')
    previous = root/BV2_PRIOR_OWNER/'task-1/closed.json'
    if not previous.is_file() or previous.is_symlink() or pin(previous)['sha256'] != row['previous']:
        missing.append('exact rev169 early ACM healthy closure in execution checkout')
    parse = root/BV2_BASE/'parse/result.json'
    if not row['parse'] or not parse.is_file() or parse.is_symlink() or pin(parse)['sha256'] != row['parse']:
        missing.append('isolated parse of final ACM AP')
    if not bv2_adopted(root):
        missing.append('base v2 contract adoption')
    return dict(study=BV2_ID, state=row['state'], catalog=receipt, missing=missing,
                authority=False, device_actions=0)


def verify_bv2_identity(value, old, guest):
    # This single attended successor retains the closed SK02 identity.
    # Never accept arbitrary replacement keys or another study's binding.
    from s22plus_autonomous_inspect_v1 import initramfs_entries
    ref = old['runtime_sources']['initramfs']
    entries,_ = initramfs_entries(verify(ref, maximum=128 << 20).read_bytes())
    original = {item['name']:digest(item['data']) for item in entries}
    keys = ('network/ssid','network/station.conf','identity/client.crt',
            'identity/server.crt','identity/server.key','hostkey','wifi.key')
    files = guest['files']
    require(all(files[k]==original[k] for k in keys) and
            files['wifi.key']==value['wifi_key']['sha256'] and
            files['identity/binding']==value['binding']['sha256'] and
            'identity/client.key' not in files, 'wrong BV21 identity payload')


def verify_bv2_payload(value, guest):
    """Check actual BOOT and embedded files, never just the sidecar claim."""
    from s22plus_autonomous_inspect_v1 import unpack_boot, initramfs_entries
    limit = 128 << 20
    verify(value['boot'], maximum=limit)
    actual = unpack_boot(verify(value['ap'], maximum=limit).read_bytes())
    require(actual['image_sha256']==value['boot']['sha256'], 'BV2 BOOT/AP mismatch')
    parts = value['runtime_sources']
    require(parts['kernel']['sha256']==ACM_KERNEL
            and parts['dtb']['sha256']=='2c9f4152421d4dd3be316aa7224b8daa85d1bfdb5ac5ea1b3059171b618e7e19',
            'different protected kernel or DTB')
    embedded = {k:verify(parts[k], maximum=limit).read_bytes() for k in ('kernel','dtb','initramfs')}
    for key,blob in embedded.items():
        require(actual['kernel'].count(blob)==1, 'BV2 embedded '+key)
    entries,_ = initramfs_entries(embedded['initramfs'])
    files = {item['name']:digest(item['data']) for item in entries}
    require(len(entries)==len(files) and files==guest['files'] and files['init']==guest['init']
            and files['transport']==parts['transport']['sha256']
            and files['l1-filter']=='1132eb22c179659be5d076fc0491820dc34c1a796a7272b3743e503c620b640b'
            and files['l1-time']=='5530523f14e0ad29d3d7fb5b651aeac7cdfd137db04413d28f4e5eef2efd3ced'
            and files['l1.nft']=='55fcfcc3eb7441b9c3b0af411031ca07a49e96365115388bad48a521f45fe5fe',
            'different BV2 archive, service or filter')
    require(not any(b'BASE-V2-H0-NOT-A-CREDENTIAL' in entry['data'] for entry in entries),
            'inert BV2 identity')
    from s22plus_bv2_layout_v1 import final_ap
    return final_ap(value,actual)
