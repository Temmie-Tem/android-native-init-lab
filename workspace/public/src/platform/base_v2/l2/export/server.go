// One sealed PAX snapshot per boot. No client-supplied path, command or key.
package main

import (
	"archive/tar"
	"bytes"
	"crypto/ed25519"
	"crypto/sha256"
	"crypto/tls"
	"encoding/binary"
	"encoding/hex"
	"encoding/json"
	"errors"
	"io"
	"net"
	"os"
	"time"
)

const chunk = 1 << 20
const limit = 384 * chunk

type manifest struct {
	Version int
	Boot    string
	Probe   string `json:",omitempty"`
	Gate    [5]uint32
	Bytes   int64
	SHA256  string
	Chunks  []string
	Files   [][]any
}

func check(ok bool) {
	if !ok {
		os.Exit(1)
	}
}

func snapshot(src *os.File) []byte {
	m := manifest{Version: 1, Boot: os.Args[1]}
	check(json.Unmarshal([]byte(os.Args[2]), &m.Gate) == nil && m.Gate[0] == 0 && m.Gate[1] > 0 && m.Gate[2] == 0)
	if len(os.Args) == 4 {
		m.Version, m.Probe = 2, os.Args[3]
		probe, err := hex.DecodeString(m.Probe)
		check(err == nil && len(probe) == 32 && string(probe[:4]) == "R1\x00\x01" &&
			binary.BigEndian.Uint32(probe[4:8]) > 0 && binary.BigEndian.Uint32(probe[8:12]) == 0)
	}
	st, err := src.Stat()
	check(err == nil && st.Size() > 0 && st.Size() <= limit)
	m.Bytes = st.Size()
	whole := sha256.New()
	buf := make([]byte, chunk)
	for off := int64(0); off < m.Bytes; off += chunk {
		data := buf[:min(chunk, m.Bytes-off)]
		_, err = src.ReadAt(data, off)
		check(err == nil)
		whole.Write(data)
		h := sha256.Sum256(data)
		m.Chunks = append(m.Chunks, hex.EncodeToString(h[:]))
	}
	m.SHA256 = hex.EncodeToString(whole.Sum(nil))
	r := tar.NewReader(io.NewSectionReader(src, 0, m.Bytes))
	var total int64
	for {
		h, err := r.Next()
		if err == io.EOF {
			break
		}
		check(err == nil && len(m.Files) < 20000 && len(h.Name) <= 4096 && len(h.Linkname) <= 4096 && h.Size >= 0 && h.Size <= limit-total)
		total += h.Size
		sum := ""
		switch h.Typeflag {
		case tar.TypeReg:
			hash := sha256.New()
			n, err := io.CopyBuffer(hash, r, buf)
			check(err == nil && n == h.Size)
			sum = hex.EncodeToString(hash.Sum(nil))
		case tar.TypeLink, tar.TypeSymlink, tar.TypeDir:
		default:
			os.Exit(1)
		}
		m.Files = append(m.Files, []any{h.Name, int(h.Typeflag), h.Uid, h.Gid, h.Mode, h.Size, h.ModTime.UnixNano(), h.Linkname, sum})
	}
	raw, err := json.Marshal(m)
	check(err == nil && len(raw) <= 8*chunk)
	return raw
}

// Authenticate before disclosing even the manifest. Only an aligned suffix
// may be requested. A broken transfer cannot trigger a second filesystem read.
func transfer(conn net.Conn, cfg *tls.Config, src *os.File, header []byte, budget *int64) bool {
	defer conn.Close()
	c := tls.Server(conn, cfg)
	if c.SetDeadline(time.Now().Add(10*time.Second)) != nil || c.Handshake() != nil || c.SetDeadline(time.Now().Add(20*time.Second)) != nil {
		return false
	}
	if _, err := c.Write(header); err != nil {
		return false
	}
	var index uint32
	if binary.Read(c, binary.BigEndian, &index) != nil {
		return false
	}
	off := int64(index) * chunk
	st, err := src.Stat()
	if err != nil || off >= st.Size() || st.Size()-off > *budget {
		return false
	}
	// A vanished TCP peer must leave time for a second route. Bound
	// each MiB of progress and the last acknowledgement independently
	// of the absolute service timer.
	for off < st.Size() {
		if c.SetDeadline(time.Now().Add(20*time.Second)) != nil {
			return false
		}
		want := min(chunk, st.Size()-off)
		n, err := io.Copy(c, io.NewSectionReader(src, off, want))
		*budget -= n
		if err != nil || n != want {
			return false
		}
		off += n
	}
	var ack [1]byte
	_, err = io.ReadFull(c, ack[:])
	return err == nil && ack[0] == 1
}

func main() {
	end := time.Now().Add(1200 * time.Second)
	time.AfterFunc(time.Until(end), func() { os.Exit(2) })
	cert, err := tls.LoadX509KeyPair("server.crt", "server.key")
	check(err == nil)
	pin, err := os.ReadFile("client.der")
	check(err == nil)
	cfg := &tls.Config{Certificates: []tls.Certificate{cert}, MinVersion: tls.VersionTLS13,
		ClientAuth: tls.RequireAnyClientCert, SessionTicketsDisabled: true,
		VerifyConnection: func(s tls.ConnectionState) error {
			if len(s.PeerCertificates) != 1 || !bytes.Equal(s.PeerCertificates[0].Raw, pin) {
				return errors.New("client")
			}
			return nil
		}}
	src := os.NewFile(3, "snapshot")
	body := snapshot(src)
	header := binary.BigEndian.AppendUint32(nil, uint32(len(body)))
	header = append(header, body...)
	header = append(header, ed25519.Sign(cert.PrivateKey.(ed25519.PrivateKey), body)...)
	budget := int64(3 * limit)
	incoming := connections()
	for i := 0; i < 12 && time.Now().Before(end); i++ {
		conn := <-incoming
		if transfer(conn, cfg, src, header, &budget) {
			return
		}
	}
	os.Exit(3)
}
