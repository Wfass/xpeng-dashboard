// icm-agent: tiny meter->head-unit telemetry sender (static, no deps).
package main

import (
	"fmt"
	"io"
	"net"
	"os"
	"os/signal"
	"strconv"
	"strings"
	"syscall"
	"time"
)

func readFile(p string) string {
	b, err := os.ReadFile(p)
	if err != nil {
		return ""
	}
	return string(b)
}

func atoi(s string) int { v, _ := strconv.Atoi(s); return v }

func ecPid() int {
	d, err := os.ReadDir("/proc")
	if err != nil {
		return 0
	}
	for _, e := range d {
		if e.IsDir() && atoi(e.Name()) > 0 {
			if strings.TrimSpace(readFile("/proc/"+e.Name()+"/comm")) == "ECluster" {
				return atoi(e.Name())
			}
		}
	}
	return 0
}

func ecCpu(pid int) int64 {
	f := strings.Fields(readFile("/proc/" + strconv.Itoa(pid) + "/stat"))
	if len(f) < 15 {
		return -1
	}
	return int64(atoi(f[13])) + int64(atoi(f[14]))
}

// memFreeKb prefers MemAvailable (kernel >= 3.14) and falls back to MemFree.
func memFreeKb() int64 {
	fallback := int64(-1)
	for _, ln := range strings.Split(readFile("/proc/meminfo"), "\n") {
		f := strings.Fields(ln)
		if len(f) < 2 {
			continue
		}
		switch f[0] {
		case "MemAvailable:":
			return int64(atoi(f[1]))
		case "MemFree:":
			fallback = int64(atoi(f[1]))
		}
	}
	return fallback
}

// luma mean-samples the framebuffer. /dev/fb0 is a char device where pread is
// unreliable, so read it sequentially into a reused buffer instead.
func luma(f *os.File, buf []byte) int {
	if f == nil {
		return -1
	}
	if _, err := f.Seek(0, io.SeekStart); err != nil {
		return -1
	}
	n, err := io.ReadFull(f, buf)
	if err != nil && n == 0 {
		return -1
	}
	var sum, cnt int64
	for i := 1; i < n; i += 4096 { // green byte of every 1024th pixel
		sum += int64(buf[i])
		cnt++
	}
	if cnt == 0 {
		return -1
	}
	return int(sum / cnt)
}

func main() {
	if len(os.Args) < 3 {
		fmt.Fprintln(os.Stderr, "usage: icm-agent <host> <port> [interval_ms]")
		os.Exit(2)
	}
	addr := net.JoinHostPort(os.Args[1], os.Args[2])
	interval := 2000
	if len(os.Args) > 3 {
		interval = atoi(os.Args[3])
	}
	stop := make(chan os.Signal, 1)
	signal.Notify(stop, syscall.SIGTERM, syscall.SIGINT)
	start := time.Now()
	fb, _ := os.Open("/dev/fb0")
	fbBuf := make([]byte, 5529600)
	lumaVal, tick := -1, 0
	var conn net.Conn
	for {
		select {
		case <-stop:
			if conn != nil {
				conn.Close()
			}
			return
		default:
		}
		if conn == nil {
			c, err := net.DialTimeout("tcp", addr, 2*time.Second)
			if err != nil {
				time.Sleep(3 * time.Second)
				continue
			}
			conn = c
		}
		if tick%5 == 0 { // framebuffer read is the expensive part
			lumaVal = luma(fb, fbBuf)
		}
		tick++
		pid := ecPid()
		line := fmt.Sprintf("{\"t\":%d,\"up\":%d,\"pid\":%d,\"cpu\":%d,\"memfree\":%d,\"luma\":%d}\n",
			time.Now().Unix(), int64(time.Since(start).Seconds()), pid, ecCpu(pid), memFreeKb(), lumaVal)
		conn.SetWriteDeadline(time.Now().Add(2 * time.Second))
		if _, err := conn.Write([]byte(line)); err != nil {
			conn.Close()
			conn = nil
			continue
		}
		select {
		case <-stop:
			conn.Close()
			return
		case <-time.After(time.Duration(interval) * time.Millisecond):
		}
	}
}
