/*
 * liblyrics_inject.c - ARM32 LD_PRELOAD library for XPeng ECluster (E28 meter).
 *
 * Interposes clock_gettime (ECluster's PLT resolves it dynamically), and every
 * ~200 ms checks /tmp/lyrics-live.txt. Rows are separated by 0x1e so a
 * multi-line last row keeps its embedded newlines. When the content changes it
 * writes up to four rows into Kanzi's ModelData under the channels
 *
 *     Card.Lyrics.Row1 .. Card.Lyrics.Row4
 *
 * by calling ECluster's own old-ABI helpers:
 *     std::string ctor  0x000938d4  (dest, const char*, allocator*)
 *     ModelData::addValue(const string&, const char*, int)  0x005734a0
 *     std::string dtor  0x000938a4
 *     KanziCard::getInstance() 0x000d9434
 *     KanziCard::getData()     0x000d9704 (this in r0)
 *     KanziCard::updateKanzi(ModelData*) 0x000d96a0
 *
 * All syscalls are raw ARM EABI svc calls: the library has no libc/libgcc
 * dependency, so it loads on the meter's glibc 2.13 without version problems.
 *
 * Build: arm-linux-gnueabihf-gcc -O2 -fPIC -shared -nostdlib -ffreestanding \
 *        -fno-stack-protector -fno-builtin -march=armv7-a -marm -mfloat-abi=soft
 */
typedef unsigned char u8;
typedef unsigned int u32;
typedef long s32;

struct timespec { long tv_sec; long tv_nsec; };

static inline long sc3(long nr, long a, long b, long c) {
  register long r7 __asm__("r7") = nr;
  register long r0 __asm__("r0") = a;
  register long r1 __asm__("r1") = b;
  register long r2 __asm__("r2") = c;
  __asm__ volatile ("svc #0" : "+r"(r0) : "r"(r1), "r"(r2), "r"(r7) : "memory");
  return r0;
}

#define SYS_open          5
#define SYS_read          3
#define SYS_close         6
#define SYS_write         4
#define SYS_lseek        19
#define SYS_clock_gettime 263

#define O_RDONLY 0
#define O_WRONLY 1
#define O_CREAT  0100
#define O_APPEND 02000
#define SEEK_END 2

static long sys_open(const char *p, int flags, int mode) { return sc3(SYS_open, (long)p, flags, mode); }
static long sys_read(int fd, void *b, long n) { return sc3(SYS_read, fd, (long)b, n); }
static long sys_close(int fd) { return sc3(SYS_close, fd, 0, 0); }
static long sys_write(int fd, const void *b, long n) { return sc3(SYS_write, fd, (long)b, n); }
static long sys_lseek(int fd, long off, int whence) { return sc3(SYS_lseek, fd, off, whence); }

/* ECluster fixed addresses (ET_EXEC, firmware 2024-10-09). */
#define ADDR_GET_INSTANCE 0x000d9434UL
#define ADDR_GET_DATA     0x000d9704UL
#define ADDR_STR_CTOR     0x000938d4UL
#define ADDR_STR_DTOR     0x000938a4UL
#define ADDR_ADD_VALUE    0x005734a0UL
#define ADDR_UPDATE       0x000d96a0UL
#define EXPECTED_EXE_SIZE 11653790L

typedef void *(*fn_get_instance)(void);
typedef void *(*fn_get_data)(void *);
typedef void (*fn_str_ctor)(void *, const char *, void *);
typedef void (*fn_str_dtor)(void *);
typedef void (*fn_add_value)(void *, void *, const char *, int);
typedef void (*fn_update)(void *, void *);

static const char *KEYS[4] = {
  "Card.Lyrics.Row1", "Card.Lyrics.Row2", "Card.Lyrics.Row3", "Card.Lyrics.Row4"
};

static char g_buf[2048];
static u8 g_lock;
static u32 g_boot_ms, g_last_ms;
static u32 g_hash = 0xffffffffu;
static int g_exe_ok = -1;   /* -1 unknown, 0 disabled, 1 enabled */
static int g_hook_logged;

static u32 mono_ms(void) {
  struct timespec t;
  if (sc3(SYS_clock_gettime, 1 /* CLOCK_MONOTONIC */, (long)&t, 0) != 0) return 0;
  return (u32)t.tv_sec * 1000u + (u32)(t.tv_nsec / 1000000L);
}

static u32 fnv1a(const u8 *p, u32 n) {
  u32 h = 2166136261u;
  while (n--) { h ^= *p++; h *= 16777619u; }
  return h;
}

static void log_line(const char *s) {
  long fd = sys_open("/tmp/lyrics-inject.log", O_WRONLY | O_CREAT | O_APPEND, 0644);
  if (fd < 0) return;
  u32 n = 0; while (s[n]) n++;
  sys_write(fd, s, n);
  sys_write(fd, "\n", 1);
  sys_close(fd);
}

