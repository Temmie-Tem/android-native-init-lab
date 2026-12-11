/* Independent RAM observation. No reply authorizes any further experiment. */
struct send_state {
    unsigned char attempted, accepted, digest[16];
};
static struct send_state *tx;

static int address_matches(const char *text)
{
    struct ifreq req = {0};
    struct in_addr expected;
    if (inet_pton(AF_INET, text, &expected) != 1) return 1;
    int fd = socket(AF_INET, SOCK_DGRAM | SOCK_CLOEXEC, 0);
    if (fd < 0) return 1;
    strcpy(req.ifr_name, "wlan0");
    int rc = ioctl(fd, SIOCGIFADDR, &req);
    close(fd);
    return rc || ((struct sockaddr_in *)&req.ifr_addr)->sin_addr.s_addr != expected.s_addr;
}

/* Defined after phase_peer.h by the source composer. */
static ssize_t record_send(int fd, const void *data, size_t size, int flags)
{
    unsigned char hash[32];
    apt_sha(data, size, hash);
    memcpy(tx->digest, hash, sizeof(tx->digest));
    tx->attempted = 1;
    ssize_t rc = send(fd, data, size, flags);
    if (rc == (ssize_t)size) tx->accepted = 1;
    return rc;
}

static void hex_bytes(char *out, const unsigned char *bytes, size_t count)
{
    static const char hex[] = "0123456789abcdef";
    for (size_t i = 0; i < count; i++) {
        *out++ = hex[bytes[i] >> 4];
        *out++ = hex[bytes[i] & 15];
    }
    *out = 0;
}

static int make_product(char out[121], unsigned stages, unsigned status,
                        const unsigned char boot[16], const unsigned char digest[16])
{
    char uuid[33], frame[33];
    unsigned char mac[32];
    hex_bytes(uuid, boot, 16);
    hex_bytes(frame, digest, 16);
    int n = snprintf(out, 121, "WOBS1-%s-%02x-%02x-%s", uuid, stages, status, frame);
    if (n != 77) return -1;
    apt_mac(out, n, mac);
    out[n++] = '-';
    hex_bytes(out+n, mac, 16);
    return 0;
}

static int load_boot(unsigned char boot[16])
{
    unsigned char uuid[37];
    if (fixed_bytes("/proc/sys/kernel/random/boot_id", uuid, sizeof(uuid)) || uuid[36] != '\n') return -1;
    unsigned j = 0;
    for (unsigned i = 0; i < 36;) {
        if (i == 8 || i == 13 || i == 18 || i == 23) {
            if (uuid[i++] != '-') return -1;
        } else {
            unsigned v;
            if (j >= 16 || sscanf((char *)uuid+i, "%2x", &v) != 1) return -1;
            boot[j++] = v;
            i += 2;
        }
    }
    return j == 16 ? 0 : -1;
}

static int observe_wifi(void)
{
    board_station();
    if (now_ms() >= 105000) return 10;
    struct apt_peer peer = {0};
    if (load_boot(peer.boot) || fixed_bytes("/identity/binding", peer.task, 32) ||
        fixed_bytes("/wifi.key", apt_key, 32)) return 11;
    unsigned char reply, body[41] = {1};
    uint64_t start = now_ms();
    if (start >= 105000) return 10;
    apt_w64(body+1, start);
    apt_sha("W12/USB-route/1", 15, body+9);
    return apt_call(&peer, 5, body, sizeof(body), &reply, 1, 3) ? 12 : 0;
}

static void report_wifi(unsigned status)
{
    unsigned char boot[16];
    if (load_boot(boot) || fixed_bytes("/wifi.key", apt_key, 32)) return;
    unsigned stages = (access("/run/wobs-associated", F_OK) == 0) |
                      ((access("/run/wobs-lease", F_OK) == 0) << 1) |
                      (tx->attempted << 2) | (tx->accepted << 3);
    if (make_product(observed_product, stages, status, boot, tx->digest)) return;
    dprintf(2, "%s\n", observed_product);
    /* No route/PMIC intervention. Allow a short read-only host descriptor observation. */
    deadline = now_ms() + 5000;
    if (!usb()) {
        struct timespec window = {30, 0};
        while (nanosleep(&window, &window) && errno == EINTR) {}
    }
}
