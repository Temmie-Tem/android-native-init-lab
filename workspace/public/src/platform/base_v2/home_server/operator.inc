/* Only the independent RAM return owner calls this. The RAM key service
 * publishes the root-only marker after checking the per-request MAC.
 * This path must never consult ext4, UTC, peer status or the guest. */
#define S7_END_MS 10000U
static int s7_operator_due(uint64_t now)
{
    static uint64_t deadline;
    if (!deadline) {
        if (access("/debian/slot/stop",F_OK) && errno==ENOENT) return 0;
        int idle=0;
        life->slot_stop=1;
        atomic_compare_exchange_strong(&life->slot_state,&idle,3);
        deadline=now+S7_END_MS;
        acm_note("operator-drain-ms",S7_END_MS);
    }
    if (life->slot_state==1 && now<deadline) return 0;
    life->stopped=1;
    return 1;
}
