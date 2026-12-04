// Send the listener's lease or PID 1's final read-only release to the fixed LAN peer.
// No response is needed for the listener to serve connections.
package main

import (
	"bytes"
	"crypto/hmac"
	"crypto/sha256"
	"errors"
	"net"
	"os"
	"syscall"
	"time"
)

func announce() error {
	key, err := os.ReadFile("/run/net/lease-notice.key")
	if err != nil || len(key) != 32 {
		return errors.New("lease notice key")
	}
	peer, err := os.ReadFile("/run/net/lease-peer")
	if err != nil {
		return err
	}
	dst := net.ParseIP(string(peer)).To4()
	if dst == nil || !dst.IsPrivate() {
		return errors.New("lease notice peer")
	}
	boot, err := os.ReadFile("/proc/sys/kernel/random/boot_id")
	if err != nil || len(boot) != 37 || boot[36] != '\n' {
		return errors.New("lease notice boot")
	}
	iface, err := net.InterfaceByName("wlan0")
	if err != nil {
		return err
	}
	addrs, err := iface.Addrs()
	if err != nil {
		return err
	}
	var src net.IP
	for _, addr := range addrs {
		ip, subnet, err := net.ParseCIDR(addr.String())
		if err != nil {
			return err
		}
		if v := ip.To4(); v != nil {
			if src != nil || !v.IsPrivate() || !subnet.Contains(dst) || v.Equal(dst) {
				return errors.New("lease notice interface")
			}
			src = v
		}
	}
	if src == nil {
		return errors.New("no WLAN lease")
	}
	conn, err := net.ListenUDP("udp4", &net.UDPAddr{IP: src})
	if err != nil {
		return err
	}
	defer conn.Close()
	raw, err := conn.SyscallConn()
	if err != nil {
		return err
	}
	var bindErr error
	err = raw.Control(func(fd uintptr) {
		bindErr = syscall.SetsockoptString(int(fd), syscall.SOL_SOCKET, syscall.SO_BINDTODEVICE, iface.Name)
		if bindErr == nil {
			bindErr = syscall.SetsockoptInt(int(fd), syscall.SOL_SOCKET, syscall.SO_DONTROUTE, 1)
		}
	})
	if err != nil {
		return err
	}
	if bindErr != nil {
		return bindErr
	}
	tag := "S22LAN01"
	var release []byte
	if len(os.Args) == 2 && os.Args[1] == "released" {
		tag = "S22END01"
		release, err = os.ReadFile("/run/service-release")
		if err != nil || len(release) != 84 {
			return errors.New("service release record")
		}
	} else if len(os.Args) == 1 {
		release, err = os.ReadFile("/run/admitted-device")
		if err != nil || len(release) != 8 {
			return errors.New("protected partition identity")
		}
	} else {
		return errors.New("notice arguments")
	}
	body := bytes.Join([][]byte{[]byte(tag), boot[:36], src, dst, release}, nil)
	mac := hmac.New(sha256.New, key)
	mac.Write(body)
	packet := append(body, mac.Sum(nil)...)
	if err = conn.SetWriteDeadline(time.Now().Add(time.Second)); err != nil {
		return err
	}
	n, err := conn.WriteToUDP(packet, &net.UDPAddr{IP: dst, Port: 47650})
	if err != nil {
		return err
	}
	if n != len(packet) {
		return errors.New("short lease notice")
	}
	return nil
}

func main() {
	if announce() != nil {
		os.Exit(1)
	}
}
