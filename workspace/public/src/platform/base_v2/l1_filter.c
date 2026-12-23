/* The retained ARM64 runtime ships libnftables.so.1 without development headers. */
#include <stdio.h>
#include <string.h>
struct nft_ctx;
extern struct nft_ctx *nft_ctx_new(unsigned int);
extern void nft_ctx_free(struct nft_ctx *);
extern int nft_run_cmd_from_filename(struct nft_ctx *, const char *);
extern int nft_run_cmd_from_buffer(struct nft_ctx *, const char *);

int main(int argc, char **argv)
{
    struct nft_ctx *ctx = nft_ctx_new(0);
    if (!ctx)
        return 1;
    int rc = -1;
    if (argc == 1)
        rc = nft_run_cmd_from_filename(ctx, "/l1.nft");
    if (argc == 2 && !strcmp(argv[1], "show"))
        rc = nft_run_cmd_from_buffer(ctx, "list table inet l1");
    nft_ctx_free(ctx);
    fprintf(stderr, "L1 nft rc=%d\n", rc);
    return rc != 0;
}
