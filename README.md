# `mt6789_flash` sysfs torch patch — tanzanite / MT6789 / o7

Deterministic binary patch for `flashlights-mt6789-o7.ko` (and the EROFS
`vendor_dlkm_tanzanite.img` image) enabling the `mt6789_flash` sysfs attribute
to support torch levels `0..12` backed by the `mt6370_torch` table (15–410 mA),
removing the hardcoded `110 mA` current, and fixing the unbounded `strcpy` into
a 20-byte buffer.

No original files outside the repository were modified; stock copies are
preserved in `patch/original/`.

## Artifact Status

| Artifact | Path | Size | SHA-256 |
|---|---|---:|---|
| Stock module | `patch/original/flashlights-mt6789-o7.ko` | 40136 | `feb37ddc6fdc190378ed0553b1a4d16903d288d0acdb5c626a208463721515d8` |
| Stock image | `patch/original/vendor_dlkm_tanzanite.img` | 12611584 | `6ff50207a8b46ad01c23b4e095af9b7ed09979a2f1da53f2dd5e0eaecb0103c9` |
| Assembly | `patch/src/att_store.S` | 2147 | — |
| New code | `patch/src/att_store.bin` | 220 (`0xDC`) | `4dc2a7170b80391ad12140d0665cf3e0d452781675cb81b47c8ba5ee2375d890` |
| Patched module | `patch/patched/flashlights-mt6789-o7.ko` | 40136 | `b94f4dfdaa102082dd8beb1c835228a03f8bf528c9f7bea6e4d95b10a4946cc3` |
| Patched image | `patch/patched/vendor_dlkm_tanzanite.img` | 12611584 | `252afbfda250e27ce42e4edcd9ab3fa1c3e6f64f723614b8076fba38b5497481` |
| Recovery zip | `patch/dist/tanzanite-mt6789-o7-torch-mod.zip` | 9684014 | `cb2f5a5c99c53306b88a815186af06730a645a965d0b2374e7e2628698279478` |
| Zip sidecar | `patch/dist/tanzanite-mt6789-o7-torch-mod.zip.sha256` | — | contains the zip hash above |
| LSPosed APK | `lsposed/dist/tanzanite-torch-lsposed.apk` | 16851 | `c8a4ce3bd24a763c0592647af06516f863ecb46491f00047d74b544f6bed440e` |
| APK sidecar | `lsposed/dist/tanzanite-torch-lsposed.apk.sha256` | — | contains the APK hash above |

Note: `vendor_dlkm_tanzanite.img` in the repository root is still the **stock
image** (same hash as `patch/original/vendor_dlkm_tanzanite.img`). Do not
assume the root file is patched; use the canonical outputs in `patch/patched/`
or the zip in `patch/dist/`.

## Target and Scope

- Device: Xiaomi Redmi Note 14 4G `tanzanite` (board `o7`, MT6789).
- Module: `flashlights-mt6789-o7.ko`, module name `flashlights_mt6789_o7`.
- Module `vermagic` (unchanged):
  `5.10.236-android12-9-ge12d1b86a99e SMP preempt mod_unload modversions aarch64`.
- Sysfs node: `/sys/devices/platform/flashlights_mt6789/mt6789_flash`.
- ELF structure: little-endian AArch64 relocatable object; `.text` file offset
  `0x1000`, `.data` file offset `0x25f0`, `.rodata` file offset `0x2780`.
- Only `att_store_mt6789` is patched. `att_show_mt6789`, `mt6789_ioctl`,
  `.rodata` tables, metadata, and section headers remain untouched.
- Already live-tested on a `tanzanite` running `5.10.269-EvernightKernel-2.0-Unified`
  recovery/boot (`CONFIG_MODVERSIONS=y`): patched module loads; sysfs levels
  `1..12` write/read succeed, `0` turns off, `13` fails with `EINVAL`; ioctl
  `SET_DUTY`/`SET_ONOFF` succeed for duties `0..12`. Battery `current_now`
  rose with level (`~68 mA` at 1, `~675 mA` at 6, `~863 mA` at 12 while
  charging, coarse/non-calibrated). Physical LED current measurement remains
  untested.

## Sysfs Behavior and Current Tables

`mt6370_torch` at `.rodata+0xb78` (file offset `0x32f8`), 14 `int32` entries:

