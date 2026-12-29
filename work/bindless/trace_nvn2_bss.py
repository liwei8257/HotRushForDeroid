#!/usr/bin/env python3
"""Inspect NVN2Texture.cpp (.bss 0xbd01xxx + GOT) to see EXACTLY how UE5.7.4 creates and streams lv>1 BC textures!"""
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
    if end < 0 or end - addr > 200:
        return ""
    return img[addr:end].decode("ascii", errors="replace")

def main():
    n = nup.open_nup(NUP_PATH)
    exefs_node = n.node("base/exefs")
    exefs_files = {name: node for name, node in n.children(exefs_node)}
    raw = n.read(exefs_files["main"])
    mod = nso.load(raw, "main")
    (t_off, t_sz), (r_off, r_sz), (d_off, d_sz) = mod.segments
    img = bytes(mod.image)
    text = img[t_off:t_off + t_sz]

    # 1. Build GOT -> nvn_name map from loader 0x13c8f00..0x13cd500
    md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
    got_to_name = {}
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
                                        got_to_name[gp + go] = name
                                        break
                                break

    # 2. Check the .got section contents! In NSO, .got entries in data segment hold the link-time addresses of the .bss globals!
    bss_to_name = {}
    for gaddr, name in got_to_name.items():
        if gaddr + 8 <= len(img):
            baddr = struct.unpack_from("<Q", img, gaddr)[0]
            if baddr:
                bss_to_name[baddr] = name
    print(f"Mapped {len(got_to_name)} GOT slots, {len(bss_to_name)} .bss globals:")
    for kw in ("SetPackagedTextureLayout", "SetPackagedTextureData", "TextureInitialize", "TextureBuilderSetStorage",
               "CopyBufferToTexture", "CopyTextureToTexture", "CopyBufferToBuffer", "WriteTexels", "SetCopyRowStride"):
        for gaddr, name in got_to_name.items():
            if kw in name:
                baddr = struct.unpack_from("<Q", img, gaddr)[0] if gaddr + 8 <= len(img) else 0
                print(f"  {name:45s} GOT={gaddr:#x} -> BSS={baddr:#x}")

    # 3. Scan NVN2RHI (0x13cd500..0x1400000) for ALL references to GOT OR BSS nvn* symbols!
    sym_map = {}
    sym_map.update(got_to_name)
    sym_map.update(bss_to_name)

    def scan_region(lo, hi):
        used = {}
        ins_list = list(md.disasm(text[lo:hi], lo))
        adrp_regs = {}
        for ins in ins_list:
            if ins.mnemonic == "adrp":
                p = ins.op_str.split(", ")
                adrp_regs[p[0]] = int(p[1].lstrip("#"), 16)
            elif ins.mnemonic in ("ldr", "add"):
                op = ins.op_str
                if ins.mnemonic == "ldr" and ", [" in op and "]!" not in op:
                    p = op.split(", [")
                    dst = p[0]
                    inside = p[1].split("]")[0].split(", ")
                    base = inside[0]
                    off = int(inside[1].lstrip("#"), 16) if len(inside) > 1 and inside[1].startswith("#") else 0
                    if base in adrp_regs:
                        addr = adrp_regs[base] + off
                        if addr in sym_map:
                            used.setdefault(sym_map[addr], []).append(ins.address)
                    adrp_regs.pop(dst, None)
                elif ins.mnemonic == "add":
                    p = op.split(", ")
                    if len(p) == 3 and p[1] in adrp_regs and p[2].startswith("#"):
                        addr = adrp_regs[p[1]] + int(p[2].lstrip("#"), 16)
                        if addr in sym_map:
                            used.setdefault(sym_map[addr], []).append(ins.address)
                    if p:
                        adrp_regs.pop(p[0], None)
        return used

    used = scan_region(0x13cd500, 0x1400000)
    print(f"\n=== NVN TEXTURE / COPY PROCS USED IN NVN2RHI (0x13cd500..0x1400000) ===")
    for k in sorted(used):
        if any(w in k for w in ("Texture", "Copy", "Flush", "Packaged", "Layout", "Texel", "Virtual", "MemoryPool")):
            print(f"  {k:45s}: {len(used[k]):3d} sites {[hex(x) for x in used[k][:10]]}")

    # 4. Disassemble the ENTIRE function around 0x13e3f00..0x13e4400 (TextureInitialize #2) AND 0x13e2800..0x13e3000!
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

    disasm_ann(0x13e3f40, 0x13e40a0, "Before TextureInitialize #2")
    disasm_ann(0x13e4250, 0x13e43c0, "After TextureInitialize #2")

if __name__ == "__main__":
    main()
