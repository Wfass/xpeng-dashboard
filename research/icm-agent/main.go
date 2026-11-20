// icm-agent: tiny meter->head-unit telemetry sender.
// Static, no deps. Sends one JSON line every interval; exits on SIGTERM.
package main

import (
	"fmt"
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

func ecPid() (int, string) {
	d, err := os.ReadDir("/proc")
	if err != nil {
		return 0, ""
	}
	for _, e := range d {
		if !e.IsDir() {
			continue
		}
		if _, err := strconv.Atoi(e.Name()); err != nil {
			continue
		}
		if strings.TrimSpace(readFile("/proc/"+e.Name()+"/comm")) == "ECluster" {
			return mustAtoi(e.Name()), e.Name()
		}
	}
	return 0, ""
}

func mustAtoi(s string) int { v, _ := strconv.Atoi(s); return v }

func ecCpu(pid int) int64 {
	// utime+stime in clock ticks
	f := strings.Fields(readFile("/proc/" + strconv.Itoa(pid) + "/stat"))
	if len(f) < 15 {
		return -1
	}
	return int64(mustAtoi(f[13])) + int64(mustAtoi(f[14]))
}

func memFreeKb() int64 {
	for _, ln := range strings.Split(readFile("/proc/meminfo"), "\n") {
		if strings.HasPrefix(ln, "MemAvailable:") {
			return int64(mustAtoi(strings.Fields(ln)[1]))
		}
	}
	return -1
}

// luma samples /dev/fb0 with a sparse stride: mean of the green byte.
func luma() int {
	f, err := os.Open("/dev/fb0")
	if err != nil {
		return -1
	}
	defer f.Close()
	st, err := f.Stat()
	if err != nil || st.Size() < 4096 {
		return -1
	}
	buf := make([]byte, 2048)
	const samples = 384
	step := st.Size() / samples
	var sum, n int64
	for i := int64(0); i < samples; i++ {
		if _, err := f.ReadAt(buf, i*step); err != nil {
			break
		}
		for j := 1; j < len(buf); j += 4 {
			sum += int64(buf[j])
			n++
		}
	}
	if n == 0 {
		return -1
	}
	return int(sum / n)
}

func main() {
	if len(os.Args) < 3 {
		fmt.Fprintln(os.Stderr, "usage: icm-agent <host> <port> [interval_ms]")
		os.Exit(2)
	}
	addr := net.JoinHostPort(os.Args[1], os.Args[2])
	interval := 2000
	if len(os.Args) > 3 {
		interval = mustAtoi(os.Args[3])
	}
	stop := make(chan os.Signal, 1)
	signal.Notify(stop, syscall.SIGTERM, syscall.SIGINT)
	start := time.Now()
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
		pid, _ := ecPid()
		line := fmt.Sprintf("{\"t\":%d,\"up\":%d,\"pid\":%d,\"cpu\":%d,\"memfree\":%d,\"luma\":%d}\n",
			time.Now().Unix(), int64(time.Since(start).Seconds()), pid, ecCpu(pid), memFreeKb(), luma())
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