| Index | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 | 13 |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| mA | 15 | 30 | 45 | 60 | 85 | 100 | 120 | 160 | 210 | 260 | 320 | 380 | 410 | 500 |

`mt6789_current` at `.rodata+0xbb0` (file offset `0x3330`), 26 entries, used by
the non-torch flash/ioctl path (unchanged):
`15, 30, 45, 60, 85, 100, 120, 160, 210, 260, 320, 380, 410, 460, 520, 580,
650, 700, 740, 800, 830, 880, 910, 970, 1030, 1100` mA.

Sysfs mapping after patching:

| Sysfs input | Action | Current |
|---:|---|---:|
| `"0"` (+ newline/whitespace) | disable torch (`torch_enable(1, 0, 0)`) | off |
| `"1"` | `mt6370_torch[1]` | 30 mA |
| `"2"` | `mt6370_torch[2]` | 45 mA |
| `"3"` | `mt6370_torch[3]` | 60 mA |
| `"4"` | `mt6370_torch[4]` | 85 mA |
| `"5"` | `mt6370_torch[5]` | 100 mA |
| `"6"` | `mt6370_torch[6]` | 120 mA |
| `"7"` | `mt6370_torch[7]` | 160 mA |
| `"8"` | `mt6370_torch[8]` | 210 mA |
| `"9"` | `mt6370_torch[9]` | 260 mA |
| `"10"` | `mt6370_torch[10]` | 320 mA |
| `"11"` | `mt6370_torch[11]` | 380 mA |
| `"12"` | `mt6370_torch[12]` | 410 mA |

Intentional consequences and limitations:

- `"0"` is preserved as **off** because `tanzanite-flashlight-bridge` writes
  `"0\n"` to turn off the torch. Consequently, `mt6370_torch[0]` (15 mA) is
  **not reachable via sysfs**; it is only accessible via ioctl duty `0`.
- Effective active sysfs levels are `1..12` = 30–410 mA (12 on levels), not 13
  levels `0..12`.
- Entry `mt6370_torch[13]` (500 mA) is unreachable from both sysfs (the parser
  caps input at `0..12`) and the torch ioctl path (duty is clamped to 12).
- A bridge writing `"1\n"` now produces **30 mA** instead of the stock 110 mA.
  If 110 mA-like behavior is desired, update the bridge to write `"5\n"`
  (100 mA), `"6\n"` (120 mA), or another preferred level.
- Valid input: one or more decimal digits evaluating to `0..12`, with no
  leading spaces or minus sign, optionally followed by whitespace/bytes
  `<= 0x20` up to NUL (including `\n`). Values `> 12`, non-digits, or empty
  inputs return `-EINVAL` (`-22`). Copies are capped at 19 bytes + NUL into
  `node_one_buf` (20 bytes, `.data+0x138`, file offset `0x2728`).
- Hardware helper return values (`torch_curr` / `torch_enable`) are not
  checked; valid writes return `count`, matching stock behavior. Invalid
  writes return `-EINVAL` without touching the stack.

## ioctl ABI (`/dev/flashlight`)

Constants from `drivers/misc/mediatek/flashlight/flashlight.h`
(`FLASHLIGHT_MAGIC 'S'`):

- `FLASH_IOC_SET_DUTY` = `0x8004536e` (`_IOR('S', 110, int)`)
- `FLASH_IOC_SET_ONOFF` = `0x80045373` (`_IOR('S', 115, int)`)

The userspace reference (`main.py` outside this repo) uses a 16-byte buffer
`struct.pack("iiii", type_id, ct_id, val, flash_ic_type)` with
`flash_ic_type = 1` for the torch path. In the available core kernel source,
`struct flashlight_user_arg` is only 3 `int`s (12 bytes: `type_id, ct_id, arg`)
and `struct flashlight_dev_arg` is 2 `int`s (8 bytes: `channel, arg`);
`copy_from_user` only copies 12 bytes, so the 4th int is ignored by the
generic core. However, disassembly of `mt6789_ioctl` reads the third field at
`+8` (offset 8) and checks it as `flash_ic_type` (`cmp ..., #1`) before
selecting the torch vs flash path. Therefore, the recommended compatible format
remains the 16-byte `iiii` buffer with the 4th value set to `1`.

