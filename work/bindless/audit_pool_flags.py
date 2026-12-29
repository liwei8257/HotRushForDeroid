#!/usr/bin/env python3
"""Audit ALL memory pool creation sites and pool flag tables in main NSO (NVN2RHI),
and check why texture pools get flags=0x64 (CPU_CACHED | GPU_CACHED | SHADER_CODE)
and whether texture-only pools are distinct from shader/buffer pools!
"""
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

    print("=== 1. DISASM 0x13d0010 (THE sole nvnMemoryPoolInitialize wrapper in NVN2RHI!) ===")
    for ins in md.disasm(text[0x13d0010:0x13d0120], 0x13d0010):
        print(f"  {ins.address:#x}: {ins.mnemonic:8s} {ins.op_str}")

    print("\n=== 2. ALL CALLERS OF 0x13d0010 IN ENTIRE MAIN ===")
    callers = []
    for off in range(0, t_sz, 4):
        w = struct.unpack_from("<I", text, off)[0]
        if (w & 0x7C000000) == 0x14000000:
            imm26 = w & 0x3FFFFFF
            if imm26 & 0x2000000:
                imm26 -= 0x4000000
            dst = off + imm26 * 4
            if dst == 0x13d0010:
                callers.append((off, "BL" if (w >> 31) else "B"))
    print(f"  Found {len(callers)} callers: {[(hex(a), op) for a, op in callers]}")
    for a, op in callers:
        print(f"\n  --- Caller @ {a:#x} ({op}) ---")
        for ins in md.disasm(text[max(0, a-0x50):min(t_sz, a+0x30)], max(0, a-0x50)):
            mark = " <<<" if ins.address == a else ""
            print(f"    {ins.address:#x}: {ins.mnemonic:8s} {ins.op_str}{mark}")

    # Also check ALL NVN memory pool initialization sites outside 0x13d0010 (e.g. sdk_loader)
    print("\n=== 3. CHECK FNVN2MemoryManager INIT (writes to [x0+0x3258..0x32b0] and 0xbd030e8!) ===")
    # Find code referencing 0xbd030e8 or storing into +0x3258
    for off in range(0x13b0000, 0x1400000, 4):
        w = struct.unpack_from("<I", text, off)[0]
        # ADRP to 0xbd03000
        if (w & 0x9F000000) == 0x90000000:
            immlo = (w >> 29) & 3
            immhi = (w >> 5) & 0x7FFFF
            imm = (immhi << 2) | immlo
            if imm & 0x100000: imm -= 0x200000
            page = (off & ~0xFFF) + (imm << 12)
            if page == 0xbd03000:
                for j in range(1, 5):
                    w2 = struct.unpack_from("<I", text, off + 4*j)[0]
                    if (w2 & 0xFFC00000) == 0x91000000 and ((w2 >> 10) & 0xFFF) == 0xe8:
                        print(f"  Ref to 0xbd030e8 @ {off:#x}")
                        break

    # Find references to +0x3258..+0x32b0 (imm12 = 0x3258/8 = 0x64b..0x656)
    pool_mgr_sites = []
    for off in range(0x13b0000, 0x1400000, 4):
        w = struct.unpack_from("<I", text, off)[0]
        if (w & 0xFFB00000) == 0xF9000000:  # STR/LDR 64-bit unsigned imm
            imm = ((w >> 10) & 0xFFF) * 8
            if 0x3258 <= imm <= 0x32b8:
                is_str = ((w >> 22) & 1) == 0
                if is_str:
                    pool_mgr_sites.append((off, imm))
    print(f"\n  STR sites to [+0x3258..0x32b8]: {[(hex(a), hex(o)) for a, o in pool_mgr_sites[:20]]}")
    if pool_mgr_sites:
        lo = max(0, pool_mgr_sites[0][0] - 0x80)
        hi = min(t_sz, pool_mgr_sites[-1][0] + 0x60)
        if hi - lo > 0x400:
            hi = lo + 0x400
        print(f"\n=== 4. DISASM POOL MANAGER INIT ({lo:#x}..{hi:#x}) ===")
        for ins in md.disasm(text[lo:hi], lo):
            print(f"  {ins.address:#x}: {ins.mnemonic:8s} {ins.op_str}")

if __name__ == "__main__":
    main()
