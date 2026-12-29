#!/usr/bin/env python3
"""1) Identify [0xbd01730] & [0xbd01748], plus 0x13e11cc & 0x13ea2dc.
2) Check DefaultEngine.ini / Switch2Engine.ini for RVT PoolSize / VirtualTexture / ReflectionCapture / Heightmap config.
"""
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

    # Search for ADRP #0xbd01000 + #0x730 or #0x748 across 0x7a00000..0x7a2b000 (NVN bootstrapper!)
    print("=== Init of 0xbd01730 & 0xbd01748 in 0x7a00000..0x7a2b000 ===")
    insns = list(md.disasm(text[0x7a20000:0x7a2b000], 0x7a20000))
    for i, ins in enumerate(insns):
        if ins.mnemonic == "adrp" and "#0xbd01000" in ins.op_str:
            for j in range(i+1, min(len(insns), i+5)):
                if any(s in insns[j].op_str for s in ["#0x730", "#0x748"]):
                    ctx = " | ".join(f"{insns[k].address:#x}:{insns[k].mnemonic} {insns[k].op_str}" for k in range(max(0, i-4), min(len(insns), j+4)))
                    print(" ", ctx)
                    break

    # Also check what 0xbd01730 and 0xbd01748 point to in GOT/data or if set via 0x13c9000..0x13cd000
    print("\n=== Check 0x13c9b50..0x13c9c20 (NVN pool proc init) ===")
    for ins in md.disasm(text[0x13c9b50:0x13c9c20], 0x13c9b50):
        print(f"  {ins.address:#x}: {ins.mnemonic:8s} {ins.op_str}")

    # Read strings referenced by 0x13c9b64..0x13c9c00
    for addr in [0x816004b, 0x82374e1, 0x80ee67e, 0x81a54c9, 0x81d7adf]:
        end = img.find(b"\x00", addr)
        print(f"  str @ {addr:#x}: {img[addr:end].decode('ascii', errors='ignore')}")

    # Check pointers at 0x9e2f7e8, 0x9e2f7f0, 0x9e2f7f8, 0x9e2ff08, 0x9e2ff28 in GOT/data!
    print("\n=== Check relocations / data around 0x9e2f7e8, 0x9e2f7f0, 0x9e2f7f8 ===")
    for a in [0x9e2f7e8, 0x9e2f7f0, 0x9e2f7f8, 0x9e2ff08, 0x9e2ff28]:
        val = struct.unpack_from("<Q", img, a)[0]
        print(f"  [{a:#x}] = {val:#x}")

    # Disassemble 0x13e11a0..0x13e1210 and 0x13ea2d0..0x13ea380
    for s, e, title in [
        (0x13e11a0, 0x13e1220, "0x13e11cc GetBufferAddress site"),
        (0x13ea2d0, 0x13ea390, "0x13ea2dc GetBufferAddress site"),
    ]:
        print(f"\n=== {title} ===")
        for ins in md.disasm(text[s:e], s):
            print(f"  {ins.address:#x}: {ins.mnemonic:8s} {ins.op_str}")

    # Check DefaultEngine.ini and Switch2Engine.ini for VirtualTexturePoolConfig / RVT!
    print("\n=== VirtualTexture sections in DefaultEngine.ini & Switch2Engine.ini ===")
    for p in [
        Path(r"d:\playground\swap2-hotwheels\work\ue5-config\extracted\hotwheels3\Config\DefaultEngine.ini"),
        Path(r"d:\playground\swap2-hotwheels\work\ue5-config\extracted\hotwheels3\Platforms\Switch2\Config\Switch2Engine.ini"),
        Path(r"d:\playground\swap2-hotwheels\work\ue5-config\extracted\Engine\Config\BaseEngine.ini"),
    ]:
        lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
        for i, ln in enumerate(lines):
            if any(k in ln.lower() for k in ["virtualtexturepool", "poolsizescale", "fixedpool", "sizeinmegabyte", "rvt", "reflectioncapture"]):
                print(f"  {p.name}:{i+1}: {ln}")

if __name__ == "__main__":
    main()
