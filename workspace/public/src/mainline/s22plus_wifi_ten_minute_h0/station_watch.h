/* Read-only route notifications for the single admitted station. No request
 * datagrams are sent. Subscribe before station startup; never resubscribe. */
#ifndef S22PLUS_STATION_WATCH_H
#define S22PLUS_STATION_WATCH_H

#include <arpa/inet.h>
#include <errno.h>
#include <fcntl.h>
#include <linux/if_link.h>
#include <linux/netlink.h>
#include <linux/rtnetlink.h>
#include <net/if.h>
#include <stdint.h>
#include <string.h>
#include <sys/socket.h>
#include <unistd.h>

enum wifi_event {
    WIFI_ARMED = 1, WIFI_ASSOCIATED, WIFI_BOUND, WIFI_RENEWED, WIFI_SEALED,
    WIFI_DISCONNECTED, WIFI_LINK_LOST, WIFI_ADDRESS_LOST, WIFI_ROUTE_LOST,
    WIFI_MONITOR_LOST, WIFI_LEASE_CHANGED, WIFI_OVERFLOW, WIFI_MLME_CONNECTED
};
enum { WIFI_EVENTS_MAX = 128 };

struct wifi_entry { uint32_t ms, kind; };
struct wifi_watch {
    int fd;
    unsigned ifindex;
    uint32_t address, mask, peer;  /* network byte order */
    unsigned associated, bound, sealed, failed, count;
    struct wifi_entry events[WIFI_EVENTS_MAX];
};

static int wifi_note(struct wifi_watch *w, enum wifi_event kind, uint32_t ms)
{
    if (w->failed) return -1;
    if (w->sealed) return -1;
    if (w->count == WIFI_EVENTS_MAX-1) kind = WIFI_OVERFLOW;
    if ((w->count && ms < w->events[w->count-1].ms) ||
        (!w->count && kind != WIFI_ARMED)) kind = WIFI_MONITOR_LOST;
    switch (kind) {
    case WIFI_ARMED: if (w->count) kind = WIFI_MONITOR_LOST; break;
    case WIFI_ASSOCIATED:
        if (w->associated) kind = WIFI_DISCONNECTED;
        else w->associated = 1;
        break;
    case WIFI_BOUND:
        if (!w->associated || w->bound) kind = WIFI_LEASE_CHANGED;
        else w->bound = 1;
        break;
    case WIFI_RENEWED: case WIFI_SEALED:
        if (!w->bound) kind = WIFI_MONITOR_LOST;
        break;
    default: break;
    }
    w->events[w->count++] = (struct wifi_entry){ms,kind};
    if (kind >= WIFI_DISCONNECTED && kind != WIFI_MLME_CONNECTED) w->failed = kind;
    if (kind == WIFI_SEALED) w->sealed = 1;
    return w->failed ? -1 : 0;
}

static int wifi_open_watch(struct wifi_watch *w, unsigned ifindex, uint32_t peer, uint32_t ms)
{
    memset(w, 0, sizeof(*w));
    w->fd = -1;
    if (!ifindex || !peer) return EINVAL;
    int fd = socket(AF_NETLINK, SOCK_RAW|SOCK_NONBLOCK|SOCK_CLOEXEC, NETLINK_ROUTE);
    if (fd < 0) return errno;
    struct sockaddr_nl a = {.nl_family=AF_NETLINK,
        .nl_groups=RTMGRP_LINK|RTMGRP_IPV4_IFADDR|RTMGRP_IPV4_ROUTE};
    if (bind(fd, (struct sockaddr *)&a, sizeof(a))) {
        int error=errno; close(fd); return error;
    }
    w->fd=fd; w->ifindex=ifindex; w->peer=peer;
    wifi_note(w, WIFI_ARMED, ms);
    return 0;
}

struct wifi_attributes {
    uint32_t address, local, dst, table, oif;
    unsigned seen, multipath, gateway;
    int carrier;
};

static int wifi_attributes(struct rtattr *a, int bytes, int family, struct wifi_attributes *out)
{
    memset(out,0,sizeof(*out));
    out->carrier=-1;
    for (; RTA_OK(a,bytes); a=RTA_NEXT(a,bytes)) {
        uint32_t *value=NULL;
        unsigned field=0;
        if (family==RTM_NEWLINK && a->rta_type==IFLA_CARRIER) {
            if (RTA_PAYLOAD(a)!=1 || out->carrier>=0) return EPROTO;
            out->carrier=*(const unsigned char *)RTA_DATA(a);
            if (out->carrier>1) return EPROTO;
        } else if (family==RTM_NEWADDR) {
            if (a->rta_type==IFA_LOCAL) { value=&out->local; field=1; }
            if (a->rta_type==IFA_ADDRESS) { value=&out->address; field=2; }
        } else if (family==RTM_NEWROUTE) {
            switch (a->rta_type) {
            case RTA_DST: value=&out->dst;field=1;break;
            case RTA_TABLE:value=&out->table;field=2;break;
            case RTA_OIF:value=&out->oif;field=4;break;
            case RTA_MULTIPATH:out->multipath=1;break;
            case RTA_GATEWAY:case RTA_VIA:case RTA_NH_ID:out->gateway=1;break;
            }
        }
        if (value) {
            if (RTA_PAYLOAD(a)!=sizeof(*value) || (out->seen&field)) return EPROTO;
            memcpy(value,RTA_DATA(a),sizeof(*value));out->seen|=field;
        }
    }
    return bytes==0 ? 0 : EPROTO;
}

