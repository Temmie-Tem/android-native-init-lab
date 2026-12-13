// Fixed TLS service on inherited descriptors; never listens or opens media.
package main

import (
	"bytes"
	"crypto/rand"
	"crypto/sha256"
	"crypto/tls"
"crypto/ecdsa"
	"encoding/pem"
	"fmt"
	"io"
	"net"
	"os"
	"time"
)

func same(r io.Reader, value []byte) error {
	data := make([]byte, len(value))
	if _, err := io.ReadFull(r, data); err != nil {
		return err
	}
	if !bytes.Equal(value, data) {
		return fmt.Errorf("protocol binding")
	}
	return nil
}
func send(w io.Writer, parts ...[]byte) error {
	for _, b := range parts {
		n, err := w.Write(b)
		if err != nil {
			return err
		}
		if n != len(b) {
			return io.ErrShortWrite
		}
	}
	return nil
}

// Relay bounded observations only. They never solicit or confer permission.
// The parent may close after a failure, including before the next step.
func control(ctl io.Reader, sc *tls.Conn, ctx []byte, expected byte) error {
    var frame [192]byte
    for count:=0; ;count++ {
        if _,err:=io.ReadFull(ctl,frame[:1]);err!=nil{return err}
        if frame[0]==expected{return nil}
        if frame[0]!=0xfe || count>=16{return fmt.Errorf("unexpected observation")}
        if _,err:=io.ReadFull(ctl,frame[1:]);err!=nil{return err}
        if err:=sc.SetWriteDeadline(time.Now().Add(2*time.Second));err!=nil{return err}
        packet:=append([]byte("W12DIAG1"),ctx...)
        if err:=send(sc,append(packet,frame[:]...));err!=nil{return err}
    }
}

func run() error {
	// Accepted USB connection, private parent control socket and worker data pipe.
	raw := os.NewFile(3, "usb")
	ctl := os.NewFile(4, "owner")
	conn, err := net.FileConn(raw)
	if err != nil {
		return err
	}
	raw.Close()
	defer conn.Close()
	pair, err := tls.LoadX509KeyPair("/identity/server.crt", "/identity/server.key")
	if err != nil {
		return err
	}
	pin, err := os.ReadFile("/identity/client.crt")
	if err != nil {
		return err
	}
	cert, _ := pem.Decode(pin)
	if cert == nil {
		return fmt.Errorf("client pin")
	}
	boot, err := os.ReadFile("/proc/sys/kernel/random/boot_id")
	if err != nil || len(boot) != 37 {
		return fmt.Errorf("boot ID")
	}
	sc := tls.Server(conn, &tls.Config{MinVersion: tls.VersionTLS13, MaxVersion: tls.VersionTLS13, Certificates: []tls.Certificate{pair}, ClientAuth: tls.RequireAnyClientCert, SessionTicketsDisabled: true,
		VerifyConnection: func(c tls.ConnectionState) error {
			if len(c.PeerCertificates) != 1 || !bytes.Equal(c.PeerCertificates[0].Raw, cert.Bytes) {
				return fmt.Errorf("wrong client")
			}
			return nil
		}})
	if err = sc.SetDeadline(time.Now().Add(25 * time.Second)); err != nil {
		return err
	}
	if err = sc.Handshake(); err != nil {
		return err
	}
	// The client challenge and a second fresh guest challenge bind this one grant.
    task, err := os.ReadFile("/identity/binding")
    if err != nil || len(task)!=32 { return fmt.Errorf("task") }
    if err=same(sc,[]byte("W12REQ01"));err!=nil{return err}
    input:=make([]byte,32)
    if _,err=io.ReadFull(sc,input);err!=nil{return err}
    fresh:=make([]byte,32)
    if _,err=rand.Read(fresh);err!=nil{return err}
    hello:=append([]byte("W12HEL01"),task...)
    hello=append(hello,input...);hello=append(hello,fresh...);hello=append(hello,boot[:36]...)
    route:=make([]byte,832)
    if _,err=io.ReadFull(ctl,route);err!=nil{return err}
    peer:=sha256.Sum256(pair.Certificate[0]); attest:=sha256.New()
    for _,field:=range [][]byte{[]byte("S22-FYG8-USB-ROUTE-v1"),peer[:],input,boot[:36],route}{attest.Write(field)}
    signature,err:=ecdsa.SignASN1(rand.Reader,pair.PrivateKey.(*ecdsa.PrivateKey),attest.Sum(nil))
    if err!=nil || len(signature)>255{return fmt.Errorf("route signature")}
    hello=append(hello,route...);hello=append(hello,byte(len(signature)));hello=append(hello,signature...)
    if err=send(sc,hello);err!=nil{return err}
    ctx:=sha256.Sum256(hello)
    if err=same(sc,append([]byte("W12ALLOW"),ctx[:]...));err!=nil{return err}
    if err=send(ctl,[]byte("A"));err!=nil{return err}
    for i:=byte(0);i<3;i++{
        if err=control(ctl,sc,ctx[:],i);err!=nil{return err}
        if err=sc.SetDeadline(time.Now().Add(8*time.Second));err!=nil{return err}
        if err=send(sc,[]byte("W12STEP1"),ctx[:],[]byte{i});err!=nil{return err}
        grant:=append([]byte("W12CONT1"),ctx[:]...);grant=append(grant,i)
        if err=same(sc,grant);err!=nil{return err}
        if err=send(ctl,[]byte{i});err!=nil{return err}
    }
    // W3: the guest asks for the authenticated fault-entry marker; the stall starts only after
    // the original host owner acknowledged it in this TLS session.
    if err=control(ctl,sc,ctx[:],'S');err!=nil{return err}
    if err=sc.SetDeadline(time.Now().Add(5*time.Second));err!=nil{return err}
    if err=send(sc,[]byte("W3STALL1"),ctx[:]);err!=nil{return err}
    if err=same(sc,append([]byte("W3STACK1"),ctx[:]...));err!=nil{return err}
    if err=send(ctl,[]byte("K"));err!=nil{return err}
    if err=control(ctl,sc,ctx[:],'E');err!=nil{return err}
    if err=sc.SetWriteDeadline(time.Now().Add(2*time.Second));err!=nil{return err}
    return send(sc,[]byte("W3ENTRY1"),ctx[:])
}
func main(){ if err:=run();err!=nil { os.Exit(1) } }
