package main

import (
	"bufio"
	"fmt"
	"net"
	"testing"
	"time"
)

// An accepted STEP can be in flight when cleanup finishes. The supervisor must
// see it before allowing a terminal frame. No device or live network needed.
func TestAckAndFinish(t *testing.T) {
	for i := 0; i < 50; i++ {
		guest, host := net.Pipe()
		pulse := make(chan int)
		finish := make(chan string)
		release := make(chan struct{})
		exit := make(chan bool, 1)
		go control(Profile{}, guest, pulse, finish, release, exit)
		host.SetDeadline(time.Now().Add(2 * time.Second))
		reader := bufio.NewReader(host)
		if s, err := reader.ReadString('\n'); err != nil || s != "STEP 0\n" {
			t.Fatal("STEP", err)
		}
		if _, err := fmt.Fprintln(host, "CONT 0"); err != nil {
			t.Fatal(err)
		}
		time.Sleep(5 * time.Millisecond)
		select {
		case finish <- "NORMAL":
			t.Fatal("terminal accepted before STEP was recorded")
		case n := <-pulse:
			if n != 0 {
				t.Fatal("wrong turn")
			}
		case <-time.After(time.Second):
			t.Fatal("pulse hung")
		}
		select {
		case finish <- "NORMAL":
		case <-time.After(time.Second):
			t.Fatal("terminal hung")
		}
		close(release)
		if s, err := reader.ReadString('\n'); err != nil || s != "FINAL 0 NORMAL\n" {
			t.Fatal("FINAL", err)
		}
		if !<-exit {
			t.Fatal("control did not close")
		}
		host.Close()
	}
}

func TestCancelBinding(t *testing.T) {
	p := Profile{Run: "run", Boot: "boot", Nonce: "nonce", Request: 8}
	for _, s := range []string{"CANCEL run wrong nonce 8\n", "CANCEL run boot wrong 8\n", "CANCEL run boot nonce 7\n", "CANCEL run boot nonce 8\n"} {
		guest, host := net.Pipe()
		events := make(chan bool, 2)
		done := make(chan struct{})
		go func() { cancelReader(p, guest, events); close(done) }()
		host.SetDeadline(time.Now().Add(time.Second))
		fmt.Fprint(host, s+s)
		host.Close()
		<-done
		if (s == "CANCEL run boot nonce 8\n") != (len(events) == 1) || len(events) > 1 {
			t.Fatal("unexpected cancel")
		}
	}
}
