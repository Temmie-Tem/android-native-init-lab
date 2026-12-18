/* Run the session r4 reader in the watchdog owner. Its bounded frame stays
 * local. The pinned module owns hardware admission and all four transfers. */
#include "panel.inc"

static int panel_done(const unsigned char *frame, ssize_t n)
{
    static const char header[] = "PANELOFF3 DONE 14 0 4 4";
    size_t len = sizeof header - 1 + 144 * 9 + 1;
    if (n != (ssize_t)len + 2 || frame[0]*256u + frame[1] != len ||
        memcmp(frame+2, header, sizeof header-1) || frame[n-1] != '\n') return 0;
    const char *p = (const char *)frame + 2 + sizeof header - 1;
    for (int i=0; i<144; ++i, p+=9) {
        if (*p != ' ') return 0;
        if (i != 143 && !memcmp(p+1,"xxxxxxxx",8)) continue;
        for (int j=1; j<=8; ++j)
            if (!(p[j]>='0' && p[j]<='9') && !(p[j]>='a' && p[j]<='f')) return 0;
    }
    unsigned flags;
    return sscanf(p-8,"%8x",&flags)==1 && (flags & 0x100008u)==0x100008u;
}

static int base_panel(void)
{
    int pair[2];
    unsigned char frame[1538];
    if (socketpair(AF_UNIX, SOCK_SEQPACKET|SOCK_CLOEXEC, 0, pair)) return 0;
    ssize_t n = panel_once(pair[0]) ? -1 :
        recv(pair[1],frame,sizeof frame,MSG_DONTWAIT|MSG_TRUNC);
    close(pair[0]);
    close(pair[1]);
    if (!panel_done(frame,n)) return 0;
    dprintf(2,"BASE_V2 panel DONE 4/4\n");
    return 1;
}
