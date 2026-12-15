// Diskless ARM64 virt only. This init contains no phone, flash or reset transport.
package main

import (
	"bufio"
	"bytes"
	"crypto/sha256"
	"crypto/tls"
	"crypto/x509"
	"encoding/binary"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"io"
	"net"
	"os"
	"os/exec"
	"strings"
	"syscall"
	"time"
	"unsafe"
)

const bodySize = 1 << 20
const beat = 5 * time.Second
const expiry = 32 * time.Second
const grace = 2 * time.Second

type Credential struct{ Cert, Key, CA, Pin string }
type Profile struct {
	Run, Boot, Case, Nonce string
	Seconds, Cut, Request  int
	Cred                   map[string]Credential
}

var serial *os.File
var epoch = time.Now()

func stamp() int64  { return time.Since(epoch).Milliseconds() }
func note(s string) { fmt.Fprintf(serial, "OBS1 %d %s\n", stamp(), s) }
func check(err error) {
	if err != nil {
		panic(err)
	}
}

func iface(name string, op uintptr, data []byte) error {
	fd, e := syscall.Socket(syscall.AF_INET, syscall.SOCK_DGRAM, 0)
	if e != nil {
		return e
	}
	defer syscall.Close(fd)
	var req [40]byte
	copy(req[:16], name)
	copy(req[16:], data)
	_, _, code := syscall.Syscall(syscall.SYS_IOCTL, uintptr(fd), op, uintptr(unsafe.Pointer(&req)))
	if code != 0 {
		return code
	}
	return nil
}
func network() {
	// Match using the last octet of the synthetic QEMU MAC, not enumeration order.
	for i := 0; i < 100; i++ {
		names, err := net.Interfaces()
		if err == nil && len(names) == 3 {
			var seen [3]bool
			for _, n := range names {
				if len(n.HardwareAddr) != 6 {
					continue
				}
				id := n.HardwareAddr[5]
				if id < 1 || id > 2 || seen[id] {
					panic("not lab taps")
				}
				seen[id] = true
				check(iface(n.Name, syscall.SIOCSIFADDR, []byte{2, 0, 0, 0, 10, 70, id, 2}))
				check(iface(n.Name, syscall.SIOCSIFNETMASK, []byte{2, 0, 0, 0, 255, 255, 255, 252}))
				check(iface(n.Name, syscall.SIOCSIFFLAGS, []byte{1, 0}))
				if id == 1 {
					check(os.Setenv("LAB_LAN", n.Name))
				}
			}
			if seen[1] && seen[2] {
				return
			}
		}
		time.Sleep(50 * time.Millisecond)
	}
	panic("no lab taps")
}

func connect(p Profile, role string, port int) (*tls.Conn, *net.TCPConn) {
	k := p.Cred[role]
	cert, e := tls.X509KeyPair([]byte(k.Cert), []byte(k.Key))
	check(e)
	roots := x509.NewCertPool()
	if !roots.AppendCertsFromPEM([]byte(k.CA)) {
		panic("CA")
	}
	proto := "lab1-" + role
	conf := &tls.Config{Certificates: []tls.Certificate{cert}, RootCAs: roots, ServerName: "host." + role + ".invalid",
		MinVersion: tls.VersionTLS13, MaxVersion: tls.VersionTLS13, NextProtos: []string{proto},
		VerifyConnection: func(c tls.ConnectionState) error {
			digest := sha256.Sum256(c.PeerCertificates[0].Raw)
			if c.NegotiatedProtocol != proto || hex.EncodeToString(digest[:]) != k.Pin {
				return fmt.Errorf("unexpected host")
			}
			return nil
		}}
	d := net.Dialer{Timeout: 3 * time.Second, LocalAddr: &net.TCPAddr{IP: net.IPv4(10, 70, 2, 2)}}
	raw, e := d.Dial("tcp4", fmt.Sprintf("10.70.2.1:%d", port))
	check(e)
	tcp := raw.(*net.TCPConn)
	check(tcp.SetNoDelay(true))
	if role == "observe" {
		check(tcp.SetWriteBuffer(2048))
	}
	conn := tls.Client(tcp, conf)
	check(conn.SetDeadline(time.Now().Add(5 * time.Second)))
	check(conn.Handshake())
	_, e = fmt.Fprintf(conn, "LAB1 %s %s %s\n", role, p.Run, p.Boot)
	check(e)
	check(conn.SetDeadline(time.Time{}))
	return conn, tcp
}

