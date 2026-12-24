/* Shared client and broker wire grammar. Names are literal Debian binary
 * names, with no versions, paths, architecture selectors or apt options. */
#define PKG_ARGS 64
#define PKG_LEN 2048
struct package_request {
    char op;
    char names[PKG_LEN];
};
static int unpack_request(struct package_request *r, size_t bytes,char **argv)
{
    if (!bytes || bytes>sizeof *r) return -1;
    if (bytes==1) return strchr("SYHUGNCDXLlWwOPTV",r->op) && r->op?0:-1;
    if (r->op!='I' && r->op!='R') return -1;
    size_t n=0;
    char *end=r->names+bytes-1;
    for (char *p=r->names;p<end;) {
        size_t l=strnlen(p,end-p);
        if (n>=PKG_ARGS || l<2 || l>=(size_t)(end-p) ||
            !strchr("abcdefghijklmnopqrstuvwxyz0123456789",*p) ||
            strspn(p,"abcdefghijklmnopqrstuvwxyz0123456789+.-")!=l) return -1;
        argv[n++]=p;
        p+=l+1;
    }
    return (int)n;
}
