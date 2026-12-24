/* The kernel counts transactions at the doorbell. These softer marks
 * leave separate margins for dpkg and for service shutdown + unmount. */
enum s7_limit { S7_OPEN, S7_NO_APT, S7_CLOSE };
static enum s7_limit s7_limit(unsigned blocks,unsigned flushes)
{
    if (blocks>=SLOT_BLOCK_LIMIT-S7_CLOSE_BLOCKS ||
        flushes>=SLOT_FLUSH_LIMIT-RESERVE_FLUSHES) return S7_CLOSE;
    if (blocks>=SLOT_BLOCK_LIMIT-2*S7_CLOSE_BLOCKS ||
        flushes>=SLOT_FLUSH_LIMIT-2*RESERVE_FLUSHES) return S7_NO_APT;
    return S7_OPEN;
}
static unsigned s7_blocks,s7_flushes;
static int s7_usage(char *buf,size_t len)
{
    return snprintf(buf,len,"storage_4k used=%u remaining=%u flushes_used=%u flushes_remaining=%u\n",
        s7_blocks,s7_blocks<SLOT_BLOCK_LIMIT?SLOT_BLOCK_LIMIT-s7_blocks:0,
        s7_flushes,s7_flushes<SLOT_FLUSH_LIMIT?SLOT_FLUSH_LIMIT-s7_flushes:0);
}
