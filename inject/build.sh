#!/bin/sh
# Build the ARM32 injection library on a machine with arm-linux-gnueabihf-gcc.
set -e
cd "$(dirname "$0")"
arm-linux-gnueabihf-gcc -O2 -fPIC -shared -nostdlib -ffreestanding \
  -fno-stack-protector -fno-builtin -fno-asynchronous-unwind-tables \
  -march=armv7-a -marm -mfloat-abi=soft \
  -Wl,-soname,liblyrics_inject.so -Wl,--build-id=none \
  -Wl,--version-script=versions.map \
  -o liblyrics_inject.so liblyrics_inject.c
arm-linux-gnueabihf-nm -u liblyrics_inject.so || true
arm-linux-gnueabihf-readelf -h -d liblyrics_inject.so | grep -E "Type:|Machine:|Flags:|NEEDED|SONAME"
