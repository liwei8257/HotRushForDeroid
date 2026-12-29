#!/usr/bin/env python3
"""Disassemble NVN2RHI DeviceBuilderSetFlags, CopyBufferToTexture, SetPackagedTextureLayout, CopyTextureToTexture, CopyBufferToBuffer in main NSO."""
import struct
import sys
from pathlib import Path
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

REPO = Path(r"d:\playground\swap2-hotwheels\Swap2-Native")
NUP_PATH = r"C:\Users\new\Desktop\playground\hot\HOT WHEELS INFINITE RUSH [0400DBB02626E000](v1.0.9)(10 DLC).nup"

sys.path.insert(0, str(REPO / "dm/tools"))
import nup
import nso

def disasm_range(text, lo, hi, mark_addrs=()):
    md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
    for ins in md.disasm(text[lo:hi], lo):
        m = " <<<" if ins.address in mark_addrs else ""
        print(f"  {ins.address:#x}: {ins.mnemonic:8s} {ins.op_str}{m}")

def find_exact_got_refs(text, target_addrs):
    """Exact ADRP Xd, #page followed within 4 insns (before Xd is overwritten) by LDR Xt, [Xd, #off]."""
    by_page = {}
    for name, addr in target_addrs.items():
        by_page.setdefault(addr & ~0xFFF, {})[addr & 0xFFF] = (name, addr)
    hits = {name: [] for name in target_addrs}
    n = len(text)
    for off in range(0, n - 4, 4):
        w = struct.unpack_from("<I", text, off)[0]
        if (w & 0x9F000000) != 0x90000000:
            continue
        immlo = (w >> 29) & 3
        immhi = (w >> 5) & 0x7FFFF
        imm = (immhi << 2) | immlo
        if imm & 0x100000:
            imm -= 0x200000
        pc = off
        page = (pc & ~0xFFF) + (imm << 12)
        if page not in by_page:
            continue
        rd = w & 0x1F
        offs = by_page[page]
        for j in range(1, 6):
            if off + 4*j >= n:
                break
            w2 = struct.unpack_from("<I", text, off + 4*j)[0]
            if (w2 & 0xFFC00000) == 0xF9400000:
                rn = (w2 >> 5) & 0x1F
                rt = w2 & 0x1F
                pimm = ((w2 >> 10) & 0xFFF) * 8
                if rn == rd:
                    if pimm in offs:
                        hits[offs[pimm][0]].append(pc)
                    if rt == rd:
                        break  # rd overwritten!
                    continue
            # Check if rd is overwritten by another insn (simple check: bits 4..0 == rd and not store/branch)
            if (w2 & 0x1F) == rd and (w2 & 0x3B000000) not in (0x39000000, 0x38000000, 0x14000000, 0x34000000, 0x35000000):
                break
    return hits

def main():
    n = nup.open_nup(NUP_PATH)
    exefs_node = n.node("base/exefs")
    exefs_files = {name: node for name, node in n.children(exefs_node)}
    raw = n.read(exefs_files["main"])
    mod = nso.load(raw, "main")
    (t_off, t_sz), (r_off, r_sz), (d_off, d_sz) = mod.segments
    text = bytes(mod.image[t_off:t_off + t_sz])
    ro = bytes(mod.image[r_off:r_off + r_sz])

    # 1. Inspect the loader around 0x13ca200..0x13ca270 and 0x13cc330..0x13cc400 to verify exact GOT slots
    print("=== VERIFYING LOADER GOT SLOTS ===")
    # Resolve all NVN proc GOT slots cleanly from 0x13c9000..0x13cd000
    md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
    insns = list(md.disasm(text[0x13c9000:0x13cd000], 0x13c9000))
    fn_gots = {}
    for i, ins in enumerate(insns):
        if ins.mnemonic == "adrp" and ins.op_str.startswith("x1, ") and i + 1 < len(insns):
            ins2 = insns[i + 1]
            if ins2.mnemonic == "add" and ins2.op_str.startswith("x1, x1, #"):
                s_addr = int(ins.op_str.split("#")[1], 16) + int(ins2.op_str.split("#")[1], 16)
                if r_off <= s_addr < r_off + r_sz:
                    end = ro.find(b"\x00", s_addr - r_off)
                    name = ro[s_addr - r_off:end].decode("ascii", errors="replace")
                    if name.startswith("nvn"):
                        # Find next blr, then next adrp x8 + ldr x8, [x8, #off]
                        for k in range(i + 2, min(len(insns), i + 12)):
                            if insns[k].mnemonic == "blr":
                                gp = None
                                for m in range(k + 1, min(len(insns), k + 8)):
                                    if insns[m].mnemonic == "adrp" and insns[m].op_str.startswith("x8, "):
                                        gp = int(insns[m].op_str.split("#")[1], 16)
                                    elif gp is not None and insns[m].mnemonic == "ldr" and insns[m].op_str.startswith("x8, [x8, #"):
                                        go = int(insns[m].op_str.split("#")[1].rstrip("]"), 16)
                                        fn_gots[name] = gp + go
                                        break
                                break

    want = [
        "nvnDeviceBuilderSetFlags",
        "nvnTextureBuilderSetPackagedTextureData",
        "nvnTextureBuilderSetPackagedTextureLayout",
        "nvnTextureBuilderSetStorage",
        "nvnTextureInitialize",
        "nvnTextureWriteTexels",
        "nvnTextureWriteTexelsStrided",
        "nvnCommandBufferCopyBufferToTexture",
        "nvnCommandBufferCopyTextureToTexture",
        "nvnCommandBufferCopyBufferToBuffer",
        "nvnCommandBufferSetCopyRowStride",
        "nvnCommandBufferSetCopyImageStride",
        "nvnMemoryPoolFlushMappedRange",
    ]
    targets = {}
    for w in want:
        if w in fn_gots:
            targets[w] = fn_gots[w]
            print(f"  {w:45s} -> GOT {fn_gots[w]:#x}")
        else:
            print(f"  {w:45s} -> NOT FOUND IN LOADER")

    refs = find_exact_got_refs(text, targets)
    for w in want:
        if w not in refs:
            continue
        callers = [a for a in refs[w] if not (0x13c9000 <= a < 0x13cd000)]
        print(f"\n  {w:45s}: {len(callers)} callers: {[hex(a) for a in callers[:10]]}")

    print("\n=== DISASM: DeviceBuilderSetFlags (around 0x13cfac4) ===")
    disasm_range(text, 0x13cf9c0, 0x13cfb10, {0x13cfac4, 0x13cfae8})

    print("\n=== DISASM: CopyBufferToTexture caller 1 (0x13eac40..0x13eadd0) ===")
    disasm_range(text, 0x13eac40, 0x13eadd0, {0x13ead80, 0x13ead8c})

    print("\n=== DISASM: CopyBufferToTexture caller 2 (0x13f19a0..0x13f1b50) ===")
    disasm_range(text, 0x13f19a0, 0x13f1b50, {0x13f1adc, 0x13f1b00})

    for fn in ("nvnTextureBuilderSetPackagedTextureLayout", "nvnCommandBufferCopyTextureToTexture", "nvnCommandBufferCopyBufferToBuffer"):
        if fn in refs:
            callers = [a for a in refs[fn] if not (0x13c9000 <= a < 0x13cd000)]
            for c in callers[:3]:
                print(f"\n=== DISASM: {fn} caller @ {c:#x} ===")
                disasm_range(text, max(0, c - 0x60), min(len(text), c + 0x50), {c})

if __name__ == "__main__":
    main()
