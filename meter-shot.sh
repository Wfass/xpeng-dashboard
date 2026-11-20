#!/bin/bash
# Capture the instrument cluster framebuffer and write a PNG on the Mac.
# Usage: ./meter-shot.sh [out.png]
# Works over LAN adb (car IP:5555) or the frp tunnel (localhost:15555).
set -euo pipefail
cd "$(dirname "$0")"
OUT="${1:-build/meter-shot-$(date +%H%M%S).png}"
JAR=/data/local/tmp/icm-card-deploy2.jar
DEV=""
for CAND in "localhost:15555" "10.91.112.36:5555"; do
  adb devices | grep -q "$CAND.*device" || { (adb connect "$CAND" >/dev/null 2>&1 &) ; sleep 2; }
  adb devices | grep -q "$CAND.*device" && { DEV="$CAND"; break; }
done
[ -n "$DEV" ] || { echo "no adb device (tunnel offline? run: ssh -f -N -L 15555:localhost:15555 wuufan)"; exit 1; }
TMP="$(mktemp)"
adb -s "$DEV" shell "CLASSPATH=$JAR app_process /system/bin IcmCardDeploy screencap" > "$TMP" 2>/dev/null || { echo "screencap failed"; rm -f "$TMP"; exit 1; }
python3 - "$TMP" "$OUT" <<'PY'
import base64,zlib,struct,sys,re,pathlib
src,dst=sys.argv[1],sys.argv[2]
t=pathlib.Path(src).read_bytes().decode('latin-1')
size=int(re.search(r'SIZE=(\d+)',t).group(1))
after=t.split('\nSIZE='+str(size),1)[1].rstrip()
after=after[:-3] if after.endswith('END') else after
b64=''.join(c for c in after if c.isalnum() or c in '+/=')
data=base64.b64decode(b64[:len(b64)//4*4])
assert len(data)==size, (len(data),size)
W,H,S=1920,720,7680
rows=bytearray()
for y in range(H):
    rows.append(0); line=data[y*S:y*S+W*4]
    b,g,r=line[0::4],line[1::4],line[2::4]
    rows+=bytes([x for t3 in zip(r,g,b) for x in t3])
def ck(tag,d): return struct.pack('>I',len(d))+tag+d+struct.pack('>I',zlib.crc32(tag+d)&0xffffffff)
png=b'\x89PNG\r\n\x1a\n'+ck(b'IHDR',struct.pack('>IIBBBBB',W,H,8,2,0,0,0))+ck(b'IDAT',zlib.compress(bytes(rows),6))+ck(b'IEND',b'')
pathlib.Path(dst).write_bytes(png)
print(dst)
PY
rm -f "$TMP"
