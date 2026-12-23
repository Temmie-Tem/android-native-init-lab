// Private VM clients drop privilege before running the packaged client.
#include <unistd.h>
int main(int argc, char **argv)
{
    if (argc != 2 || setgid(1000) || setuid(1000)) return 2;
    execl("/bin/wifi", "wifi", argv[1], (char *)0);
    return 3;
}
