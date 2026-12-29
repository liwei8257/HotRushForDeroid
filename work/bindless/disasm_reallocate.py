#!/usr/bin/env python3
"""Disassemble 0x141a7d0 (CopySharedMips) and 0x13e4f80..0x13e5220 (RHIAsyncReallocateTexture2D) in main."""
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

    for title, lo, hi in [
        ("0x141a7d0 (CopySharedMips)", 0x141a7d0, 0x141a980),
        ("0x13e4fc0..0x13e5120 (RHIAsyncReallocateTexture2D start)", 0x13e4fc0, 0x13e5120),
    ]:
        print(f"\n=== {title} ===")
        for ins in md.disasm(text[lo:hi], lo):
            print(f"  {ins.address:#x}: {ins.mnemonic:8s} {ins.op_str}")

if __name__ == "__main__":
    main()
