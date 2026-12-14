    for step := uint32(0); step < 8700; step++ {
        var tag [1]byte
        if _,err=io.ReadFull(ctl,tag[:]);err!=nil{return err}
        if err=sc.SetDeadline(time.Now().Add(6*time.Second));err!=nil{return err}
        if tag[0]==254 && step>1 {
            if err=send(sc,[]byte("S12PERF2"),ctx[:]);err!=nil{return err}
            if _,err=io.ReadFull(ctl,tag[:]);err!=nil{return err}
            if err=sc.SetDeadline(time.Now().Add(6*time.Second));err!=nil{return err}
        }
        var seq [4]byte
        binary.BigEndian.PutUint32(seq[:],step)
        if tag[0]==255 && step>0 {
            // The local owner can reach this point only after seal and disarm.
            const total=149984
            chain:=sha256.Sum256(append([]byte("S12PAGE2"),ctx[:]...))
            var page [2048]byte
            for offset:=0;offset<total;offset+=len(page) {
                n:=total-offset
                if n>len(page){n=len(page)}
                if _,err=io.ReadFull(ctl,page[:n]);err!=nil{return err}
                var head [10]byte
                binary.BigEndian.PutUint32(head[0:4],step)
                binary.BigEndian.PutUint32(head[4:8],uint32(offset/len(page)))
                binary.BigEndian.PutUint16(head[8:],uint16(n))
                h:=sha256.New()
                h.Write(chain[:]);h.Write(head[:]);h.Write(page[:n])
                if err=send(sc,[]byte("S12PAGE2"),ctx[:],head[:],chain[:],page[:n]);err!=nil{return err}
                copy(chain[:],h.Sum(nil))
            }
            if err=send(sc,[]byte("S12DONE2"),ctx[:],seq[:],chain[:]);err!=nil{return err}
            receipt:=append([]byte("S12SAVED"),ctx[:]...)
            receipt=append(receipt,seq[:]...)
            if err=same(sc,append(receipt,chain[:]...));err!=nil{return err}
            return send(ctl,[]byte("D"))
        }
        if tag[0]!=1 {return fmt.Errorf("progress tag")}
        if err=same(ctl,seq[:]);err!=nil{return err}
        if err=send(sc,[]byte("S12STEP2"),ctx[:],seq[:]);err!=nil{return err}
        grant:=append([]byte("S12CONT2"),ctx[:]...)
        if err=same(sc,append(grant,seq[:]...));err!=nil{return err}
        if err=send(ctl,seq[:]);err!=nil{return err}
