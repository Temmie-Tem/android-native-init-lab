            // Done is emitted by the owner only after PID1 release and
            // watchdog disablement. Forward one context-bound raw record.
            var nbytes [2]byte
            if _,err=io.ReadFull(ctl,nbytes[:]);err!=nil{return err}
            n:=int(nbytes[0])*256+int(nbytes[1])
            if n==0 || n>=3072{return fmt.Errorf("idle report length")}
            report:=make([]byte,n)
            if _,err=io.ReadFull(ctl,report);err!=nil{return err}
            if err=send(sc,[]byte("W12IDL01"),ctx[:],nbytes[:],report);err!=nil{return err}
