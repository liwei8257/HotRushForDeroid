#!/usr/bin/env python3
"""1) Disassemble 0x13ba5d0..0x13ba660 (dedicated pool path) and 0x13ceb00..0x13ced40 (NVN2MemoryManager sub-allocator init).
2) Check if FNVN2Texture ever reads [res+0x98] (gpu_addr) anywhere in NVN2Texture.cpp (0x13e2000..0x13eb500).
3) Search main rodata for UE5 CVars controlling RVT (4624x4624), ReflectionCapture (64x64x774), and Shadow/Heightmap (4096x4096).
"""
import re
import struct
import sys
from pathlib import Path
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

REPO = Path(r"d:\playground\swap2-hotwheels\Swap2-Native")
NUP_PATH = r"C:\Users\new\Desktop\playground\hot\HOT WHEELS INFINITE RUSH [0400DBB02626E000](v1.0.9)(10 DLC).nup"

sys.path.insert(0, str(REPO / "dm/tools"))
import nup, nso

def main():
    n = nup.open_nup(NUP_PATH)
    ex = {k: v for k, v in n.children(n.node("base/exefs"))}
    mod = nso.load(n.read(ex["main"]), "main")
    (t_off, t_sz), (r_off, r_sz), (d_off, d_sz) = mod.segments
    img = bytes(mod.image)
    text = img[t_off:t_off + t_sz]
    ro = img[r_off:r_off + r_sz]
    md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)

    print("=== 1. DEDICATED POOL PATH 0x13ba5c0..0x13ba660 ===")
    for ins in md.disasm(text[0x13ba5c0:0x13ba660], 0x13ba5c0):
        print(f"  {ins.address:#x}: {ins.mnemonic:8s} {ins.op_str}")

    print("\n=== 2. SUB-ALLOCATOR INIT 0x13ceb00..0x13ced80 ===")
    for ins in md.disasm(text[0x13ceb00:0x13ced80], 0x13ceb00):
        print(f"  {ins.address:#x}: {ins.mnemonic:8s} {ins.op_str}")

    # Check if 0x13e2828..0x13e31c0 (FNVN2Texture ctor) sets w1=0,1,2 and check ALL readers of [res+0x98] in NVN2Texture!
    print("\n=== 3. READS OF +0x98 (gpu_addr) IN NVN2Texture (0x13e2000..0x13eb500) ===")
    for ins in md.disasm(text[0x13e2000:0x13eb500], 0x13e2000):
        if "#0x98]" in ins.op_str and ins.mnemonic.startswith("ld"):
            print(f"  {ins.address:#x}: {ins.mnemonic:8s} {ins.op_str}")

    # Check what 0x13e3098 (caller of 0x13ba4b8 with w1=0!) is!
    print("\n=== 4. CALLER 0x13e3098 OF 0x13ba4b8 (w1=0 inside FNVN2Texture!) ===")
    for ins in md.disasm(text[0x13e3040:0x13e30f0], 0x13e3040):
        print(f"  {ins.address:#x}: {ins.mnemonic:8s} {ins.op_str}")

    # Search UTF-16LE CVars for r.VT. / r.ReflectionCapture / r.Shadow.Virtual / r.SkyLight
    print("\n=== 5. RELEVANT UE5 CVARS IN MAIN ===")
    for prefix in ["r.VT.", "r.ReflectionCapture", "r.Shadow.Virtual", "r.Streaming.PoolSize", "r.Shadow.MaxResolution", "r.Shadow.MaxCSMResolution", "r.Lumen.Reflections"]:
        kw = prefix.encode("utf-16-le")
        hits = set()
        pos = 0
        while True:
            idx = ro.find(kw, pos)
            if idx < 0: break
            end = idx
            while end + 1 < len(ro) and not (ro[end] == 0 and ro[end+1] == 0) and end - idx < 160:
                end += 2
            s = ro[idx:end].decode("utf-16-le", errors="replace")
            if all(32 <= ord(c) < 127 for c in s):
                hits.add(s)
            pos = idx + 2
        print(f"  [{prefix}] ({len(hits)} hits): {sorted(hits)[:15]}")

if __name__ == "__main__":
    main()
