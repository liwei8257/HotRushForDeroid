#!/usr/bin/env python3
"""1) Decode ALL 6 NVN2Memory pool types initialized at 0x13bb6e8..0x13bb850!
2) Decode all NVN2RHI CVars registered in 0x13bb600..0x13bbbe0!
3) Decode NVN formats of the Top-8 Open World images + check ALL 1,398 MiB of placed pools in boot10_openworld_oom.log!
"""
import re
import struct
import sys
from pathlib import Path
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

REPO = Path(r"d:\playground\swap2-hotwheels\Swap2-Native")
NUP_PATH = r"C:\Users\new\Desktop\playground\hot\HOT WHEELS INFINITE RUSH [0400DBB02626E000](v1.0.9)(10 DLC).nup"
OOM_LOG = Path(r"d:\playground\swap2-hotwheels\work\device\boot10_openworld_oom.log")

sys.path.insert(0, str(REPO / "dm/tools"))
import nup, nso

def read_u16(img, addr):
    out = []
    p = addr
    while p + 1 < len(img) and len(out) < 160:
        ch = struct.unpack_from("<H", img, p)[0]
        if ch == 0: break
        out.append(chr(ch))
        p += 2
    return "".join(out)

def main():
    n = nup.open_nup(NUP_PATH)
    ex = {k: v for k, v in n.children(n.node("base/exefs"))}
    mod = nso.load(n.read(ex["main"]), "main")
    (t_off, t_sz), (r_off, r_sz), (d_off, d_sz) = mod.segments
    img = bytes(mod.image)
    text = img[t_off:t_off + t_sz]
    md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)

    # 1. Print constants loaded in 0x13bb6e8..0x13bb850
    print("=== 1. CONSTANTS AT 0x13bb6e8..0x13bb850 ===")
    insns = list(md.disasm(text[0x13bb6e8:0x13bb850], 0x13bb6e8))
    adrp = {}
    for ins in insns:
        note = ""
        if ins.mnemonic == "adrp":
            p = ins.op_str.split(", ")
            adrp[p[0]] = int(p[1].lstrip("#"), 16)
        elif ins.mnemonic == "ldr" and ", [" in ins.op_str:
            p = ins.op_str.split(", [")
            inside = p[1].split("]")[0].split(", ")
            if inside[0] in adrp:
                off = int(inside[1].lstrip("#"), 16) if len(inside) > 1 and inside[1].startswith("#") else 0
                addr = adrp[inside[0]] + off
                if r_off <= addr < r_off + r_sz:
                    v0, v1 = struct.unpack_from("<II", img, addr)
                    note = f"  ; [{addr:#x}] = ({v0:#x}, {v1:#x})"
        print(f"  {ins.address:#x}: {ins.mnemonic:8s} {ins.op_str}{note}")

    # 2. Decode NVN2RHI CVars in 0x13bb500..0x13bbc00!
    print("\n=== 2. NVN2RHI CVARS REGISTERED IN 0x13bb500..0x13bbc00 ===")
    insns = list(md.disasm(text[0x13bb500:0x13bbc00], 0x13bb500))
    adrp = {}
    cvar_name = cvar_help = None
    for ins in insns:
        if ins.mnemonic == "adrp":
            p = ins.op_str.split(", ")
            adrp[p[0]] = int(p[1].lstrip("#"), 16)
        elif ins.mnemonic == "add" and "#" in ins.op_str:
            p = ins.op_str.split(", ")
            if len(p) == 3 and p[1] in adrp and p[2].startswith("#"):
                addr = adrp[p[1]] + int(p[2].lstrip("#"), 16)
                if r_off <= addr < r_off + r_sz:
                    s = read_u16(img, addr)
                    if p[0] == "x1" and len(s) >= 3:
                        cvar_name = s
                    elif p[0] == "x3" and len(s) >= 3:
                        cvar_help = s
        elif ins.mnemonic == "bl" and cvar_name:
            if "#0x148" in ins.op_str or "#0x948" in ins.op_str:
                print(f"  {ins.address:#x}: {cvar_name:45s} | {cvar_help}")
                cvar_name = cvar_help = None

    # 3. Check ALL callers of 0x13ba4b8 grouped by pool_type (w1)!
    print("\n=== 3. ALL 36 CALLERS OF 0x13ba4b8 WITH POOL TYPE (w1) ===")
    for off in range(0, t_sz, 4):
        w = struct.unpack_from("<I", text, off)[0]
        if (w & 0x7C000000) == 0x14000000:
            imm26 = w & 0x3FFFFFF
            if imm26 & 0x2000000: imm26 -= 0x4000000
            if off + imm26 * 4 == 0x13ba4b8:
                ctx = list(md.disasm(text[off-0x30:off], off-0x30))
                w1_ins = [f"{i.mnemonic} {i.op_str}" for i in ctx if i.op_str.startswith("w1,") or i.op_str.startswith("x1,")]
                w2_ins = [f"{i.mnemonic} {i.op_str}" for i in ctx if i.op_str.startswith("w2,")]
                print(f"  {off:#x}: w1={w1_ins[-1] if w1_ins else '?':25s}  w2={w2_ins[-1] if w2_ins else '?'}")

    # 4. Also check boot10_openworld_oom.log for EVERY "placed" / "file-backed" / "memory pool" count!
    print("\n=== 4. BOOT10 OOM LOG: ALL POOL PLACEMENT STATS ===")
    lines = OOM_LOG.read_text(encoding="utf-8", errors="replace").splitlines()
    for ln in lines:
        if "memory pool 0x" in ln or "file-backed pools at present" in ln or "placed parts" in ln or "memory: placed pools" in ln:
            if "memory pool 0x" in ln and "placed when" not in ln and "placing " not in ln:
                continue
            print(" ", ln)

if __name__ == "__main__":
    main()
