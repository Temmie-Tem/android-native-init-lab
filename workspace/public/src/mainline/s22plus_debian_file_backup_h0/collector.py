"""File-level export on the already qualified S22+ backup control connection."""
import array
import os
import socket
import struct
import threading

from . import control, ssh_stream
from mainline.s22plus_installed_network_h0 import lan
from s22plus_native_records_v3 import Journal, clock, pin, publish, read, require, verify


def ssh(folder, endpoint, manifest, v, nonce, before, limit):
    found=read(verify(endpoint))
    facts={'station':manifest['network']['device_ip'],'challenge':nonce.hex()}
    plan={'host':manifest['network']['host_ip'],'client':str(verify(v['ssh']['pc'])),'known':str(verify(v['ssh']['known']))}
    argv=lan.command(facts,plan)
    require(argv.pop()=='root-proof '+nonce.hex(),'SSH command builder differs')
    argv.append('export-'+nonce.hex())
    before('before-ssh')
    with socket.socket(socket.AF_INET,socket.SOCK_STREAM) as tcp, socket.socket(socket.AF_UNIX,socket.SOCK_SEQPACKET) as server:
        tcp.settimeout(6)
        tcp.setsockopt(socket.SOL_SOCKET,socket.SO_BINDTODEVICE,found['interface'].encode()+b'\0')
        tcp.bind((manifest['network']['host_ip'],0))
        tcp.connect((facts['station'],2222))
        before('after-ssh-connect')
        server.bind('\0g0q-lan-'+nonce.hex());server.listen(1);server.settimeout(6)
        sent=[]
        def send_fd():
            try:
                channel,_=server.accept()
                with channel:
                    _,uid,_=struct.unpack('3i',channel.getsockopt(socket.SOL_SOCKET,socket.SO_PEERCRED,12))
                    require(uid==os.geteuid() and clock()<limit,'SSH descriptor admission')
                    sent.append(channel.sendmsg([b'F'],[(socket.SOL_SOCKET,socket.SCM_RIGHTS,array.array('i',[tcp.fileno()]))]))
            except (OSError,ValueError):pass
        worker=threading.Thread(target=send_fd);worker.start()
        try:
            result=ssh_stream.receive(argv,folder,limit/1e9)
        finally:
            worker.join()
        require(sent==[1],'SSH socket handoff incomplete')
    return result


def exchange(adapter,folder,tls,cert,v,manifest,intent,nonce,endpoint,limit,save_route):
    def permit(boot,rate,stamp,sig):
        endpoint('before-permit')
        p=publish(folder/'backup-permit.json',dict(intent=intent,boot_id=boot.decode(),rate=int.from_bytes(rate,'big'),
                  witness=stamp.hex(),witness_signature=sig.hex(),when_ns=clock()))
        Journal(adapter.directory/'journal').append('backup-permit-intent',permit=p)
        endpoint('at-permit')
    def collect():
        count,digest=ssh(folder,read(verify(intent))['endpoint'],manifest,v,nonce,endpoint,limit)
        publish(folder/'ssh-result.json',dict(intent=intent,size=count,digest=digest))
        return count,digest
    from s22plus_mainline_backup_v1 import calibration_recorder
    with tls:
        proof=control.capture(tls,cert.fingerprint(control.hashes.SHA256()),nonce,save_route,permit,
            collect,lambda:endpoint('before-ack'),on_calibration=calibration_recorder(folder,intent),owner_deadline_ns=limit)
    require(clock()<limit,'late file backup')
    output=folder/'archive.partial'
    require(output.stat().st_size==proof['size'],'SSH staging length')
    os.chmod(output,0o400)
    completion=publish(folder/'backup-finished.json',dict(intent=intent,proof=proof,ssh_result=pin(folder/'ssh-result.json'),finished_ns=clock()))
    Journal(adapter.directory/'journal').append('backup-capture-complete',receipt=completion)
