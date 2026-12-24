/* The old validation still applies on every clean mount and on release.
 * For a pending journal only, check the original CRC BEFORE validating
 * the two transient fields separately from the invariant geometry. */
static int s7_replay;
static int s7_super(const uint8_t *s,size_t n,const uint8_t *uuid,uint64_t blocks)
{
    if (n!=1024 || fs1_u32(s+0x60)!=(FS1_INCOMPAT|4))
        return fs1_superblock(s,n,uuid,blocks);
    if (fs1_u32(s+0x3fc)!=fs1_crc32c(s,0x3fc)) return 0;
    unsigned orphan=fs1_u32(s+0xe8);
    if (orphan && (orphan<fs1_u32(s+0x54) || orphan>fs1_u32(s))) return 0;
    uint8_t stable[1024];
    memcpy(stable,s,sizeof stable);
    stable[0x60]&=~4;
    memset(stable+0xe8,0,4);
    uint32_t check=htole32(fs1_crc32c(stable,0x3fc));
    memcpy(stable+0x3fc,&check,4);
    return fs1_superblock(stable,n,uuid,blocks);
}
static int s7_before(int fd,struct l2_plan *p)
{
    const uint8_t *s=p->first+1024;
    if (!(fs1_u32(s+0x60)&4)) return l2_clean(fd,p,1);
    _Alignas(FS1_BLOCK) uint8_t j[FS1_BLOCK];
    if (fs1_u32(s+0x100)!=12 || memcmp(s+0x200,(uint8_t[64]){0},64) ||
        fs1_u32(s+40)<8 || !l2_journal(fd,p,j)) return 0;
    uint32_t start=be32toh(fs1_u32(j+28)),max=be32toh(fs1_u32(j+16)),first=be32toh(fs1_u32(j+20));
    if (fs1_u32(j)!=htobe32(0xc03b3998) || fs1_u32(j+4)!=htobe32(4) ||
        fs1_u32(j+12)!=htobe32(FS1_BLOCK) || fs1_u32(j+32) ||
        memcmp(j+48,p->uuid,16) || !first || first>=max ||
        (start && (start<first || start>=max))) return 0;
    s7_replay=1;
    return 1;
}
