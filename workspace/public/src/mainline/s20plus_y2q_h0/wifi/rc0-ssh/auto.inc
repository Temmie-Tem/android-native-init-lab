// SPDX-License-Identifier: MIT
#include <sys/wait.h>
/* Guest-only overlay for accelerated time tests. No client key in the VM. */
static void test_steps(void)
{
    int how = number("/action");
    if (how <= 0) return;
    if (how == 5) {
        sleep(390);
        REQUIRE(access("/run/sshd.pid", F_OK) != 0);
        dprintf(2, "SIM no late service\n");
        _exit(0);
    }
    for (int i=0; i<200 && number("/run/sshd.pid")<=0; i++) usleep(100000);
    REQUIRE(number("/run/sshd.pid") > 0);
    REQUIRE(!setgid(1000) && !setuid(1000));
    if (how==4) sleep(500);
    if (how==2) {
        pid_t child = fork();
        REQUIRE(child >= 0);
        if (!child) { execl("/bin/rc0","rc0","suppliers",NULL); _exit(1); }
        int status;
        REQUIRE(waitpid(child, &status, 0) == child && status == 0);
    }
    execl("/bin/rc0","rc0",how==1 ? "suppliers" : how==2 ? "link" : "all",NULL);
    fail("exec rc0");
}
