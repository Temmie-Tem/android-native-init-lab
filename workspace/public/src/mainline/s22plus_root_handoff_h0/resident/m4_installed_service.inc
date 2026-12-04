static void service(void)
{
    struct state s = load_state();
    struct stat init, pid1, root, file;
    require(getppid() == 1 && !stat("/proc/1/exe", &pid1) && !stat("/usr/sbin/init", &init) &&
            !stat("/", &root) && pid1.st_ino == init.st_ino && pid1.st_dev == root.st_dev &&
            pid1.st_dev == init.st_dev, "installed init parent");
    /* Only the fixed service gets the directory fd; the installed root stays read-only. */
    struct statvfs root_view, state_view;
    struct stat parent, opened;
    int dir = open(s.phase == 'W' ? "/run/private/home" : "/home/lab", O_DIRECTORY | O_NOFOLLOW | O_RDONLY);
    require(dir >= 0 && !stat("/home/lab", &parent) && !fstat(dir, &opened) &&
            parent.st_dev == root.st_dev && opened.st_dev == parent.st_dev && opened.st_ino == parent.st_ino &&
            !statvfs("/", &root_view) && (root_view.f_flag & ST_RDONLY) && !fstatvfs(dir, &state_view) &&
            !!(state_view.f_flag & ST_RDONLY) == (s.phase == 'R'), "protected root and service directory");
#if defined(M4_TLS_VM) || defined(M4_HANDSET)
    int evidence=open("/run/service-result",O_WRONLY|O_CREAT|O_EXCL|O_CLOEXEC,0400);
    require(evidence>=0,"fresh RAM service receipt");
#endif
#ifdef M4_HANDSET
    require(!unshare(CLONE_NEWNET), "private service network");
#endif
    require(!setgroups(0, NULL) && !setgid(1000) && !setuid(1000) &&
            !prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0), "unprivileged service");
    size_t n = strlen(s.value);
    if (s.phase == 'W') {
        int fd = openat(dir, NAME, O_WRONLY | O_CREAT | O_EXCL | O_NOFOLLOW, 0600);
        require(fd >= 0, "exclusive service create");
        transfer(fd, s.value, n, 1);
        require(!fsync(fd) && !close(fd) && !fsync(dir), "service sync");
    }
    int fd = openat(dir, NAME, O_RDONLY | O_NOFOLLOW);
    require(fd >= 0 && !fstat(fd, &file) && file.st_dev == root.st_dev && S_ISREG(file.st_mode) &&
            (file.st_mode & 07777) == 0600 && file.st_uid == 1000 && file.st_gid == 1000 &&
            file.st_nlink == 1 && (off_t)n == file.st_size, "service file identity");
    char actual[sizeof(s.value)];
    transfer(fd, actual, n, 0);
    require(!memcmp(actual, s.value, n), "service payload");
#if defined(M4_TLS_VM) || defined(M4_HANDSET)
    struct service_result proof = {.pid=getpid()};
    raw_digest(actual,n,proof.digest);transfer(evidence,&proof,sizeof(proof),1);close(evidence);
#endif
#ifndef M4_HANDSET
    dprintf(1, "M4 SERVICE %c %s %lu\n", s.phase, s.value, (unsigned long)init.st_ino);
#endif
}

static void request_shutdown(void)
{
#ifdef M4_HANDSET
    int receipt=open("/run/shutdown-request",O_WRONLY|O_CREAT|O_EXCL|O_NOFOLLOW|O_CLOEXEC,0400);
    pid_t requester=getpid();
    require(receipt>=0,"shutdown request identity");
    transfer(receipt,&requester,sizeof(requester),1);require(!close(receipt),"request identity close");
#endif
    int installed = open("/usr/sbin/init", O_RDONLY | O_CLOEXEC);
    require(installed >= 0 && !mount(TOOL, "/usr/sbin/init", NULL, MS_BIND, NULL), "shutdown bind");
    char *const args[] = {"telinit", "u", NULL};
    execveat(installed, "", args, environ, AT_EMPTY_PATH);
    require(0, "telinit");
}
