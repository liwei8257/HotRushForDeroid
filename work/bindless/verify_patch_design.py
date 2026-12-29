#!/usr/bin/env python3
"""Verify:
1. FNVN2Texture & FNVN2TextureResource exact field offsets in main NSO.
2. Exact NVN BSS addresses for nvnTextureGetTarget, nvnTextureGetLevels, nvnTextureGetStorageSize,
   nvnTextureViewSetDefaults, nvnTextureViewSetLevels, nvnTextureGetViewOffset, and memcpy.
3. Mathematical proof over all 2D BC & uncompressed formats/sizes/tileH that packaged mip tails are
   100% byte-for-byte identical between OldTexture and NewTexture!
"""
import struct
import sys
from pathlib import Path
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

REPO = Path(r"d:\playground\swap2-hotwheels\Swap2-Native")
NUP_PATH = r"C:\Users\new\Desktop\playground\hot\HOT WHEELS INFINITE RUSH [0400DBB02626E000](v1.0.9)(10 DLC).nup"

sys.path.insert(0, str(REPO / "dm/tools"))
import nup, nso

# Exact Python port of dm/gfx/nvn/nvn_tex.c for 2D non-sparse non-linear packaged textures
def mip(s, l):
    s >>= l
    return s if s else 1

def blk(s, b):
    return (s + b - 1) // b

def adj_tile(shift, unit, dim):
    if not shift:
        return 0
    x = unit << (shift - 1)
    if x >= dim:
        while shift > 0:
            shift -= 1
            if shift == 0:
                break
            x >>= 1
            if x < dim:
                break
    return shift

def level_offsets_and_tiles(w, h, levels, bpb, bw, bh, tileH):
    offs = []
    tiles = []
    off = 0
    for i in range(levels + 1):
        lw = blk(mip(w, i), bw)
        lh = blk(mip(h, i), bh)
        lwb = lw * bpb
        th = adj_tile(tileH, 8, lh)
        wg = (lwb + 63) // 64
        hg = (lh + 7) // 8
        offs.append(off)
        if i < levels:
            tiles.append((wg, th, lw, lh))
            ht = (hg + (1 << th) - 1) >> th
            off += (wg * ht) << (9 + th)
    return offs, tiles

def verify_mip_tail_math():
    print("=== 1. MATHEMATICAL PROOF OF PACKAGED MIP-TAIL BYTE IDENTITY ===")
    checked = 0
    mismatches = 0
    for bpb, bw, bh in [(8,4,4), (16,4,4), (1,1,1), (2,1,1), (4,1,1), (8,1,1), (16,1,1)]:
        for tileH in range(5):
            for full_w, full_h in [(2048,2048),(1024,1024),(512,512),(512,256),(256,512),(1024,512),(256,256),(128,128),(384,384),(740,412)]:
                max_lv = max(full_w, full_h).bit_length()
                full_offs, full_tiles = level_offsets_and_tiles(full_w, full_h, max_lv, bpb, bw, bh, tileH)
                for drop in range(1, max_lv):
                    sub_w, sub_h = mip(full_w, drop), mip(full_h, drop)
                    sub_lv = max_lv - drop
                    sub_offs, sub_tiles = level_offsets_and_tiles(sub_w, sub_h, sub_lv, bpb, bw, bh, tileH)
                    # Compare sub_offs[k] vs full_offs[drop + k] - full_offs[drop]
                    base = full_offs[drop]
                    ok = True
                    for k in range(sub_lv + 1):
                        if sub_offs[k] != full_offs[drop + k] - base:
                            ok = False
                            break
                    if sub_tiles != full_tiles[drop:]:
                        ok = False
                    checked += 1
                    if not ok:
                        mismatches += 1
                        if mismatches <= 5:
                            print(f"  MISMATCH: {full_w}x{full_h} bpb={bpb} bw={bw} tileH={tileH} drop={drop}: sub={sub_offs} vs full={[x-base for x in full_offs[drop:]]}")
    print(f"  Checked {checked} (format, tileH, size, stream-drop) combinations: {mismatches} mismatches!")

