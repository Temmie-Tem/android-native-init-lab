/* This executable exists only in the isolated disposable guest. */
#include <fcntl.h>
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include <unistd.h>
#include "model.h"
int main(void)
{
    char name[32]={0};
    int f=open("/run/scenario",O_RDONLY);
    if(getpid()<=1 || f<0 || read(f,name,sizeof name-1)!=8 || strcmp(name,"restart\n"))return 2;
    close(f);
    for(unsigned i=0;i<DISK_MIB*2;i++){
        volatile char *p=malloc(1024*1024);
        if(!p)return 3;
        for(unsigned j=0;j<1024*1024;j+=4096)p[j]=1;
    }
    return 4;
}
