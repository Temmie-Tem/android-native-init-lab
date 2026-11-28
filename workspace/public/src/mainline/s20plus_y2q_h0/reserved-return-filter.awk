function observe(g,    a,k,old,instance,i,f,tag,seq,pos,p,r,t,reg,x,y,z,rc,dir,lo,hi) {
    a=substr(g,1,160);k=substr(a,17,32);old=(k==previous_key || k==direction_key);dir=(k==direction_key)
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
        if((i<2)!=(tag=="544c5032") || (!dir && tag=="544c4433")){invalid=1;return}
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

        }else{
            x=little(f,17);y=little(f,25);z=little(f,33);rc=little(f,41)
            if(seq<1 || seq>32 || (seq-1)%2!=i%2 || x>=33554432 || y>=(old?33554432:268435456) || z>=1024 ||
               (and(z,184) && and(z,68)) || (rc%65536 && !and(x,8192)) ||
               (int(rc/65536) && !and(y,8192))){invalid=1;return}
            if(!old){
                if((and(y,67108864) && !and(y,33554432)) || (and(y,134217728) && !and(y,67108864))){invalid=1;return}
                lo=rc%65536;hi=int(rc/65536)
                slots++;initial=or(initial,x);worker=or(worker,y);progress=or(progress,z)
                if(and(x,8192))initial_rc[lo]=1
                if(and(y,8192))worker_rc[hi]=1
                if(and(z,59)==59)wait_done=1
                if(and(z,187)==187)outer_true=1
                if(and(z,71)==71)outer_false=1
            }
        }
    }
}
