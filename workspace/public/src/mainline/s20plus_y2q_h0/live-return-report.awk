BEGIN {
    split("0 1 3 7", g, " "); for(i in g)gpio_ok[g[i]+0]=1
    split("0 1 3 7 11 27 59 67 71 187", f, " "); for(i in f)flush_ok[f[i]+0]=1
}
function report(    i) {
    if(invalid){print "RS5,invalid";return}
    printf "RS5,%d,%d,%d,%d,%d,",total,previous_windows,windows,slots,ignored
    for(i=0;i<2048;i++)if(i in seen_status)printf "%03x",i
    printf "\n"
}
