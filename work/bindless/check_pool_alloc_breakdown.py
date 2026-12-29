#!/usr/bin/env python3
"""1) Disassemble 0x13cec60..0x13cedc0 (NVN2MemoryManager sub-allocator init loop for pool types 0..5!).
2) Verify if FNVN2TextureResource+0x98 (gpu_addr) is EVER read anywhere for FNVN2Texture!
3) Decode the exact NVN formats of all Top-8 Open World images from boot10_openworld_oom.log.
"""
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
    text = bytes(mod.image[mod.segments[0][0]:mod.segments[0][0] + mod.segments[0][1]])
    md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)

    print("=== 1. SUB-ALLOCATOR INIT LOOP 0x13cec60..0x13cedd0 ===")
    for ins in md.disasm(text[0x13cec60:0x13cedd0], 0x13cec60):
        print(f"  {ins.address:#x}: {ins.mnemonic:8s} {ins.op_str}")

    print("\n=== 2. CHECK ALL READS OF [xN, #0x98] IN 0x13e2000..0x13eb500 (context!) ===")
    insns = list(md.disasm(text[0x13e2000:0x13eb500], 0x13e2000))
    for i, ins in enumerate(insns):
        if "#0x98]" in ins.op_str and "[sp," not in ins.op_str and ins.mnemonic.startswith("ld"):
            print(f"  --- hit @ {ins.address:#x} ---")
            for j in range(max(0, i-3), min(len(insns), i+3)):
                m = " <<<" if j == i else ""
                print(f"    {insns[j].address:#x}: {insns[j].mnemonic:8s} {insns[j].op_str}{m}")

    print("\n=== 3. CHECK ALL READS OF [xN, #0x80] (FNVN2Texture->res) FOLLOWED BY +0x98 IN ENTIRE NVN2RHI (0x13b8000..0x1400000) ===")
    insns = list(md.disasm(text[0x13b8000:0x1400000], 0x13b8000))
    for i, ins in enumerate(insns):
        if "#0x98]" in ins.op_str and "[sp," not in ins.op_str and ins.mnemonic.startswith("ld"):
            # check if previous 4 insns loaded [reg, #0x80]
            prev = " | ".join(f"{insns[j].mnemonic} {insns[j].op_str}" for j in range(max(0, i-4), i))
            if "#0x80]" in prev:
                print(f"  {ins.address:#x}: {ins.mnemonic} {ins.op_str}   (prev: {prev})")

if __name__ == "__main__":
    main()
