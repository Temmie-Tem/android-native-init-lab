package main

import (
	"net"
	"os"
)

// Both listeners were bound to a specific local address and interface before
// dropping privileges. Serve at most one connection at a time across links.
func connections() <-chan net.Conn {
	incoming := make(chan net.Conn)
	for _, fd := range []uintptr{4, 5} {
		f := os.NewFile(fd, "listen")
		listener, err := net.FileListener(f)
		check(err == nil)
		f.Close()
		go func() {
			for {
				conn, err := listener.Accept()
				if err != nil {
					return
				}
				incoming <- conn
			}
		}()
	}
	return incoming
}
