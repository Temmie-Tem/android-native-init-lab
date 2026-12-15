// Two independent, single-use authenticated USB connections on inherited
// listeners. No additional authority on the existing heartbeat stream.
package main

import (
	"bytes"
	"crypto/tls"
	"encoding/pem"
	"fmt"
	"io"
	"net"
	"os"
	"syscall"
	"time"
)

func init() {
	if len(os.Args) == 2 && (os.Args[0] == "observe" || os.Args[0] == "cancel") {
		if side(os.Args[0], os.Args[1]) != nil {
			os.Exit(2)
		}
		os.Exit(0)
	}
}
func side(role, host string) error {
	raw := os.NewFile(3, "usb")
	sock, e := net.FileListener(raw)
	raw.Close()
	if e != nil {
		return e
	}
	defer sock.Close()
	if e = sock.(*net.TCPListener).SetDeadline(time.Now().Add(40 * time.Second)); e != nil {
		return e
	}
	peer, e := sock.Accept()
	if e != nil {
		return e
	}
	defer peer.Close()
	sock.Close()
	if !peer.RemoteAddr().(*net.TCPAddr).IP.Equal(net.ParseIP(host)) {
		return fmt.Errorf("wrong peer")
	}
	path := "/identity/" + role + "-"
	cert, e := tls.LoadX509KeyPair(path+"server.crt", path+"server.key")
	if e != nil {
		return e
	}
	b, e := os.ReadFile(path + "client.crt")
	if e != nil {
		return e
	}
	pin, rest := pem.Decode(b)
	if pin == nil || len(rest) > 0 {
		return fmt.Errorf("peer certificate")
	}
	boot, e := os.ReadFile("/proc/sys/kernel/random/boot_id")
	if e != nil || len(boot) != 37 || boot[36] != '\n' {
		return fmt.Errorf("boot")
	}
	proto := "svc1-" + role
	conn := tls.Server(peer, &tls.Config{MinVersion: tls.VersionTLS13, MaxVersion: tls.VersionTLS13,
		Certificates: []tls.Certificate{cert}, ClientAuth: tls.RequireAnyClientCert, NextProtos: []string{proto},
		SessionTicketsDisabled: true, VerifyConnection: func(s tls.ConnectionState) error {
			if s.NegotiatedProtocol != proto || len(s.PeerCertificates) != 1 || !bytes.Equal(s.PeerCertificates[0].Raw, pin.Bytes) {
				return fmt.Errorf("binding")
			}
			return nil
		}})
	if e = conn.SetDeadline(time.Now().Add(5 * time.Second)); e != nil {
		return e
	}
	if _, e = conn.Write(append([]byte("SVO1"), boot...)); e != nil {
		return e
	}
	if role == "cancel" {
		if e = conn.SetReadDeadline(time.Now().Add(320 * time.Second)); e != nil {
			return e
		}
		expect := append([]byte("END1"), boot...)
		msg := make([]byte, len(expect))
		if _, e = io.ReadFull(conn, msg); e != nil || !bytes.Equal(msg, expect) {
			return fmt.Errorf("cancel binding")
		}
		return syscall.Sendto(4, []byte{'C'}, syscall.MSG_DONTWAIT|syscall.MSG_NOSIGNAL, nil)
	}
	tcp := peer.(*net.TCPConn)
	if e = tcp.SetWriteBuffer(2048); e != nil {
		return e
	}
	if e = tcp.SetNoDelay(true); e != nil {
		return e
	}
	fd := os.NewFile(4, "samples")
	defer fd.Close()
	data := make([]byte, 225)
	for i := 0; i < 1200; i++ {
		n, err := fd.Read(data)
		if n != 224 || err != nil {
			return fmt.Errorf("sample")
		}
		if err = conn.SetWriteDeadline(time.Now().Add(200 * time.Millisecond)); err != nil {
			return err
		}
		if n, err = conn.Write(data[:224]); err != nil || n != 224 {
			return fmt.Errorf("closed")
		}
	}
	return nil
}
