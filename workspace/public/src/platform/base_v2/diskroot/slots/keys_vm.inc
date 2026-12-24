/* Model the root-only RAM endpoint using a disposable local public key.
 * The authenticated PC protocol is separately tested with the real parser. */
static void vm_keys(void)
{
    for(int i=0;i<200 && access(S6_RAM "operators",F_OK);i++)usleep(20000);
    int pub=open("/test.pub",O_RDONLY);
    char frame[2048]={'K'};
    ssize_t n=read(pub,frame+1,sizeof frame-1);
    assert(n>0 && n<sizeof frame-1 && !close(pub));
    int add=!access("/home-test",F_OK),remove=!access("/remove-test",F_OK);
    struct stat st;
    assert(!stat(S6_RAM "operators",&st) && st.st_size==(remove?n:0));
    if(remove){
        char raw[2048];
        assert(!fixed_bytes(S6_RAM "operators",(unsigned char*)raw,n) && !memcmp(raw,frame+1,n));
    }
    if(add || remove){
        struct sockaddr_un a={.sun_family=AF_UNIX,.sun_path=S6_CTL};
        int fd=socket(AF_UNIX,SOCK_SEQPACKET,0);
        assert(fd>=0 && !connect(fd,(void*)&a,sizeof a));
        ssize_t size=add?n+1:1;
        char ack;
        assert(send(fd,frame,size,MSG_NOSIGNAL)==size && recv(fd,&ack,1,0)==1 && ack=='K' && !close(fd));
        assert(!stat(S6_RAM "operators",&st) && st.st_size==(add?n:0));
    }
    dprintf(2,"VM OPERATOR %s PASS\n",add?"add":remove?"restored-remove":"empty");
}
