int session_watchdog(int ready)
{
    ready_fd=ready;
    signal(SIGPIPE,SIG_IGN);
    if(unshare(CLONE_NEWNS) || mount(NULL,"/",NULL,MS_REC|MS_PRIVATE,NULL))return 20;
    release_socket=socket(AF_UNIX,SOCK_SEQPACKET|SOCK_CLOEXEC,0);
    if(release_socket<0 ||
       bind(release_socket,(const struct sockaddr *)&rendezvous,sizeof rendezvous) ||
       listen(release_socket,1))return 21;
    return w12_session();
}