static enum wifi_event wifi_message(const struct wifi_watch *w, struct nlmsghdr *h)
{
    struct wifi_attributes a;
    if (h->nlmsg_type==NLMSG_OVERRUN || h->nlmsg_type==NLMSG_ERROR) return WIFI_MONITOR_LOST;
    if (h->nlmsg_type==RTM_NEWLINK || h->nlmsg_type==RTM_DELLINK) {
        if (h->nlmsg_len<NLMSG_LENGTH(sizeof(struct ifinfomsg))) return WIFI_MONITOR_LOST;
        struct ifinfomsg *i=NLMSG_DATA(h);
        if ((unsigned)i->ifi_index!=w->ifindex) return 0;
        if (wifi_attributes(IFLA_RTA(i),IFLA_PAYLOAD(h),RTM_NEWLINK,&a)) return WIFI_MONITOR_LOST;
        if (h->nlmsg_type==RTM_DELLINK || (w->bound &&
            (!(i->ifi_flags&IFF_UP) || !(i->ifi_flags&(1U<<16)) || a.carrier==0))) return WIFI_LINK_LOST;
    } else if (h->nlmsg_type==RTM_DELADDR || h->nlmsg_type==RTM_NEWADDR) {
        if (h->nlmsg_len<NLMSG_LENGTH(sizeof(struct ifaddrmsg))) return WIFI_MONITOR_LOST;
        struct ifaddrmsg *i=NLMSG_DATA(h);
        if (i->ifa_family!=AF_INET || i->ifa_index!=w->ifindex || !w->bound) return 0;
        if (wifi_attributes(IFA_RTA(i),IFA_PAYLOAD(h),RTM_NEWADDR,&a) || !(a.seen&3)) return WIFI_MONITOR_LOST;
        uint32_t local=(a.seen&1)?a.local:a.address;
        if (h->nlmsg_type==RTM_DELADDR && local==w->address) return WIFI_ADDRESS_LOST;
        if (h->nlmsg_type==RTM_NEWADDR && (local!=w->address ||
            i->ifa_prefixlen!=__builtin_popcount(w->mask))) return WIFI_LEASE_CHANGED;
    } else if (h->nlmsg_type==RTM_DELROUTE || h->nlmsg_type==RTM_NEWROUTE) {
        if (h->nlmsg_len<NLMSG_LENGTH(sizeof(struct rtmsg))) return WIFI_MONITOR_LOST;
        struct rtmsg *m=NLMSG_DATA(h);
        if (m->rtm_family!=AF_INET || !w->bound) return 0;
        if (wifi_attributes(RTM_RTA(m),RTM_PAYLOAD(h),RTM_NEWROUTE,&a) || m->rtm_dst_len>32) return WIFI_MONITOR_LOST;
        uint32_t table=(a.seen&2)?a.table:m->rtm_table;
        if (table!=RT_TABLE_MAIN || m->rtm_dst_len<__builtin_popcount(w->mask)) return 0;
        uint32_t mask=m->rtm_dst_len?htonl(UINT32_MAX<<(32-m->rtm_dst_len)):0;
        if (!(a.seen&1) || ((w->peer^a.dst)&mask)) return 0;
        if (h->nlmsg_type==RTM_DELROUTE && m->rtm_dst_len==__builtin_popcount(w->mask) &&
            (!a.oif || a.oif==w->ifindex)) return WIFI_ROUTE_LOST;
        if (h->nlmsg_type==RTM_NEWROUTE && (m->rtm_type!=RTN_UNICAST || a.multipath ||
            a.gateway || a.oif!=w->ifindex || m->rtm_scope!=RT_SCOPE_LINK)) return WIFI_ROUTE_LOST;
    }
    return 0;
}

static int wifi_drain(struct wifi_watch *w, uint32_t ms)
{
    if (w->failed || w->sealed) return -1;
    for (unsigned n=0;n<128;n++) {
        union { struct nlmsghdr align; unsigned char bytes[16384]; } b;
        struct sockaddr_nl sender={0};
        struct iovec io={b.bytes,sizeof(b.bytes)};
        struct msghdr msg={.msg_name=&sender,.msg_namelen=sizeof(sender),.msg_iov=&io,.msg_iovlen=1};
        ssize_t count=recvmsg(w->fd,&msg,MSG_DONTWAIT);
        if (count<0 && (errno==EAGAIN || errno==EWOULDBLOCK)) return 0;
        if (count<0 && errno==EINTR) continue;
        if (count<=0 || msg.msg_flags&(MSG_TRUNC|MSG_CTRUNC) || msg.msg_namelen!=sizeof(sender) ||
            sender.nl_family!=AF_NETLINK || sender.nl_pid!=0) return wifi_note(w,WIFI_MONITOR_LOST,ms);
        int left=(int)count;
        for (struct nlmsghdr *h=&b.align;NLMSG_OK(h,left);h=NLMSG_NEXT(h,left)) {
            enum wifi_event stop=wifi_message(w,h);
            if (stop) return wifi_note(w,stop,ms);
        }
        if (left) return wifi_note(w,WIFI_MONITOR_LOST,ms);
    }
    return wifi_note(w,WIFI_OVERFLOW,ms);
}
#endif
