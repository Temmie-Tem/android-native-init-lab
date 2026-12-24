// Fixed A record for the isolated VM's HTTP mirror. No forwarding.
#include <arpa/inet.h>
#include <stdint.h>
#include <string.h>
#include <unistd.h>
int main(int argc,char **argv)
{
    struct sockaddr_in local={.sin_family=AF_INET,.sin_port=htons(53)},peer;
    unsigned char packet[576],answer[]={192,12,0,1,0,1,0,0,0,60,0,4,0,0,0,0};
    int fd=socket(AF_INET,SOCK_DGRAM,0);
    if(argc!=3 || inet_pton(AF_INET,argv[1],&local.sin_addr)!=1 ||
       inet_pton(AF_INET,argv[2],answer+12)!=1 ||
       bind(fd,(void *)&local,sizeof local)) return 1;
    for(;;) {
        socklen_t len=sizeof peer;
        int n=recvfrom(fd,packet,512,0,(void *)&peer,&len);
        static const char q[]="\003deb\006debian\003org\0\0\1\0\1";
        if(n<0) return 1;
        if(n<12+(int)sizeof q-1 || memcmp(packet+12,q,sizeof q-1)) continue;
        packet[2]=0x81;
        packet[3]=0x80;
        memset(packet+6,0,6);
        packet[7]=1;
        n=12+sizeof q-1;
        memcpy(packet+n,answer,sizeof answer);
        sendto(fd,packet,n+sizeof answer,0,(void *)&peer,len);
    }
}
