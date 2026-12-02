"""Same-stream base-v1 exchange. The goal's live adapter remains unenrolled."""
from concurrent.futures import ThreadPoolExecutor
import ipaddress

import device_action_raw_capture_v1 as raw
from mainline.s22plus_installed_network_h0 import base1_wire, lan
from s22plus_installed_lan_observation_v1 import observe, outcome
from s22plus_native_records_v3 import clock, pin, publish, read, require


def slots(folder, facts, ready, manifest, endpoint):
    net = manifest['network']
    usb = ipaddress.IPv4Interface(net['host_ip']+'/'+net['netmask'])
    wlan = manifest['lan_plan']
    require(wlan['usb_network'] == str(usb.network) and wlan['ifindex'] != endpoint['ifindex']
            and not ipaddress.IPv4Interface(wlan['host']).network.overlaps(usb.network),
            'base-v1 interfaces or subnets overlap')
    usb_plan = dict(wlan, interface=endpoint['interface'], ifindex=endpoint['ifindex'], host=str(usb))
    for name, att, plan, direct in zip(('usb','lan'),base1_wire.attempts(facts,ready,usb_peer=net['device_ip']),
                                      (usb_plan,wlan),(lan.direct_route,lan.direct)):
        yield name, folder/('ssh-'+name), att, dict(manifest,lan_plan=plan), direct


def rederive_receipts(folder, facts, ready, manifest, endpoint, deadline, receipt_limit):
    link = folder/'link-complete.json'
    receipts = []
    for name, path, att, bound, direct in slots(folder,facts,ready,manifest,endpoint):
        passed = outcome(path,att,bound,deadline,direct=direct,link=link,receipt_limit=receipt_limit)
        record = pin(path/'lan-done.json') if att['listening'] else None
        status = (2 if passed else 1) if att['listening'] else 0
        receipt = path/'disposition.json'
        result = read(receipt)
        completed = read(path/'lan-done.json')['finished_ns'] if record else read(link)['finished_ns']
        require(result == dict(channel=name,status=status,link=pin(link),challenge=att['challenge'],
                               attempt=record,sealed_ns=result['sealed_ns'])
                and completed <= result['sealed_ns'] < receipt_limit, 'base-v1 SSH receipt changed or late')
        receipts.append((status,bytes.fromhex(pin(receipt)['sha256'])))
    return receipts


def observe_attempts(folder, facts, ready, manifest, endpoint, deadline, receipt_limit, guard):
    link = folder/'link-complete.json'
    require(clock()<deadline,'base-v1 SSH window expired before attempts')
    def attempt(slot):
        name, path, att, bound, direct = slot
        path.mkdir(mode=0o700)
        observe(path,att,bound,deadline,guard,direct=direct,link=link)
        passed = outcome(path,att,bound,deadline,direct=direct,link=link,receipt_limit=receipt_limit)
        record = pin(path/'lan-done.json') if att['listening'] else None
        status = (2 if passed else 1) if att['listening'] else 0
        publish(path/'disposition.json',dict(channel=name,status=status,link=pin(link),
                                             challenge=att['challenge'],attempt=record,sealed_ns=clock()))
    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(attempt,slots(folder,facts,ready,manifest,endpoint)))
    return rederive_receipts(folder,facts,ready,manifest,endpoint,deadline,receipt_limit)


def observe_finish(client, folder, finish, deadline, capture_frame, guard):
    require(clock()<deadline,'base-v1 finish window expired')
    captured = raw.publish_captured_bytes(folder,'base1-finish',stdout=finish,stderr=b'')
    publish(folder/'base1-finish-intent.json',dict(finish=pin(captured.receipt_path),
            ready=pin(folder/'link-complete.json'),opened_ns=clock(),deadline_ns=deadline))
    guard()
    remaining = (deadline-clock())/1e9
    require(remaining>0,'base-v1 finish dispatch expired')
    client.settimeout(min(1,remaining))
    client.sendall(finish)
    publish(folder/'base1-finish-sent.json',dict(intent=pin(folder/'base1-finish-intent.json'),sent_ns=clock()))
    final = capture_frame(client,folder,'base1-final',base1_wire.FINAL,deadline)
    publish(folder/'base1-complete.json',dict(sent=pin(folder/'base1-finish-sent.json'),
            final=pin(final.receipt_path),finished_ns=clock()))


def rederive_final(folder, finish, deadline, bytes_for):
    intent = read(folder/'base1-finish-intent.json')
    sent = read(folder/'base1-finish-sent.json')
    complete = read(folder/'base1-complete.json')
    require(intent == dict(finish=pin(folder/'base1-finish.capture.json'),ready=pin(folder/'link-complete.json'),
                           opened_ns=intent['opened_ns'],deadline_ns=deadline)
            and sent == dict(intent=pin(folder/'base1-finish-intent.json'),sent_ns=sent['sent_ns'])
            and complete == dict(sent=pin(folder/'base1-finish-sent.json'),final=pin(folder/'base1-final.capture.json'),
                                 finished_ns=complete['finished_ns'])
            and all(read(folder/('ssh-'+name)/'disposition.json')['sealed_ns'] <= intent['opened_ns']
                    for name in ('usb','lan'))
            and read(folder/'link-complete.json')['finished_ns'] <= intent['opened_ns'] <= sent['sent_ns'] <
            complete['finished_ns'] < deadline
            and bytes_for(folder,'base1-finish',base1_wire.FINISH) == finish,
            'base-v1 finish or final capture does not bind the original attempt')
    return bytes_for(folder,'base1-final',base1_wire.FINAL)
