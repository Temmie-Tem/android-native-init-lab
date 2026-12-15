    if err = sc.SetDeadline(time.Now().Add(150*time.Second)); err != nil { return err }

    chain:=ctx
    for n:=byte(1);n<=64;n++{
        var b [42]byte
        b[0]=n
        if _,err=io.ReadFull(ctl,b[1:2]);err!=nil{return err}
        if b[1]=='s'{
            if _,err=io.ReadFull(ctl,b[10:]);err!=nil{return err}
        }
        var ts syscall.Timespec
        _,_,errNo:=syscall.Syscall(syscall.SYS_CLOCK_GETTIME,7,uintptr(unsafe.Pointer(&ts)),0)
        if errNo!=0 || ts.Sec<0 || ts.Sec>=150 {return fmt.Errorf("boot time")}
        binary.BigEndian.PutUint64(b[2:],uint64(ts.Sec*1000+ts.Nsec/1000000))
        frame:=append(append([]byte("S22-STATION-EVENT-v1"),chain[:]...),b[:]...)
        digest:=sha256.Sum256(frame)
        sig,e:=ecdsa.SignASN1(rand.Reader,pair.PrivateKey.(*ecdsa.PrivateKey),digest[:])
        if e!=nil || len(sig)>80{return fmt.Errorf("signature")}
        if err=send(sc,b[:],[]byte{byte(len(sig))},sig);err!=nil{return err}
        chain=digest
        if err=same(sc,chain[:]);err!=nil{return err}
        if err=send(ctl,[]byte{b[1],'\n'});err!=nil{return err}
        if b[1]=='!' || b[1]=='s'{return nil}
    }
    return fmt.Errorf("too many events")
}
func main(){if run()!=nil{os.Exit(1)}}