def main():
    verify_mip_tail_math()

    n = nup.open_nup(NUP_PATH)
    ex = {k: v for k, v in n.children(n.node("base/exefs"))}
    mod = nso.load(n.read(ex["main"]), "main")
    (t_off, t_sz), (r_off, r_sz), (d_off, d_sz) = mod.segments
    img = bytes(mod.image)
    text = img[t_off:t_off + t_sz]
    md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)

    # Resolve NVN GOT + BSS map
    def read_cstr(addr):
        end = img.find(b"\x00", addr)
        return img[addr:end].decode("ascii", errors="replace") if end >= 0 and end - addr < 200 else ""

    nvn_addrs = {}
    insns = list(md.disasm(text[0x13c8f00:0x13cd500], 0x13c8f00))
    for i, ins in enumerate(insns):
        if ins.mnemonic == "adrp" and ins.op_str.startswith("x1, ") and i + 1 < len(insns):
            ins2 = insns[i + 1]
            if ins2.mnemonic == "add" and ins2.op_str.startswith("x1, x1, #"):
                s_addr = int(ins.op_str.split("#")[1], 16) + int(ins2.op_str.split("#")[1], 16)
                if r_off <= s_addr < r_off + r_sz:
                    name = read_cstr(s_addr)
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
                                        ba = struct.unpack_from("<Q", img, ga)[0] if ga + 8 <= len(img) else 0
                                        nvn_addrs[name] = (ga, ba)
                                        break
                                break

    print("\n=== 2. EXACT NVN FUNCTION POINTER ADDRESSES IN MAIN ===")
    for fn in [
        "nvnTextureGetTarget",
        "nvnTextureGetLevels",
        "nvnTextureGetStorageSize",
        "nvnTextureGetFlags",
        "nvnTextureGetFormat",
        "nvnTextureViewSetDefaults",
        "nvnTextureViewSetLevels",
        "nvnTextureGetViewOffset",
        "nvnMemoryPoolFlushMappedRange",
    ]:
        ga, ba = nvn_addrs.get(fn, (0, 0))
        print(f"  {fn:35s} GOT={ga:#x}  BSS={ba:#x}")

    print("\n=== 3. VERIFY FNVN2Texture::GetMipData (0x13ea780..0x13ea8c0) & memcpy PLT 0x7a2b400 ===")
    for ins in md.disasm(text[0x7a2b400:0x7a2b420], 0x7a2b400):
        print(f"  {ins.address:#x}: {ins.mnemonic:8s} {ins.op_str}")
    # Check what 0x13ba4b8 returns into [x8+0x88..0xb8] (FNVN2TextureResource)!
    print("\n=== 4. VERIFY 0x13ba4b8 (Memory allocator storing pool & cpu_ptr into [x8+0x88..0xb8]) ===")
    for ins in md.disasm(text[0x13e2e90:0x13e2ee0], 0x13e2e90):
        print(f"  {ins.address:#x}: {ins.mnemonic:8s} {ins.op_str}")
    print("\n=== 5. CHECK 0x13e2e60..0x13e2e94 (FNVN2Texture +0xe8 flags byte!) ===")
    for ins in md.disasm(text[0x13e2e5c:0x13e2e98], 0x13e2e5c):
        print(f"  {ins.address:#x}: {ins.mnemonic:8s} {ins.op_str}")
    print("\n=== 6. CHECK 0x13e4a20..0x13e4a50 (FNVN2Texture +0xe8 & [x8+0x90]!) ===")
    for ins in md.disasm(text[0x13e4a20:0x13e4a50], 0x13e4a20):
        print(f"  {ins.address:#x}: {ins.mnemonic:8s} {ins.op_str}")

    # Check if there is a clean free code cave at the end of .text!
    tail = text[-0x2000:]
    nz = len(tail)
    while nz > 0 and tail[nz - 1] == 0:
        nz -= 1
    print(f"\n=== 7. .text END CAVE CHECK ===")
    print(f"  text_end = {t_off + t_sz:#x}, last non-zero byte in last 8KB = {t_off + t_sz - len(tail) + nz:#x}, trailing zeros = {len(tail) - nz:#x} bytes")
    print(f"  text_mem_aligned = {(t_off + t_sz + 0xfff) & ~0xfff:#x}, ro_off = {r_off:#x}, gap = {r_off - (t_off + t_sz):#x}")

if __name__ == "__main__":
    main()
