"""OpenSSH fdpass relay. Only a local UNIX socket is opened by this helper."""
import array
import os
import re
import socket
import sys


def relay(token):
    if not re.fullmatch('[0-9a-f]{64}',token): raise ValueError('invalid LAN challenge')
    with socket.socket(socket.AF_UNIX,socket.SOCK_SEQPACKET) as owner:
        owner.settimeout(4)
        owner.connect('\0g0q-lan-'+token)
        body,fields,flags,_=owner.recvmsg(1,socket.CMSG_SPACE(array.array('i').itemsize))
        if flags or body!=b'F' or len(fields)!=1 or fields[0][:2]!=(socket.SOL_SOCKET,socket.SCM_RIGHTS):
            raise ValueError('expected one original-owner descriptor')
        fds=array.array('i');fds.frombytes(fields[0][2])
        if len(fds)!=1:raise ValueError('unexpected descriptor count')
        try:
            with socket.socket(fileno=1) as ssh:
                ssh.sendmsg([b'\0'],[(socket.SOL_SOCKET,socket.SCM_RIGHTS,fds)])
        finally:
            os.close(fds[0])


if __name__=='__main__':relay(sys.argv[1])
