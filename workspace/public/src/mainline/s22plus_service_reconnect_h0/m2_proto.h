/* M2 (installed-service-reconnect-v1) local protocol between the RAM observer and the
 * installed-root service supervisor. Local, unauthenticated, fixed-size records on one
 * abstract AF_UNIX SOCK_SEQPACKET connection. The observer alone signs evidence. */
#ifndef S22PLUS_M2_PROTO_H
#define S22PLUS_M2_PROTO_H
#include <stddef.h>
#include <stdint.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/un.h>
#include <sys/file.h>

#define M2_SOCKET_NAME "s22plus.m2.admission.v1"

/* D6 deadlines, guest CLOCK_BOOTTIME milliseconds. Each includes its work and is absolute. */
#define M2_ADMIT_MS 165000U    /* admitted + first association + gen-1 lease + LAN listener bound */
#define M2_LAN1_MS 195000U     /* LAN-1 slot done */
#define M2_DOWN_MS 215000U     /* DOWN published */
#define M2_USB_MS 245000U      /* USB-outage slot done */
#define M2_REASSOC_MS 300000U  /* re-association verified */
#define M2_LEASE2_MS 340000U   /* gen-2 lease validated + new listener bound */
#define M2_LAN2_MS 370000U     /* LAN-2 slot done */
#define M2_STOP_MS 405000U     /* services stopped/reaped + lifecycle sealed */
#define M2_DONE_MS 410000U     /* supervisor reports its owner's wait status */
#define M2_FINAL_MS 450000U    /* final gate sample + finish */
#define M2_RETURN_MS 465000U   /* early return dispatched */

/* Per slot: host cap ends at open+12 s, guest TERM at open+13 s, KILL at +14 s, reaped by +15 s. */
#define M2_SLOT_HOST_MS 12000U
#define M2_SLOT_TERM_MS 13000U
#define M2_SLOT_KILL_MS 14000U
#define M2_SLOT_END_MS 15000U

enum m2_type { M2_HELLO = 'H', M2_ADMIT = 'A', M2_OWNER = 'O', M2_WATCH = 'W', M2_PHASE = 'P', M2_SLOT = 'S',
               M2_STOPPED = 'T', M2_DONE = 'D', M2_ACK = 'K', M2_NAK = 'X' };
enum m2_phase { M2_BASELINE_READY = 1, M2_DOWN = 2, M2_REBOUND = 3 };
enum m2_status {
    M2_OK = 0,
    M2_ADMISSION_FAILED = 1,
    M2_STATION_FAILED = 2,
    M2_LISTENER_FAILED = 3,
    M2_CARRIER_NOT_DROPPED = 4,
    M2_DECONFIG_INCOMPLETE = 5,
    M2_REASSOCIATION_TIMEOUT = 6,
    M2_LEASE_REJECTED = 7,
    M2_WORKER_DIED = 8,
    M2_RUN_EXHAUSTED = 9,
    M2_PHASE_LATE = 10,
    M2_OBSERVER_MISMATCH = 11,
    M2_STALE_ASSOCIATION = 12,
};

/* One record: a type byte and 63 little-endian u32 values (256 bytes). */
#define M2_WAIT_UNKNOWN (-2)
#define M2_NOT_STARTED (-1)
#define M2_COUNT_UNKNOWN 65535U
#define M2_WORDS 63
struct m2_msg { uint8_t type, pad[3]; uint32_t v[M2_WORDS]; };

/* ADMIT (observer -> supervisor) */
enum { A_MODULE_ERRNO, A_USB_ERRNO, A_USB_PEER, A_USB_LOCAL, A_OBSERVER_PID, A_RECOVERY_PID,
       A_BOOT0, A_BOOT1, A_BOOT2, A_BOOT3, A_ADMITTED_MS };
/* HELLO / OWNER (supervisor -> observer) */
enum { H_PID, H_VERSION };
enum { O_OWNER_PID };
/* PHASE (owner -> observer); addresses are in network byte order */
enum { P_PHASE, P_STATUS, P_ERRNO, P_GEN, P_IP, P_GW, P_MASK, P_ASSOC_EVENTS, P_CARRIER, P_DOWN_SAMPLES,
       P_BFREE, P_FFREE, P_BLOCKS, P_FILES, P_BSIZE, P_USB_LISTENING, P_LAN_LISTENING, P_OLD_IP, P_REASSOC_MS };
/* ACK (observer -> owner) */
enum { K_PUBLISHED_MS };
/* SLOT (owner -> observer) */
enum { S_INDEX, S_OPENED, S_ELIGIBLE, S_WRONG, S_WAIT, S_SURVIVORS, S_OPEN_MS, S_CLOSE_MS };
/* STOPPED (owner -> observer) */
enum { T_STATUS, T_ERRNO, T_STATION, T_SUPPLICANT, T_DHCP1, T_DHCP2, T_USB_LISTENER, T_LAN_LISTENER,
       T_SURVIVORS, T_READY_BFREE, T_READY_FFREE, T_PEAK_BFREE, T_PEAK_FFREE, T_STOP_BFREE, T_STOP_FFREE,
       T_BLOCKS, T_FILES, T_BSIZE, T_PROBE_RAN, T_PROBE_REMOUNT, T_PROBE_SYSFS, T_PROBE_REBOOT, T_PROBE_MODULE,
       T_PROBE_MKNOD, T_PROBE_KILL_OBSERVER, T_PROBE_KILL_RECOVERY, T_ORPHANS, T_ASSOC_TOTAL, T_MONITOR_ERRNO };
/* DONE (supervisor -> observer) */
enum { D_OWNER_WAIT, D_OWNER_PID };

/* Carrier observation: the sysfs value, or bit 31 plus the read errno. */
#define M2_CARRIER_ERRNO 0x80000000U

static socklen_t m2_address(struct sockaddr_un *address)
{
    static const char name[] = M2_SOCKET_NAME;
    memset(address, 0, sizeof(*address));
    address->sun_family = AF_UNIX;
    memcpy(address->sun_path + 1, name, sizeof(name) - 1);
    return offsetof(struct sockaddr_un, sun_path) + sizeof(name);
}
#endif
