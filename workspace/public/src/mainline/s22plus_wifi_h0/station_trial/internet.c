// Fixed IPv4 DNS and HTTPS observations on the station interface.
// Public addresses and the host-approved certificate time window are build inputs.
#include "internet-target.h"
#include <arpa/inet.h>
#include <arpa/nameser.h>
#include <openssl/ssl.h>
#include <openssl/x509v3.h>
#include <resolv.h>
#include <signal.h>
#include <stdio.h>
#include <string.h>
#include <sys/random.h>
#include <sys/socket.h>
#include <unistd.h>

#define NAME "one.one.one.one"
#define DEVICE "wlan0"

static int station_socket(int type, struct in_addr address, unsigned short port)
{
    struct sockaddr_in peer = { .sin_family = AF_INET, .sin_port = htons(port),
                                .sin_addr = address };
    int fd = socket(AF_INET, type | SOCK_CLOEXEC, 0);
    if (fd < 0)
        return -1;
    if (setsockopt(fd, SOL_SOCKET, SO_BINDTODEVICE, DEVICE, sizeof(DEVICE)) ||
        connect(fd, (struct sockaddr *)&peer, sizeof(peer))) {
        close(fd);
        return -1;
    }
    return fd;
}

static const char *dns_lookup(struct in_addr primary, struct in_addr alternate,
                              struct in_addr *selected)
{
    unsigned char query[] = {0,0,1,0,0,1,0,0,0,0,0,0,
                             3,'o','n','e',3,'o','n','e',3,'o','n','e',3,'o','n','e',0,0,1,0,1};
    unsigned char packet[512];
    struct timeval limit = { .tv_sec = 4 };
    int fd = station_socket(SOCK_DGRAM, primary, 53);
    if (fd < 0)
        return "failed";
    ssize_t size = -1;
    if (!setsockopt(fd, SOL_SOCKET, SO_RCVTIMEO, &limit, sizeof(limit)) &&
        getrandom(query, 2, 0) == 2 && send(fd, query, sizeof(query), 0) == sizeof(query))
        size = recv(fd, packet, sizeof(packet), MSG_TRUNC);
    close(fd);
    if (size < 0)
        return "failed";
    ns_msg msg;
    ns_rr row;
    if (size < 12 || size > (ssize_t)sizeof(packet) || memcmp(packet, query, 2) ||
        ns_initparse(packet, size, &msg) || !ns_msg_getflag(msg, ns_f_qr) ||
        ns_msg_getflag(msg, ns_f_opcode) || ns_msg_getflag(msg, ns_f_tc) ||
        ns_msg_getflag(msg, ns_f_rcode) || ns_msg_count(msg, ns_s_qd) != 1 ||
        ns_parserr(&msg, ns_s_qd, 0, &row) || strcasecmp(ns_rr_name(row), NAME) ||
        ns_rr_class(row) != ns_c_in || ns_rr_type(row) != ns_t_a)
        return "unexpected";
    for (int i = 0; i < ns_msg_count(msg, ns_s_an); ++i) {
        if (ns_parserr(&msg, ns_s_an, i, &row))
            return "unexpected";
        if (!strcasecmp(ns_rr_name(row), NAME) && ns_rr_type(row) == ns_t_a &&
            ns_rr_class(row) == ns_c_in && ns_rr_rdlen(row) == sizeof(*selected) &&
            (!memcmp(ns_rr_rdata(row), &primary, sizeof(primary)) ||
             !memcmp(ns_rr_rdata(row), &alternate, sizeof(alternate)))) {
            memcpy(selected, ns_rr_rdata(row), sizeof(*selected));
            return "answer";
        }
    }
    return "unexpected";
}

static const char *head_request(SSL *ssl)
{
    static const char request[] = "HEAD / HTTP/1.1\r\nHost: " NAME "\r\nConnection: close\r\n\r\n";
    char line[256];
    if (SSL_write(ssl, request, sizeof(request)-1) != (int)sizeof(request)-1)
        return "http_failed";
    for (size_t i = 0; i < sizeof(line); ++i) {
        if (SSL_read(ssl, &line[i], 1) != 1)
            break;
        if (line[i] == '\n') {
            if (i < 13 || line[i-1] != '\r' ||
                (memcmp(line, "HTTP/1.1 ", 9) && memcmp(line, "HTTP/1.0 ", 9)) ||
                line[9] < '2' || line[9] > '5' || line[10] < '0' || line[10] > '9' ||
                line[11] < '0' || line[11] > '9' || line[12] != ' ')
                break;
            return "reply";
        }
    }
    return "http_failed";
}

static const char *https_probe(struct in_addr address)
{
    int fd = station_socket(SOCK_STREAM, address, 443);
    if (fd < 0)
        return "tcp_failed";
    const char *result = "tls_failed";
    SSL_CTX *ctx = SSL_CTX_new(TLS_client_method());
    SSL *ssl = NULL;
    if (!ctx || !SSL_CTX_set_min_proto_version(ctx, TLS1_2_VERSION) ||
        !SSL_CTX_load_verify_locations(ctx, "/etc/g0q-public-roots.pem", NULL))
        goto done;
    SSL_CTX_set_verify(ctx, SSL_VERIFY_PEER, NULL);
    ssl = SSL_new(ctx);
    if (!ssl || !SSL_set_fd(ssl, fd) || !SSL_set_tlsext_host_name(ssl, NAME) ||
        !SSL_set1_host(ssl, NAME))
        goto done;
    // The host admits the boot inside this window. Check every certificate
    // at its start and require the verified chain to remain valid to its end.
    X509_VERIFY_PARAM_set_time(SSL_get0_param(ssl), PROBE_START);
    if (SSL_connect(ssl) != 1 || SSL_get_verify_result(ssl) != X509_V_OK)
        goto done;
    STACK_OF(X509) *chain = SSL_get0_verified_chain(ssl);
    time_t end = PROBE_END;
    if (sk_X509_num(chain) <= 0)
        goto done;
    for (int i = 0; i < sk_X509_num(chain); ++i)
        if (X509_cmp_time(X509_get0_notAfter(sk_X509_value(chain, i)), &end) != 1)
            goto done;
    result = head_request(ssl);
done:
    SSL_free(ssl);
    SSL_CTX_free(ctx);
    close(fd);
    return result;
}

int main(void)
{
    struct in_addr primary, alternate;
    if (inet_pton(AF_INET, PROBE_PRIMARY, &primary) != 1 ||
        inet_pton(AF_INET, PROBE_ALTERNATE, &alternate) != 1)
        return 1;
    struct in_addr destination = primary;
    signal(SIGPIPE, SIG_IGN);
    alarm(14);
    puts(dns_lookup(primary, alternate, &destination));
    fflush(stdout);
    puts(https_probe(destination));
    return 0;
}
