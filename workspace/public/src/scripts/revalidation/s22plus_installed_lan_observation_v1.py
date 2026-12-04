"""One already-authenticated WLAN endpoint, direct SSH challenge and retained result."""
import array
import errno
import ipaddress
import os
import socket
import struct
import threading
from pathlib import Path

from mainline.s22plus_installed_network_h0 import lan
import device_action_raw_capture_v1 as raw
from s22plus_native_records_v3 import clock, pin, publish, read, require, verify


def route_argv(facts):
    return ['/usr/sbin/ip','-j','-4','route','get',facts['station']]


def checked_route(facts, plan, capture, *, direct=lan.direct):
    if capture.timed_out or capture.output_exceeded or capture.producer_error_type or capture.returncode!=0:
        return False
    try:
        direct(facts,plan,raw.read_stdout(capture,maximum=4096))
    except (ValueError,KeyError,TypeError):
        return False
    return True


def bound_tcp(facts,plan,deadline):
    peer=(facts['station'],2222)
    host=str(ipaddress.IPv4Interface(plan['host']).ip)
    iface=plan['interface']
    require(socket.if_nametoindex(iface)==plan['ifindex'],'prepared LAN interface changed')
    tcp=socket.socket(socket.AF_INET,socket.SOCK_STREAM)
    try:
        remaining=(deadline-clock())/1e9
        require(remaining>0,'LAN window expired')
        tcp.settimeout(min(5,remaining))
        tcp.setsockopt(socket.SOL_SOCKET,socket.SO_BINDTODEVICE,iface.encode()+b'\0')
        tcp.setsockopt(socket.SOL_SOCKET,socket.SO_DONTROUTE,1)
        tcp.bind((host,0))
        tcp.connect(peer)
        local=tcp.getsockname()
        require(tcp.getpeername()==peer and local[0]==host and local[1]>0 and
                tcp.getsockopt(socket.SOL_SOCKET,socket.SO_BINDTODEVICE,32).rstrip(b'\0').decode()==iface
                and tcp.getsockopt(socket.SOL_SOCKET,socket.SO_DONTROUTE)==1
                and socket.if_nametoindex(iface)==plan['ifindex'],'observed TCP is not directly LAN-bound')
        tcp.setblocking(True)
        return tcp, dict(interface=iface,ifindex=plan['ifindex'],local=list(local),peer=list(peer),dont_route=True)
    except BaseException:
        tcp.close()
        raise


def ssh_over_socket(tcp,challenge,argv,folder,deadline,guard, *, bounded_proxy=False):
    errors=[]
    with socket.socket(socket.AF_UNIX,socket.SOCK_SEQPACKET) as server:
        server.bind('\0g0q-lan-'+challenge)
        server.listen(1)
        server.settimeout(min(5, max(0, (deadline - clock()) / 1e9)) if bounded_proxy else 5)
        def send_once():
            try:
                client,_=server.accept()
                with client:
                    _,uid,_=struct.unpack('3i',client.getsockopt(socket.SOL_SOCKET,socket.SO_PEERCRED,12))
                    require(uid==os.geteuid() and clock()<deadline,'expired or foreign fd recipient')
                    client.sendmsg([b'F'],[(socket.SOL_SOCKET,socket.SCM_RIGHTS,array.array('i',[tcp.fileno()]))])
            except (OSError,ValueError) as error:
                errors.append(type(error).__name__)
        worker=threading.Thread(target=send_once)
        worker.start()
        try:
            handle=raw.acquire_command(argv,folder,'lan-ssh',timeout=12,stdout_maximum=2048,stderr_maximum=2048,
                                       boottime_deadline_ns=deadline,before_spawn=guard,
                                       env={'PATH':'/usr/bin:/usr/sbin','LC_ALL':'C'},start_new_session=True)
        finally:
            if bounded_proxy:
                try:
                    server.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass
            worker.join()
        return handle,not errors


