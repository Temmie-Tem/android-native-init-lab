// Isolated dummy_hcd peer. Authenticate the historical relay and stop at hello.
// Sends no station command, service permit or other post-authentication data.
package main

import (
	"bytes"
	"crypto/ecdsa"
	"crypto/rand"
	"crypto/sha256"
	"crypto/tls"
	"crypto/x509"
	"fmt"
	"io"
	"net"
	"os"
	"strings"
	"time"
)

func check(ok bool) {
	if !ok {
		panic("VM peer mismatch")
	}
}
func read(name string) []byte {
	b, err := os.ReadFile(name)
	check(err == nil)
	return b
}
func main() {
	check(len(os.Args) == 5 && len(read("/regression-vm")) > 0)
	_, wrong := os.Stat("/wrong-tls")
	path := "/identity/client.crt"
	if wrong == nil {
		path = "/own.crt"
	}
	client, err := tls.LoadX509KeyPair(path, "/identity/client.key")
	check(err == nil)
	roots := x509.NewCertPool()
	check(roots.AppendCertsFromPEM(read("/identity/server.crt")))
	local := &net.TCPAddr{IP: net.ParseIP(os.Args[1])}
	c, err := net.DialTCP("tcp4", local, &net.TCPAddr{IP: net.ParseIP(os.Args[2]), Port: 47649})
	check(err == nil)
	fmt.Println("VM_TCP")
	defer c.Close()
	check(c.SetDeadline(time.Now().Add(8*time.Second)) == nil)
	sc := tls.Client(c, &tls.Config{MinVersion: tls.VersionTLS13, MaxVersion: tls.VersionTLS13,
		Certificates: []tls.Certificate{client}, RootCAs: roots, ServerName: "regression.invalid",
		VerifyConnection: func(cs tls.ConnectionState) error {
			if cs.DidResume || len(cs.PeerCertificates) != 1 {
				return fmt.Errorf("unexpected VM certificate")
			}
			return nil
		}})
	check(sc.Handshake() == nil)
	auth := sc.ConnectionState().PeerCertificates[0]
	nonce := make([]byte, 32)
	_, err = rand.Read(nonce)
	check(err == nil)
	n, err := sc.Write(append([]byte(os.Args[3]), nonce...))
	check(n == 40 && err == nil)
	b := make([]byte, 973)
	_, err = io.ReadFull(sc, b)
	if wrong == nil {
		check(err != nil && (strings.Contains(err.Error(), "remote error: tls:") || strings.Contains(err.Error(), "bad certificate")))
		fmt.Println("VM_TLS_REJECT")
		return
	}
	check(err == nil && string(b[:8]) == os.Args[4] && bytes.Equal(b[8:40], read("/identity/binding")) &&
		bytes.Equal(b[40:72], nonce) && !bytes.Equal(b[72:104], make([]byte, 32)) &&
		bytes.Equal(b[104:140], bytes.TrimSpace(read("/proc/sys/kernel/random/boot_id"))))
	check(b[972] > 0 && b[972] <= 80)
	signature := make([]byte, int(b[972]))
	_, err = io.ReadFull(sc, signature)
	check(err == nil)
	p := sha256.Sum256(auth.Raw)
	h := sha256.New()
	for _, v := range [][]byte{[]byte("S22-FYG8-USB-ROUTE-v1"), p[:], nonce, b[104:140], b[140:972]} {
		h.Write(v)
	}
	check(ecdsa.VerifyASN1(auth.PublicKey.(*ecdsa.PublicKey), h.Sum(nil), signature))
	fmt.Println("VM_AUTH_NO_PERMIT")
}