Ioctl path behavior (unpatched):

- `FLASH_IOC_SET_DUTY` with `val = 0..12` and `flash_ic_type = 1` indexes
  `mt6370_torch[val]`: `0` = 15 mA, `1..11` = 30..380 mA, `12` = 410 mA.
  `val < 0` is clamped to `0` (15 mA); `val >= 12` is clamped to `12` (410 mA).
- `FLASH_IOC_SET_ONOFF` with `val = 1` enables the torch; `val = 0` disables
  it.
- `mt6789_ioctl` has special branches for duties `6` and `12` that still map
  to `mt6370_torch[6]` (120 mA) and `mt6370_torch[12]` (410 mA).
- For `flash_ic_type != 1` on the general duty branch (other than `6`/`12`),
  the flash path uses `mt6789_current` (`subpmic_camera_set_led_flash_curr`),
  not this sysfs patch.
- `15 mA` (`duty 0`) is only available through ioctl, not sysfs `"0"`.

Example ioctl test (on-device, requires access to `/dev/flashlight`):

```python
import fcntl, os, struct, time

fd = os.open("/dev/flashlight", os.O_RDWR)
try:
    for duty in range(13):  # 0..12 -> 15..410 mA
        arg = struct.pack("iiii", 1, 1, duty, 1)
        fcntl.ioctl(fd, 0x8004536e, arg, True)  # SET_DUTY
        arg = struct.pack("iiii", 1, 1, 1, 1)
        fcntl.ioctl(fd, 0x80045373, arg, True)  # ONOFF=1
        time.sleep(0.5)
        arg = struct.pack("iiii", 1, 1, 0, 1)
        fcntl.ioctl(fd, 0x80045373, arg, True)  # ONOFF=0
finally:
    os.close(fd)
```

(`type_id=1, ct_id=1` follows the reference; adjust to match the torch device
registered in DT if different.)

## Module Patch: `att_store_mt6789`

### Offsets and Regions

- Symbol `att_store_mt6789` at `.text` VMA `0xaa0`; symbol size stays `652`
  bytes (`0x28c`); `.text` remains `0x15f0` bytes.
- Code file offset = `0x1000 + VMA`.
- Original code: `.text+0xaa0..0xd2c` (file `0x1aa0..0x1d2c`), 163
  instructions.
- Replacement code: `.text+0xaa0..0xb7c` (file `0x1aa0..0x1b7c`), 55
  instructions, 220 bytes (`0xDC`); `paciasp` and `str x30,[x18],#8` at
  `0xaa0`/`0xaa4` match the original bytes.
- Old tail `.text+0xb7c..0xd2c` (file `0x1b7c..0x1d2c`, 432 bytes / `0x1b0`)
  is zero-filled.
- Changed bytes: **1018 bytes** total — 473 bytes in `.text` (file
  `0x1aa8..0x1d2b`) and 545 bytes in the relocation table (file
  `0x5480..0x5d14`; zeroed entries extend through `0x5d20`).

### Issues in Stock Code

| `.text` VMA | File offset | Instruction/bytes | Issue |
|---:|---:|---|---|
| `0xab8`/`0xabc` | `0x1ab8`/`0x1abc` | `adrp x0` / `add x0` to `.data+0x138` | address of `node_one_buf` (20 bytes) |
| `0xacc` | `0x1acc` | `bl strcpy` (reloc `R_AARCH64_CALL26 strcpy`) | unbounded `strcpy` from user buffer into 20-byte `node_one_buf` |
| `0xc04` | `0x1c04` | `mov w2, #0x6e` (`#110`) | hardcoded 110 mA torch current |
| `0xc0c` | `0x1c0c` | `bl subpmic_camera_set_led_torch_curr` | single fixed current only |
| `0xcd0` | `0x1cd0` | `mov x0, x19` | returns `count` saved in `x19` (not stack) |

The stock code also logs debug `printk` messages, compares input against
`"1"`/`"0"`, fetches `g_led_dev`, increments/decrements the `get_duty` counter
at `.data+0x150`/`.bss+0x84` (under mutex), and calls curr/enable. The entire
`0xaa8..0xd2c` block is replaced; old relocations pointing into that block are
removed/neutralized.

