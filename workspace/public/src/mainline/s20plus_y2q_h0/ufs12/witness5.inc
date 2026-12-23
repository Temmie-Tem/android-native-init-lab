                char last[96] = {};
                unsigned tick = 0;
                while (boot_ms() < 540000) {
                    char msg[96];
                    int count = read_attr("/sys/kernel/y2q_step", msg, sizeof msg - 1);
                    if (count > 3 && count < (int)sizeof msg && !memcmp(msg,"U5 ",3)) {
                        msg[count] = 0;
                        if (strcmp(msg,last) && write(fd,msg,count) == count) {
                            /* Receipt: the non-blocking ACM write was fully accepted. */
                            char id[12];
                            int len = 0;
                            for (const char *q = msg+3; *q >= '0' && *q <= '9' && len < 10; q++)
                                id[len++] = *q;
                            int ack = open("/sys/kernel/y2q_acm", O_WRONLY|O_CLOEXEC);
                            if (ack >= 0) {
                                (void)!write(ack, id, len);
                                close(ack);
                            }
                            memcpy(last,msg,count+1);
                        }
                    } else if (!(tick++ % 40)) {
                        (void)!write(fd,line,n);
                    }
                    usleep(25000);
                }
