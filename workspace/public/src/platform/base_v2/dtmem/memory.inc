/* One pre-drop snapshot in the wire child. Only kernel accounting and OF
 * property bytes. No physical address is dereferenced or used as an offset. */
static char dt_snapshot[128*1024];
static size_t dt_length;

static void dt_file(FILE *out, const char *path)
{
    char data[65536];
    size_t n;
    int e=read_small(path,data,sizeof data,&n);
    fprintf(out,"[%s] errno=%d\n",path,e);
    if (!e) fwrite(data,1,n,out);
}

static void dt_children(FILE *out, const char *base, int remote)
{
    DIR *dir=opendir(base);
    fprintf(out,"[%s] errno=%d\n",base,dir ? 0 : errno);
    if (!dir) return;
    for (unsigned i=0;;) {
        errno=0;
        struct dirent *entry=readdir(dir);
        if (!entry) {
            if (errno) fprintf(out,"readdir errno=%d\n",errno);
            break;
        }
        if (entry->d_name[0]=='.' || (!remote && entry->d_type!=DT_DIR)) continue;
        if (++i>128) { fputs("truncated\n",out); break; }
        char path[384];
        if (remote) {
            snprintf(path,sizeof path,"%s/%s/name",base,entry->d_name);
            dt_file(out,path);
            snprintf(path,sizeof path,"%s/%s/state",base,entry->d_name);
            dt_file(out,path);
            continue;
        }
        fprintf(out,"%s",entry->d_name);
        const char *fields[]={"reg","no-map","reusable","status","size"};
        for (unsigned j=0;j<sizeof fields/sizeof *fields;j++) {
            unsigned char prop[128];
            size_t n;
            snprintf(path,sizeof path,"%s/%s/%s",base,entry->d_name,fields[j]);
            int e=read_small(path,prop,sizeof prop,&n);
            if (e==ENOENT) continue;
            fprintf(out," %s=",fields[j]);
            if (e) fprintf(out,"errno:%d",e);
            else if (!n) fputs("present",out);
            else for (size_t k=0;k<n;k++) fprintf(out,"%02x",prop[k]);
        }
        fputc('\n',out);
    }
    closedir(dir);
}

static void dt_collect(void)
{
    FILE *out=fmemopen(dt_snapshot,sizeof dt_snapshot,"w");
    if (!out) return;
    fprintf(out,"DTMEM1 boot_ms=%llu\n",(unsigned long long)now_ms());
    dt_file(out,"/proc/meminfo");
    dt_file(out,"/proc/iomem");
    dt_children(out,"/sys/firmware/devicetree/base/reserved-memory",0);
    dt_children(out,"/sys/class/remoteproc",1);
    dt_file(out,"/sys/kernel/debug/memblock/memory");
    dt_file(out,"/sys/kernel/debug/memblock/reserved");
    fputs("END DTMEM1\n",out);
    long n=ftell(out);
    int ok=!ferror(out) && n>0 && (size_t)n<sizeof dt_snapshot;
    if (!fclose(out) && ok) dt_length=n;
}