### Complete Replacement Instructions (55 Instructions)

File offset = `0x1000 + VMA`. The Word column shows 32-bit little-endian words
in `patch/patched/flashlights-mt6789-o7.ko` (ADRP/ADD immediates are filled in
by relocations at load time; raw file words are placeholders `0x90000008` /
`0x91000108`).

| VMA | Word | Instruction |
|---:|---|---|
| `aa0` | `d503233f` | `paciasp` |
| `aa4` | `f800865e` | `str x30, [x18], #8` |
| `aa8` | `90000008` | `adrp x8, .data+0x138` (reloc 197) |
| `aac` | `91000108` | `add x8, x8, #:lo12:.data+0x138` (reloc 198) |
| `ab0` | `aa0803e9` | `mov x9, x8` |
| `ab4` | `d280026a` | `mov x10, #0x13` (`19`) |
| `ab8` | `eb0a007f` | `cmp x3, x10` |
| `abc` | `9a8a906a` | `csel x10, x3, x10, ls` |
| `ac0` | `b40000ca` | `cbz x10, 0xad8` |
| `ac4` | `3840144b` | `ldrb w11, [x2], #1` |
| `ac8` | `3800152b` | `strb w11, [x9], #1` |
| `acc` | `3400006b` | `cbz w11, 0xad8` |
| `ad0` | `f100054a` | `subs x10, x10, #1` |
| `ad4` | `54ffff81` | `b.ne 0xac4` |
| `ad8` | `3900013f` | `strb wzr, [x9]` |
| `adc` | `39400100` | `ldrb w0, [x8]` |
| `ae0` | `5100c001` | `sub w1, w0, #0x30` |
| `ae4` | `7100243f` | `cmp w1, #9` |
| `ae8` | `54000428` | `b.hi 0xb6c` |
| `aec` | `52800005` | `mov w5, #0` |
| `af0` | `52800144` | `mov w4, #10` |
| `af4` | `1b0404a5` | `madd w5, w5, w4, w1` |
| `af8` | `710030bf` | `cmp w5, #12` |
| `afc` | `54000388` | `b.hi 0xb6c` |
| `b00` | `38401d00` | `ldrb w0, [x8, #1]!` |
| `b04` | `5100c001` | `sub w1, w0, #0x30` |
| `b08` | `7100243f` | `cmp w1, #9` |
| `b0c` | `54ffff49` | `b.ls 0xaf4` |
| `b10` | `34000100` | `cbz w0, 0xb30` |
| `b14` | `7100801f` | `cmp w0, #0x20` |
| `b18` | `540002a8` | `b.hi 0xb6c` |
| `b1c` | `38401d00` | `ldrb w0, [x8, #1]!` |
| `b20` | `34000080` | `cbz w0, 0xb30` |
| `b24` | `7100801f` | `cmp w0, #0x20` |
| `b28` | `54ffffa9` | `b.ls 0xb1c` |
| `b2c` | `14000010` | `b 0xb6c` |
| `b30` | `f81f0fe3` | `str x3, [sp, #-16]!` |
| `b34` | `34000105` | `cbz w5, 0xb54` |
| `b38` | `52800020` | `mov w0, #1` |
| `b3c` | `90000008` | `adrp x8, .rodata+0xb78` (reloc 199) |
| `b40` | `91000108` | `add x8, x8, #:lo12:.rodata+0xb78` (reloc 200) |
| `b44` | `b8657901` | `ldr w1, [x8, x5, lsl #2]` |
| `b48` | `97fffe1a` | `bl 0x3b0` (`mt6789_camera_set_led_torch_curr`) |
| `b4c` | `52800021` | `mov w1, #1` |
| `b50` | `14000002` | `b 0xb58` |
| `b54` | `52800001` | `mov w1, #0` |
| `b58` | `52800020` | `mov w0, #1` |
| `b5c` | `52800002` | `mov w2, #0` |
| `b60` | `97fffe36` | `bl 0x438` (`mt6789_camera_set_led_torch_enable`) |
| `b64` | `f84107e0` | `ldr x0, [sp], #16` |
| `b68` | `14000002` | `b 0xb70` |
| `b6c` | `928002a0` | `mov x0, #-22` (`-EINVAL`) |
| `b70` | `f85f8e5e` | `ldr x30, [x18, #-8]!` |
| `b74` | `d50323bf` | `autiasp` |
| `b78` | `d65f03c0` | `ret` |

