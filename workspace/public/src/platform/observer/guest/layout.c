/* Keep the fixed read-only ARM64 TCP_INFO projection honest. */
#include <stddef.h>
#include <linux/tcp.h>
#define FIELD(k,n) _Static_assert(offsetof(struct tcp_info,tcpi_##k)==n, #k)
FIELD(state,0);
FIELD(probes,3);
FIELD(rto,8);
FIELD(unacked,24);
FIELD(total_retrans,100);
FIELD(bytes_acked,120);
FIELD(notsent_bytes,144);
