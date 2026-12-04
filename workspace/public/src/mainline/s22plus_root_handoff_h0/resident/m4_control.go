// M4 fixed two-boot exchange. FD 3 is an accepted USB connection; FD 4 belongs
// to the RAM supervisor. This process cannot open a UFS window or reboot.
package main

import (
	"bytes"
	"crypto/ecdsa"
	"crypto/rand"
	"crypto/sha256"
	"crypto/tls"
	"encoding/binary"
	"encoding/pem"
	"errors"
	"fmt"
	"io"
	"net"
	"os"
	"time"
)

func readN(r io.Reader, n int) ([]byte, error) {
	b := make([]byte, n)
	_, err := io.ReadFull(r, b)
	return b, err
}

func send(w io.Writer, data []byte) error {
	n, err := w.Write(data)
	if err == nil && n != len(data) {
		return io.ErrShortWrite
	}
	return err
}

func expect(r io.Reader, b []byte) error {
	v, err := readN(r, len(b))
	if err != nil {
		return err
	}
	if !bytes.Equal(b, v) {
		return errors.New("wrong stage or binding")
	}
	return nil
}

func joined(parts ...[]byte) []byte { return bytes.Join(parts, nil) }

func attest(c io.Writer, key *ecdsa.PrivateKey, message, label, body []byte) error {
	h := sha256.Sum256(message)
	sig, err := ecdsa.SignASN1(rand.Reader, key, h[:])
	if err != nil {
		return err
	}
	return send(c, joined(label, body, []byte{byte(len(sig))}, sig))
}

// Cert/key and exact DER client pin are the same trust model as the USB backup
// transport. Each M4 candidate uses a fresh pair, also pinned by the host.
func serve(usb, parent net.Conn, pair tls.Certificate, clientDER, boot []byte) error {
	cfg := &tls.Config{Certificates: []tls.Certificate{pair}, MinVersion: tls.VersionTLS13, MaxVersion: tls.VersionTLS13,
		ClientAuth: tls.RequireAnyClientCert, SessionTicketsDisabled: true,
		VerifyConnection: func(s tls.ConnectionState) error {
			if len(s.PeerCertificates) != 1 || !bytes.Equal(s.PeerCertificates[0].Raw, clientDER) {
				return errors.New("client certificate")
			}
			return nil
		}}
	c := tls.Server(usb, cfg)
	// One total connection bound includes all parent and network operations.
	end := time.Now().Add(245 * time.Second)
	if err := c.SetDeadline(end); err != nil {
		return err
	}
	if err := parent.SetDeadline(end); err != nil {
		return err
	}
	if err := c.Handshake(); err != nil {
		return err
	}
	key, ok := pair.PrivateKey.(*ecdsa.PrivateKey)
	if !ok || key.Curve.Params().BitSize != 256 || len(boot) != 36 {
		return errors.New("key or boot identity")
	}
	if err := expect(c, []byte("M4START1")); err != nil {
		return err
	}
	request, err := readN(c, 64) // task digest, new challenge
	if err != nil {
		return err
	}
	if bytes.Equal(request[:32], make([]byte, 32)) || bytes.Equal(request[32:], make([]byte, 32)) {
		return errors.New("empty binding")
	}
	peer := sha256.Sum256(pair.Certificate[0])
	context := joined([]byte("S22-FYG8-M4-v1"), peer[:], request, boot)
	if err = send(c, joined([]byte("M4HELLO1"), peer[:], request, boot)); err != nil {
		return err
	}
	route, err := readN(parent, 832)
	if err != nil {
		return err
	}
	err = attest(c, key, joined([]byte("S22-FYG8-USB-ROUTE-v1"), peer[:], request[32:], boot, route), []byte("S22BKMX1"), route)
	if err != nil {
		return err
	}

	// The first host message selects protected media admission, never an RW mount.
	if err = expect(c, []byte("M4MEDIA1")); err != nil {
		return err
	}
	selection, err := readN(c, 167)
	if err != nil {
		return err
	} // phase, partition binding, first block, expected 102-byte value
	phase := selection[0]
	if phase != 'A' && phase != 'B' {
		return errors.New("invalid phase")
	}
	if err = send(parent, joined([]byte("M4MEDIA1"), request, boot, selection)); err != nil {
		return err
	}
	if err = expect(parent, []byte("M4READY1")); err != nil {
		return err
	}
	ready, err := readN(parent, 84)
	if err != nil {
		return err
	}
	ctx := joined(context, selection)
	if err = attest(c, key, joined(ctx, []byte("M4READY1"), ready), []byte("M4READY1"), ready); err != nil {
		return err
	}
	permit := []byte("M4READ01")
	if phase == 'A' {
		permit = []byte("M4WRITE1")
	}
	// Exact transcript prevents substituting a permit from another stage/boot.
	binding := sha256.Sum256(joined(ctx, ready))
	grant := joined(permit, binding[:])
	if phase == 'A' {
		// The kernel takes an absolute BOOTTIME limit. Transport delay must
		// consume the window rather than starting a fresh 60 seconds on arrival.
		stamp := binary.BigEndian.Uint64(ready[76:])
		if stamp < 60000 || stamp >= 495000 {
			return errors.New("write permit guest time")
		}
		grant = binary.BigEndian.AppendUint64(grant, stamp+60000)
	}
	if err = expect(c, grant); err != nil {
		return err
	}
	if err = send(parent, grant); err != nil {
		return err
	}
	if err = expect(parent, []byte("M4CLOSE1")); err != nil {
		return err
	}
	closed, err := readN(parent, 120)
	if err != nil {
		return err
	}
	msg := joined(ctx, ready, permit, []byte("M4CLOSE1"), closed)
	if err = attest(c, key, msg, []byte("M4CLOSE1"), closed); err != nil {
		return err
	}
	action := []byte("M4RETURN")
	if phase == 'A' {
		action = []byte("M4REBOOT")
	}
	h := sha256.Sum256(msg)
	if err = expect(c, joined(action, h[:])); err != nil {
		return err
	}
	return send(parent, joined(action, h[:]))
}

func run() error {
	asConn := func(fd uintptr) (net.Conn, error) {
		f := os.NewFile(fd, "m4")
		if f == nil {
			return nil, errors.New("missing descriptor")
		}
		defer f.Close()
		return net.FileConn(f)
	}
	c, e := asConn(3)
	if e != nil {
		return e
	}
	defer c.Close()
	p, e := asConn(4)
	if e != nil {
		return e
	}
	defer p.Close()
	pair, e := tls.LoadX509KeyPair("/identity/server.crt", "/identity/server.key")
	if e != nil {
		return e
	}
	raw, e := os.ReadFile("/identity/client.crt")
	if e != nil {
		return e
	}
	pin, rest := pem.Decode(raw)
	if pin == nil || pin.Type != "CERTIFICATE" || len(bytes.TrimSpace(rest)) != 0 {
		return errors.New("invalid pin")
	}
	b, e := os.ReadFile("/proc/sys/kernel/random/boot_id")
	if e != nil || len(b) != 37 || b[36] != '\n' {
		return errors.New("boot ID")
	}
	return serve(c, p, pair, pin.Bytes, b[:36])
}

func main() {
	if err := run(); err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
}