Key details:

- Copy is capped at `min(count, 19)` bytes, stops at NUL, and writes a NUL byte
  at `node_one_buf[19]` at the latest. `strcpy` is no longer called.
- `x3` (`count`) is caller-saved; calling helpers via `bl` can clobber it. `x3`
  is therefore saved on the stack at `0xb30` before the helper calls and
  restored into `x0` at `0xb64` (`ldr x0, [sp], #16`). Without this, sysfs
  `store` could return `0` and be treated as a failure by VFS.
- The error path (`0xb6c`) never touches the stack and directly returns `-22`.
- `w5 = 0` → `w1 = 0` (off) → enable; `w5 = 1..12` → `w1 =
  mt6370_torch[w5]` → `torch_curr(1, mA)` → `w1 = 1` → enable with `w0 = 1`
  (LED id), `w2 = 0` (decouple).
- Symbol size remains `652` and the `.cfi_jt` entry at `.text+0x15b0` is
  unchanged, keeping CFI slots and function bounds valid.

### ELF Relocations

Section `.rela.text.mt6789_camera_set_led_flash_curr` sits at file offset
`0x4208`, with 570 entries × 24 bytes (`sh_size = 0x3570`); entry format is
`r_offset:u64, r_info:u64 (sym<<32 | type), r_addend:i64`. File offset for
entry `i` = `0x4208 + i*24`. Entries `197..288` (92 entries) belong to the old
`att_store_mt6789` code (`.text+0xab8..0xd24`).

New entries:

| Index | File offset | `r_offset` | Symbol | Type | Addend |
|---:|---:|---:|---|---|---:|
| 197 | `0x5480` | `0xaa8` | 94 (`SHN .data`) | `0x113` `R_AARCH64_ADR_PREL_PG_HI21` | `0x138` |
| 198 | `0x5498` | `0xaac` | 94 (`SHN .data`) | `0x115` `R_AARCH64_ADD_ABS_LO12_NC` | `0x138` |
| 199 | `0x54b0` | `0xb3c` | 95 (`SHN .rodata`) | `0x113` `R_AARCH64_ADR_PREL_PG_HI21` | `0xb78` |
| 200 | `0x54c8` | `0xb40` | 95 (`SHN .rodata`) | `0x115` `R_AARCH64_ADD_ABS_LO12_NC` | `0xb78` |

Entries `201..288` (88 entries, file `0x54e0..0x5d20`) are neutralized to
`(r_offset=0, r_info=0, r_addend=0)` ≡ `R_AARCH64_NONE` with symbol 0. Entries
`0..196` and `289..569` are untouched. Internal calls `bl 0x3b0` (`0xb48`, word
`97fffe1a`) and `bl 0x438` (`0xb60`, word `97fffe36`) are encoded directly as
PC-relative `BL` instructions without relocations since the targets lie within
the same module's `.text` section.

### ELF Verification by `patch/apply_patch.py`

The script checks:

1. SHA-256 of the stock module and `att_store.bin`, plus code size `0xDC`.
2. ELF section headers are unchanged; `.text` remains `0x15f0`; relocation
   section size remains `570*24`.
3. Code start offset `0x1aa0`, zeroed tail bounds `0x1b7c..0x1d2c`.
4. All relocation entries `0..196` and `289..569` are identical to stock;
   entries `197..200` match the table above; `201..288` are all zeroes.
5. New relocation semantics: symbol 94 maps to section index 3 (`.data`),
   symbol 95 to section index 4 (`.rodata`); addends fit within their sections;
   `adrp` and `add` opcodes match.
6. Internal `BL` targets `0xb48 -> 0x3b0` and `0xb60 -> 0x438`.
7. Replacement code and zeroed tail regions are exact.
8. `.modinfo` strings `vermagic=5.10.236-android12-9-ge12d1b86a99e SMP preempt
   mod_unload modversions aarch64` and `name=flashlights_mt6789_o7` remain
   intact.

## EROFS Image Patch: `vendor_dlkm_tanzanite.img`

