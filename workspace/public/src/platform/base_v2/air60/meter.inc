/* Read-only extension. Same reservation and end-to-end acquisition deadline
 * as P2. No adapter lookup or command entry point of our own. */
static int air_snapshot(struct i2c_client *charger, u64 deadline, u8 extra[4])
{
    static const u8 regs[] = {0xb2, 0xb3, 0xbd, 0xb7};
    for (unsigned i=0; i<ARRAY_SIZE(regs); i++) {
        if (boot_ms() >= deadline) return -ETIMEDOUT;
        int v=i2c_smbus_read_byte_data(charger,regs[i]);
        if (v<0) return v;
        extra[i]=v;
    }
    return 0;
}
