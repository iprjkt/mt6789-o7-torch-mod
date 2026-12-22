#!/usr/bin/env python3
"""Stage payloads and build the deterministic recovery flashable zip."""
import hashlib
import re
import shutil
import subprocess
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RECOVERY = ROOT / "recovery"
DIST = ROOT / "dist"
OUT = DIST / "tanzanite-mt6789-o7-torch-mod.zip"
SHA_FILE = DIST / "tanzanite-mt6789-o7-torch-mod.zip.sha256"

ORIG_IMG = ROOT / "original" / "vendor_dlkm_tanzanite.img"
PATCHED_MOD = ROOT / "patched" / "flashlights-mt6789-o7.ko"
PATCHED_IMG = ROOT / "patched" / "vendor_dlkm_tanzanite.img"
UPDATE_BINARY = RECOVERY / "META-INF" / "com" / "google" / "android" / "update-binary"
UPDATER_SCRIPT = RECOVERY / "META-INF" / "com" / "google" / "android" / "updater-script"
STAGED_MOD = RECOVERY / "payload" / "flashlights-mt6789-o7.ko"
STAGED_IMG = RECOVERY / "payload" / "vendor_dlkm_tanzanite.img"
BUSYBOX = RECOVERY / "tools" / "busybox"
LPTOOLS = RECOVERY / "tools" / "lptools"

FIXED_DATE = (1980, 1, 1, 0, 0, 0)
ENTRIES = [
    ("META-INF/", 0o040755, None),
    ("META-INF/com/", 0o040755, None),
    ("META-INF/com/google/", 0o040755, None),
    ("META-INF/com/google/android/", 0o040755, None),
    ("META-INF/com/google/android/updater-script", 0o100644, UPDATER_SCRIPT),
    ("META-INF/com/google/android/update-binary", 0o100755, UPDATE_BINARY),
    ("payload/", 0o040755, None),
    ("payload/flashlights-mt6789-o7.ko", 0o100644, STAGED_MOD),
    ("payload/vendor_dlkm_tanzanite.img", 0o100644, STAGED_IMG),
    ("tools/", 0o040755, None),
    ("tools/busybox", 0o100755, BUSYBOX),
    ("tools/lptools", 0o100755, LPTOOLS),
]


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main() -> None:
    text = UPDATE_BINARY.read_text()
    hashes = {}
    for key in ("EXPECTED_IMG_SHA", "EXPECTED_MOD_SHA", "ORIG_IMG_SHA"):
        m = re.search(rf'^{key}="([0-9a-f]{{64}})"$', text, re.M)
        assert m, f"{key} missing from update-binary"
        hashes[key] = m.group(1)

    assert sha(PATCHED_MOD.read_bytes()) == hashes["EXPECTED_MOD_SHA"], "module sha mismatch vs update-binary"
    assert sha(PATCHED_IMG.read_bytes()) == hashes["EXPECTED_IMG_SHA"], "image sha mismatch vs update-binary"
    assert sha(ORIG_IMG.read_bytes()) == hashes["ORIG_IMG_SHA"], "original image sha mismatch vs update-binary"
    assert PATCHED_IMG.stat().st_size == 12611584, "unexpected patched image size"
    assert b"vermagic=5.10.236-android12-9-ge12d1b86a99e SMP preempt mod_unload modversions aarch64\0" in PATCHED_MOD.read_bytes()

    # Keep the staged payload copies in sync with canonical patched outputs.
    for src, dst in ((PATCHED_MOD, STAGED_MOD), (PATCHED_IMG, STAGED_IMG)):
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)
        dst.chmod(0o644)
    assert BUSYBOX.is_file() and LPTOOLS.is_file(), "recovery tools missing"
    assert UPDATE_BINARY.is_file() and UPDATER_SCRIPT.is_file(), "update scripts missing"

    sh = shutil.which("sh")
    if sh:
        subprocess.run([sh, "-n", str(UPDATE_BINARY)], check=True)

    DIST.mkdir(parents=True, exist_ok=True)
    tmp = OUT.with_suffix(".zip.tmp")
    with zipfile.ZipFile(tmp, "w") as zf:
        for name, mode, path in ENTRIES:
            info = zipfile.ZipInfo(name, date_time=FIXED_DATE)
            info.create_system = 3
            info.external_attr = mode << 16
            data = b"" if path is None else path.read_bytes()
            info.compress_type = zipfile.ZIP_DEFLATED if data else zipfile.ZIP_STORED
            zf.writestr(info, data, compress_type=info.compress_type, compresslevel=9 if data else None)
    tmp.replace(OUT)

    with zipfile.ZipFile(OUT) as zf:
        assert zf.testzip() is None, "zip CRC error"
        names = zf.namelist()
        assert names == [entry[0] for entry in ENTRIES], "unexpected zip entries"
        for name, mode, _ in ENTRIES:
            info = zf.getinfo(name)
            assert (info.external_attr >> 16) == mode, f"mode mismatch for {name}"
        assert sha(zf.read("payload/flashlights-mt6789-o7.ko")) == hashes["EXPECTED_MOD_SHA"]
        assert sha(zf.read("payload/vendor_dlkm_tanzanite.img")) == hashes["EXPECTED_IMG_SHA"]

    digest = sha(OUT.read_bytes())
    SHA_FILE.write_text(f"{digest}  {OUT.name}\n")
    print(f"wrote {OUT} ({OUT.stat().st_size} bytes)")
    print(f"sha256 {digest}")
    print(f"wrote {SHA_FILE}")


if __name__ == "__main__":
    main()
