/* Bind to the linked station. S2/S3 and historical donors stay stricter. */
#ifdef S4_ACTIVE_STOP
#define S4_STORAGE_STOP S4_ACTIVE_STOP
#elif defined(SERVER6) && (!defined(SLOT_SECONDS) || SLOT_SECONDS==1800)
#define S4_STORAGE_STOP S4_CPU_STOP_MC
#else
#define S4_STORAGE_STOP S4_LEGACY_MC
#endif
