/* All times on this interface are CLOCK_BOOTTIME milliseconds. Only the
 * pinned UFS owner may arm or renew. Revocation is strictly subtractive. */
struct s7_term { unsigned long long issued, until, hard; int revoked; };
static int s7_term_set(struct s7_term *t, unsigned long long now, unsigned long long issued,
                       unsigned long long until, unsigned int blocks, unsigned int flushes)
{
    if (t->revoked || issued<=t->issued || issued>now || now-issued>S7_FRESH_MS ||
        until<=now || until-issued>S7_LEASE_MS ||
        blocks!=S7_BLOCKS || flushes!=S7_FLUSHES) return 0;
    if (t->until && (now>=t->until || until<=t->until)) return 0;
    if (!t->hard) t->hard=issued+S7_STAY_MS;
    if (now>=t->hard) return 0;
    t->issued=issued;
    t->until=until<t->hard?until:t->hard;
    return 1;
}