Approach: **in-place compressed-block replacement** rather than rebuilding via
`mkfs.erofs`, preserving UUID, timestamps, xattrs, SELinux labels, NIDs, inode
layouts, map headers, and all other metadata.

- The module resides at NID `392964`; inode offset `0xbfe080`; size `40136`;
  inode format `0x0006`; `layout=3` (compressed extents); xattr icount `2` /
  shared id `299`.
- The 8-byte EROFS map header at `0xbfe0b0` (`00 00 00 00 01 00 00 00`) is
  unchanged.
- Three logical module chunks and 4 KiB physical blocks:
  - chunk 0: `0:13789` → pblk `0x26b` (file offset `0x26b000`), LZ4 HC level
    12 = `4094` bytes;
  - chunk 1: `13789:29633` → pblk `0x26c` (`0x26c000`), = `3558` bytes;
  - chunk 2: `29633:40136` → pblk `0x26d` (`0x26d000`), = `3920` bytes.
- Each 4 KiB block contains leading zero-padding followed by the compressed
  payload; block capacity is 4096 bytes. Chunk 0 leaves only a 2-byte margin,
  so the script asserts `0 < n <= 4096`.
- Only those three data blocks differ; bytes before `0x26b000` and after
  `0x26e000` are identical. The superblock checksum (`image[1024:4096]`,
  checksum field zeroed during calculation, raw CRC32C) is unchanged because
  no metadata changed.
- `patch/build_image.py` verifies input hashes, the original superblock
  checksum, inode format/size and map header, per-chunk recompression +
  decompression round-trips, and block/metadata diff boundaries, then runs
  `fsck.erofs --xattrs` and extracts the image to a temporary directory to
  confirm `lib/modules/flashlights-mt6789-o7.ko` extracts with SHA-256
  `b94f...`.

## Recovery Flashable Zip

Contents of `patch/dist/tanzanite-mt6789-o7-torch-mod.zip` (deterministic,
fixed timestamp `1980-01-01`, fixed entry modes, deflate level 9):

- `META-INF/com/google/android/updater-script` (`#MAGISK` stub)
- `META-INF/com/google/android/update-binary` (POSIX `sh` installer)
- `payload/vendor_dlkm_tanzanite.img` (patched image `252a...`)
- `payload/flashlights-mt6789-o7.ko` (patched module `b94f...`)
- `tools/busybox` and `tools/lptools` (static ARM64 binaries)

`patch/build_recovery.py` copies payloads from `patch/patched`, matches hashes
in `update-binary` against stock/patched files, verifies the `vermagic` string,
runs `sh -n`, and verifies entry lists, permissions, zip CRCs, and payload
hashes. The `.sha256` sidecar contains the final zip hash above.

`update-binary` flow:

1. Extract `payload/*` and `tools/*` using `unzip` (must be present in
   recovery); run `chmod 755` on tools. (`busybox`/`lptools` are static ARM64
   binaries and cannot execute on the build host.)
2. Verify image size `12611584`, patched image SHA-256, patched module SHA-256,
   `vermagic=5.10.236-android12*`, and the exact ABI suffix
   `SMP preempt mod_unload modversions aarch64` in the payload module.
3. Verify `uname -r` starts with `5.10.236-android12` or is a recovery/custom
   kernel matching `5.10.*` (warn and continue, since recovery only writes
   `vendor_dlkm` and the module loads on Android boot); reject kernels outside
   `5.10.*`. Verify device is `tanzanite` (`getprop ro.product.device`,
   fallback to vendor/boot product props and `/proc/cmdline`); detect slot
   `_a`/`_b` via `ro.boot.slot_suffix` or cmdline
   `androidboot.slot_suffix`/`androidboot.slot`.
4. Locate `vendor_dlkm${SLOT}` under `/dev/block/mapper`, `/dev/block/by-name`,
   or UFS/bootdevice paths; if absent, map `vendor_dlkm${SLOT}` from
   `/dev/block/by-name/super` using `lptools`.
5. Run `umount -fl /vendor_dlkm` and the partition; `blockdev --setrw`; check
   partition size `>= 12611584` (`blockdev --getsize64`, falling back to
   bundled busybox `--getsize64` then `--getsz * 512`).
