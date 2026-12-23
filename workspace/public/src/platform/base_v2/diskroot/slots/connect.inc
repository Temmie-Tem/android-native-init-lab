/* No NIC. Give loopback the private proxy address in this disposable VM.
 * Collect only the first CONNECT and ClientHello. Never serve a package. */
static void fake_mirror(void)
{
    int listener=socket(AF_INET,SOCK_STREAM|SOCK_CLOEXEC,0);
    assert(listener>=0);
    struct ifreq req={.ifr_name="lo"};
    struct sockaddr_in addr={.sin_family=AF_INET,.sin_port=htons(3143)};
    assert(inet_pton(AF_INET,FIXTURE_STATION,&addr.sin_addr)==1);
    memcpy(&req.ifr_addr,&addr,sizeof addr);
    assert(!ioctl(listener,SIOCSIFADDR,&req));
    assert(!ioctl(listener,SIOCGIFFLAGS,&req));
    req.ifr_flags|=IFF_UP;
    assert(!ioctl(listener,SIOCSIFFLAGS,&req));
    assert(!bind(listener,(void*)&addr,sizeof addr) && !listen(listener,8));
    pid_t mirror=fork();
    assert(mirror>=0);
    if (!mirror) {
        alarm(90);
        int fd=accept(listener,NULL,NULL);
        assert(fd>=0);
        unsigned char data[16384]={0};
        size_t used=0;
        do {
            assert(used<4096 && read(fd,data+used,1)==1);
            used++;
        } while (used<4 || memcmp(data+used-4,"\r\n\r\n",4));
        dprintf(fd,"HTTP/1.1 200 Connection established\r\n\r\n");
        assert(recv(fd,data+used,5,MSG_WAITALL)==5);
        size_t n=256*data[used+3]+data[used+4];
        used+=5;
        assert(n && n<=sizeof data-used && recv(fd,data+used,n,MSG_WAITALL)==(ssize_t)n);
        char hex[sizeof data*2+1];
        for (size_t i=0;i<used+n;i++) sprintf(hex+2*i,"%02x",data[i]);
        dprintf(1,"APT_HELLO %s\n",hex);
        _exit(0);
    }
    close(listener);
}
