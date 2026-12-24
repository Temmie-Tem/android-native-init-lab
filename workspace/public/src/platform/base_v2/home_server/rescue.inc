/* A station-key login can inspect a verified snapshot even while a fresh
 * generation is staged. No mount, fd or write on A survives this pass.
 * Keep the snapshot outside the disk namespace and operator view. */
static int s7_rescue(int parent)
{
    int scan=slot_file(parent,".",O_RDONLY|O_DIRECTORY);
    DIR *d=scan<0?NULL:fdopendir(scan);
    if (!d) return problem("generation_scan",errno,0);
    int found=0;
    errno=0;
    for (struct dirent *e;(e=readdir(d));)
        if (!strncmp(e->d_name,".s7-",4) || !strcmp(e->d_name,".C.staging") ||
            !strcmp(e->d_name,"C")) {found=1;break;}
    int err=errno;
    if (closedir(d) || err) return problem("generation_list",err?err:errno,0);
    if (!found) return 0;
    /* Construct privately. Never make a writable/set-id copy visible to
     * the RAM login. No C service has begun and no guest path is reused. */
    int ram=open("/debian/slot",O_RDONLY|O_CLOEXEC|O_DIRECTORY|O_NOFOLLOW);
    if (ram<0 || mkdirat(ram,".rescue",0700)) return problem("rescue_stage",errno,0);
    int tmp=slot_file(ram,".rescue",O_RDONLY|O_DIRECTORY);
    if (tmp<0 || fill_slot(tmp,"A")) return problem("rescue_copy",errno,0);
    int a=slot_file(tmp,"A",O_RDONLY|O_DIRECTORY);
    if (a<0 || compare_slot(a)) return problem("rescue_hash",errno,0);
    for (unsigned i=NITEMS;i--;) {
        const struct item *e=&inventory[i];
        if (!(i%64) && !s7_admit()) return problem("rescue_stop",1,0);
        if (e->type=='2') continue;
        if (fchownat(a,e->name,0,0,AT_SYMLINK_NOFOLLOW) ||
            fchmodat(a,e->name,e->mode&0555,0))
            return problem("rescue_mode",errno,0);
    }
    if (close(a) || renameat2(tmp,"A",ram,"A",RENAME_NOREPLACE) ||
        close(tmp) || close(ram)) return problem("rescue_publish",errno,0);
    progress_mark("verified-A");
    return 0;
}
