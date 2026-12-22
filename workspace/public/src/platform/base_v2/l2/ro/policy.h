/* Applied in addition to the retained UFS gate. No data-out direction,
 * SYNCHRONIZE CACHE, START STOP, passthrough or unclassified operation. */
#include "backup_cdb.h"
static inline int ro_scsi(const unsigned char *c, unsigned n, unsigned lun,
                          int from_disk, int no_data, unsigned bytes)
{
    if (!n) return 0;
    if (c[0] == 0) return n == 6 && no_data && !bytes;
    if (!from_disk || !bytes) return 0;
    switch (c[0]) {
    case 0x03: case 0x12: case 0x1a: return n == 6;
    case 0x25: case 0x5a: return n == 10;
    case 0xa0: return n == 12;
    case 0x9e: return n == 16 && c[1] == 0x10;
    default: break;
    }
    if (!backup_media_read(c, n, lun)) return 0;
    unsigned long long count = n == 6 ? (c[4] ? c[4] : 256) :
        n == 10 ? (c[7]*256u+c[8]) :
        (c[10]*16777216u+c[11]*65536u+c[12]*256u+c[13]);
    return count*4096 == bytes;
}

/* Standard Query READs plus volatile fDeviceInit, never a payload. */
static inline int ro_query(const unsigned char *q)
{
    if (q[10] || q[11]) return 0;
    if (q[0] == 0) return q[5] == 0;
    if (q[0] != 0x16) return 0;
    if (q[5] == 0x01) return q[12] == 1 || q[12] == 3 || q[12] == 5;
    return q[5] == 0x81 && q[12] == 6 && q[13] == 1 && !q[14] && !q[15];
}
