// SPDX-License-Identifier: GPL-2.0-only
/* One parser for every SCSI COMMAND response (U6b, U7). No notification and
 * no sense value drives any feature, power or storage action. Only the
 * fields below are kept. Never dump returned blocks or region numbers.
 *
 * Accepted as success: GOOD with no data segment, with a zero sense length,
 * with well-formed current fixed or descriptor sense whose key is NO SENSE or
 * RECOVERED ERROR, or with a well-formed vendor HPB notification (the
 * Samsung/IYC2 "ufshpb_rsp_field": 20-byte data segment, 18 sense bytes,
 * code 0x80, length 0x10, type 1, at most two active and two inactive
 * counts, not both zero). The device-information byte (EVENT_ALERT and any
 * reserved bit) is logged by the caller and never refused.
 * Retry once: CHECK CONDITION with a unit attention (key 6, ASC 29h, 2Ah or
 * 3Fh), nothing transferred. Device-reported failure (-EIO, the only item
 * failure the inventory may skip): any other key or status with a well-formed
 * reply. Everything malformed is -EPROTO. */
struct reply_info {
    u8 code, key, asc, ascq, hpb;
};

#define NO_SENSE_FIELDS { .code=0xff, .key=0xff, .asc=0xff, .ascq=0xff }

static bool hpb_note(const u8 *s, unsigned int len)
{
    /* Byte 3 is reserved on older and a LU hint on newer devices: ignored. */
    return len == 18 && s[0] == 0x80 && s[1] == 0x10 && s[2] == 1 &&
           s[4] <= 2 && s[5] <= 2 && (s[4] | s[5]);
}

static int scsi_reply(const u8 *r, u32 expected, struct reply_info *info)
{
    const u8 *s = r+34;
    unsigned int n = get_unaligned_be16(r+10), len = 0;
    u32 residual = get_unaligned_be32(r+12);

    *info = (struct reply_info)NO_SENSE_FIELDS;
    if (n > 2 && n <= 255) info->code = s[0];
    if (r[0] != 0x21 || r[8] || r[6] > 1 || (r[1] & ~0x20) ||
        residual > expected || (!!residual != !!(r[1] & 0x20)))
        return -EPROTO;
    if (n == 1 || n > 20) return -EPROTO;
    if (n) {
        len = get_unaligned_be16(r+32);
        if (len + 2 != n) return -EPROTO;
    }
    if (len) {
        if (s[0] == 0x80) {
            /* Not a SPC response code (code 0 with VALID). Only on GOOD. */
            if (!hpb_note(s,len) || r[6] || r[7] || residual)
                return -EPROTO;
            info->hpb = 1;
            return 0;
        }
        /* Fixed or descriptor sense. The additional length must account
         * for every byte. Deferred sense (71h, 73h) reports a failure of an
         * earlier command: parsed for the log, never accepted. */
        if (len < 8 || len > 18 || len != 8u + s[7]) return -EPROTO;
        if ((s[0] & 0x7e) == 0x70) {
            if (s[7] < 6 || s[2] & 0x10) return -EPROTO;
            info->key = s[2] & 15;
            info->asc = s[12];
            info->ascq = s[13];
        } else if (s[0] == 0x72 || s[0] == 0x73) {
            if (s[1] & 0xf0 || s[4] || s[5] || s[6]) return -EPROTO;
            for (unsigned int i = 8; i < len; ) {
                if (len-i < 2 || (unsigned int)s[i+1] + 2 > len-i) return -EPROTO;
                i += 2 + s[i+1];
            }
            info->key = s[1];
            info->asc = s[2];
            info->ascq = s[3];
        } else {
            return -EPROTO;
        }
        if (s[0] == 0x71 || s[0] == 0xf1 || s[0] == 0x73) return -EIO;
    }
    switch (r[7]) {
    case 0:
        /* Target failure with GOOD, or a short read, contradicts itself. */
        if (r[6] || residual) return -EPROTO;
        return info->key != 0xff && info->key > 1 ? -EIO : 0;
    case 2:
        if (info->key == 0xff) return -EPROTO;
        if (info->key == 6 &&
            (info->asc == 0x29 || info->asc == 0x2a || info->asc == 0x3f) &&
            (!residual || residual == expected))
            return -EAGAIN;
        return -EIO;
    case 0x08: case 0x18: case 0x28: case 0x30: case 0x40:
        return -EIO;
    default:
        return -EPROTO;
    }
}
