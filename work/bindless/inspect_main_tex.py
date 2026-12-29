#!/usr/bin/env python3
"""Inspect main NSO inside Hot Wheels .nup for NVN texture upload paths, GOB flags, format 0xa2, and 0xc7 layout."""
import re
import struct
import sys
from pathlib import Path
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

REPO = Path(r"d:\playground\swap2-hotwheels\Swap2-Native")
NUP_PATH = r"C:\Users\new\Desktop\playground\hot\HOT WHEELS INFINITE RUSH [0400DBB02626E000](v1.0.9)(10 DLC).nup"

sys.path.insert(0, str(REPO / "dm/tools"))
sys.path.insert(0, str(REPO / "dm/games"))
sys.path.insert(0, str(REPO / "dm/gfx/tools"))

import nup
import nso

def main():
    n = nup.open_nup(NUP_PATH)
    exefs_node = n.node("base/exefs")
    exefs_files = {name: node for name, node in n.children(exefs_node)}
    raw = n.read(exefs_files["main"])
    mod = nso.load(raw, "main")
    (t_off, t_sz), (r_off, r_sz), (d_off, d_sz) = mod.segments
    text = bytes(mod.image[t_off:t_off + t_sz])
    ro = bytes(mod.image[r_off:r_off + r_sz])
    rw = bytes(mod.image[d_off:d_off + d_sz])
    print(f"main: text={t_sz:#x} @ {t_off:#x}, ro={r_sz:#x} @ {r_off:#x}, rw={d_sz:#x} @ {d_off:#x}")

    # 1. Search for NVN strings in rodata
    nvn_strs = {}
    for m in re.finditer(rb"nvn[A-Z][A-Za-z0-9_]{3,80}\x00", ro):
        s = m.group(0)[:-1].decode("ascii", errors="replace")
        addr = r_off + m.start()
        if any(k in s for k in ("Texture", "CopyBuffer", "CopyTexture", "DeviceBuilder", "Packaged", "WriteTexels", "Virtual", "MemoryPool", "Mip", "Stride")):
            nvn_strs[s] = addr
    print(f"\nFound {len(nvn_strs)} relevant NVN strings in rodata:")
    for s in sorted(nvn_strs):
        if any(k in s for k in ("SetPackaged", "WriteTexels", "ReadTexels", "CopyBufferToTexture", "CopyTextureTo", "CopyBufferToBuffer", "DeviceBuilderSetFlags", "SetCopyRowStride", "SetCopyImageStride", "SetStorage", "SetFlags", "MapVirtual")):
            print(f"  {nvn_strs[s]:#x}: {s}")

    # 2. Search UE5 NVN RHI strings related to texture upload / swizzle / Switch2 / NVN2 / Ounce / packaged
    print("\nUE5 NVN texture/swizzle strings in rodata:")
    for pat in [
        rb"NVN2[^\x00]{0,100}",
        rb"nvnTexture[^\x00]{0,100}",
        rb"CopyBufferToTexture[^\x00]{0,100}",
        rb"PackagedTexture[^\x00]{0,100}",
        rb"BlockLinear[^\x00]{0,100}",
        rb"Swizzle[^\x00]{0,100}",
        rb"r\.NVN\.[^\x00]{0,100}",
        rb"r\.Switch[^\x00]{0,100}",
        rb"r\.Ounce\.[^\x00]{0,100}",
        rb"bUsePackaged[^\x00]{0,100}",
        rb"TextureStreaming[^\x00]{0,80}",
    ]:
        hits = set()
        for m in re.finditer(pat, ro):
            s = m.group(0).decode("ascii", errors="replace")
            if len(s) < 120:
                hits.add(s)
        if hits:
            print(f"  [{pat.decode('ascii', errors='replace')}] ({len(hits)} hits):")
            for s in sorted(hits)[:25]:
                print(f"    {s}")

    # 3. Search UTF-16LE strings for r.NVN / r.Switch / r.Ounce / Packaged / BlockLinear
    print("\nUTF-16LE UE5 CVars / NVN texture strings:")
    for kw in [b"r\x00.\x00N\x00V\x00N\x00", b"r\x00.\x00O\x00u\x00n\x00c\x00e\x00", b"P\x00a\x00c\x00k\x00a\x00g\x00e\x00d\x00T\x00e\x00x\x00t\x00u\x00r\x00e\x00", b"B\x00l\x00o\x00c\x00k\x00L\x00i\x00n\x00e\x00a\x00r\x00", b"G\x00O\x00B\x00"]:
        hits = set()
        start = 0
        while True:
            idx = ro.find(kw, start)
            if idx < 0:
                break
            end = idx
            while end + 1 < len(ro) and not (ro[end] == 0 and ro[end+1] == 0) and (end - idx) < 200:
                end += 2
            s = ro[idx:end].decode("utf-16le", errors="replace")
            hits.add(s)
            start = idx + 2
        if hits:
            print(f"  [{kw.decode('utf-16le')}] ({len(hits)} hits):")
            for s in sorted(hits)[:30]:
                print(f"    {s}")

if __name__ == "__main__":
    main()
