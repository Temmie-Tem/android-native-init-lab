"""One NIC, one private emulator, no station server. Test VM vCPUs reflect 8 CPU guest policy."""
import os
from pathlib import Path
import socket
import subprocess as sp
import sys
import time

import air_build
from air_build import donor,require
from witness import Witness
donor.paths('air60')
import exercise as vm
import server1_pc as pc


def trial(kind,output):
    require(os.readlink('/proc/self/ns/net')!=os.environ['OUTER_NET'] and
            [n for _,n in socket.if_nameindex()]==['lo'],'private network required')
    work=donor.WORK
    folder=work/output
    src=work/'capped'/('vm-'+kind)
    console=folder/'console.log'
    ports=[vm.lab.listen_port() for _ in range(7)]
    cmd,_,_=vm.command(src,folder/'radio.pcap',ports)
    i=next(i for i,v in enumerate(cmd) if str(v).startswith('user,id=usb,'))
    require(cmd[i-1]=='-netdev' and cmd[i+1]=='-device' and 'netdev=usb,' in cmd[i+2],'unexpected NIC')
    del cmd[i-1:i+3]
    require(cmd.count('-netdev')==1 and cmd[cmd.index('-m')+1]=='768','VM envelope')
    cmd[cmd.index('-smp')+1]='8'
    cmd+=['-append','normal','-accel','tcg,thread=multi,tb-size=128']
    proof=Witness((src/'keys/wifi.key').read_bytes(),90 if kind=='continuous' else 300)
    logins=[]
    first=None
    def login():
        key=vm.host_key(pc.get(vm.LOCAL,ports[6],'/host'),proof.boot,proof.key)
        require(key==(work/'model/host.pub').read_bytes(),'host drift')
        (folder/'known_hosts').write_bytes(b'ram '+key)
        ssh=['ssh','-F','/dev/null','-oBatchMode=yes','-oIdentitiesOnly=yes','-oIdentityAgent=none',
             '-oHostKeyAlias=ram','-oStrictHostKeyChecking=yes','-oConnectTimeout=5',
             f'-oUserKnownHostsFile={folder}/known_hosts','-i',work/'vm-client',
             '-p',str(ports[2]),'lab@'+vm.LOCAL]
        ret=sp.run(ssh+['test ! -e /sys/class/net/usb0 && test -e /sys/class/net/wlan0 && id -u'],
                   stdin=sp.DEVNULL,capture_output=True,timeout=16)
        (folder/'ssh.log').open('ab').write(ret.stderr)
        require(ret.returncode==0 and ret.stdout==b'1000\n','WLAN lab SSH')
        logins.append(int(proof.rows[-1][2]))
        print('verified WLAN SSH, no USB',len(proof.rows))
        if kind=='short' and len(proof.rows)==1:
            pc.set_utc(ssh)
        elif kind=='short':
            receipt=sp.check_output(ssh+['cat /run/air-rescue'],timeout=12,stderr=sp.DEVNULL)
            require(receipt.strip()==b'check=app_starts value=2 limit=2 rescue=ssh','RAM rescue')
            print('SSH survived optional service failure')

    with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as udp, console.open('xb') as out:
        udp.bind((vm.LOCAL,vm.station.LAN_PORT))
        udp.settimeout(.4)
        env=dict(LD_LIBRARY_PATH=str(work/'qemu/lib/x86_64-linux-gnu'),LANG='C')
        guest=sp.Popen(cmd,stdout=out,stderr=sp.STDOUT,stdin=sp.DEVNULL,env=env)
        until=time.monotonic()+454
        try:
            while time.monotonic()<until:
                try:
                    packet=udp.recv(1024)
                except socket.timeout:
                    if guest.poll() is not None:
                        break
                    continue
                with (folder/'frames').open('ab') as f:
                    f.write(packet.hex().encode()+b'\n')
                accepted=proof.receive(packet)
                if accepted:
                    if not first:
                        first=time.monotonic_ns()
                    print('frame',len(proof.rows),bool(proof.end))
                    if proof.end:
                        finish=time.monotonic_ns()
                        break
                    seq=int(proof.rows[-1][2])
                    if (kind=='short' and seq in (1,9)) or (kind=='continuous' and seq in (1,3)):
                        login()
            require(guest.wait(timeout=12)==0,'guest exit')
        finally:
            if guest.poll() is None:
                guest.kill()
                guest.wait()
    log=console.read_text(errors='replace')
    if kind=='continuous':
        require('name=complete_ms' in log and 'SOAK return active=1 armed=1 rows=4' in log
                and proof.end and logins==[1,3],'missing continuous run')
        # Only the emulator process exit stands in for the Download edge here.
        result=proof.evidence(transfer_ns=0,first_ns=first,finish_ns=finish,
                              download_ns=time.monotonic_ns(),ssh_boot=proof.boot)
        require(result['continuous_observation'],'LAN observation gap')
    elif kind=='short':
        require(logins==[1,9],'two WLAN logins')
        require('name=complete_ms' in log and 'SOAK return active=1 armed=1 rows=11' in log
                and proof.end and proof.missing and (folder/'ssh.log').exists(),'missing armed completion')
    else:
        require('name=battery_pct value=35 limit=35' in log and not proof.end,'battery refusal')
    print('PASS',kind)


if __name__=='__main__':
    trial(*sys.argv[1:])
