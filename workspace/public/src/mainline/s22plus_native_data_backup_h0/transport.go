// Fixed TLS service on inherited descriptors; never listens or opens media.
package main

import (
	"bytes"
	"crypto/ecdsa"
	"crypto/rand"
	"crypto/sha256"
	"crypto/tls"
	"encoding/binary"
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

// Measure two full client-confirmed encrypted transfers using RAM only.
func calibration(c *tls.Conn, nonce []byte) (uint64, error) {
	const sample = 16 << 20
	buf := make([]byte, 65536)
	if _, err := rand.Read(buf); err != nil {
		return 0, err
	}
	var floor uint64
	for i := 0; i < 2; i++ {
		h := sha256.New()
		h.Write(nonce)
		h.Write([]byte{byte(i)})
		started := time.Now()
		for n := 0; n < sample; n += len(buf) {
			if err := send(c, buf); err != nil {
				return 0, err
			}
			h.Write(buf)
		}
		if err := same(c, append([]byte("S22BKCAL"), h.Sum(nil)...)); err != nil {
			return 0, err
		}
		elapsed := time.Since(started).Nanoseconds()
		if elapsed <= 0 {
			return 0, fmt.Errorf("calibration duration")
		}
		rate := uint64(sample) * 1000000000 / uint64(elapsed)
		if i == 0 || rate < floor {
			floor = rate
		}
	}
	return floor * 2 / 3, nil
}
func run() error {
	// Accepted USB connection, private parent control socket and worker data pipe.
	raw := os.NewFile(3, "usb")
	ctl := os.NewFile(4, "owner")
	data := os.NewFile(5, "reader")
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
	if err = same(sc, []byte("S22BKREQ")); err != nil {
		return err
	}
	nonce := make([]byte, 32)
	if _, err = io.ReadFull(sc, nonce); err != nil {
		return err
	}
	if bytes.Equal(nonce, make([]byte, 32)) {
		return fmt.Errorf("empty challenge")
	}
	binding := sha256.Sum256(pair.Certificate[0])
	if err = send(sc, []byte("S22BKHEL"), binding[:], nonce, boot[:36]); err != nil {
		return err
	}
	route := make([]byte, 832)
	if _, err = io.ReadFull(ctl, route); err != nil {
		return err
	}
	attest := sha256.New()
	for _, field := range [][]byte{[]byte("S22-FYG8-USB-ROUTE-v1"), binding[:], nonce, boot[:36], route} {
		attest.Write(field)
	}
	routeSig, err := ecdsa.SignASN1(rand.Reader, pair.PrivateKey.(*ecdsa.PrivateKey), attest.Sum(nil))
	if err != nil {
		return err
	}
	if err = send(sc, []byte("S22BKMX1"), route, []byte{byte(len(routeSig))}, routeSig); err != nil {
		return err
	}
	rate, err := calibration(sc, nonce)
	if err != nil {
		return err
	}
	var measured [8]byte
	binary.BigEndian.PutUint64(measured[:], rate)
	if err = send(sc, []byte("S22BKRAT"), measured[:]); err != nil {
		return err
	}
	if err = same(sc, append([]byte("S22BKGO1"), nonce...)); err != nil {
		return err
	}
	if err = send(ctl, []byte("A"), measured[:]); err != nil {
		return err
	}
	if err = sc.SetDeadline(time.Now().Add(12 * time.Minute)); err != nil {
		return err
	}
	// Forward the four media-owner milestones before copying any payload.
	for stage := uint32(1); stage <= 4; stage++ {
		var row [32]byte
		if _, err = io.ReadFull(ctl, row[:]); err != nil {
			return err
		}
		if binary.LittleEndian.Uint32(row[:4]) != stage {
			return fmt.Errorf("media milestone order")
		}
		message := sha256.New()
		for _, field := range [][]byte{[]byte("S22-FYG8-UFS-PREP-v1"), binding[:], nonce, boot[:36], measured[:], row[:]} {
			message.Write(field)
		}
		sig, signErr := ecdsa.SignASN1(rand.Reader, pair.PrivateKey.(*ecdsa.PrivateKey), message.Sum(nil))
		if signErr != nil {
			return signErr
		}
		if err = send(sc, []byte("S22BKUF1"), row[:], []byte{byte(len(sig))}, sig); err != nil {
			return err
		}
		if err = send(ctl, []byte{'K'}); err != nil {
			return err
		}
		if binary.LittleEndian.Uint32(row[16:20]) != 0 {
			return fmt.Errorf("media preparation stopped")
		}
	}
	h := sha256.New()
	h.Write(binding[:])
	h.Write(nonce)
	h.Write(boot[:36])
	h.Write(measured[:])
	if _, err = io.Copy(io.MultiWriter(sc, h), data); err != nil {
		return err
	}
	// Only the parent has authority to issue the successful gate and completion bytes.
	final := make([]byte, 256)
	if _, err = io.ReadFull(ctl, final[:1]); err != nil {
		return err
	}
	size := int(final[0])
	if size < 8 {
		return fmt.Errorf("missing final gate")
	}
	if _, err = io.ReadFull(ctl, final[:size]); err != nil {
		return err
	}
	h.Write(final[:size])
	digest := h.Sum(nil)
	private, ok := pair.PrivateKey.(*ecdsa.PrivateKey)
	if !ok {
		return fmt.Errorf("server key type")
	}
	attestation := sha256.Sum256(append([]byte("S22-FYG8-BACKUP-FINAL-v1"), digest...))
	sig, err := ecdsa.SignASN1(rand.Reader, private, attestation[:])
	if err != nil {
		return err
	}
	if err = send(sc, []byte("S22BKGAT"), []byte{byte(size)}, final[:size], digest, []byte{byte(len(sig))}, sig); err != nil {
		return err
	}
	if err = same(sc, append([]byte("S22BKACK"), digest...)); err != nil {
		return err
	}
	if err = send(sc, []byte("S22BKEND"), digest); err != nil {
		return err
	}
	if err = sc.CloseWrite(); err != nil {
		return err
	}
	return send(ctl, []byte("C"))
}

func main() {
	if err := run(); err != nil {
		fmt.Fprintln(os.Stderr, "backup transport:", err)
		os.Exit(1)
	}
}
