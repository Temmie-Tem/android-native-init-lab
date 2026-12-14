/* A two-vCPU, diskless Linux test for overlap between the CPU worker lease
 * and a delayed meter. Reuse the short VM worker implementation verbatim. */
#define main unused_network_fixture
#include "preflight.c"
#undef main

static void latency_case(int nonblocking)
{
    struct workers *s=mmap(NULL,sizeof(*s),PROT_READ|PROT_WRITE,
                           MAP_SHARED|MAP_ANONYMOUS,-1,0);
    CHECK(s!=MAP_FAILED && atomic_is_lock_free(&s->lease));
    uint64_t start=boot_ns(), end=start+2400*NS_MS;
    s->lease=start+700*NS_MS;
    pid_t w=fork();
    CHECK(w>=0);
    if (!w) cpu(s,0,end);
    int meter=-1, completed=0;
    uint64_t delay=0, max_gap=0, last=start;
    for (unsigned i=1;i<=12;++i) {
        delay_until(start+200*i*NS_MS);
        uint64_t now=boot_ns();
        if (now-last>max_gap) max_gap=now-last;
        if (now-last>=700*NS_MS || s->halted) break;
        last=now;
        s->lease=now+700*NS_MS<end ? now+700*NS_MS : end;
        if (i==2) {
            delay=now+901*NS_MS;
            meter=fixed_alarm(delay);
            CHECK(matching_alarm(meter,delay));
        }
        if (meter>=0) {
            struct pollfd poller={meter,POLLIN,0};
            int rc=poll(&poller,1,nonblocking ? 0 : 1400);
            CHECK(rc>=0);
            if (rc) {
                uint64_t expirations;
                CHECK(read(meter,&expirations,sizeof expirations)==sizeof expirations);
                CHECK(expirations==1 && boot_ns()>=delay);
                ++completed;
                close(meter);
                meter=-1;
            }
        }
    }
    int status;
    CHECK(waitpid(w,&status,0)==w && WIFEXITED(status) && s->work[0]>0 && completed==1);
    CHECK(nonblocking ? (!s->halted && WEXITSTATUS(status)==0 && max_gap<700*NS_MS) :
                        (s->halted && WEXITSTATUS(status)==11 && max_gap>=901*NS_MS));
    printf("N9 wait %s %llu %d\n",nonblocking ? "async" : "blocking",
           (unsigned long long)(max_gap/NS_MS),WEXITSTATUS(status));
    CHECK(!munmap(s,sizeof(*s)));
}

int main(void)
{
    if (getpid()!=1) return 77;
    int fd=open("/fixture-console",O_RDWR|O_NOCTTY);
    if (fd<0 || dup2(fd,1)<0 || dup2(fd,2)<0) park();
    setvbuf(stdout,NULL,_IONBF,0);
    latency_case(0);
    latency_case(1);
    puts("N9 end");
    park();
    return 0;
}
