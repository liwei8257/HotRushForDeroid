#!/usr/bin/env python3
"""Verify every safety detail for pure-texture NVN2 pool separation + check Top-8 Open World images."""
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

    def dis(start, end, title):
        print(f"\n=== {title} ({start:#x}..{end:#x}) ===")
        for ins in md.disasm(text[start:end], start):
            print(f"  {ins.address:#x}: {ins.mnemonic:8s} {ins.op_str}")

    # 1. Exact values in 0x9e817dc (6 uint32 cutoffs) and pool bucket pairs
    print("=== 0x9e817dc (dedicated pool cutoffs for types 0..5) ===")
    cutoffs = struct.unpack_from("<6I", img, 0x9e817dc)
    print(" ", [hex(x) for x in cutoffs])

    print("\n=== Pool bucket (max_alloc, chunk_size) pairs in rodata ===")
    for name, addr in [
        ("Type2_b0", 0x8067a70),
        ("Type2_b1", 0x804f520),
        ("Type2_b2", 0x80569f0),
        ("Type2_b3", 0x8051148),
        ("Type3_b0", 0x8065d00),
        ("Type4_b0", 0x8060708),
        ("Type5_b0", 0x80503c0),
    ]:
        a, b = struct.unpack_from("<2I", img, addr)
        print(f"  {name} @ {addr:#x}: max_alloc={a:#x} ({a}), chunk_size={b:#x} ({b//1024} KiB)")

    # 2. Find ALL references to NVN proc pointers in NVN2RHI (0x13b0000..0x1425000):
    # - 0x9e30aa8 (nvnTextureGetTextureAddress)
    # - 0x9e2f7f8 (nvnMemoryPoolGetBufferAddress)
    # - 0xbd01730 & 0xbd01748 (called in FNVN2Memory::Free!)
    print("\n=== References in NVN2RHI (0x13b0000..0x1425000) to key NVN function pointers ===")
    insns = list(md.disasm(text[0x13b0000:0x1425000], 0x13b0000))
    for i, ins in enumerate(insns):
        if ins.mnemonic == "adrp":
            for label, page, off in [
                ("nvnTextureGetTextureAddress", "#0x9e30000", "#0xaa8"),
                ("nvnMemoryPoolGetBufferAddress", "#0x9e2f000", "#0x7f8"),
                ("nvn_slot_bd01730", "#0xbd01000", "#0x730"),
                ("nvn_slot_bd01748", "#0xbd01000", "#0x748"),
            ]:
                if page in ins.op_str:
                    for j in range(i+1, min(len(insns), i+6)):
                        if off in insns[j].op_str:
                            ctx = " | ".join(f"{insns[k].address:#x}:{insns[k].mnemonic} {insns[k].op_str}" for k in range(i, min(len(insns), j+3)))
                            print(f"  [{label}] {ctx}")
                            break

    # 3. Resolve what populates 0xbd01730 and 0xbd01748 by scanning 0x13c9000..0x13cb500 (or wherever nvn procs are initialized)
    print("\n=== Checking what populates 0xbd01730 & 0xbd01748 (and 0x9e2f7e8/7f0/7f8/f08/f28) ===")
    init_insns = list(md.disasm(text[0x13c9000:0x13cc000], 0x13c9000))
    for i, ins in enumerate(init_insns):
        if any(s in ins.op_str for s in ["#0x730", "#0x748", "#0xf08", "#0xf28", "#0x7e8", "#0x7f0", "#0x7f8"]):
            # check preceding 6 insns for adrp+add string
            ctx = " | ".join(f"{init_insns[k].address:#x}:{init_insns[k].mnemonic} {init_insns[k].op_str}" for k in range(max(0, i-4), min(len(init_insns), i+3)))
            print(f"  {ctx}")

    # 4. Check where 0xbd01730 and 0xbd01748 are written in ALL of NVN2RHI (0x13b0000..0x1425000)
    print("\n=== All writes to 0xbd01730 / 0xbd01748 / 0x9e2ff08 / 0x9e2ff28 in 0x13b0000..0x1425000 ===")
    for i, ins in enumerate(insns):
        if ins.mnemonic == "adrp" and ("#0xbd01000" in ins.op_str or "#0x9e2f000" in ins.op_str):
            for j in range(i+1, min(len(insns), i+6)):
                if any(s in insns[j].op_str for s in ["#0x730", "#0x748", "#0xf08", "#0xf28"]):
                    ctx = " | ".join(f"{insns[k].address:#x}:{insns[k].mnemonic} {insns[k].op_str}" for k in range(max(0, i-2), min(len(insns), j+4)))
                    print(f"  {ctx}")
                    break

    # 5. Disassemble 0x13d04e0..0x13d0604 (new-chunk path in SubAllocator::Allocate)
    dis(0x13d04e0, 0x13d0604, "SubAllocator::Allocate new-chunk tail")

    # 6. Disassemble 0x13efc8c..0x13efd60 (SubAllocator::FreeChunk)
    dis(0x13efc8c, 0x13efd60, "SubAllocator::FreeChunk")

    # 7. Disassemble 0x13c41e0..0x13c42a8 (what is caller 0x13c42d8?)
    dis(0x13c41e0, 0x13c42a8, "Function containing 0x13c42d8 (w1=0)")

    # 8. Check 0x13cec60..0x13ced80 (SubAllocator init loop - how Type 0..5 sub-allocators are constructed!)
    dis(0x13cec60, 0x13ced60, "SubAllocator init loop")

    # 9. Check what 0x13e2d30..0x13e2d44 (pool_type selection) checks! Disassemble 0x13e2a00..0x13e2b20 to see w21 & [x19+0x99] bits!
    dis(0x13e29a0, 0x13e2ac0, "FNVN2Texture builder flags -> w21 & [x19+0x99]")

if __name__ == "__main__":
    main()
