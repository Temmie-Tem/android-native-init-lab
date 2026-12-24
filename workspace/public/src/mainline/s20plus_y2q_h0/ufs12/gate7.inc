// SPDX-License-Identifier: GPL-2.0-only
/* Verify final DMA memory, including reserved bytes, independently of the
 * builder. Every path (including initialization) calls this at the same DB. */
enum y7_op { Y_NOP, Y_SET, Y_POLL, Y_DEVICE, Y_UNIT, Y_TUR, Y_INQ, Y_CAP, Y_READ };
struct y7_io {
    enum y7_op op;
    u32 lu, lba, bytes;
};

static bool y7_gate(const struct y7_io *io, unsigned int tag, bool started,
                    bool published, const u8 *d, const u8 *u, u64 command, u64 data)
{
    u8 header[32] = {}, request[512] = {}, prd[16] = {};
    u32 bytes = io->bytes, lu = io->lu;

#ifdef Y9
    const unsigned int tags = 32;
#else
    const unsigned int tags = 4;
#endif
    if (tag >= tags || lu >= 4 || (!published && tag) ||
        (io->op != Y_READ && io->lba))
        return false;
    request[3] = tag;
    switch (io->op) {
    case Y_NOP:
        if (published || started || lu || bytes) return false;
        break;
    case Y_SET:
    case Y_POLL:
        if (published || lu || bytes || started != (io->op == Y_POLL))
            return false;
        request[0] = 0x16;
        request[5] = started ? 1 : 0x81;
        request[12] = started ? 5 : 6;
        request[13] = 1;
        break;
    case Y_DEVICE:
    case Y_UNIT:
        if (published || !started || bytes || (io->op == Y_DEVICE && lu))
            return false;
        request[0] = 0x16;
        request[5] = request[12] = 1;
        request[13] = io->op == Y_UNIT ? 2 : 0;
        request[14] = lu;
        request[19] = 255;
        break;
    case Y_TUR:
    case Y_INQ:
    case Y_CAP:
    case Y_READ:
        if (!started) return false;
        request[0] = 1;
        request[2] = lu;
        if (io->op == Y_TUR) {
            if (bytes) return false;
        } else if (io->op == Y_INQ) {
            if (!published || bytes != 36) return false;
            request[16] = 0x12;
            request[20] = 36;
        } else if (io->op == Y_CAP) {
            if (bytes != 32) return false;
            request[16] = 0x9e;
            request[17] = 0x10;
            request[29] = 32;
        } else {
            if (!bytes || bytes > 131072 || (bytes & 4095) ||
                (u64)io->lba + (bytes >> 12) > blocks[lu] ||
#ifdef Y8_PROBE
                /* Before sd, only the four primary GPT blocks and eight
                 * aligned 128 KiB chunks of the fixed comparison range. */
                (!published && (lu || !((bytes == 4096 && io->lba < 4) ||
                    (bytes == 131072 && io->lba >= 64 && io->lba < 320 &&
                     !(io->lba & 31))))))
#else
                (!published && (lu || io->lba != 1 || bytes != 4096)))
#endif
                return false;
            request[16] = 0x28;
            put_unaligned_be32(io->lba, request+18);
            request[24] = bytes >> 12;
        }
        if (bytes) {
            request[1] = 0x40;
            put_unaligned_be32(bytes, request+12);
        }
        break;
    default:
        return false;
    }
    header[3] = bytes ? 0x14 : 0x10;
#ifdef Y8_PROBE
    if (published) header[3] |= 1;
#endif
    header[8] = 15;
    put_unaligned_le64(command,header+16);
    header[24] = header[26] = 128;
    if (bytes) {
        header[28] = header[31] = 1;
        put_unaligned_le64(data,prd);
        put_unaligned_le32(bytes-1,prd+12);
    }
    return !memcmp(d,header,sizeof(header)) && !memcmp(u,request,sizeof(request)) &&
        !memchr_inv(u+512,0xff,512) && !memcmp(u+1024,prd,sizeof(prd));
}
