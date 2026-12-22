#!/bin/sh
# Reassemble patch/src/att_store.S into patch/src/att_store.bin.
set -eu
ROOT="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
AS="${AS:-aarch64-linux-gnu-as}"
OBJCOPY="${OBJCOPY:-aarch64-linux-gnu-objcopy}"
EXPECTED_SHA="4dc2a7170b80391ad12140d0665cf3e0d452781675cb81b47c8ba5ee2375d890"

"$AS" -march=armv8-a -o "$ROOT/src/att_store.o" "$ROOT/src/att_store.S"
"$OBJCOPY" -O binary -j .text "$ROOT/src/att_store.o" "$ROOT/src/att_store.bin"
GOT_SHA="$(sha256sum "$ROOT/src/att_store.bin" | awk '{print $1}')"
if [ "$GOT_SHA" != "$EXPECTED_SHA" ]; then
  echo "att_store.bin sha256 mismatch: got $GOT_SHA expected $EXPECTED_SHA" >&2
  exit 1
fi
echo "att_store.bin $(wc -c < "$ROOT/src/att_store.bin") bytes sha256 $GOT_SHA"
