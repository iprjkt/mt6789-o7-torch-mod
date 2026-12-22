#!/usr/bin/env python3
"""Rebuild the EROFS vendor_dlkm image with the patched torch module in place."""
import ctypes
import hashlib
import shutil
import struct
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ORIG = ROOT / "original" / "vendor_dlkm_tanzanite.img"
MODULE = ROOT / "patched" / "flashlights-mt6789-o7.ko"
OUT = ROOT / "patched" / "vendor_dlkm_tanzanite.img"

ORIG_SHA256 = "6ff50207a8b46ad01c23b4e095af9b7ed09979a2f1da53f2dd5e0eaecb0103c9"
MODULE_SHA256 = "b94f4dfdaa102082dd8beb1c835228a03f8bf528c9f7bea6e4d95b10a4946cc3"
MODULE_NID = 392964
MODULE_SIZE = 40136
CHUNKS = ((0, 13789), (13789, 29633), (29633, 40136))
PBLKS = (0x26B, 0x26C, 0x26D)
LZ4_LEVEL = 12


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def crc32c_raw(data: bytes, crc: int = 0xFFFFFFFF) -> int:
    """Linux crc32c(seed, data) without final xor (used by EROFS)."""
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = (crc >> 1) ^ (0x82F63B78 if crc & 1 else 0)
    return crc & 0xFFFFFFFF


def lz4():
    lib = ctypes.CDLL("liblz4.so.1")
    lib.LZ4_compress_HC.argtypes = [
        ctypes.c_char_p, ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int
    ]
    lib.LZ4_compress_HC.restype = ctypes.c_int
    lib.LZ4_decompress_safe.argtypes = [
        ctypes.c_char_p, ctypes.c_void_p, ctypes.c_int, ctypes.c_int
    ]
    lib.LZ4_decompress_safe.restype = ctypes.c_int
    return lib


def main() -> None:
    orig = ORIG.read_bytes()
    module = MODULE.read_bytes()
    assert sha(orig) == ORIG_SHA256, "original image hash mismatch"
    assert sha(module) == MODULE_SHA256, "patched module hash mismatch"
    assert len(module) == MODULE_SIZE, "patched module size mismatch"
    assert len(orig) == 12611584, "unexpected original image size"

    # Verify original EROFS superblock checksum and module inode/map header.
    sb = bytearray(orig[1024:4096])
    stored = struct.unpack_from("<I", sb, 4)[0]
    sb[4:8] = b"\0" * 4
    assert crc32c_raw(bytes(sb)) == stored, "original EROFS checksum mismatch"
    inode = orig[MODULE_NID * 32:MODULE_NID * 32 + 56]
    assert struct.unpack_from("<H", inode, 0)[0] == 0x0006, "unexpected inode format"
    assert struct.unpack_from("<I", inode, 8)[0] == MODULE_SIZE, "unexpected module size"
    assert inode[48:56] == b"\0\0\0\0\1\0\0\0", "unexpected EROFS map header"

    lib = lz4()
    patched = bytearray(orig)
    for idx, ((start, end), pblk) in enumerate(zip(CHUNKS, PBLKS)):
        chunk = module[start:end]
        cap = 4096
        dst = ctypes.create_string_buffer(cap)
        n = lib.LZ4_compress_HC(chunk, dst, len(chunk), cap, LZ4_LEVEL)
        assert 0 < n <= 4096, f"chunk {idx} compressed size {n} does not fit"
        compressed = dst.raw[:n]
        out = ctypes.create_string_buffer(len(chunk))
        got = lib.LZ4_decompress_safe(compressed, out, n, len(chunk))
        assert got == len(chunk) and out.raw == chunk, f"chunk {idx} round-trip failed"
        block = b"\0" * (4096 - n) + compressed
        patched[pblk * 4096:(pblk + 1) * 4096] = block
        print(f"chunk {idx}: logical {start}:{end} -> pblk {pblk:#x}, lz4hc {n} bytes")

    # Only the three compressed data blocks may differ; metadata and checksum stay intact.
    assert patched[:PBLKS[0] * 4096] == orig[:PBLKS[0] * 4096]
    assert patched[(PBLKS[-1] + 1) * 4096:] == orig[(PBLKS[-1] + 1) * 4096:]
    for pblk in PBLKS:
        assert patched[pblk * 4096:(pblk + 1) * 4096] != orig[pblk * 4096:(pblk + 1) * 4096]
    assert patched[1024:4096] == orig[1024:4096]
    check = bytearray(patched[1024:4096])
    check[4:8] = b"\0" * 4
    assert crc32c_raw(bytes(check)) == stored, "patched EROFS checksum changed"

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_bytes(patched)
    print(f"wrote {OUT} ({len(patched)} bytes)")
    print(f"sha256 {sha(patched)}")

    fsck = shutil.which("fsck.erofs")
    if fsck:
        subprocess.run([fsck, "--xattrs", str(OUT)], check=True)
        tmp = Path(tempfile.mkdtemp(prefix="erofs_check_"))
        tmp.rmdir()
        try:
            subprocess.run([fsck, f"--extract={tmp}", str(OUT)], check=True)
            extracted = tmp / "lib/modules/flashlights-mt6789-o7.ko"
            assert extracted.is_file(), "extracted module missing"
            assert sha(extracted.read_bytes()) == MODULE_SHA256, "extracted module mismatch"
            print("fsck/extract verified")
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
