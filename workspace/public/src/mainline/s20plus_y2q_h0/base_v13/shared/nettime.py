#!/usr/bin/python3
"""One cold-start UTC step in trusted RAM. No TLS, RTC, disk writes or host input."""
import ipaddress
import os
import socket
import stat
import struct
import sys
import threading
import time
from itertools import combinations

NSEC=1_000_000_000
EPOCH=2_208_988_800
YEAR=366*86400
SERVERS=('time.cloudflare.com','time.google.com','time.apple.com',
         'time.facebook.com','ntp.ubuntu.com','time.windows.com')
CLOCK=time.CLOCK_BOOTTIME


def boot():
    return time.clock_gettime_ns(CLOCK)


def require(ok,name,value,limit):
    if not ok:
        raise ValueError(f'check={name} value={value} limit={limit}')


def floor(build,stamp=None):
    """Optional previous good sync mtime, only on trusted persistent installations."""
    if not stamp:
        return build
    try:
        info=os.stat(stamp,follow_symlinks=False)
    except FileNotFoundError:
        return build
    require(stat.S_ISREG(info.st_mode) and info.st_uid==0 and not info.st_mode&0o022,
            'sync_stamp','unsafe','trusted_regular')
    return max(build,int(info.st_mtime))


def decode(wire,lower):
    secs,frac=struct.unpack('!II',wire)
    require(secs or frac,'timestamp',0,'nonzero')
    # Select the NTP era nearest the trusted floor, including the 2036 wrap.
    secs+=((lower+EPOCH-secs+(1<<31))>>32)<<32
    return (secs-EPOCH)*NSEC+((frac*NSEC)>>32)


def estimate(packet,cookie,sent,got,lower):
    require(len(packet)>=48 and len(packet)%4==0,'bytes',len(packet),'48_or_more_aligned')
    v,layer=packet[:2]
    require(v&7==4,'mode',v&7,4)
    require((v>>3)&7 in (3,4),'version',(v>>3)&7,'3..4')
    require(v>>6!=3,'leap',v>>6,'0..2')
    require(1<=layer<=15,'stratum',layer,'1..15')
    require(packet[24:32]==cookie,'origin','mismatch','echo')
    rx=decode(packet[32:40],lower)
    tx=decode(packet[40:48],lower)
    delay=(got-sent)-(tx-rx)
    require(0<=tx-rx<=NSEC,'service_ms',(tx-rx)//1_000_000,'0..1000')
    require(-1_000_000<=delay<=2*NSEC,'network_ms',delay//1_000_000,'-1..2000')
    utc=tx+max(0,delay)//2
    require(lower<=utc//NSEC<=lower+YEAR,'age_s',utc//NSEC-lower,'0..31622400')
    return utc-got


def query(index,host,lower):
    ips=socket.getaddrinfo(host,123,socket.AF_INET,socket.SOCK_DGRAM)
    addr=ips[0][4][0]
    ip=ipaddress.IPv4Address(addr)
    require(ip.is_global and not ip.is_multicast,'destination','nonpublic','public_unicast')
    cookie=os.urandom(8)
    with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as sock:
        sock.settimeout(2)
        sock.connect((addr,123))
        sent=boot()
        sock.send(bytes([35])+bytes(39)+cookie)
        packet=sock.recv(4096)
        got=boot()
    return (index,int(ip)>>8,estimate(packet,cookie,sent,got,lower))


def agree(samples):
    # One answer per distinct provider and /24. Refuse disjoint tied clusters.
    for n in range(len(samples),2,-1):
        candidates=[]
        for group in combinations(samples,n):
            if any(len({row[i] for row in group})<n for i in (0,1)):
                continue
            ranked=sorted(row[2] for row in group)
            if ranked[-1]-ranked[0]<=2*NSEC:
                median=(ranked[n//2]+ranked[(n-1)//2])//2
                candidates.append((ranked[-1]-ranked[0],median))
        if candidates:
            centers=[x[1] for x in candidates]
            require(max(centers)-min(centers)<=2*NSEC,'split_ms',
                    (max(centers)-min(centers))//1_000_000,'0..2000')
            width,median=min(candidates)
            for ident,_,value in samples:
                if abs(value-median)>2*NSEC:
                    print('peer=%d check=outlier value=%d limit_ms=2000'%(ident,(value-median)//1_000_000))
            return median,n,width
    counts=[len({s[i] for s in samples}) for i in (0,1)]
    require(False,'quorum','%d_providers_%d_networks'%tuple(counts),'3_distinct_within_2000ms')


def collect(lower):
    answers=[]
    def worker(i,host):
        try:
            answers.append(query(i,host,lower))
        except ValueError as exc:
            print('peer=%d'%i,str(exc),flush=True)
        except OSError as exc:
            print('peer=%d check=response value=%s limit=valid_within_2s'%(i,type(exc).__name__),flush=True)
    threads=[threading.Thread(target=worker,args=(i,h),daemon=True) for i,h in enumerate(SERVERS)]
    for t in threads:
        t.start()
    end=boot()+6*NSEC
    for t in threads:
        t.join(max(0,(end-boot())/NSEC))
    return agree(answers[:])


def sync(lower):
    base,n,width=collect(lower)
    before=time.time_ns()
    target=base+boot()
    require(lower<=target//NSEC<=lower+YEAR,'set_age_s',target//NSEC-lower,'0..31622400')
    time.clock_settime_ns(time.CLOCK_REALTIME,target)
    err=time.time_ns()-(base+boot())
    require(abs(err)<50_000_000,'residual_us',err//1000,'abs_below_50000')
    return ('source=ntp peers=%d spread_ms=%d step_ms=%d residual_us=%d'%
            (n,width//1_000_000,(target-before)//1_000_000,err//1000))


if __name__=='__main__':
    try:
        print(sync(floor(int(sys.argv[1]),*sys.argv[2:])),flush=True)
    except (ValueError,OSError) as exc:
        print(str(exc) if isinstance(exc,ValueError) else
              'check=settime value=%s limit=success'%type(exc).__name__)
        sys.exit(1)
