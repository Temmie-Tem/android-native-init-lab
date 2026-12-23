#include <linux/capability.h>
#include <sys/mman.h>
#include <sys/resource.h>
#include "archive_filter.h"
#include "tar_worker.inc"

/* Re-enter the same GPT, journal and mount checks on the already guarded LU.
 * Only this second pass can run the isolated, RAM-resident reader. */
static int snapshot_fd=-1;

static int archive_tree(void)
{
    int st, errors=memfd_create("diagnostics",MFD_CLOEXEC);
    if(errors<0)return EIO;
    pid_t owner=getpid(),child=fork();
    if(!child){
        struct rlimit size={384U<<20,384U<<20};
        if(prctl(PR_SET_PDEATHSIG,SIGKILL)||getppid()!=owner ||
           setrlimit(RLIMIT_FSIZE,&size)||unshare(CLONE_NEWNS)||
           mount(NULL,"/",NULL,MS_REC|MS_PRIVATE,NULL)||
           mount("/run/l2","/archiver/native",NULL,MS_BIND,NULL))_exit(2);
        alarm(180);
        _exit(tar_worker(snapshot_fd,errors));
    }
    if(child<0 || waitpid(child,&st,0)!=child || st || lseek(errors,0,SEEK_END)!=0 ||
       close(errors) || lseek(snapshot_fd,0,SEEK_SET) ||
       fcntl(snapshot_fd,F_ADD_SEALS,F_SEAL_WRITE|F_SEAL_SHRINK|F_SEAL_GROW|F_SEAL_SEAL))return EIO;
    return 0;
}
