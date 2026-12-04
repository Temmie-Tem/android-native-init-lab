# The assembly producer commits the full 40-byte stage frame. Report
# presence per stage across the run without joining boots or slot groups.
BEGIN {
    pre_data="5932514550524531" key
    entry_data="59325145454e5431" key
    pre_frame=pre_data digest(pre_data,key)
    entry_frame=entry_data digest(entry_data,key)
    early_pattern=pre_data "|" entry_data
}
function scan_early(limit,    i,n,f) {
    i=1
    while (!overflow && i<=limit && match(substr(buf,i),early_pattern)) {
        n=i+RSTART-1
        if (n>limit) break
        i=n+1
        if (!(n%2)) continue
        f=substr(buf,n,80)
        if (f==pre_frame) ++prebranch
        if (f==entry_frame) ++entry
        if (prebranch+entry>256) overflow=1
    }
}
