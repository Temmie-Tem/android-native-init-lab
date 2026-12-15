package main

import (
	"bytes"
	"encoding/binary"
	"fmt"
	"io"
	"net"
	"os"
	"os/signal"
	"sync"
	"sync/atomic"
	"syscall"
	"time"
	"unsafe"
)

// Fixed ARM64 Linux UAPI offsets, checked by the cross-compiled layout test.
// Only the worker reads its own accepted TCP socket.
type Sample [12]int64

func nowMS() int64 {
	var ts syscall.Timespec
	if _, _, e := syscall.Syscall(syscall.SYS_CLOCK_GETTIME, 7, uintptr(unsafe.Pointer(&ts)), 0); e != 0 {
		panic(e)
	}
	return ts.Nano() / 1000000
}
func tcpInfo(fd uintptr, s *Sample) {
	var b [192]byte
	n := uint32(len(b))
	_, _, e := syscall.Syscall6(syscall.SYS_GETSOCKOPT, fd, syscall.IPPROTO_TCP, syscall.TCP_INFO,
		uintptr(unsafe.Pointer(&b[0])), uintptr(unsafe.Pointer(&n)), 0)
	if e != 0 || n < 148 {
		return
	}
	s[4] = 1
	s[5] = int64(binary.LittleEndian.Uint64(b[120:]))
	s[6] = u32(b[24:])
	s[7] = u32(b[144:])
	s[8] = u32(b[100:])
	s[9] = int64(b[3])
	s[10] = int64(b[0])
	s[11] = u32(b[8:])
}

func publish(raw syscall.RawConn, index, total, event int) {
	s := Sample{nowMS(), int64(index), int64(total), int64(event)}
	if raw != nil {
		raw.Control(func(fd uintptr) { tcpInfo(fd, &s) })
	}
	var b [96]byte
	for i, n := range s {
		binary.LittleEndian.PutUint64(b[8*i:], uint64(n))
	}
	// A missing, stalled or saturated receiver must never block application work.
	syscall.Sendto(3, b[:], syscall.MSG_DONTWAIT|syscall.MSG_NOSIGNAL, nil)
}
func serve(p Profile) {
	quit := make(chan os.Signal, 1)
	signal.Notify(quit, syscall.SIGTERM)
	l, e := net.ListenTCP("tcp4", &net.TCPAddr{IP: net.IPv4(10, 70, 1, 2), Port: 8080})
	check(e)
	defer l.Close()
	body := bytes.Repeat([]byte{'Z'}, bodySize)
	copy(body, p.Run)
	for i := 1; i <= p.Request; i++ {
		for {
			select {
			case <-quit:
				return
			default:
			}
			l.SetDeadline(time.Now().Add(100 * time.Millisecond))
			c, e := l.AcceptTCP()
			if e != nil {
				if ne, ok := e.(net.Error); ok && ne.Timeout() {
					publish(nil, i-1, 0, 0)
					continue
				}
				panic(e)
			}
			check(c.SetNoDelay(true))
			check(c.SetWriteBuffer(32768))
			c.SetDeadline(time.Now().Add(2 * time.Second))
			want := "GET /fixed HTTP/1.0\r\nConnection: close\r\n\r\n"
			b := make([]byte, len(want))
			_, e = io.ReadFull(c, b)
			check(e)
			if string(b) != want {
				panic("GET")
			}
			text := fmt.Sprintf("HTTP/1.0 200 OK\r\nContent-Length: %d\r\n\r\n", bodySize)
			_, e = io.WriteString(c, text)
			check(e)
			if i < p.Request {
				_, e = c.Write(body)
				check(e)
				check(c.Close())
				break
			}
			raw, e := c.SyscallConn()
			check(e)
			var accepted atomic.Int64
			accepted.Store(int64(len(text)))
			sampled := make(chan struct{})
			halt := make(chan struct{})
			go func() {
				defer close(sampled)
				for {
					select {
					case <-halt:
						return
					case <-time.After(100 * time.Millisecond):
						publish(raw, p.Request, int(accepted.Load()), 0)
					}
				}
			}()
			var writers sync.WaitGroup
			write := func(data []byte) {
				for len(data) > 0 {
					select {
					case <-halt:
						return
					default:
					}
					var n int
					var e error
					// Bounded nonblocking progress. Remain cancellable with a full send queue.
					check(raw.Control(func(fd uintptr) { n, e = syscall.Write(int(fd), data) }))
					if n > 0 {
						accepted.Add(int64(n))
						data = data[n:]
					}
					if e != nil && e != syscall.EAGAIN && e != syscall.EINTR {
						return
					}
					if n <= 0 {
						time.Sleep(5 * time.Millisecond)
					}
				}
			}
			write(body[:p.Cut])
			publish(raw, p.Request, int(accepted.Load()), 1)
			if p.Case == "frozen" {
				syscall.Kill(os.Getpid(), syscall.SIGSTOP)
			}
			if p.Case == "blackhole" {
				// Give the isolated host time to install an ingress drop at the cut.
				time.Sleep(450 * time.Millisecond)
				writers.Add(1)
				go func() { defer writers.Done(); write(body[p.Cut:]) }()
			}
			if p.Case == "flood" {
				for j := 0; j < 500; j++ {
					publish(raw, p.Request, int(accepted.Load()), 1)
					time.Sleep(3 * time.Millisecond)
				}
			}
			if p.Cut == bodySize && p.Case != "eof" {
				close(halt)
				<-sampled
				writers.Wait() // No active writer can race the last snapshot or close.
				publish(raw, p.Request, int(accepted.Load()), 2)
				check(c.Close())
				for {
					select {
					case <-quit:
						return
					case <-time.After(100 * time.Millisecond):
						publish(nil, p.Request, 0, 0)
					}
				}
			}
			<-quit
			close(halt)
			<-sampled
			writers.Wait() // No active writer can race the last snapshot or close.
			publish(raw, p.Request, int(accepted.Load()), 2)
			c.Close()
			return
		}
	}
}