6. Read the first 3079 blocks (`12611584` bytes) and compute SHA-256:
   - matches patched image (`252a...`) → already installed, exit 0 without
     writing;
   - must match stock image (`6ff5...`); otherwise abort (refuses to overwrite
     an unknown image).
7. AVB guard: read `ro.boot.veritymode` (fallback to cmdline
   `androidboot.veritymode=`/`ro.boot.veritymode=`). If `enforcing` and
   `/tmp/allow_modified_vendor_dlkm` does not exist, abort with a message; the
   override only bypasses the check and does not disable AVB.
8. Back up the full partition to
   `/tmp/mt6789_o7_torch_mod/vendor_dlkm_orig${SLOT}.img` and verify the
   SHA-256 of the first 3079 blocks; if `/sdcard` or `/data/media/0` is
   writable, copy it to `.backup/vendor_dlkm_orig${SLOT}.img` (only if no
   non-empty file already exists).
9. Run `dd if=payload image of=partition bs=4M`, `sync`, and verify the
   partition SHA-256 equals `252a...`. On failure, roll back via `dd` from the
   backup, verify the stock SHA-256, and abort.
10. Never touches `vbmeta` or disables AVB/dm-verity.

### Reproducible Build Steps

Host prerequisites: `python3`, `aarch64-linux-gnu-as`,
`aarch64-linux-gnu-objcopy`, `liblz4.so.1`, `fsck.erofs`, `sh`, `unzip`,
`sha256sum`.

```sh
./patch/build_code.sh
python3 patch/apply_patch.py
python3 patch/build_image.py
python3 patch/build_recovery.py
cd patch/dist && sha256sum -c tanzanite-mt6789-o7-torch-mod.zip.sha256
cd ../.. && unzip -t patch/dist/tanzanite-mt6789-o7-torch-mod.zip
```

This sequence must reproduce the hashes: `att_store.bin 4dc2...`, module
`b94f...`, image `252a...`, zip `cb2f5a...`. `build_code.sh` checks the `.bin`
hash; `apply_patch.py` checks module hash and relocations; `build_image.py`
checks EROFS + fsck/extract; `build_recovery.py` checks payloads, `sh -n`, and
zip CRC/mode/hashes.

### Flashing Steps

1. Confirm you have a stock backup and record the stock image hash. Verify the
   zip using the `.sha256` sidecar.
2. Reboot to recovery (TWRP/custom recovery providing `unzip`). Install
   `patch/dist/tanzanite-mt6789-o7-torch-mod.zip` (via sideload or storage).
3. If `ro.boot.veritymode=enforcing` is detected, the installer aborts. Disable
   verity/verification in `vbmeta` first (or use a boot setup that accepts AVB
   disabled), or create `/tmp/allow_modified_vendor_dlkm` before flashing to
   force-bypass the guard — understand the boot failure risk if `vbmeta` still
   verifies `vendor_dlkm`.
4. Reboot and test sysfs:

```sh
NODE=/sys/devices/platform/flashlights_mt6789/mt6789_flash
echo 1 > "$NODE"   # 30 mA
echo 12 > "$NODE"  # 410 mA
echo 0 > "$NODE"   # off
```

Level `13` or non-digit text must fail (`EINVAL`). The last sysfs value can be
read via `cat "$NODE"`.

Manual rollback from recovery using the backup for the active slot (`/tmp` may
not survive reboot; also check `/sdcard/.backup/`):

```sh
# in recovery; replace _a/_b with the active slot
dd if=/sdcard/.backup/vendor_dlkm_orig_a.img \
   of=/dev/block/mapper/vendor_dlkm_a bs=4M
sync
# verify first 3079 blocks sha256 == 6ff50207...
```

## LSPosed Module (`lsposed/`)

Connects HyperOS `miui.systemui.plugin` (`MiFlashlightActivity` vertical
brightness slider) and `com.android.systemui` (`MiuiFlashlightControllerImpl` /
`MiFlashlightOnSystemUiReceiver`) directly to
`/sys/devices/platform/flashlights_mt6789/mt6789_flash`:

