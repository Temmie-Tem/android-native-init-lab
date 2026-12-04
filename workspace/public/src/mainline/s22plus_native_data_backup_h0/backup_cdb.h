/* Only the protective MBR/GPT regions and the selected partition on LU0.
 * Check whole intervals. A crossing or a zero-length request is refused. */
static inline int backup_media_read(const unsigned char *c, unsigned n, unsigned lun)
{
    unsigned long long first=0, blocks=0;
    if (lun != 0 || !n) return 0;
    if (c[0]==8 && n==6) {
        first=((c[1]&31U)<<16)|(c[2]<<8)|c[3];
        blocks=c[4] ? c[4] : 256U;
    } else if (c[0]==0x28 && n==10) {
        for (unsigned i=2;i<6;i++) first=(first<<8)|c[i];
        blocks=(c[7]<<8)|c[8];
    } else if (c[0]==0x88 && n==16) {
        for (unsigned i=2;i<10;i++) first=(first<<8)|c[i];
        for (unsigned i=10;i<14;i++) blocks=(blocks<<8)|c[i];
    } else return 0;
    if (!blocks) return 0;
    return (first<6 && blocks<=6-first) ||
           (first>=12115456 && first<62305024 && blocks<=62305024-first) ||
           (first>=62305271 && first<62305280 && blocks<=62305280-first);
}
