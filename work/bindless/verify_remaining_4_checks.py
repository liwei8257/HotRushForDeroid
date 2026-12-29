#!/usr/bin/env python3
"""Verify the final 4 safety checks for the 100% lossless pure-texture NVN2 pool patch."""
import struct, sys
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
    img = bytes(mod.image)
    text = img[mod.segments[0][0]:mod.segments[0][0] + mod.segments[0][1]]
    md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)

    # 1. Find ALL callers of 0x13d0120 (FNVN2SubAllocator::Allocate) in NVN2RHI
    print("=== 1. ALL CALLERS OF 0x13d0120 (FNVN2SubAllocator::Allocate) ===")
    insns = list(md.disasm(text[0x13b0000:0x1425000], 0x13b0000))
    for ins in insns:
        if ins.mnemonic in ("bl", "b") and ins.op_str == "#0x13d0120":
            print(f"  {ins.address:#x}: {ins.mnemonic} {ins.op_str}")

    # 2. Check w1 at ambiguous callers of 0x13ba4b8
    print("\n=== 2. Ambiguous callers of 0x13ba4b8 ===")
    for addr in [0x13ba094, 0x13c5bf0, 0x13c8210, 0x13cf300, 0x13db240]:
        print(f"  --- around {addr:#x} ---")
        for ins in md.disasm(text[addr - 0x40:addr + 4], addr - 0x40):
            print(f"    {ins.address:#x}: {ins.mnemonic:8s} {ins.op_str}")

    # 3. Check nvnMemoryPoolMap in hle_nvn.c
    print("\n=== 3. nvnMemoryPoolMap in hle_nvn.c ===")
    hle = (REPO / "dm/gfx/nvn/hle_nvn.c").read_text(encoding="utf-8", errors="replace").splitlines()
    for i, ln in enumerate(hle, 1):
        if "nvnMemoryPoolMap" in ln:
            for k in range(max(0, i-2), min(len(hle), i+6)):
                print(f"  L{k+1}: {hle[k]}")

    # 4. Check where nvnProgramSetShaders is called to verify shaders ONLY come from Type 3
    print("\n=== 4. Check callers of nvnProgramSetShaders / shader pool types ===")
    # Check 0x13c7d80..0x13c8220
    for ins in md.disasm(text[0x13c7da0:0x13c7de0], 0x13c7da0):
        print(f"  {ins.address:#x}: {ins.mnemonic:8s} {ins.op_str}")

    # 5. Verify 0x13e2d30..0x13e2d44 (does Type 1 ALWAYS have w21 bit 3 set?)
    print("\n=== 5. Check 0x13e2a50..0x13e2b60 (SetFlags call on TextureBuilder) ===")
    for ins in md.disasm(text[0x13e2b20:0x13e2c00], 0x13e2b20):
        print(f"  {ins.address:#x}: {ins.mnemonic:8s} {ins.op_str}")

    # 6. Check current patches.py to see what cave addresses are used
    pp = Path(r"d:\playground\swap2-hotwheels\work\profile\0400DBB02626E000\patches.py").read_text(encoding="utf-8")
    print(f"\n=== 6. Current patches.py length: {len(pp)} bytes ===")
    for ln in pp.splitlines():
        if "0xac" in ln or "0x141a980" in ln or "def " in ln:
            print(" ", ln)

if __name__ == "__main__":
    main()
