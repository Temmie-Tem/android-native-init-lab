#include "enroll.inc"
static int s7_prepare(int c)
{
    int prev=handle(".",O_DIRECTORY|O_RDONLY);
    EQ(fchdir(c),0);
    shell("/bin/sh /prepare");
    EQ(fchdir(prev),0);
    EQ(close(prev),0);
    return 0;
}
static const char *last_stop="virtual";
static void s7_finish(void) {}
static int s7_run(int parent,int first,int replay)
{
    if (replay) shell("dmesg | grep 'EXT4-fs.*recovery complete'");
    dprintf(2,"EXT4 journal_recovery_needed=%d\nGATED_MOUNT rw replay=%d\nROOT_C created=%d\n",replay,replay,first);
    EQ(replay,!strcmp(mode,"recover"));
    if (!strcmp(mode,"init")) return 0;
    if (S7_CUT) {
        EQ(first,0);
        EQ(replay,0);
        int fd=slot_file(parent,"server7.cut-spent",O_WRONLY|O_CREAT|O_EXCL);
        OK(fd>=0);
        EQ(write(fd,proof.seed,sizeof proof.seed),sizeof proof.seed);
        EQ(fsync(fd),0);
        EQ(close(fd),0);
        EQ(fsync(parent),0);
        dprintf(2,"VM_CUT_COMMITTED\n");
    }
    delegate();
    int good=cycle(mode,0);
    if(good && (!strcmp(mode,"recover") || !strcmp(mode,"test"))){
        dprintf(2,"RAM_RESTARTING_DISK supervisor_pid=%d feeds=%u\n",getpid(),pulse->count);
        generation++;delegate();
        good=cycle("restart",1);
    }
    return good?0:problem("container",0,1);
}
