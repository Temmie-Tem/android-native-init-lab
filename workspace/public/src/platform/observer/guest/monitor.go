package main

import (
	"encoding/binary"
	"encoding/json"
	"net"
	"os"
	"strconv"
	"strings"
	"syscall"
	"time"
	"unsafe"
)

func queued(t *net.TCPConn) int32 {
	r, e := t.SyscallConn()
	if e != nil {
		return 1 << 30
	}
	var n int32
	if r.Control(func(fd uintptr) {
		_, _, code := syscall.Syscall(syscall.SYS_IOCTL, fd, syscall.TIOCOUTQ, uintptr(unsafe.Pointer(&n)))
		if code != 0 {
			n = 1 << 30
		}
	}) != nil {
		return 1 << 30
	}
	return n
}
func stat(k string) int64 {
	b, e := os.ReadFile("/sys/class/net/" + os.Getenv("LAB_LAN") + "/" + k)
	if e != nil {
		return -1
	}
	v, e := strconv.ParseInt(strings.TrimSpace(string(b)), 10, 64)
	if e != nil || v < 0 {
		return -1
	}
	return v
}

func observe(p Profile) {
	syscall.Setpriority(syscall.PRIO_PROCESS, 0, 10)
	sock, tcp := connect(p, "observe", 4413)
	defer sock.Close()
	var last Sample
	var seq, drops int64
	var history []int64
	var previousRetrans int64
	next := nowMS()
	var first int64
	for {
		var event int64
		for j := 0; j < 64; j++ {
			var b [96]byte
			n, _, err := syscall.Recvfrom(3, b[:], syscall.MSG_DONTWAIT)
			if n != len(b) || err != nil {
				break
			}
			for i := range last {
				last[i] = int64(binary.LittleEndian.Uint64(b[8*i:]))
			}
			if last[3] > 0 {
				event = last[3]
			}
			if last[8] > previousRetrans && event == 0 {
				event = 3
			}
			previousRetrans = last[8]
		}
		now := nowMS() // one timestamp for cadence, freshness and the emitted frame
		for len(history) > 0 && history[0]+10000 <= now {
			history = history[1:]
		}
		if now >= next || (event != 0 && (len(history) < 3 || (event == 2 && len(history) < 4))) {
			if now >= next {
				next = now + 1000
				event = 0
			} else {
				history = append(history, now)
			}
			seq++
			if seq == 1 {
				first = now
			}
			if queued(tcp) > 1536 {
				drops++
				continue
			}
			if last[0] == 0 || now-last[0] > 500 {
				last = Sample{}
			}
			// Fields 20..24 are explicitly unavailable in this guest. No log text.
			frame := [25]int64{seq, now, drops, event, last[0], last[1], last[2], last[4], last[5],
				last[6], last[7], last[8], last[9], last[10], last[11], stat("statistics/tx_bytes"),
				stat("statistics/rx_bytes"), stat("statistics/tx_errors"), stat("carrier"), stat("statistics/rx_errors"),
				-1, -1, -1, -1, -1}
			if p.Case == "invalid" && seq == 2 {
				// VM fault: a syntactically valid frame at an impossible regular cadence.
				frame[1] = first + 994
				frame[4] = frame[1] - 10
			}
			b, e := json.Marshal(frame)
			check(e)
			if len(b) > 510 {
				return
			}
			sock.SetWriteDeadline(time.Now().Add(150 * time.Millisecond))
			// Never resume a failed TLS write, even if the stream accepted a prefix.
			if n, e := sock.Write(append(b, '\n')); e != nil || n != len(b)+1 {
				return
			}
		}
		time.Sleep(20 * time.Millisecond)
	}
}
