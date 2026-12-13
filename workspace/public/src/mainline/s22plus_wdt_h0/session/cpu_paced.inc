        /* Fixed CPU4..6 and CPU7 work slots, staggered to avoid a common
         * wake edge. Never catch up missed work. After every sleep the loop
         * checks the monitor expiry and absolute load deadline again. */
        if(cpu>=4){
            unsigned phase=(now-load_start+5*(cpu-4))%23;
            unsigned run=cpu==7?7:9;
            if(phase>=run){
                struct timespec pause={0,(long)(23-phase)*1000000L};
                if(nanosleep(&pause,NULL) && errno!=EINTR){
                    atomic_store(&halted,1);
                    break;
                }
                continue;
            }
        }
