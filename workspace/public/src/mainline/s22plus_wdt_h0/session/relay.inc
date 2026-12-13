    for step:=byte(0); step<50; step++ {
        var request [1]byte
        if _,err=io.ReadFull(ctl,request[:]);err!=nil{return err}
        if err=sc.SetDeadline(time.Now().Add(6*time.Second));err!=nil{return err}
        if request[0]==255 && step>0 {
            if err=send(sc,[]byte("W12DONE1"),ctx[:]);err!=nil{return err}
            return send(ctl,[]byte("D"))
        }
        if request[0]!=step{return fmt.Errorf("out of sequence")}
        if err=send(sc,[]byte("W12STEP1"),ctx[:],request[:]);err!=nil{return err}
        grant:=append([]byte("W12CONT1"),ctx[:]...)
        if err=same(sc,append(grant,step));err!=nil{return err}
        if err=send(ctl,request[:]);err!=nil{return err}
    }
    return fmt.Errorf("service budget exceeded")
}
