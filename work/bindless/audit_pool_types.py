#!/usr/bin/env python3
"""Inspect FNVN2Memory pool type table (0xbd030e8), exact NVNmemoryPoolFlags per pool type,
and ALL callers of 0x13ba4b8 (FNVN2Memory::Allocate) in main NSO!
"""
import struct
import sys
from pathlib import Path
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

REPO = Path(r"d:\playground\swap2-hotwheels\Swap2-Native")
NUP_PATH = r"C:\Users\new\Desktop\playground\hot\HOT WHEELS INFINITE RUSH [0400DBB02626E000](v1.0.9)(10 DLC).nup"
OOM_LOG = Path(r"d:\playground\swap2-hotwheels\work\device\boot10_openworld_oom.log")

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

    print("=== 1. ALL CALLERS OF 0x13ba4b8 (FNVN2Memory::Allocate(mgr, pool_type, size, align)) ===")
    callers = []
    for off in range(0, t_sz, 4):
        w = struct.unpack_from("<I", text, off)[0]
        if (w & 0x7C000000) == 0x14000000:
            imm26 = w & 0x3FFFFFF
            if imm26 & 0x2000000: imm26 -= 0x4000000
            if off + imm26 * 4 == 0x13ba4b8:
                callers.append(off)
    print(f"  Found {len(callers)} callers: {[hex(a) for a in callers]}")
    for a in callers:
        print(f"  --- @ {a:#x} ---")
        for ins in md.disasm(text[a-0x24:a+8], a-0x24):
            mark = " <<<" if ins.address == a else ""
            print(f"    {ins.address:#x}: {ins.mnemonic:8s} {ins.op_str}{mark}")

    print("\n=== 2. DISASM 0x13d06d0..0x13d0800 (refs 0xbd030e8) ===")
    for ins in md.disasm(text[0x13d06d0:0x13d0800], 0x13d06d0):
        print(f"  {ins.address:#x}: {ins.mnemonic:8s} {ins.op_str}")

    print("\n=== 3. DISASM 0x13e0b80..0x13e0dc0 (pool table init, refs 0xbd030e8) ===")
    for ins in md.disasm(text[0x13e0b80:0x13e0dc0], 0x13e0b80):
        print(f"  {ins.address:#x}: {ins.mnemonic:8s} {ins.op_str}")

    print("\n=== 4. DISASM 0x13e1340..0x13e1520 (refs 0xbd030e8) ===")
    for ins in md.disasm(text[0x13e1340:0x13e1520], 0x13e1340):
        print(f"  {ins.address:#x}: {ins.mnemonic:8s} {ins.op_str}")

    # Check static initializer for 0xbd030e8 in .init_array or data!
    print(f"\n=== 5. OOM LOG EXISTS? {OOM_LOG.exists()} ===")
    if OOM_LOG.exists():
        print(f"  Size: {OOM_LOG.stat().st_size} bytes")

if __name__ == "__main__":
    main()
