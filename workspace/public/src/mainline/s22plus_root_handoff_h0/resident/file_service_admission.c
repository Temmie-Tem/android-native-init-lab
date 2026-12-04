/* Reuse the existing mounted-tree scanner for the post-write VM view. */
static char service_digest[65];
#define main check_mounted_tree
#include "../root_admission.c"
#undef main

int main(int argc, char **argv)
{
    if (argc != 2 || strlen(argv[1]) != 64 || strspn(argv[1], "0123456789abcdef") != 64)
        return 1;
    memcpy(service_digest, argv[1], sizeof(service_digest));
    return check_mounted_tree();
}