// Worker and monitor receive only their own inputs. No executable or path comes from a recipe.
func child(role string, p Profile, file *os.File) *exec.Cmd {
	if role == "monitor" {
		p.Cred = map[string]Credential{"observe": p.Cred["observe"]}
	} else {
		p.Cred = nil
	}
	p.Nonce = ""
	raw, e := json.Marshal(p)
	check(e)
	cmd := exec.Command("/init", role)
	cmd.Stdin = bytes.NewReader(raw)
	// Only PID 1 owns the VM terminal.
	cmd.ExtraFiles = []*os.File{file}
	uid := uint32(65534)
	if role == "monitor" {
		uid = 65533
	}
	cmd.SysProcAttr = &syscall.SysProcAttr{Credential: &syscall.Credential{Uid: uid, Gid: uid}, Pdeathsig: syscall.SIGKILL}
	check(cmd.Start())
	check(file.Close())
	return cmd
}

func cancelReader(p Profile, c net.Conn, req chan<- bool) {
	defer c.Close()
	// One read, one sole request. No action on EOF, replay, an acknowledgement or a diagnostic.
	want := fmt.Sprintf("CANCEL %s %s %s %d\n", p.Run, p.Boot, p.Nonce, p.Request)
	b := make([]byte, len(want))
	if _, err := io.ReadFull(c, b); err == nil && string(b) == want {
		req <- true
	}
}
func control(p Profile, c net.Conn, pulses chan<- int, finish <-chan string, released <-chan struct{}, exited chan<- bool) {
	ok := false
	defer func() { c.Close(); exited <- ok }()
	r := bufio.NewReaderSize(c, 128)
	for i := 0; ; i++ {
		next := time.Now().Add(beat)
		c.SetDeadline(time.Now().Add(2 * time.Second))
		if _, err := fmt.Fprintf(c, "STEP %d\n", i); err != nil {
			return
		}
		b, err := r.ReadSlice('\n')
		if err != nil || string(b) != fmt.Sprintf("CONT %d\n", i) {
			return
		}
		pulses <- i
		select {
		case <-time.After(time.Until(next)):
		case kind := <-finish:
			<-released // Only PID 1 can commit VM_D_REQUEST.
			if p.Case == "missing-final" {
				return
			}
			c.SetWriteDeadline(time.Now().Add(300 * time.Millisecond))
			_, err = fmt.Fprintf(c, "FINAL %d %s\n", i, kind)
			ok = err == nil
			return
		}
	}
}

