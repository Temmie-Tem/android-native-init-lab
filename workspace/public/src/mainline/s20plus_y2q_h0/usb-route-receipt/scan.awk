# Retain 39 bytes so a record straddling od chunks can be checked in full.
function flush(final,    end,at,pos,record,fields) {
    end=length(buf)-(final?0:78)
    at=1
    while (at<=end && (pos=index(substr(buf,at),"5932515553425231"))) {
        pos+=at-1
        if (pos>end) break
        at=pos+1
        if (!(pos%2)) continue
        record=substr(buf,pos,80)
        if (++candidates>256) {invalid=1;return}
        if (length(record)!=80 || digest(substr(record,1,48),key)!=substr(record,49,32)) {
            ignored++;continue
        }
        fields=substr(record,33,16)
        if (!(fields in seen)) {
            if (count>=12) {invalid=1;return}
            seen[fields]=1; ordered[++count]=fields
        }
    }
    buf=substr(buf,end+1)
}
function finish_scan(    i) {
    if (bad || total!=expected) exit 3
    if (!invalid) flush(1)
    if (invalid) {print "UR1,overflow";return}
    printf "UR1,%d,%d",total,ignored
    for(i=1;i<=count;i++) printf ",%s",ordered[i]
    printf "\n"
}
