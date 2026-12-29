#!/usr/bin/env python3
"""1) Disassemble 0x13bb6c0..0x13bba20 (THE NVN2MemoryManager pool-type flag initialization, incl. 0x13bb7f8 mov w9, #0x64!).
2) Quantify EVERY placed pool in work/device/boot10_openworld_oom.log by reason ("a texture in a shader-code pool" vs others)
   AND list the exact top-8 Open World images + their NVN formats!
"""
import re
import sys
from pathlib import Path
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

REPO = Path(r"d:\playground\swap2-hotwheels\Swap2-Native")
NUP_PATH = r"C:\Users\new\Desktop\playground\hot\HOT WHEELS INFINITE RUSH [0400DBB02626E000](v1.0.9)(10 DLC).nup"
OOM_LOG = Path(r"d:\playground\swap2-hotwheels\work\device\boot10_openworld_oom.log")

sys.path.insert(0, str(REPO / "dm/tools"))
import nup, nso

def main():
    # 1. Quantify placed pools in boot10_openworld_oom.log
    print("=== 1. PLACED POOLS IN boot10_openworld_oom.log BY REASON ===")
    lines = OOM_LOG.read_text(encoding="utf-8", errors="replace").splitlines()
    by_reason = {}
    tex_sh_pools = []
    for i, ln in enumerate(lines, 1):
        m = re.search(r"memory pool (0x[0-9a-f]+)\+(0x[0-9a-f]+) placed when the GPU was given [^(]+\(([^;)]+)", ln)
        if m:
            addr, sz_hex, why = m.group(1), m.group(2), m.group(3).strip()
            sz = int(sz_hex, 16)
            by_reason.setdefault(why, []).append((addr, sz))
            if "texture in a shader-code pool" in why:
                tex_sh_pools.append((i, addr, sz))
        m2 = re.search(r"memory pool (0x[0-9a-f]+)\+(0x[0-9a-f]+) \(placed by parts\): placing (?:part [^ ]+|the rest of it whole) \(([^)]+)\) for [^(]+\(([^)]+)\)", ln)
        if m2:
            pass
    for why, items in sorted(by_reason.items(), key=lambda kv: -sum(x[1] for x in kv[1])):
        tot = sum(x[1] for x in items)
        print(f"  {why:55s}: {len(items):4d} pools, {tot/1048576:7.1f} MiB")

    # Also check ALL "memory pool 0x..." lines with "placed" or "parts"
    part_by_reason = {}
    for ln in lines:
        m = re.search(r"memory pool (0x[0-9a-f]+)\+(0x[0-9a-f]+) \(placed by parts\): placing .*?for [^(]+\(([^)]+)\)", ln)
        if m:
            sz = int(m.group(2), 16)
            why = m.group(3).strip()
            part_by_reason.setdefault(why, set()).add((m.group(1), sz))
    print("\n=== 1b. PLACED-BY-PARTS POOLS (UNIQUE) ===")
    for why, items in sorted(part_by_reason.items(), key=lambda kv: -sum(x[1] for x in kv[1])):
        tot = sum(x[1] for x in items)
        print(f"  {why:55s}: {len(items):4d} pools, {tot/1048576:7.1f} MiB")

    # Print all "largest of" lines from boot10_openworld_oom.log!
    print("\n=== 1c. ALL TOP-8 IMAGE CENSUS LINES IN boot10_openworld_oom.log ===")
    for i, ln in enumerate(lines, 1):
        if "largest of" in ln:
            print(f"  L{i}: {ln}")

    # 2. Disassemble 0x13bb6c0..0x13bba40!
    n = nup.open_nup(NUP_PATH)
    ex = {k: v for k, v in n.children(n.node("base/exefs"))}
    mod = nso.load(n.read(ex["main"]), "main")
    text = bytes(mod.image[mod.segments[0][0]:mod.segments[0][0] + mod.segments[0][1]])
    md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)

    print("\n=== 2. DISASM 0x13bb6c0..0x13bba40 (NVN2MemoryManager pool-type setup & mov w9, #0x64!) ===")
    for ins in md.disasm(text[0x13bb6c0:0x13bba40], 0x13bb6c0):
        mark = " <<<" if ins.address == 0x13bb7f8 else ""
        print(f"  {ins.address:#x}: {ins.mnemonic:8s} {ins.op_str}{mark}")

if __name__ == "__main__":
    main()