static int self_is_ec(void) {
  static const char want[] = "/app/hmi/bin/ECluster.real";
  char path[128];
  long n = sc3(85 /* SYS_readlink */, (long)"/proc/self/exe", (long)path, (long)sizeof(path) - 1);
  if (n <= 0 || n >= (long)sizeof(path)) return 0;
  path[n] = 0;
  int i = 0;
  while (want[i] && path[i] == want[i]) i++;
  return want[i] == 0 && path[i] == 0;
}

static int check_exe(void) {
  if (!self_is_ec()) return 0;
  long fd = sys_open("/app/hmi/bin/ECluster.real", O_RDONLY, 0);
  if (fd < 0) return 0;
  long sz = sys_lseek(fd, 0, SEEK_END);
  sys_close(fd);
  return sz == EXPECTED_EXE_SIZE;
}

static void inject_lines(void) {
  if (g_exe_ok < 0) {
    g_exe_ok = check_exe();
    log_line(g_exe_ok ? "inject: exe ok" : "inject: exe not found/mismatch, disabled");
  }
  if (!g_exe_ok) return;

  void *card = ((fn_get_instance)ADDR_GET_INSTANCE)();
  if (!card) return;
  void *data = ((fn_get_data)ADDR_GET_DATA)(card);
  if (!data) return;

  int line = 0, start = 0, i = 0;
  for (;; i++) {
    if (line >= 4) break;
    if (g_buf[i] != '\x1e' && g_buf[i] != '\0') continue;  /* 0x1e separates rows */
    int len = i - start;
    while (len > 0 && g_buf[start + len - 1] == '\r') len--;
    u32 key_obj[2];
    u32 alloc[2];
    key_obj[0] = key_obj[1] = 0;
    alloc[0] = alloc[1] = 0;
    ((fn_str_ctor)ADDR_STR_CTOR)(key_obj, KEYS[line], alloc);
    ((fn_add_value)ADDR_ADD_VALUE)(data, key_obj, &g_buf[start], len);
    ((fn_str_dtor)ADDR_STR_DTOR)(key_obj);
    line++;
    start = i + 1;
    if (g_buf[i] == '\0') break;
  }
  ((fn_update)ADDR_UPDATE)(card, data);
}

static void poll_file(void) {
  long fd = sys_open("/tmp/lyrics-live.txt", O_RDONLY, 0);
  if (fd < 0) return;
  long n = sys_read(fd, g_buf, (long)sizeof(g_buf) - 1);
  sys_close(fd);
  if (n < 0) return;
  g_buf[n] = '\0';
  u32 h = fnv1a((const u8 *)g_buf, (u32)n);
  if (h == g_hash) return;
  inject_lines();
  g_hash = h;
  log_line("inject: lines pushed");
}

static void maybe_update(void) {
  if (!g_hook_logged) {
    g_hook_logged = 1;
    log_line("inject: clock hook active");
  }
  u32 now = mono_ms();
  if (!now) return;
  if (!g_boot_ms) { g_boot_ms = now; g_last_ms = now - 1000u; return; }
  if ((u32)(now - g_boot_ms) < 15000u) return;       /* let Kanzi finish booting */
  if ((u32)(now - g_last_ms) < 200u) return;
  if (__sync_lock_test_and_set(&g_lock, 1)) return;  /* another thread is inside */
  g_last_ms = now;
  poll_file();
  __sync_lock_release(&g_lock);
}

__attribute__((visibility("default")))
int clock_gettime(int clk, struct timespec *ts) {
  long r = sc3(SYS_clock_gettime, clk, (long)ts, 0);
  if (r == 0) maybe_update();
  return r == 0 ? 0 : -1;
}

struct timeval { long tv_sec; long tv_usec; };

struct epoll_event;

__attribute__((visibility("default")))
int usleep(unsigned int usec) {
  struct timespec ts;
  ts.tv_sec = (long)(usec / 1000000u);
  ts.tv_nsec = (long)(usec % 1000000u) * 1000L;
  long r = sc3(162 /* SYS_nanosleep */, (long)&ts, 0, 0);
  maybe_update();
  return r == 0 ? 0 : -1;
}

__attribute__((visibility("default")))
int nanosleep(const struct timespec *req, struct timespec *rem) {
  long r = sc3(162 /* SYS_nanosleep */, (long)req, (long)rem, 0);
  maybe_update();
  return r == 0 ? 0 : -1;
}



/* Second hook: some engine/libc paths use gettimeofday instead. */
__attribute__((visibility("default")))
int gettimeofday(struct timeval *tv, void *tz) {
  long r = sc3(78 /* SYS_gettimeofday */, (long)tv, (long)tz, 0);
  if (r == 0) maybe_update();
  return (int)r;
}

/* Load probe: proves LD_PRELOAD reached us even before any hooked call. */
__attribute__((constructor)) static void inject_on_load(void) {
  log_line("inject: library loaded");
}

/* ECluster logs through libc write(); this is the reliable periodic trigger. */
__attribute__((visibility("default")))
long write(int fd, const void *buf, unsigned long count) {
  long r = sc3(4 /* SYS_write */, fd, (long)buf, (long)count);
  if (r > 0) maybe_update();
  return r;
}
