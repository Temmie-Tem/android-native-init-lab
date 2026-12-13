    /* Keep the original 3072-byte, one-newline, post-disarm slot. */
    APPEND(" D1 %u %u %u %u ",CPU_CASE,cpu_calls,cpu_restored,cpu_refused);
    const unsigned char *src=(const unsigned char *)&perf.trace;
    const char *b64="ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
    if(len+4*((sizeof perf.trace+2)/3)+2>=3072)return -1;
    for(size_t i=0;i<sizeof perf.trace;i+=3){
        unsigned a=src[i], b=i+1<sizeof perf.trace?src[i+1]:0, c=i+2<sizeof perf.trace?src[i+2]:0;
        p[len++]=b64[a>>2];p[len++]=b64[((a&3)<<4)|(b>>4)];
        p[len++]=i+1<sizeof perf.trace?b64[((b&15)<<2)|(c>>6)]:'=';
        p[len++]=i+2<sizeof perf.trace?b64[c&63]:'=';
    }