func run(p Profile) {
	network()
	id, e := os.ReadFile("/proc/sys/kernel/random/boot_id")
	check(e)
	p.Boot = strings.ReplaceAll(strings.TrimSpace(string(id)), "-", "")
	if len(p.Boot) != 32 {
		panic("boot")
	}
	note("START " + p.Run + " " + p.Boot)
	controlConn, _ := connect(p, "control", 4411)
	workConn, _ := connect(p, "work", 4412)
	pair, e := syscall.Socketpair(syscall.AF_UNIX, syscall.SOCK_DGRAM|syscall.SOCK_CLOEXEC|syscall.SOCK_NONBLOCK, 0)
	check(e)
	rx, tx := os.NewFile(uintptr(pair[0]), "rx"), os.NewFile(uintptr(pair[1]), "tx")
	var monitor *exec.Cmd
	if p.Case != "disabled" {
		monitor = child("monitor", p, rx)
		go monitor.Wait()
	} else {
		rx.Close()
	}
	worker := child("worker", p, tx)
	done := make(chan error, 1)
	go func() { done <- worker.Wait() }()
	request := make(chan bool, 1)
	go cancelReader(p, workConn, request)
	// An in-flight STEP must rendezvous with the supervisor before it can accept finish.
	pulses := make(chan int)
	finish := make(chan string)
	var deliver chan string
	released := make(chan struct{})
	exited := make(chan bool, 1)
	go control(p, controlConn, pulses, finish, released, exited)
	stop := time.After(time.Duration(p.Seconds) * time.Second)
	until := time.Now().Add(expiry)
	guard := time.NewTimer(expiry)
	var cleanup <-chan time.Time
	var cleanupEnd time.Time
	var obsLoss <-chan time.Time
	if p.Case == "observer-loss" {
		obsLoss = time.After(3 * time.Second)
	}
	kind := ""
	failed := false
	// This timer is a VM model. Only matching control replies feed it.
	// The VM also has an independent outer process deadline.
	for {
		select {
		case <-obsLoss:
			monitor.Process.Signal(syscall.SIGSTOP)
			obsLoss = nil
		case <-guard.C:
			note("GUARD_EXPIRED")
			return
		case n := <-pulses:
			if !failed && time.Now().Before(until) {
				until = time.Now().Add(expiry)
				guard.Reset(expiry)
				note(fmt.Sprintf("ACK %d", n))
			}
		case <-exited:
			failed = true
			note("CONTROL_LOST")
		case <-request:
			if !failed && kind == "" {
				kind = "CANCEL"
				note("CANCEL")
				worker.Process.Signal(syscall.SIGTERM)
				cleanupEnd = time.Now().Add(grace)
				cleanup = time.After(grace)
			}
		case <-stop:
			if !failed && kind == "" {
				kind = "NORMAL"
				note("NORMAL")
				worker.Process.Signal(syscall.SIGTERM)
				cleanupEnd = time.Now().Add(grace)
				cleanup = time.After(grace)
			}
		case <-cleanup:
			deliver = nil
			failed = true
			note("CLEANUP_TIMEOUT")
			controlConn.NetConn().Close()
		case err := <-done:
			if failed || err != nil || kind == "" || !time.Now().Before(cleanupEnd) || !time.Now().Before(until) {
				failed = true
				note("WORKER_LOST")
				controlConn.NetConn().Close()
				continue
			}
			note("QUIESCED")
			// No real disk, release, watchdog or D command exists here.
			note("VM_SEAL")
			deliver = finish
		case deliver <- kind:
			deliver = nil
			if failed || !time.Now().Before(cleanupEnd) || !time.Now().Before(until) {
				failed = true
				continue
			}
			note("VM_D_REQUEST")
			close(released)
			select {
			case ok := <-exited:
				if ok {
					note("FINAL_SENT")
				} else {
					note("NO_FINAL")
				}
			case <-time.After(time.Second):
				note("NO_FINAL")
			}
			return
		}
	}
}
func main() {
	if len(os.Args) == 2 {
		var p Profile
		check(json.NewDecoder(os.Stdin).Decode(&p))
		switch os.Args[1] {
		case "monitor":
			observe(p)
		case "worker":
			serve(p)
		}
		return
	}
	if os.Getpid() != 1 {
		os.Exit(91)
	}
	var e error
	serial, e = os.OpenFile("/serial", os.O_WRONLY, 0)
	check(e)
	defer func() {
		if r := recover(); r != nil {
			fmt.Fprintf(serial, "ERROR %v\n", r)
		}
		syscall.Reboot(syscall.LINUX_REBOOT_CMD_POWER_OFF)
		select {}
	}()
	for _, s := range []string{"proc", "sys", "dev"} {
		check(os.MkdirAll("/"+s, 0755))
	}
	check(syscall.Mount("proc", "/proc", "proc", 0, ""))
	check(syscall.Mount("sysfs", "/sys", "sysfs", 0, ""))
	check(syscall.Mount("devtmpfs", "/dev", "devtmpfs", 0, ""))
	var p Profile
	raw, e := os.ReadFile("/study")
	check(e)
	check(os.Remove("/study"))
	check(json.Unmarshal(raw, &p))
	clear(raw)
	check(os.Chmod("/init", 0555))
	run(p)
	// Let pending VM tap packets drain after the terminal decision. No guest ACK is required.
	time.Sleep(150 * time.Millisecond)
}

func u32(b []byte) int64 { return int64(binary.LittleEndian.Uint32(b)) }