def observe(folder, facts, manifest, deadline, guard, *, direct=lan.direct, link=None, bounded_proxy=False):
    plan=manifest['lan_plan']
    if not facts['listening']:return
    def before():
        guard()
        require(clock()<deadline,'installed LAN observation expired')
    request=dict(link=pin(link or folder/'link-complete.json'),challenge=facts['challenge'],
                 route=route_argv(facts),opened_ns=clock(),deadline_ns=deadline)
    intent=publish(folder/'lan-route-intent.json',request)
    route=raw.acquire_command(request['route'],folder,'lan-route',timeout=3,stdout_maximum=4096,stderr_maximum=1024,
                            boottime_deadline_ns=deadline,before_spawn=before,env={'PATH':'/usr/bin:/usr/sbin','LC_ALL':'C'})
    route_pin=pin(route.receipt_path)
    ssh=None
    connected=None
    if checked_route(facts,plan,route,direct=direct):
        for value in manifest['lan_files'].values(): verify(value,maximum=16<<20)
        choice=publish(folder/'lan-connect-intent.json',dict(route=route_pin,owner=intent,
                       interface=plan['interface'],endpoint=facts['station'],opened_ns=clock()))
        before()
        try:
            tcp,observed=bound_tcp(facts,plan,deadline)
        except OSError as error:
            code = errno.ETIMEDOUT if isinstance(error, TimeoutError) else error.errno or errno.EIO
            connected=publish(folder/'lan-socket.json',dict(intent=choice,error=code,observed=None))
        else:
            with tcp:
                connected=publish(folder/'lan-socket.json',dict(intent=choice,error=0,observed=observed))
                argv=lan.command(facts,plan)
                ssh_intent=publish(folder/'lan-ssh-intent.json',dict(argv=argv,socket=connected,opened_ns=clock()))
                handle,passed=ssh_over_socket(tcp,facts['challenge'],argv,folder,deadline,before,
                                              bounded_proxy=bounded_proxy)
                ssh=dict(intent=ssh_intent,capture=pin(handle.receipt_path),passed=passed)
    publish(folder/'lan-done.json',dict(intent=intent,route=route_pin,socket=connected,ssh=ssh,finished_ns=clock()))


def outcome(folder, facts, manifest, deadline, *, direct=lan.direct, link=None, receipt_limit=None):
    if not facts['listening']:
        require(not (folder/'lan-route-intent.json').exists(),'LAN attempted without a listener')
        return False
    plan=manifest['lan_plan']
    intent=pin(folder/'lan-route-intent.json')
    start=read(verify(intent))
    require(start==dict(link=pin(link or folder/'link-complete.json'),challenge=facts['challenge'],
                        route=route_argv(facts),opened_ns=start['opened_ns'],deadline_ns=deadline),
            'different LAN route question')
    done=read(folder/'lan-done.json')
    route=raw.load_handle(folder/'lan-route.capture.json')
    require(done['intent']==intent and done['route']==pin(route.receipt_path) and
            read(verify(start['link']))['finished_ns']<=start['opened_ns']<min(deadline,done['finished_ns'])
            and done['finished_ns']<(deadline if receipt_limit is None else receipt_limit),
            'LAN capture outside selected operation')
    if not checked_route(facts,plan,route,direct=direct):
        require(done['socket'] is None and done['ssh'] is None and not (folder/'lan-connect-intent.json').exists() and not (folder/'lan-ssh-intent.json').exists(),'SSH attempted off the direct LAN')
        return False
    choice=pin(folder/'lan-connect-intent.json');request=read(verify(choice))
    require(request==dict(route=done['route'],owner=intent,interface=plan['interface'],endpoint=facts['station'],
                          opened_ns=request['opened_ns']) and start['opened_ns']<=request['opened_ns']<done['finished_ns'],
            'LAN connect intent differs')
    connected=pin(folder/'lan-socket.json');record=read(verify(connected))
    require(done['socket']==connected and record['intent']==choice,'LAN socket owner differs')
    if record['error'] != 0:
        require(record['error'] is None or type(record['error']) is int and record['error'] > 0,
                'invalid TCP failure code')
        require(record['observed'] is None and done['ssh'] is None and not (folder/'lan-ssh-intent.json').exists(),
                'SSH without a connected LAN socket')
        return False
    observed=record['observed'];port=observed['local'][1]
    require(type(port) is int and 0<port<=65535 and observed==dict(interface=plan['interface'],ifindex=plan['ifindex'],
            local=[str(ipaddress.IPv4Interface(plan['host']).ip),port],peer=[facts['station'],2222],dont_route=True),
            'recorded SSH socket is not the original direct LAN peer')
    si=pin(folder/'lan-ssh-intent.json')
    statement=read(verify(si))
    handle=raw.load_handle(folder/'lan-ssh.capture.json')
    require(type(done['ssh']['passed']) is bool and done['ssh']==dict(intent=si,capture=pin(handle.receipt_path),passed=done['ssh']['passed']) and
            statement==dict(argv=lan.command(facts,plan),socket=connected,opened_ns=statement['opened_ns'])
            and request['opened_ns']<=statement['opened_ns']<done['finished_ns'],'different SSH capture or owner')
    if not done['ssh']['passed'] or handle.returncode!=0 or handle.timed_out or handle.output_exceeded or handle.producer_error_type:
        return False
    try:
        lan.verify_reply(facts,plan,raw.read_stdout(handle,maximum=2048),source_port=port)
    except (ValueError,UnicodeError):
        return False
    return True
