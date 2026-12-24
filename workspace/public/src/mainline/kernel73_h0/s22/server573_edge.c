/* Diskless dummy-virt only. No phone or network data in this fixture.
 * The test supplies elapsed time, local sensor/probe readings and contact
 * events. The driver, VM lifecycle, contact, promotion, feed and terminal
 * checks run on the ARM64 guest. Kernel watchdog time remains real. */
#ifndef STATION_VM
#error test only
#endif
_Static_assert(SOAK_DURATION==21600,"six hours only");

static void service(void)
{
    struct meter m={0};
    unsigned cursor=0, kicks=0;
    int fd=arm_watchdog();
    assert(fd>=0 && read_state(-1,ACTIVE,0,last_feed,last_feed));
    assert(!fixed_bytes("/key",apt_key,32) && !fixed_bytes("/challenge",challenge,64));
    life->armed=life->permitted=1;
    life->usb=life->lan=life->epoch=now_ms();
    for (unsigned ms=0;ms<=21608500;ms+=100) {
        *test_ms=life->epoch+ms;
        life->last_cpu=*test_ms;
        life->peak=42000;
        if (!(ms%1000)) life->health=*test_ms;
        if (!(ms%30000)) {
            char text[160];
            unsigned k=life->acquired;
            assert(k<SOAK_DURATION/30+1);
            battery_fixture(text,sizeof text,k,*test_ms);
            struct battery_reading *r=&life->readings[k];
            assert(battery_decode(r,text,k+1,*test_ms,*test_ms));
            life->battery=r->battery_mc;
            life->gauge_end=r->end_ms;
            life->head=life->acquired=k+1;
        }
        if (!(ms%5000)) {
            assert(kick(fd,kicks,kicks ? life->last_ping : last_feed,&m));
            kicks++;
            if (!ms) assert(select_long_timer());
        }
        if (ms%60000==5000)
            assert(record_contact('H',cursor,life->head,*test_ms)=='H');
        if (ms%300000==5000) {
            assert(record_contact('U',cursor,life->head,*test_ms)=='U');
            cursor=life->head;
        }
        complete_pull();
        assert(life->done==(ms==21608500));
    }
    assert(kicks==4322 && pulled==721);
    vm_fds("finish",getpid());
    vm_counts("finish");
    finish_watchdog(kicks,0,&m);
}

int main(void)
{
    assert(getpid()==1);
    assert(!mount("devtmpfs","/dev","devtmpfs",0,NULL));
    assert(!mount("proc","/proc","proc",0,NULL));
    assert(!mount("sysfs","/sys","sysfs",0,NULL));
    int tty=open("/dev/ttyAMA0",O_RDWR);
    assert(tty>=0 && dup2(tty,1)==1 && dup2(tty,2)==2);
    vm_mode="normal";
    life=mmap(NULL,sizeof *life,PROT_READ|PROT_WRITE,MAP_ANONYMOUS|MAP_SHARED,-1,0);
    test_ms=mmap(NULL,sizeof *test_ms,PROT_READ|PROT_WRITE,MAP_ANONYMOUS|MAP_SHARED,-1,0);
    assert(life!=MAP_FAILED && test_ms!=MAP_FAILED);
    *test_ms=64000;
    assert(!m4_start_return_owner());
    int fds[2];
    assert(!pipe(fds));
    pid_t child_id=fork();
    if (!child_id) {
        char token;
        close(fds[1]);
        assert(read(fds[0],&token,1)==1 && token=='R');
        service();
        abort();
    }
    assert(child_id>1);
    struct ram_ready ticket={'R',child_id};
    assert(send(soak_channel,&ticket,sizeof ticket,MSG_NOSIGNAL)==sizeof ticket);
    assert(write(fds[1],"R",1)==1);
    for (;;) pause();
}
