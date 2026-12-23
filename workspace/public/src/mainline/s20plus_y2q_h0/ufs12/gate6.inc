// SPDX-License-Identifier: GPL-2.0-only
/* The only submission policy. Match the final DMA bytes, independently of
 * the builder. No external LUN, CDB, address or length input. */
enum step { NOP, SET_INIT, GET_INIT, DESC, TUR, CAP, GPT };

static bool permit(enum step step, u8 lu, u32 arg, bool cold, bool init_sent)
{
    u8 *u = x.slot.command;
    u8 cmd[512] = {}, desc[32] = {}, prd[16] = {};
    u32 bytes = 0;

    if (lu > 3 || (cold && lu))
        return false;
    switch (step) {
    case NOP:
        if (lu || arg) return false;
        break;
    case SET_INIT:
    case GET_INIT:
        if (lu || arg || (step == SET_INIT) == init_sent) return false;
        cmd[0] = 0x16;
        cmd[5] = step == SET_INIT ? 0x81 : 1;
        cmd[12] = step == SET_INIT ? 6 : 5;
        cmd[13] = 1;
        break;
    case DESC:
        if (cold || (arg != 2 && (lu || (arg != 0 && arg != 7 && arg != 9))))
            return false;
        cmd[0] = 0x16;
        cmd[5] = cmd[12] = 1;
        cmd[13] = arg;
        cmd[14] = lu;
        cmd[19] = 255;
        break;
    case TUR:
    case CAP:
    case GPT:
        cmd[0] = 1;
        cmd[2] = lu;
        if (step == GPT) {
            if (lu || (arg > 3 && (cold || (arg != 62458847 &&
                         arg != 62458848 && arg != 62458879))))
                return false;
            cmd[16] = 0x28;
            put_unaligned_be32(arg, cmd+18);
            cmd[24] = 1;
            bytes = 4096;
        } else if (arg) {
            return false;
        } else if (step == CAP) {
            cmd[16] = 0x9e;
            cmd[17] = 0x10;
            cmd[29] = 32;
            bytes = 32;
        } /* TUR is exactly sixteen zero CDB bytes. */
        if (bytes) {
            cmd[1] = 0x40;
            put_unaligned_be32(bytes, cmd+12);
        }
        break;
    default:
        return false;
    }
    desc[3] = bytes ? 0x14 : 0x10;
    desc[8] = 15;
    put_unaligned_le64(x.slot.command_dma, desc+16);
    desc[24] = desc[26] = 128;
    if (bytes) {
        desc[28] = desc[31] = 1;
        put_unaligned_le64(bus, prd);
        put_unaligned_le32(bytes-1, prd+12);
    }
    return !memcmp(x.slot.list, desc, sizeof(desc)) &&
           !memcmp(u, cmd, sizeof(cmd)) && !memcmp(u+1024, prd, sizeof(prd)) &&
           !memchr_inv(u+512, 0xff, 512);
}
