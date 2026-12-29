#!/usr/bin/env python3
"""Verify:
1. FNVN2Texture vtable[0x40] (0x8731438 + 0x40) and 0x31665b4 caller of 0x141a980.
2. 0x13ba598..0x13ba660 (confirms [res+0x90] == pool_mapped_cpu_ptr + offset).
3. Exact vtable store offset inside FMallocBinned3::FMallocBinned3 (0xac100..0xac638).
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

    # 1. Check FNVN2Texture vtable (0x8731438) slot +0x40 and +0x18
    vt = 0x8731438
    fn_18 = struct.unpack_from("<Q", img, vt + 0x18)[0]
    fn_40 = struct.unpack_from("<Q", img, vt + 0x40)[0]
    print(f"=== 1. FNVN2Texture vtable @ {vt:#x}: [+0x18]={fn_18:#x}, [+0x40]={fn_40:#x} ===")
    for name, a in [("vtable[+0x18]", fn_18), ("vtable[+0x40]", fn_40)]:
        if 0 < a < t_sz:
            print(f"  {name} ({a:#x}):")
            for ins in md.disasm(text[a:a+0x20], a):
                print(f"    {ins.address:#x}: {ins.mnemonic:8s} {ins.op_str}")

    # Check FRHICommandCopyTexture execute function (vtable 0x8732b70!)
    cmd_vt = 0x8732b70
    cmd_exec = struct.unpack_from("<Q", img, cmd_vt)[0]
    print(f"\n=== 2. FRHICommandCopyTexture vtable @ {cmd_vt:#x}: [+0]={cmd_exec:#x} ===")
    if 0 < cmd_exec < t_sz:
        for ins in md.disasm(text[cmd_exec:cmd_exec+0x80], cmd_exec):
            print(f"  {ins.address:#x}: {ins.mnemonic:8s} {ins.op_str}")

    # 3. Check 0x3166580..0x31665c4 (one of the 9 engine callers of 0x141a980)
    print("\n=== 3. Engine caller 0x31665b4 of 0x141a980 ===")
    for ins in md.disasm(text[0x3166580:0x31665c8], 0x3166580):
        print(f"  {ins.address:#x}: {ins.mnemonic:8s} {ins.op_str}")

    # 4. Check 0x13ba580..0x13ba620 (how 0x13ba4b8 fills output struct at x19 = [res+0x88..0xb8])
    print("\n=== 4. 0x13ba580..0x13ba620 (FNVN2Memory::Allocate) ===")
    for ins in md.disasm(text[0x13ba580:0x13ba620], 0x13ba580):
        print(f"  {ins.address:#x}: {ins.mnemonic:8s} {ins.op_str}")

    # 5. Check FMallocBinned3::FMallocBinned3 (0xac100..0xac200) to find exact vtable store offset!
    print("\n=== 5. FMallocBinned3::FMallocBinned3 (0xac100..0xac1c0) ===")
    for ins in md.disasm(text[0xac100:0xac1c0], 0xac100):
        print(f"  {ins.address:#x}: {ins.mnemonic:8s} {ins.op_str}")

if __name__ == "__main__":
    main()
