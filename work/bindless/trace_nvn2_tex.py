#!/usr/bin/env python3
"""Trace NVN2RHI texture creation, device flags, and upload call sites in main NSO + check boot9.log texture lines."""
import re
import struct
import sys
from pathlib import Path
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

REPO = Path(r"d:\playground\swap2-hotwheels\Swap2-Native")
NUP_PATH = r"C:\Users\new\Desktop\playground\hot\HOT WHEELS INFINITE RUSH [0400DBB02626E000](v1.0.9)(10 DLC).nup"
BOOT9_LOG = Path(r"d:\playground\swap2-hotwheels\work\device\boot9.log")

sys.path.insert(0, str(REPO / "dm/tools"))
import nup
import nso

def check_boot9_log():
    print("=== BOOT9.LOG TEXTURE / NVN LINES ===")
    kws = ("packaged texture", "WriteTexels", "CopyBuffer", "gob", "GOB", "0xa2", "soft texture",
           "re-uploaded", "tiled mip", "CPU-written", "NVN2", "Ounce", "device flag",
           "TextureBuilder", "sparse", "texture follow", "bands of its storage", "file-backed",
           "low-RAM", "image cache", "bc alias", "zero-shared", "TEXINFO", "CopyTexture")
    with open(BOOT9_LOG, "r", encoding="utf-8", errors="replace") as f:
        for i, line in enumerate(f, 1):
            if any(k in line for k in kws):
                print(f"L{i}: {line.rstrip()}")

def find_adrp_refs(text, t_off, target_addr):
    """Find ADRP+ADD/LDR instructions in text referencing target_addr."""
    page = target_addr & ~0xFFF
    poff = target_addr & 0xFFF
    hits = []
    # Fast scan for ADRP: (insn & 0x9F000000) == 0x90000000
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
        pc = t_off + off
        adrp_val = (pc & ~0xFFF) + (imm << 12)
        if adrp_val != page:
            continue
        rd = w & 0x1F
        # Check next 4 instructions for ADD Xn, Xd, #poff
        for j in range(1, 6):
            if off + 4*j >= n:
                break
            w2 = struct.unpack_from("<I", text, off + 4*j)[0]
            # ADD (imm) 64-bit: (w2 & 0xFFC00000) == 0x91000000
            if (w2 & 0xFFC00000) == 0x91000000:
                rn = (w2 >> 5) & 0x1F
                imm12 = (w2 >> 10) & 0xFFF
                if rn == rd and imm12 == poff:
                    hits.append(pc)
                    break
    return hits

def disasm_around(text, t_off, addr, before=16, after=24):
    md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
    start = max(0, addr - t_off - before * 4)
    end = min(len(text), addr - t_off + after * 4)
    for ins in md.disasm(text[start:end], t_off + start):
        mark = " <<<" if ins.address == addr else ""
        print(f"    {ins.address:#x}: {ins.mnemonic:8s} {ins.op_str}{mark}")

def main():
    check_boot9_log()
    print("\n=== LOADING MAIN NSO ===")
    n = nup.open_nup(NUP_PATH)
    exefs_node = n.node("base/exefs")
    exefs_files = {name: node for name, node in n.children(exefs_node)}
    raw = n.read(exefs_files["main"])
    mod = nso.load(raw, "main")
    (t_off, t_sz), (r_off, r_sz), (d_off, d_sz) = mod.segments
    text = bytes(mod.image[t_off:t_off + t_sz])
    ro = bytes(mod.image[r_off:r_off + r_sz])

    # Find how NVN function pointers are loaded (nvnDeviceGetProcAddress table)
    targets = [
        b"nvnDeviceBuilderSetFlags\x00",
        b"nvnTextureBuilderSetPackagedTextureLayout\x00",
        b"nvnTextureBuilderSetPackagedTextureData\x00",
        b"nvnTextureWriteTexels\x00",
        b"nvnTextureWriteTexelsStrided\x00",
        b"nvnCommandBufferCopyBufferToTexture\x00",
        b"nvnCommandBufferCopyTextureToTexture\x00",
        b"NVN2RHI/Private/NVN2Texture.cpp",
    ]
    # Check if rodata holds pointers to these strings (function pointer loader table!)
    for t in targets:
        idx = ro.find(t)
        if idx < 0:
            print(f"\n[MISS] {t}")
            continue
        addr = r_off + idx
        refs = find_adrp_refs(text, t_off, addr)
        print(f"\n[{t.rstrip(b'\\x00').decode()}] @ {addr:#x}: {len(refs)} ADRP+ADD refs")
        for r in refs[:4]:
            print(f"  ref @ {r:#x}:")
            disasm_around(text, t_off, r, before=6, after=12)

if __name__ == "__main__":
    main()
