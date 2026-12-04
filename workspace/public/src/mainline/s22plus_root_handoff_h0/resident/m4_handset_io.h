/* Fixed FYG8 RAM PID 1 operations. No connected host commands. */
#ifndef M4_HANDSET_IO_H
#define M4_HANDSET_IO_H
#include <stdint.h>
#include <sys/types.h>
struct m4_handset_session {
    int parent, disk;
    pid_t tls_pid;
    char phase, value[103];
    uint8_t identity[32], expected[32];
};
int m4_start_media_session(int finish_listener, struct m4_handset_session *session);
struct m4_media_closure {
    uint8_t digest[32];
    uint64_t released_ms, blocks;
    uint32_t writes;
};
int m4_start_return_owner(void);
int m4_request_end(const char *control_dir, char action);
int m4_await_service_permit(const struct m4_handset_session *s, uint64_t *until_ms);
int m4_ack_release(int peer, const struct m4_handset_session *s, const uint8_t file_hash[32],
                   const struct m4_media_closure *closed, uint64_t until_ms);
int m4_usb_peer(uint8_t route[832]);
int m4_load_partition(char phase, const uint8_t expected[32], int *fd);
int m4_begin_window(int fd, uint64_t deadline_ms);
int m4_seal_partition(char phase, const uint8_t expected[32], struct m4_media_closure *closure);
#endif
