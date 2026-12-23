#include <stdint.h>
#include <stdio.h>
#include <assert.h>
#include "lan.h"
int main(void)
{
    int id,count=0;
    for(id=0;id<=255;id++){
        int port=web_port(id);
        assert(port==(id=='L'||id=='W'?80:id=='l'||id=='w'?81:0));
    }
    uint32_t guest,host,router;
    while(scanf("%u%u%u",&guest,&host,&router)==3){
        assert(same_lan(guest,host,router));
        assert(!same_lan(router,host,router));
        assert(!same_lan(guest^256,host,router));
        assert(!same_lan(guest&~255u,host,router));
        assert(!same_lan(guest|255u,host,router));
        count++;
    }
    assert(count && feof(stdin));
    printf("HTTP selector and %d recorded LAN addresses PASS\n",count);
}
