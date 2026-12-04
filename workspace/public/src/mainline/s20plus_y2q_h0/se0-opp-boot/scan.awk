# Only anchors carrying the current build key are candidates for decoding.
function observe(window,    anchor,mode,epoch,slot,f) {
    anchor=substr(window,1,160)
    if (++candidates>256) {overflow=1;return}
    if (length(window)!=320 || substr(anchor,81,48)!=zeros(48) ||
        digest(substr(anchor,1,128),key)!=substr(anchor,129,32)) {
        bad_anchor++;return
    }
    mode=substr(anchor,1,16)=="544c45504f434832"?"E":"F"
    epoch=substr(anchor,49,32)
    if (mode=="F" && epoch!="52554e2d4c4556454c2d4f4e4c592121") {
        bad_anchor++;return
    }
    ++windows
    for (slot=0;slot<2;slot++) {
        f=substr(window,161+80*slot,80)
        if (substr(f,1,8)!="59324f31") continue
        if (digest(substr(f,1,48),digest(epoch,key))!=substr(f,49,32)) {
            torn++;continue
        }
        if (count>=12) {overflow=1;return}
        rows[++count]=sprintf("%d%s%d%s",windows,mode,slot,substr(f,9,40))
    }
}
function flush(final,    limit,i,n,anchor) {
    limit=length(buf)-(final?0:318)
    i=1
    while (!overflow && i<=limit && match(substr(buf,i),anchor_pattern)) {
        n=i+RSTART-1
        if (n>limit) break
        if (n%2) observe(substr(buf,n,320))
        i=n+1
    }
    if (limit>0) buf=substr(buf,limit+1)
}
function finish_scan(    i) {
    if (bad || total!=expected) exit 3
    if (!overflow) flush(1)
    if (overflow) {print "OB1,overflow";return}
    printf "OB1,%d,%d,%d,%d",total,windows,bad_anchor,torn
    for (i=1;i<=count;i++) printf ",%s",rows[i]
    printf "\n"
}
BEGIN {anchor_pattern="(544c45504f434832|544c464958454432)" key}
