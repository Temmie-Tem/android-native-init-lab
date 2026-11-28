# Pin and tile tables are generated from the reviewed offline traversal.
function observe(g,    a,k,old,instance,i,f,tag,seq,pos,p,r,t,reg,x,y,z,rc) {
    a=substr(g,1,160);k=substr(a,17,32);old=(k==previous_key)
    if(length(g)!=480 || (!old && k!=key) || substr(a,81,48)!=reserved_zeros ||
       digest(substr(a,1,128),k)!=substr(a,129,32) ||
       (substr(a,1,16)=="544c464958454432" && substr(a,49,32)!="52554e2d4c4556454c2d4f4e4c592121")){
        invalid=1;return
    }
    if(old)previous_windows++;else windows++
    instance=digest(substr(a,49,32),k)
    for(i=0;i<4;i++){
        authenticated[i]=0;torn[i]=0
        f=substr(g,161+80*i,80);tag=substr(f,1,8)
        if(tag!="544c4433" && tag!="544c5032" && tag!="544c5732")continue
        if((i<2)!=(tag=="544c5032") || (old && tag=="544c4433")){invalid=1;return}
        if(digest(substr(f,1,48),instance)!=substr(f,49,32)){
            if(old){invalid=1;return}
            torn[i]=1;ignored++;continue
        }
        authenticated[i]=1
        seq=little(f,9)
        if(tag=="544c4433"){
            if(seq<1 || seq>2*lines || (seq-1)%2!=i%2){invalid=1;return}
            pos=int((seq+1)/2)
            p=little(f,17);r=little(f,25);t=little(f,33);reg=little(f,41)
            if(p!=pins[pos]+1 || r!=(seq%2 ? (pos>1 ? pins[pos-1]+1 : 0) : p) ||
               t!=tiles[pos] || reg!=(p==181 ? 753664 : (p-1)*4096)){invalid=1;return}
            seen[seq]=1;directions++
        }else{
            x=little(f,17);y=little(f,25);z=little(f,33);rc=little(f,41)
            if(seq<1 || seq>32 || (seq-1)%2!=i%2 || x>=33554432 || y>=33554432 || z>=1024 ||
               (and(z,184) && and(z,68)) || (rc%65536 && !and(x,8192)) ||
               (int(rc/65536) && !and(y,8192))){invalid=1;return}
            if(!old)milestones++
        }
    }
}
# Only bytes of a verified object can contain incidental embedded tag text.
# A torn slot owns just its checked four-byte header, never its payload.
function owned(start,width,    rel,i,off) {
    rel=start-window_start
    if(rel<80)return rel+width<=80
    i=int((rel-80)/40);off=(rel-80)%40
    return (authenticated[i] && off+width<=40) || (torn[i] && off==0 && width==4)
}
function flush(end,    stop,i,n,start,tag) {
    stop=end?length(buf)-1:length(buf)-479
    if(stop<1)return
    i=1
    while(!invalid && match(substr(buf,i),/544c464958454432|544c45504f434832|544c5032|544c5732|544c4433/)){
        n=i+RSTART-1
        if(n>stop)break
        if(n%2){
            start=consumed+(n-1)/2;tag=substr(buf,n,8)
            if(start<next_start){
                if(!owned(start,RLENGTH/2))invalid=1
            }else if(tag=="544c5032" || tag=="544c5732" || tag=="544c4433"){
                invalid=1
            }else{
                if(windows+previous_windows>=256){invalid=1;break}
                window_start=start;next_start=start+240
                observe(substr(buf,n,480))
            }
        }
        i=n+1
    }
    consumed+=(stop+1)/2
    buf=substr(buf,stop+2)
}
function report(    s) {
    if(invalid){print "DIR3,invalid";return}
    printf "DIR3,%d,%d,%d,%d,%d,%d,",total,windows,previous_windows,milestones,directions,ignored
    for(s=1;s<=2*lines;s++)if(s in seen)printf "%03x",s
    printf "\n"
}
