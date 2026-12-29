#!/usr/bin/env python3
"""Inspect DeviceBuilderSetFlags strings, all 3 TextureInitialize functions, and SetPackagedTextureLayout callers in main."""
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
        return repr(img[addr:addr+64])
    return img[addr:end].decode("utf-8", errors="replace")

def read_u16str(img, addr):
    out = []
    p = addr
    while p + 1 < len(img) and len(out) < 120:
        ch = struct.unpack_from("<H", img, p)[0]
        if ch == 0:
            break
        out.append(chr(ch))
        p += 2
    return "".join(out)

def main():
    n = nup.open_nup(NUP_PATH)
    exefs_node = n.node("base/exefs")
    exefs_files = {name: node for name, node in n.children(exefs_node)}
    raw = n.read(exefs_files["main"])
    mod = nso.load(raw, "main")
    (t_off, t_sz), (r_off, r_sz), (d_off, d_sz) = mod.segments
    img = bytes(mod.image)
    text = img[t_off:t_off + t_sz]

    print("=== 1. DeviceBuilderSetFlags (0x13cf9c0..0x13cfa88) strings & table ===")
    for label, addr, is_u16 in [
        ("0x7eaba4a", 0x7eaba4a, True),
        ("0x7e72efa", 0x7e72efa, True),
        ("0x7afcee4", 0x7afcee4, True),
        ("0x7e49386", 0x7e49386, True),
        ("0x80ee7bb", 0x80ee7bb, False),
        ("0x81d714b", 0x81d714b, False),
    ]:
        s = read_u16str(img, addr) if is_u16 else read_cstr(img, addr)
        print(f"  {label}: {s!r}")
    tbl = struct.unpack_from("<4I", img, 0x8078da0)
    print(f"  table @ 0x8078da0: {[hex(x) for x in tbl]}")

    # Build full GOT -> nvn name map from both loaders!
    md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
    got_to_name = {}
    for rlo, rhi in [(0x13c8f00, 0x13cd500), (0x7a25000, 0x7a2c000)]:
        insns = list(md.disasm(text[rlo:rhi], rlo))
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

    # Also check how 0x13e2ab8 (`adrp x8, #0xbd01000; add x8, x8, #0x878`) works!
    # Wait: the GOT entries point to .bss globals (0xbd01xxx)! Let's inspect the .got relocations or just annotate ADRP+LDR!
    def disasm_annotated(lo, hi, title):
        print(f"\n=== {title} ({lo:#x}..{hi:#x}) ===")
        insns = list(md.disasm(text[lo:hi], lo))
        adrp_regs = {}
        for ins in insns:
            note = ""
            if ins.mnemonic == "adrp":
                parts = ins.op_str.split(", ")
                adrp_regs[parts[0]] = int(parts[1].lstrip("#"), 16)
            elif ins.mnemonic == "ldr" and ", [" in ins.op_str:
                parts = ins.op_str.split(", [")
                dst = parts[0]
                inside = parts[1].rstrip("]").split(", ")
                base = inside[0]
                off = int(inside[1].lstrip("#"), 16) if len(inside) > 1 and inside[1].startswith("#") else 0
                if base in adrp_regs:
                    addr = adrp_regs[base] + off
                    if addr in got_to_name:
                        note = f"  ; GOT -> {got_to_name[addr]}"
                if dst in adrp_regs:
                    del adrp_regs[dst]
            elif ins.mnemonic == "add" and "#" in ins.op_str:
                parts = ins.op_str.split(", ")
                if len(parts) == 3 and parts[1] in adrp_regs and parts[2].startswith("#"):
                    addr = adrp_regs[parts[1]] + int(parts[2].lstrip("#"), 16)
                    if r_off <= addr < r_off + r_sz:
                        s1 = read_cstr(img, addr)
                        s2 = read_u16str(img, addr)
                        if len(s1) >= 4 and s1.isprintable():
                            note = f"  ; str {s1[:60]!r}"
                        elif len(s2) >= 4 and s2.isprintable():
                            note = f"  ; u16 {s2[:60]!r}"
            print(f"  {ins.address:#x}: {ins.mnemonic:8s} {ins.op_str}{note}")

    disasm_annotated(0x13dd900, 0x13ddaf0, "TextureInitialize #1 (0x13dda70)")
    disasm_annotated(0x13e4080, 0x13e42c0, "TextureInitialize #2 (0x13e4264)")
    disasm_annotated(0x13e65c0, 0x13e6780, "TextureInitialize #3 (0x13e6734)")

    # Check ALL callers in main of sdk_loader:nvnTextureBuilderSetPackagedTextureLayout (0x9e45d90) and main_loader (0x9e300e0)
    print("\n=== ALL CALLERS OF SetPackagedTextureLayout (both loaders) & .bss address ===")
    # Also check ALL NVN procs in 0x13e0000..0x13f4000 (NVN2Texture.cpp / NVN2Commands.cpp)!
    # Scan 0x13c8000..0x1400000 for ALL GOT references to nvn* functions
    used = {}
    insns = list(md.disasm(text[0x13cd500:0x1400000], 0x13cd500))
    adrp_regs = {}
    for ins in insns:
        if ins.mnemonic == "adrp":
            parts = ins.op_str.split(", ")
            adrp_regs[parts[0]] = int(parts[1].lstrip("#"), 16)
        elif ins.mnemonic == "ldr" and ", [" in ins.op_str:
            parts = ins.op_str.split(", [")
            dst = parts[0]
            inside = parts[1].rstrip("]").split(", ")
            base = inside[0]
            off = int(inside[1].lstrip("#"), 16) if len(inside) > 1 and inside[1].startswith("#") else 0
            if base in adrp_regs:
                addr = adrp_regs[base] + off
                if addr in got_to_name:
                    used.setdefault(got_to_name[addr], []).append(ins.address)
            if dst in adrp_regs:
                del adrp_regs[dst]
    print(f"Found {len(used)} distinct NVN procs called via GOT in NVN2RHI (0x13cd500..0x1400000):")
    for k in sorted(used):
        if any(w in k for w in ("Texture", "Copy", "Buffer", "Pool", "Flush", "Layout", "Packaged", "Texel")):
            print(f"  {k:45s}: {len(used[k]):3d} sites {[hex(x) for x in used[k][:6]]}")

if __name__ == "__main__":
    main()
