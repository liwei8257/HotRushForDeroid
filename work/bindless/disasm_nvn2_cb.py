#!/usr/bin/env python3
"""Disassemble 0x13ea6a0 (packaged upload callback!), 0x13e4c60..0x13e5000, and check NVN2RHI streaming functions!"""
import struct
import sys
from pathlib import Path
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

REPO = Path(r"d:\playground\swap2-hotwheels\Swap2-Native")
NUP_PATH = r"C:\Users\new\Desktop\playground\hot\HOT WHEELS INFINITE RUSH [0400DBB02626E000](v1.0.9)(10 DLC).nup"

sys.path.insert(0, str(REPO / "dm/tools"))
import nup
import nso

def read_cstr(img, addr):
    end = img.find(b"\x00", addr)
    return img[addr:end].decode("ascii", errors="replace") if end >= 0 and end - addr < 200 else ""

def main():
    n = nup.open_nup(NUP_PATH)
    exefs_node = n.node("base/exefs")
    exefs_files = {name: node for name, node in n.children(exefs_node)}
    raw = n.read(exefs_files["main"])
    mod = nso.load(raw, "main")
    (t_off, t_sz), (r_off, r_sz), (d_off, d_sz) = mod.segments
    img = bytes(mod.image)
    text = img[t_off:t_off + t_sz]

    md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
    sym_map = {}
    insns = list(md.disasm(text[0x13c8f00:0x13cd500], 0x13c8f00))
    for i, ins in enumerate(insns):
        if ins.mnemonic == "adrp" and ins.op_str.startswith("x1, ") and i + 1 < len(insns):
            ins2 = insns[i + 1]
            if ins2.mnemonic == "add" and ins2.op_str.startswith("x1, x1, #"):
                s_addr = int(ins.op_str.split("#")[1], 16) + int(ins2.op_str.split("#")[1], 16)
                if r_off <= s_addr < r_off + r_sz:
                    name = read_cstr(img, s_addr)
                    if name.startswith("nvn"):
                        for k in range(i + 2, min(len(insns), i + 12)):
                            if insns[k].mnemonic == "blr":
                                gp = None
                                for m in range(k + 1, min(len(insns), k + 8)):
                                    if insns[m].mnemonic == "adrp" and insns[m].op_str.startswith("x8, "):
                                        gp = int(insns[m].op_str.split("#")[1], 16)
                                    elif gp is not None and insns[m].mnemonic == "ldr" and insns[m].op_str.startswith("x8, [x8, #"):
                                        go = int(insns[m].op_str.split("#")[1].rstrip("]"), 16)
                                        ga = gp + go
                                        sym_map[ga] = name
                                        if ga + 8 <= len(img):
                                            ba = struct.unpack_from("<Q", img, ga)[0]
                                            if ba:
                                                sym_map[ba] = name
                                        break
                                break

    def disasm_ann(lo, hi, title):
        print(f"\n=== {title} ({lo:#x}..{hi:#x}) ===")
        ins_list = list(md.disasm(text[lo:hi], lo))
        adrp_regs = {}
        for ins in ins_list:
            note = ""
            if ins.mnemonic == "adrp":
                p = ins.op_str.split(", ")
                adrp_regs[p[0]] = int(p[1].lstrip("#"), 16)
            elif ins.mnemonic == "ldr" and ", [" in ins.op_str and "]!" not in ins.op_str:
                p = ins.op_str.split(", [")
                dst = p[0]
                inside = p[1].split("]")[0].split(", ")
                base = inside[0]
                off = int(inside[1].lstrip("#"), 16) if len(inside) > 1 and inside[1].startswith("#") else 0
                if base in adrp_regs:
                    addr = adrp_regs[base] + off
                    if addr in sym_map:
                        note = f"  ; {sym_map[addr]}"
                adrp_regs.pop(dst, None)
            elif ins.mnemonic == "add":
                p = ins.op_str.split(", ")
                if len(p) == 3 and p[1] in adrp_regs and p[2].startswith("#"):
                    addr = adrp_regs[p[1]] + int(p[2].lstrip("#"), 16)
                    if addr in sym_map:
                        note = f"  ; {sym_map[addr]}"
                if p:
                    adrp_regs.pop(p[0], None)
            print(f"  {ins.address:#x}: {ins.mnemonic:8s} {ins.op_str}{note}")

    disasm_ann(0x13ea6a0, 0x13ea780, "0x13ea6a0 (packaged upload callback)")
    disasm_ann(0x13ce940, 0x13cea20, "nvnCommandBufferCopyBufferToBuffer caller (0x13ce9c4)")
    disasm_ann(0x13e5100, 0x13e5320, "NVN2Texture streaming / async reallocate (0x13e5100..)")
    # Also check where 0x13e4334 (RHICreateTexture) and 0x13e2dc0 (FNVN2Texture ctor) are called in NVN2RHI!
    print("\n=== Searching for functions calling 0x13e2dc0 (FNVN2Texture ctor) or 0x13e2828 ===")
    for target_name, target in [("FNVN2Texture_builder(0x13e2828)", 0x13e2828), ("FNVN2Texture_ctor(0x13e2dc0)", 0x13e2dc0), ("0x13e4a00", 0x13e4a00), ("0x13ce9c4_fn", 0x13ce940)]:
        callers = []
        for off in range(0x13c8000, 0x1400000, 4):
            w = struct.unpack_from("<I", text, off)[0]
            if (w & 0xFC000000) == 0x94000000:  # BL
                imm26 = w & 0x3FFFFFF
                if imm26 & 0x2000000:
                    imm26 -= 0x4000000
                dst = off + imm26 * 4
                if dst == target:
                    callers.append(off)
        print(f"  {target_name}: {[hex(c) for c in callers]}")

if __name__ == "__main__":
    main()
