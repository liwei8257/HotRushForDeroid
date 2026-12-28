#!/usr/bin/env python3
"""Deep read-only inspection of RomFS, IoStore/Pak, NRO, and UE5/SDK markers."""
import collections
import os
import re
import struct
import sys
from pathlib import Path

REPO = Path(r"d:\playground\swap2-hotwheels\Swap2-Native")
NUP_PATH = r"C:\Users\new\Desktop\playground\hot\HOT WHEELS INFINITE RUSH [0400DBB02626E000](v1.0.9)(10 DLC).nup"

sys.path.insert(0, str(REPO / "dm/tools"))
sys.path.insert(0, str(REPO / "dm/games"))
sys.path.insert(0, str(REPO / "dm/gfx/tools"))

import nup
import nso
import nso_syms
import romfs
import uepak
import sdk_patches
import ue_malloc
import ue_region
import ue_cvar

def main():
    n = nup.open_nup(NUP_PATH)
    romfs_virtual = f"{NUP_PATH}:base/romfs"

    print("=== ALL 23 ROMFS FILES ===")
    rnode = n.node("base/romfs")
    for rel, dirs, files in n.walk(rnode):
        for fn in files:
            fp = f"{rel}/{fn}" if rel else fn
            sz, off, stored, sha, codec = n.record(n.find(fp, rnode))
            print(f"  {fp:95s} {sz:13d} B ({sz/1048576:8.2f} MiB)  {'zstd' if codec else 'raw'}")

    print("\n=== SMALL TEXT / VERSION FILES IN ROMFS ===")
    for fn in ["Manifest_UFSFiles_Switch2.txt", "Manifest_NonUFSFiles_Switch2.txt", "Manifest_DebugFiles_Switch2.txt", "Cloud/hotwheels3.version"]:
        pass
    for rel, dirs, files in n.walk(rnode):
        for fn in files:
            fp = f"{rel}/{fn}" if rel else fn
            node = n.find(fp, rnode)
            sz = n.file_size(node)
            if fn.endswith((".version", ".ini", ".tps")) or (sz < 2000 and fn.endswith(".txt")):
                print(f"  --- {fp} ({sz} B) ---")
                print("  " + n.read(node).decode("utf-8", errors="replace").replace("\n", "\n  "))
            elif fn.startswith("Manifest_") and fn.endswith(".txt"):
                txt = n.read(node).decode("utf-8", errors="replace")
                lines = txt.splitlines()
                print(f"  --- {fp} ({sz} B, {len(lines)} lines) ---")
                shaders = [l for l in lines if "shader" in l.lower() or "wwise" in l.lower() or "bink" in l.lower() or ".bk2" in l.lower() or ".mp4" in l.lower() or ".bnk" in l.lower() or ".pck" in l.lower() or "dlss" in l.lower() or "ngx" in l.lower()]
                print(f"    first 5 lines: {lines[:5]}")
                print(f"    shader/audio/video/dlss matches ({len(shaders)}):")
                for s in shaders[:30]:
                    print(f"      {s}")

    print("\n=== UEPAK ARCHIVE NAMES FROM MANIFESTS ===")
    names = uepak.archive_names(romfs_virtual)
    print(f"  archive_names: {names}")

    print("\n=== IOSTORE TOC INSPECTION ===")
    for utoc_rel in ["hotwheels3/Content/Paks/global.utoc", "hotwheels3/Content/Paks/pakchunk0-Switch2.utoc"]:
        vpath = f"{romfs_virtual}/{utoc_rel}"
        toc = uepak.Toc(vpath)
        by_type = collections.Counter(c[11] for c in toc.ids)
        lib_idxs = toc.of_type(uepak.IO_SHADER_LIBRARY)
        code_idxs = toc.of_type(uepak.IO_SHADER_CODE)
        print(f"  {utoc_rel}:")
        print(f"    version={toc.version}, chunks={len(toc.ids)}, blocks={len(toc.blocks)}, block_size={toc.block_size}, methods={toc.methods}, encrypted={toc.encrypted}")
        print(f"    chunk types (byte 11): {dict(sorted(by_type.items()))}")
        print(f"    IO_SHADER_LIBRARY (type {uepak.IO_SHADER_LIBRARY}): {len(lib_idxs)}")
        for idx in lib_idxs:
            print(f"      chunk[{idx}] id={toc.ids[idx].hex()} range={toc.ranges[idx]} -> name={uepak.io_library_name(toc, idx, names)}")
        print(f"    IO_SHADER_CODE (type {uepak.IO_SHADER_CODE}): {len(code_idxs)}")

    print("\n=== PAK FOOTER INSPECTION ===")
    pak_node = n.find("hotwheels3/Content/Paks/pakchunk0-Switch2.pak", rnode)
    pak_sz = n.file_size(pak_node)
    with n.open(pak_node) as f:
        f.seek(pak_sz - 0x100)
        tail = f.read(0x100)
    magic_pos = tail.rfind(struct.pack("<I", 0x5A6F12E1))
    print(f"  pak size={pak_sz}, magic at tail+{magic_pos:#x} (EOF-{0x100 - magic_pos:#x})")
    if magic_pos >= 0:
        # Footer v11 is 0xdd bytes: guid(16), enc(1), magic(4), ver(4), ioff(8), isz(8), sha1(20), methods(5*32=160) -> total 221 = 0xdd
        enc = tail[magic_pos - 1]
        ver, ioff, isz = struct.unpack_from("<IQQ", tail, magic_pos + 4)
        meth_off = magic_pos + 4 + 4 + 8 + 8 + 20
        meths_raw = tail[meth_off:]
        meths = [meths_raw[i:i+32].split(b"\0", 1)[0].decode("latin1", errors="replace") for i in range(0, len(meths_raw) - 31, 32)]
        print(f"  encrypted_index={enc}, version={ver}, index_off={ioff:#x}, index_size={isz:#x}, methods={meths}")
        print(f"  footer remaining bytes after methods start: {len(meths_raw)} (EOF-{0x100 - (magic_pos - 17):#x} from guid)")
        if not enc:
            with n.open(pak_node) as f:
                f.seek(ioff)
                idx_head = f.read(min(isz, 256))
            print(f"  index head (raw): {idx_head[:120]!r}")

    print("\n=== MAIN NSO DEEP MARKERS (ASCII & UTF-16LE) ===")
    main_m = nso.load(n.read(n.node("base/exefs/main")), "main")
    img = bytes(main_m.image)
    for label, pat in [
        ("UTF-16 SF_GLSL", "SF_GLSL_".encode("utf-16-le")),
        ("UTF-16 SP_GLSL", "SP_GLSL_".encode("utf-16-le")),
        ("UTF-16 ++UE5", "++UE5".encode("utf-16-le")),
        ("UTF-16 Unreal", "Unreal".encode("utf-16-le")),
        ("UTF-16 hotwheels", "hotwheels".encode("utf-16-le")),
        ("UTF-16 DLSS", "DLSS".encode("utf-16-le")),
        ("UTF-16 Bink", "Bink".encode("utf-16-le")),
        ("UTF-16 Wwise", "Wwise".encode("utf-16-le")),
    ]:
        cnt = img.count(pat)
        samples = []
        pos = 0
        while len(samples) < 8:
            i = img.find(pat, pos)
            if i < 0: break
            chunk = img[i:i+120]
            # stop at UTF-16 null
            end = 0
            while end + 1 < len(chunk) and chunk[end:end+2] != b"\0\0":
                end += 2
            samples.append(chunk[:end].decode("utf-16-le", errors="replace"))
            pos = i + 2
        print(f"  {label}: count={cnt}, samples={samples}")

    for label, pat in [
        ("ASCII DLSS", b"DLSS"),
        ("ASCII NGX", b"NGX"),
        ("ASCII Wwise", b"Wwise"),
        ("ASCII FMOD", b"FMOD"),
        ("ASCII Bink", b"Bink"),
        ("ASCII OodleLZ_Decompress", b"OodleLZ_Decompress"),
        ("ASCII nvnDeviceSetDepthMode", b"nvnDeviceSetDepthMode"),
        ("ASCII NVN2", b"NVN2"),
        ("ASCII Ounce", b"Ounce"),
        ("ASCII PhysX", b"PhysX"),
    ]:
        cnt = img.count(pat)
        samples = []
        pos = 0
        while len(samples) < 5:
            i = img.find(pat, pos)
            if i < 0: break
            lo = max(0, i - 20)
            while lo < i and not (32 <= img[lo] < 127): lo += 1
            hi = min(len(img), i + 80)
            while hi > i and (img[hi-1] == 0 or not (32 <= img[hi-1] < 127)): hi -= 1
            s = img[lo:hi].split(b"\0", 1)[0].decode("ascii", errors="replace")
            samples.append(s)
            pos = i + len(pat)
        print(f"  {label}: count={cnt}, samples={samples}")

    print("\n=== NRO INSPECTION ===")
    nro_bytes = n.read(n.find("nro/EOSSDK-Switch2-Shipping.nro", rnode))
    print(f"  nro magic at +0x10: {nro_bytes[0x10:0x14]!r}, size={len(nro_bytes)}")
    nro_syms = nso_syms.dynsyms(nro_bytes)
    nro_imp = {s for s, d, _ in nro_syms if not d}
    nro_exp = {s for s, d, b in nro_syms if d and b in (1, 2)}
    print(f"  EOSSDK NRO: imports={len(nro_imp)}, exports={len(nro_exp)}, sample exports={sorted(nro_exp)[:10]}")

    print("\n=== REWRITER ENGINE-WIDE RULES CHECK ===")
    sdk_m = nso.load(n.read(n.node("base/exefs/sdk")), "sdk")
    sdk_img = bytes(sdk_m.image)
    print(f"  sdk build_id={sdk_m.build_id[:16].hex()}")
    try:
        sp = sdk_patches.cuts_for(sdk_img, sdk_m.segments[0][1]) if hasattr(sdk_patches, "cuts_for") else "check attrs"
        print(f"  sdk_patches attrs: {[a for a in dir(sdk_patches) if not a.startswith('_')]}")
    except Exception as e:
        print(f"  sdk_patches error: {e}")
    print(f"  ue_malloc attrs: {[a for a in dir(ue_malloc) if not a.startswith('_')]}")
    print(f"  ue_region attrs: {[a for a in dir(ue_region) if not a.startswith('_')]}")
    print(f"  ue_cvar NAMES: {ue_cvar.NAMES}")

if __name__ == "__main__":
    main()
