/* Bind to the linked station. S2/S3 and historical donors stay stricter. */
#ifdef S4_ACTIVE_STOP
#define S4_STORAGE_STOP S4_ACTIVE_STOP
#elif (defined(SERVER6) || defined(SERVER7)) && (!defined(SLOT_SECONDS) || SLOT_SECONDS==1800)
#define S4_STORAGE_STOP S4_CPU_STOP_MC
#else
#define S4_STORAGE_STOP S4_LEGACY_MC
#endif

#ifdef SERVER7
/* Two idle and two in-transaction trials reached verified RO within
 * 2544 ms including warning. Leave the last five seconds to release
 * even if the frontend lock remains held. Never delay a hard stop. */
#define S7_RELEASE_MS 5000
#define S7_NOTICE_MS 1100
_Static_assert(S7_NOTICE_MS + S7_RELEASE_MS < S4_DRAIN_MS, "thermal close budget");
#endif
