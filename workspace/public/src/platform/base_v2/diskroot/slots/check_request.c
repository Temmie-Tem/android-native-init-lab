/* Native and AArch64 contract test of the exact broker request decoder. */
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "request.h"

static int names(char op,const char *args,size_t length)
{
    struct package_request req={.op=op};
    char *argv[PKG_ARGS];
    assert(length<=PKG_LEN);
    if(length)memcpy(req.names,args,length);
    return unpack_request(&req,length+1,argv);
}

int main(void)
{
    const char *bad[]={"-o","--help","../file","a:arm64","x",":","Apt","/tmp/a.deb",
        "pkg=1","apt*","foo bar","foo\nbar","$(id)","?name(x)",""};
    for(size_t i=0;i<sizeof bad/sizeof bad[0];i++)assert(names('I',bad[i],strlen(bad[i])+1)<0);
    assert(names('R',"ab",2)<0 && names('S',"ab",3)<0 && names('Q',"",0)<0);
    assert(names('I',"g++\0liba.1",sizeof "g++\0liba.1")==2);
    char all[3*(PKG_ARGS+1)];
    for(unsigned i=0;i<=PKG_ARGS;i++)memcpy(all+i*3,"ab",3);
    assert(names('I',all,sizeof all-3)==PKG_ARGS && names('R',all,sizeof all)<0);
    char line[4096];
    unsigned count=0;
    while(fgets(line,sizeof line,stdin)){
        size_t n=strcspn(line,"\n");
        assert(line[n]=='\n');
        line[n]=0;
        assert(names('I',line,n+1)==1 && names('R',line,n+1)==1);
        count++;
    }
    assert(feof(stdin) && count);
    printf("literal names replayed %u, negative grammar and count boundaries PASS\n",count);
}
