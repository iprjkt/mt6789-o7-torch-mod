#!/usr/bin/env python3
"""Apply deterministic in-place patch to flashlights-mt6789-o7.ko copy."""
import hashlib
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ORIG = ROOT / "original" / "flashlights-mt6789-o7.ko"
CODE = ROOT / "src" / "att_store.bin"
OUT = ROOT / "patched" / "flashlights-mt6789-o7.ko"

ORIG_SHA256 = "feb37ddc6fdc190378ed0553b1a4d16903d288d0acdb5c626a208463721515d8"
CODE_SHA256 = "4dc2a7170b80391ad12140d0665cf3e0d452781675cb81b47c8ba5ee2375d890"
CODE_SIZE = 0xDC
TEXT_OFF, TEXT_ADDR = 0x1000, 0xAA0
OLD_END = 0xD2C
REL_OFF, REL_N = 0x4208, 570
OLD_REL_START, OLD_REL_END = 197, 288
SYM_DATA, SYM_RODATA = 94, 95
R_ADR_PREL_PG_HI21, R_ADD_ABS_LO12_NC = 0x113, 0x115

NEW_RELOCS = [
    (0xAA8, SYM_DATA, R_ADR_PREL_PG_HI21, 0x138),
    (0xAAC, SYM_DATA, R_ADD_ABS_LO12_NC, 0x138),
    (0xB3C, SYM_RODATA, R_ADR_PREL_PG_HI21, 0xB78),
    (0xB40, SYM_RODATA, R_ADD_ABS_LO12_NC, 0xB78),
]


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sections(data: bytes):
    shoff = struct.unpack_from("<Q", data, 0x28)[0]
    shentsize, shnum, shstrndx = struct.unpack_from("<HHH", data, 0x3A)
    hdrs = [struct.unpack_from("<IIQQQQIIQQ", data, shoff + i * shentsize) for i in range(shnum)]
    shstr_off = hdrs[shstrndx][4]
    shstr_size = hdrs[shstrndx][5]
    strtab = data[shstr_off:shstr_off + shstr_size]
    out = {}
    for h in hdrs:
        name_off = h[0]
        end = strtab.index(0, name_off)
        out[strtab[name_off:end].decode()] = h
    return hdrs, out


def main() -> None:
    orig = ORIG.read_bytes()
    code = CODE.read_bytes()
    assert sha(orig) == ORIG_SHA256, "original module hash mismatch"
    assert len(code) == CODE_SIZE, f"replacement size {len(code):#x} != {CODE_SIZE:#x}"
    assert sha(code) == CODE_SHA256, "replacement code hash mismatch"

    patched = bytearray(orig)
    code_start = TEXT_OFF + TEXT_ADDR
    patched[code_start:code_start + len(code)] = code
    old_tail_start = code_start + len(code)
    old_tail_end = TEXT_OFF + OLD_END
    assert old_tail_start == 0x1B7C and old_tail_end == 0x1D2C
    patched[old_tail_start:old_tail_end] = b"\0" * (old_tail_end - old_tail_start)

    for idx in range(OLD_REL_START, OLD_REL_END + 1):
        off = REL_OFF + idx * 24
        if idx < OLD_REL_START + len(NEW_RELOCS):
            r_off, sym, rtype, addend = NEW_RELOCS[idx - OLD_REL_START]
            struct.pack_into("<QQq", patched, off, r_off, (sym << 32) | rtype, addend)
        else:
            patched[off:off + 24] = b"\0" * 24

    # Structural and relocation checks.
    hdrs0, sec0 = sections(orig)
    hdrs1, sec1 = sections(patched)
    assert hdrs0 == hdrs1, "section headers changed"
    assert sec1[".text"][5] == 0x15F0
    assert sec1[".rela.text.mt6789_camera_set_led_flash_curr"][5] == REL_N * 24
    assert len(patched) == len(orig)
    assert patched[:TEXT_OFF] == orig[:TEXT_OFF]

    for i in range(REL_N):
        off = REL_OFF + i * 24
        a = struct.unpack_from("<QQq", orig, off)
        b = struct.unpack_from("<QQq", patched, off)
        if OLD_REL_START <= i <= OLD_REL_END:
            if i < OLD_REL_START + len(NEW_RELOCS):
                r_off, sym, rtype, addend = NEW_RELOCS[i - OLD_REL_START]
                assert b == (r_off, (sym << 32) | rtype, addend)
            else:
                assert b == (0, 0, 0)
        else:
            assert b == a
    assert all(struct.unpack_from("<QQq", patched, REL_OFF + i * 24) == (0, 0, 0)
               for i in range(OLD_REL_START + len(NEW_RELOCS), OLD_REL_END + 1))

    # Verify pre-encoded internal helper calls: .text+0xb48 -> 0x3b0, +0xb60 -> 0x438.
    for call_off, target in ((0xB48, 0x3B0), (0xB60, 0x438)):
        w = struct.unpack_from("<I", patched, TEXT_OFF + call_off)[0]
        assert (w >> 26) == 0x25, "not a BL instruction"
        imm = w & 0x03FFFFFF
        if imm & (1 << 25):
            imm -= 1 << 26
        assert call_off + imm * 4 == target, f"BL at {call_off:#x} targets {call_off + imm * 4:#x}"

    # Simulate relocation semantics for the four new entries.
    symtab_hdr = sec1[".symtab"]
    symtab_off, symtab_entsize = symtab_hdr[4], symtab_hdr[9]
    # Section symbols in this ELF use st_name=0; resolve them by section index.
    for sym, expected_shndx in ((SYM_DATA, 3), (SYM_RODATA, 4)):
        st_shndx = struct.unpack_from("<H", patched, symtab_off + sym * symtab_entsize + 6)[0]
        assert st_shndx == expected_shndx, (sym, st_shndx)
    for r_off, sym, rtype, addend in NEW_RELOCS:
        val = addend
        if sym == SYM_DATA:
            assert sec1[".data"][5] >= addend + 8
        else:
            assert sec1[".rodata"][5] >= addend + 8
        w = struct.unpack_from("<I", patched, TEXT_OFF + r_off)[0]
        if rtype == R_ADR_PREL_PG_HI21:
            assert (w & 0x9F000000) == 0x90000000
        else:
            assert (w & 0x7F800000) == 0x11000000
            assert val & 0xFFF < 4096

    # Verify module metadata is untouched and patched code/tail is as expected.
    assert patched[code_start:code_start + len(code)] == code
    assert patched[old_tail_start:old_tail_end] == b"\0" * (old_tail_end - old_tail_start)
    modinfo = sec1[".modinfo"]
    mi = bytes(patched[modinfo[4]:modinfo[4] + modinfo[5]])
    assert b"vermagic=5.10.236-android12-9-ge12d1b86a99e SMP preempt mod_unload modversions aarch64\0" in mi
    assert b"name=flashlights_mt6789_o7\0" in mi

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_bytes(patched)
    print(f"wrote {OUT} ({len(patched)} bytes)")
    print(f"sha256 {sha(patched)}")


if __name__ == "__main__":
    main()
