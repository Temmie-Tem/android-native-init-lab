        // Receive exactly one bounded report from the watchdog owner. This
        // is a one-way observation. It grants no progress or new operation.
        if step==0 {
            var size [2]byte
            if _,err=io.ReadFull(ctl,size[:]);err!=nil{return err}
            n:=int(size[0])*256+int(size[1])
            if n<1 || n>=1536{return fmt.Errorf("panel length")}
            result:=make([]byte,n)
            if _,err=io.ReadFull(ctl,result);err!=nil{return err}
            if err=sc.SetDeadline(time.Now().Add(6*time.Second));err!=nil{return err}
            if err=send(sc,[]byte("W12PNL01"),ctx[:],size[:],result);err!=nil{return err}
        }
