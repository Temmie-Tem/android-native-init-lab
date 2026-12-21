/* BV2-30M only. Freeze the BEGIN checks before later mailbox samples.
 * mx.io_errors remains the cumulative count in the common route header. */
enum early_stage {
    EARLY_NONE, FSA_ID, FSA_CONTROL, FSA_STATUS, REQUIRED_READ, ADAPTER_ID,
    CONTROL_READ, PLATFORM_BIND, ATTACH_GATE, COMMAND_RESULT, GAP_WAIT
};
enum early_decision { EARLY_RETURN, SKIP_INITIAL, SKIP_FRESH, WRITE_USB };
static struct {
    uint32_t boot_ms;
    uint8_t first, required, initial, decision, old_veto;
} early_diag;

static void first_error(enum early_stage stage)
{
    if (!early_diag.first) {
        early_diag.first = stage;
        early_diag.boot_ms = (uint32_t)mx_now();
    }
}

static int early_stop(enum early_stage stage)
{
    first_error(stage);
    early_diag.decision = EARLY_RETURN;
    return 0;
}

/* These three reads alone are diagnostic. Never infer a failure count
 * from a cumulative counter or shift a negative errno. */
static void fsa_observe(void)
{
    static const uint8_t reg[] = {0x00, 0x04, 0x05};
    for (unsigned i = 0; i < sizeof reg; ++i) {
        uint8_t sample = 0;
        if (mx_raw_read(MX_FSA_ADDR, reg[i], &sample, 1)) {
            mx.io_errors++;
            mx.fsa_status |= 1U << i;
            first_error(FSA_ID + i);
        } else {
            mx.fsa[i] = sample;
        }
    }
}

/* Extend only the reserved header bytes of the signed route. */
static void early_fill(uint8_t *out)
{
    out[26] = early_diag.first;
    out[27] = early_diag.required;
    g_put32(out + 56, early_diag.boot_ms);
    out[60] = early_diag.initial;
    out[61] = early_diag.decision;
    out[62] = early_diag.old_veto;
    out[63] = 170;
}
