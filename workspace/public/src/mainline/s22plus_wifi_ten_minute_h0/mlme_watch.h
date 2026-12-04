#ifndef S22PLUS_MLME_WATCH_H
#define S22PLUS_MLME_WATCH_H
#include <linux/genetlink.h>
#include <poll.h>
#include <linux/nl80211.h>
#include "station_watch.h"

/* The supplicant control monitor has no loss counter. Also subscribe directly
 * to cfg80211's MLME multicast group, retaining netlink overrun indications. */
struct mlme_watch {int fd;uint16_t family;uint32_t group;unsigned connects;};
static struct mlme_watch lw_mlme={.fd=-1};
struct nlattrs {const unsigned char *p;size_t left;};
static int mlme_next(struct nlattrs *cursor,unsigned *type,struct nlattrs *value){
    if(!cursor->left)return 0;
    if(cursor->left<sizeof(struct nlattr))return -1;
    struct nlattr h;memcpy(&h,cursor->p,sizeof(h));
    if(h.nla_len<sizeof(h) || (size_t)NLA_ALIGN(h.nla_len)>cursor->left)return -1;
    *type=h.nla_type & NLA_TYPE_MASK;value->p=cursor->p+sizeof(h);value->left=h.nla_len-sizeof(h);
    cursor->p+=NLA_ALIGN(h.nla_len);cursor->left-=NLA_ALIGN(h.nla_len);return 1;
}
static int mlme_group(struct nlattrs groups,uint32_t *group){
    struct nlattrs entry,val;unsigned tag;int more;
    while((more=mlme_next(&groups,&tag,&entry))>0){
        unsigned id=0,match=0;
        while((more=mlme_next(&entry,&tag,&val))>0){
            if(tag==CTRL_ATTR_MCAST_GRP_NAME)match=val.left==sizeof("mlme")&&!memcmp(val.p,"mlme",sizeof("mlme"));
            if(tag==CTRL_ATTR_MCAST_GRP_ID){if(val.left!=4)return EPROTO;memcpy(&id,val.p,4);}
        }
        if(more<0)return EPROTO;
        if(match){if(!id||*group)return EPROTO;*group=id;}
    }
    return more<0?EPROTO:0;
}
static int mlme_open(void){
    int fd=socket(AF_NETLINK,SOCK_RAW|SOCK_NONBLOCK|SOCK_CLOEXEC,NETLINK_GENERIC);
    if(fd<0)return errno;
    int err=EPROTO;
    struct sockaddr_nl peer={.nl_family=AF_NETLINK};
    struct {struct nlmsghdr h;struct genlmsghdr g;struct nlattr a;char name[NLA_ALIGN(sizeof("nl80211"))];} query={
        .h={.nlmsg_type=GENL_ID_CTRL,.nlmsg_flags=NLM_F_REQUEST,.nlmsg_seq=1},.g={.cmd=CTRL_CMD_GETFAMILY,.version=1},
        .a={.nla_type=CTRL_ATTR_FAMILY_NAME,.nla_len=NLA_HDRLEN+sizeof("nl80211")},.name="nl80211"};
    query.h.nlmsg_len=NLMSG_LENGTH(GENL_HDRLEN+NLA_ALIGN(query.a.nla_len));
    if(bind(fd,(void *)&peer,sizeof(peer)) || sendto(fd,&query,query.h.nlmsg_len,0,(void *)&peer,sizeof(peer))!=(ssize_t)query.h.nlmsg_len){err=errno;goto fail;}
    struct pollfd p={fd,POLLIN,0};
    if(poll(&p,1,500)!=1){err=ETIMEDOUT;goto fail;}
    union {struct nlmsghdr h;char b[32768];} buf;
    socklen_t addrlen=sizeof(peer);
    ssize_t n=recvfrom(fd,buf.b,sizeof(buf),MSG_TRUNC,(void *)&peer,&addrlen);
    if(n<(ssize_t)NLMSG_LENGTH(GENL_HDRLEN)||n>(ssize_t)sizeof(buf)||addrlen!=sizeof(peer)||peer.nl_pid||
       buf.h.nlmsg_type!=GENL_ID_CTRL||buf.h.nlmsg_seq!=1||buf.h.nlmsg_len!=(unsigned)n)goto fail;
    struct genlmsghdr *g=NLMSG_DATA(&buf.h);
    if(g->cmd!=CTRL_CMD_NEWFAMILY)goto fail;
    struct nlattrs cursor={(const unsigned char*)g+GENL_HDRLEN,n-NLMSG_LENGTH(GENL_HDRLEN)},v;
    unsigned type;int more,found=0;
    while((more=mlme_next(&cursor,&type,&v))>0){
        if(type==CTRL_ATTR_FAMILY_NAME)found=v.left==sizeof("nl80211")&&!memcmp(v.p,"nl80211",sizeof("nl80211"));
        if(type==CTRL_ATTR_FAMILY_ID){if(v.left!=2||lw_mlme.family)goto fail;memcpy(&lw_mlme.family,v.p,2);}
        if(type==CTRL_ATTR_MCAST_GROUPS && mlme_group(v,&lw_mlme.group))goto fail;
    }
    if(more<0||!found||!lw_mlme.family||!lw_mlme.group)goto fail;
    if(setsockopt(fd,SOL_NETLINK,NETLINK_ADD_MEMBERSHIP,&lw_mlme.group,sizeof(lw_mlme.group))){err=errno;goto fail;}
    lw_mlme.fd=fd;return 0;
fail:close(fd);return err?err:EPROTO;
}
static int mlme_message(struct wifi_watch *w,struct nlmsghdr *h,uint32_t ms){
    if(h->nlmsg_type!=lw_mlme.family||h->nlmsg_len<NLMSG_LENGTH(GENL_HDRLEN))return EPROTO;
    struct genlmsghdr *g=NLMSG_DATA(h);
    if(g->cmd!=NL80211_CMD_CONNECT&&g->cmd!=NL80211_CMD_ROAM&&g->cmd!=NL80211_CMD_DISCONNECT&&
       g->cmd!=NL80211_CMD_DEAUTHENTICATE&&g->cmd!=NL80211_CMD_DISASSOCIATE)return 0;
    unsigned idx=0,type;int more,code=-1;
    struct nlattrs cur={(const unsigned char*)g+GENL_HDRLEN,h->nlmsg_len-NLMSG_LENGTH(GENL_HDRLEN)},v;
    while((more=mlme_next(&cur,&type,&v))>0){
        if(type==NL80211_ATTR_IFINDEX){if(v.left!=4||idx)return EPROTO;memcpy(&idx,v.p,4);}
        if(type==NL80211_ATTR_STATUS_CODE){uint16_t u;if(v.left!=2||code!=-1)return EPROTO;memcpy(&u,v.p,2);code=u;}
    }
    if(more<0||!idx)return EPROTO;
    if(idx!=w->ifindex)return 0;
    if(g->cmd!=NL80211_CMD_CONNECT||code!=0||lw_mlme.connects++)return ENOLINK;
    return wifi_note(w,WIFI_MLME_CONNECTED,ms)?EPROTO:0;
}
static int mlme_drain(struct wifi_watch *w,uint32_t ms){
    union{struct nlmsghdr align;char b[16384];} buf;
    for(unsigned i=0;i<128;i++){
        struct sockaddr_nl src={0};socklen_t size=sizeof(src);
        ssize_t n=recvfrom(lw_mlme.fd,buf.b,sizeof(buf),MSG_TRUNC|MSG_DONTWAIT,(void *)&src,&size);
        if(n<0&&(errno==EAGAIN||errno==EWOULDBLOCK))return 0;
        if(n<0&&errno==EINTR)continue;
        if(n<=0||n>(ssize_t)sizeof(buf)||size!=sizeof(src)||src.nl_family!=AF_NETLINK||src.nl_pid)return EPROTO;
        int left=(int)n;
        for(struct nlmsghdr *h=&buf.align;NLMSG_OK(h,left);h=NLMSG_NEXT(h,left)){
            int e=mlme_message(w,h,ms);if(e)return e;
        }
        if(left)return EPROTO;
    }
    return EOVERFLOW;
}
#endif
