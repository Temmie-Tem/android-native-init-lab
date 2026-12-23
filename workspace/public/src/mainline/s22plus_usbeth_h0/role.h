/* FYG8 H0 only. No role setter or live source of independent power evidence. */
#ifndef FYG8_USBETH_ROLE_H
#define FYG8_USBETH_ROLE_H

#include <stdbool.h>
#include <stdint.h>

struct max_status {
    uint8_t bc, cc_status0, cc_status1, pd_status0, pd_status1;
    uint8_t int_ok, details_00, cnfg_00, cnfg_12;
};

enum output_state { OUTPUT_UNKNOWN, OUTPUT_OFF, BOOST, BOOST_OTG };

struct role_sample {
    uint64_t start_ms, end_ms; /* CLOCK_BOOTTIME */
    struct max_status raw;
    bool stable;
};

struct role_status {
    unsigned cc, pin, chgin_detail, wcin_detail, mode;
    bool dfp, ps_rdy, vbus, chgin_ok, chgin_selected, wcin_ok;
    enum output_state output;
};

/* Continuous independent observation on this port and boot, through now.
 * No MAX register or cached Android property supplies these facts. */
struct power_evidence {
    uint64_t since_ms, through_ms;
    bool inward_pd, boost_off, source_inhibited;
};

enum data_role { PERIPHERAL, HOST };

/* Caller owns an already identified 994000.i2c descriptor. */
struct role_sample observe_role(int fd);
struct role_status decode_role(const struct role_sample *sample);
enum data_role decide_role(const struct role_sample *sample,
                           const struct power_evidence *power, uint64_t now_ms);
#endif
