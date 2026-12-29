#!/usr/bin/env python3
"""Verify 0x13ba4b8 ([res+0x90] == cpu_ptr), all callers of 0x141a980/0x141a7d0, and find dead code cave in NVN2RHI or FMallocBinned3."""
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
    md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)

    print("=== 1. ALL CALLERS IN ENTIRE MAIN OF 0x141a980, 0x141a7d0, 0x13e5014 ===")
    targets = {0x141a980: "CopySharedMips_Wrapper", 0x141a7d0: "CopySharedMips_Inner", 0x13e5014: "RHIAsyncReallocateTexture2D"}
    hits = {k: [] for k in targets}
    for off in range(0, t_sz, 4):
        w = struct.unpack_from("<I", text, off)[0]
        if (w & 0x7C000000) == 0x14000000:  # B or BL
            imm26 = w & 0x3FFFFFF
            if imm26 & 0x2000000:
                imm26 -= 0x4000000
            dst = off + imm26 * 4
            if dst in hits:
                hits[dst].append((off, "BL" if (w >> 31) else "B"))
    for k, name in targets.items():
        print(f"  {name} ({k:#x}): {[(hex(a), op) for a, op in hits[k]]}")

    print("\n=== 2. DISASM 0x13ba4b8 (FNVN2Memory allocate -> [res+0x88..0xb8]) ===")
    for ins in md.disasm(text[0x13ba4b8:0x13ba580], 0x13ba4b8):
        print(f"  {ins.address:#x}: {ins.mnemonic:8s} {ins.op_str}")

    print("\n=== 3. CHECK 0xac100..0xac638 (FMallocBinned3::FMallocBinned3 - cut by ue_malloc!) ===")
    # Find ALL callers in entire main to 0xac100..0xac638
    ac_callers = []
    for off in range(0, t_sz, 4):
        w = struct.unpack_from("<I", text, off)[0]
        if (w & 0x7C000000) == 0x14000000:
            imm26 = w & 0x3FFFFFF
            if imm26 & 0x2000000:
                imm26 -= 0x4000000
            dst = off + imm26 * 4
            if 0xac100 <= dst < 0xac638 and not (0xac100 <= off < 0xac658):
                ac_callers.append((off, dst, "BL" if (w >> 31) else "B"))
    print(f"  External callers to 0xac100..0xac637: {[(hex(a), hex(d), op) for a, d, op in ac_callers]}")

    # Also check if any vtable/data pointer points into 0xac100..0xac637
    ro_data = img[r_off:]
    ptrs = []
    for off in range(0, len(ro_data) - 8, 8):
        v = struct.unpack_from("<Q", ro_data, off)[0]
        if 0xac100 <= v < 0xac638:
            ptrs.append((r_off + off, v))
    print(f"  Data/rodata pointers into 0xac100..0xac637: {[(hex(a), hex(v)) for a, v in ptrs]}")

if __name__ == "__main__":
    main()