- **Package:** `com.iprjkt.tanzanite.torchhook`
- **Recommended scope:** `miui.systemui.plugin`, `com.android.systemui`
- **How it works:**
  - Spoofs `CameraCharacteristics.FLASH_INFO_STRENGTH_MAXIMUM_LEVEL` (`<= 1` ->
    `100`) so HyperOS enables the native brightness slider and restores saved
    `mi_flashlight_strength` on QS toggle.
  - Intercepts `CameraManager.turnOnTorchWithStrengthLevel(cameraId, 1..100)`:
    enables torch via `setTorchMode(cameraId, true)` on off->on transitions
    (keeping QS tile, Dynamic Island/notification, and camera-conflict
    callbacks in sync), then writes the mapped level `1..12` (`30..410 mA`) to
    `/sys/devices/platform/flashlights_mt6789/mt6789_flash` (permitted directly
    for `system_app` via `u:object_r:flash_light:s0`).
  - Mirrors `setTorchMode(cameraId, false)` to sysfs `"0"` and tracks external
    camera takeover via `CameraManager.TorchCallback`.
- **Build & test:**

```sh
./lsposed/build.sh
```

Produces `lsposed/dist/tanzanite-torch-lsposed.apk` and its `.sha256` sidecar
after running host JVM unit tests (`SysfsTorchBridgeTest`).

## Risks and Unverified Items

- **Runtime status:** Live-tested on `5.10.269-EvernightKernel-2.0-Unified`
  (`tanzanite`): module loaded; sysfs `1..12` accepted and echoed back, `13`
  rejected with `EINVAL`; ioctl duty `0..12` on/off succeeded. Not yet verified:
  calibrated LED current for each level and long-term stability.
- **AVB/dm-verity:** A modified `vendor_dlkm` will be rejected if `vbmeta` is
  still enforcing. The zip does not modify `vbmeta` or disable AVB; flashing is
  only safe when verity is already disabled or the boot chain accepts AVB
  disabled.
- **Kernel/module compatibility:** Payload `vermagic` is
  `5.10.236-android12-9-ge12d1b86a99e SMP preempt mod_unload modversions aarch64`.
  The installer checks the `5.10.236-android12` prefix and exact ABI suffix; for
  the running kernel it accepts `5.10.*` (for example custom recovery
  `5.10.269-EvernightKernel-2.0-Unified`) and prints a warning. With
  `CONFIG_MODVERSIONS=y` and module CRCs, the kernel ignores the localversion
  before the first space in `vermagic` and compares the ABI suffix + symbol
  CRCs; a `5.10.*` kernel with a different config or changed symbol CRCs can
  still fail to load the module at boot.
- **Level mapping:** `"0"` = off, making 15 mA (`mt6370_torch[0]`) unavailable
  via sysfs (ioctl duty `0` only). Active sysfs levels are `1..12` =
  30..410 mA. Any bridge writing `"1"` drops from 110 mA to 30 mA.
- **Table upper bound:** `mt6370_torch[13]` (500 mA) is unreachable; the sysfs
  parser rejects `> 12`, and the torch ioctl path clamps duties `>= 12` to `12`
  (410 mA).
- **Hardware errors not propagated:** Sysfs `store` returns `count` for valid
  inputs even if `torch_curr`/`torch_enable` helpers return an error.
- **EROFS compression margin:** Chunk 0 has only 2 bytes of headroom below 4096
  bytes; further code growth may overflow the block (the build script asserts
  instead of emitting a corrupt image).
- **Recovery kernel mismatch:** Custom recoveries may run a different kernel
  (e.g. `5.10.269-EvernightKernel-2.0-Unified`) than the stock module
  `vermagic` localversion. The installer allows `5.10.*` to flash, but final
  module load happens on Android boot with `CONFIG_MODVERSIONS=y`.
- **Recovery environment dependencies:** The installer requires `unzip` and an
  executable `/tmp`; `getprop` is used when available with `/proc/cmdline`
  fallbacks. Persistent backups are only copied if storage is writable and no
  backup file exists yet; double-check backup contents before flashing.
- **Partition must match stock:** The installer refuses to overwrite a
  `vendor_dlkm` whose hash is neither stock `6ff5...` nor patched `252a...`;
  other firmware/build variants must be re-patched.
- **Git:** `.gitignore` ignores `*.img`, `/scratch`, `/extracted`,
  `lsposed/build/`, `patch/dist/`, and `lsposed/dist/`, so raw partition
  images, build intermediates, and packaged release artifacts are not tracked
  in Git (published via GitHub Releases).
