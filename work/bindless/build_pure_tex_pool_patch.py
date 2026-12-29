#!/usr/bin/env python3
"""Assemble & Capstone-verify the 100%-lossless, 100%-.text-only pure-texture NVN2 pool patch
for Hot Wheels Infinite Rush (0400DBB02626E000) main NSO.
"""
import struct, sys
from pathlib import Path
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

REPO = Path(r"d:\playground\swap2-hotwheels\Swap2-Native")
NUP_PATH = r"C:\Users\new\Desktop\playground\hot\HOT WHEELS INFINITE RUSH [0400DBB02626E000](v1.0.9)(10 DLC).nup"

sys.path.insert(0, str(REPO / "dm/tools"))
import nup, nso

def enc_b(pc, target):
    diff = target - pc
    assert diff % 4 == 0 and -(1 << 27) <= diff < (1 << 27), f"b out of range: {pc:#x}->{target:#x}"
    return 0x14000000 | ((diff >> 2) & 0x03ffffff)

def enc_bl(pc, target):
    diff = target - pc
    assert diff % 4 == 0 and -(1 << 27) <= diff < (1 << 27), f"bl out of range: {pc:#x}->{target:#x}"
    return 0x94000000 | ((diff >> 2) & 0x03ffffff)

def enc_bcond(pc, target, cond):
    diff = target - pc
    assert diff % 4 == 0 and -(1 << 20) <= diff < (1 << 20)
    return 0x54000000 | (((diff >> 2) & 0x7ffff) << 5) | cond

def enc_adrp(pc, target_page, rd):
    delta = (target_page >> 12) - (pc >> 12)
    assert -(1 << 20) <= delta < (1 << 20)
    imm = delta & 0x1fffff
    immlo = imm & 3
    immhi = (imm >> 2) & 0x7ffff
    return 0x90000000 | (immlo << 29) | (immhi << 5) | rd

def enc_movz_w(rd, imm16, shift=0):
    hw = shift // 16
    assert hw in (0, 1)
    return 0x52800000 | (hw << 21) | ((imm16 & 0xffff) << 5) | rd

def enc_ldr_d(rt, rn, off):
    assert off % 8 == 0 and 0 <= off < 0x8000
    return 0xfd400000 | ((off // 8) << 10) | (rn << 5) | rt

def enc_str_d(rt, rn, off):
    assert off % 8 == 0 and 0 <= off < 0x8000
    return 0xfd000000 | ((off // 8) << 10) | (rn << 5) | rt

def enc_str_w(rt, rn, off):
    assert off % 4 == 0 and 0 <= off < 0x4000
    return 0xb9000000 | ((off // 4) << 10) | (rn << 5) | rt

def enc_ldr_x(rt, rn, off):
    assert off % 8 == 0 and 0 <= off < 0x8000
    return 0xf9400000 | ((off // 8) << 10) | (rn << 5) | rt

def enc_ldrb(rt, rn, off):
    assert 0 <= off < 0x1000
    return 0x39400000 | (off << 10) | (rn << 5) | rt

def enc_cmp_w_imm(rn, imm12):
    return 0x7100001f | ((imm12 & 0xfff) << 10) | (rn << 5)

def build_patches(img):
    CAVE = 0xac4e0
    words = []
    def emit(w): words.append(w)
    def cur_pc(): return CAVE + len(words) * 4

    # Part A: Pool-table init hook (called from 0x13bb84c: bl #0xac4e0; x8 = 0xbd030e8, x0 preserved for 0x7a2b440)
    STARTUP_PC = cur_pc()
    for src, dst in [(0xc0, 0x00), (0xd8, 0x18), (0xf0, 0x30), (0x108, 0x48)]:
        emit(enc_ldr_d(1, 8, src))
        emit(enc_str_d(1, 8, dst))
    emit(enc_movz_w(9, 0x24))
    for off in (0x08, 0x20, 0x38, 0x50):
        emit(enc_str_w(9, 8, off))
    # Set Type 0 dedicated cutoff *(uint32_t*)(main + 0x9e817dc) = 0x100000 (1 MiB, match Type 2)
    emit(enc_adrp(cur_pc(), 0x9e81000, 9))
    emit(enc_movz_w(10, 0x10, shift=16))
    emit(enc_str_w(10, 9, 0x7dc))
    emit(enc_b(cur_pc(), 0x7a2b440))

    # Part B: 4 skip-GetBufferAddress trampolines for pure-texture pool_type < 2 (Type 0 & Type 1)
    orig_tst_1 = struct.unpack_from("<I", img, 0x13ba620)[0]
    orig_tst_2 = struct.unpack_from("<I", img, 0x13d02d4)[0]
    orig_tst_3 = struct.unpack_from("<I", img, 0x13d0540)[0]
    orig_tst_4 = struct.unpack_from("<I", img, 0x13d0650)[0]

    SITE1_PC = cur_pc()
    emit(enc_ldrb(8, 19, 0x28))
    emit(enc_cmp_w_imm(8, 2))
    emit(enc_bcond(cur_pc(), cur_pc() + 8, 2))
    emit(enc_b(cur_pc(), 0x13ba640))
    emit(orig_tst_1)
    emit(enc_b(cur_pc(), 0x13ba624))

    SITE2_PC = cur_pc()
    emit(enc_ldrb(8, 22, 0x28))
    emit(enc_cmp_w_imm(8, 2))
    emit(enc_bcond(cur_pc(), cur_pc() + 8, 2))
    emit(enc_b(cur_pc(), 0x13d02fc))
    emit(orig_tst_2)
    emit(enc_b(cur_pc(), 0x13d02d8))

    SITE3_PC = cur_pc()
    emit(enc_ldrb(8, 20, 0x28))
    emit(enc_cmp_w_imm(8, 2))
    emit(enc_bcond(cur_pc(), cur_pc() + 8, 2))
    emit(enc_b(cur_pc(), 0x13d0568))
    emit(orig_tst_3)
    emit(enc_b(cur_pc(), 0x13d0544))

    SITE4_PC = cur_pc()
    emit(enc_ldr_x(8, 31, 0x18))
    emit(enc_ldrb(8, 8, 0x28))
    emit(enc_cmp_w_imm(8, 2))
    emit(enc_bcond(cur_pc(), cur_pc() + 8, 2))
    emit(enc_b(cur_pc(), 0x13d067c))
    emit(orig_tst_4)
    emit(enc_b(cur_pc(), 0x13d0654))

    cave_end = cur_pc()
    assert cave_end <= 0xac638, f"Cave overflow: {cave_end:#x} > 0xac638"
    cave_bytes = b"".join(struct.pack("<I", w) for w in words)

    entries = [
        (0x13ba078, struct.pack("<I", enc_movz_w(1, 2)), "GPU-only buffer alloc: bic w1 -> mov w1, #2 (keep on Type 2)"),
        (0x13c42cc, struct.pack("<I", enc_movz_w(1, 2)), "NVN shader scratch alloc: mov w1, wzr -> mov w1, #2 (keep on Type 2)"),
        (0x13e308c, struct.pack("<I", enc_movz_w(1, 2)), "NVN ZCull save alloc: mov w1, wzr -> mov w1, #2 (keep on Type 2)"),
        (0x13e2d08, struct.pack("<I", enc_movz_w(8, 0)), "FNVN2Texture CPU-accessible pool_type: mov w8, #2 -> mov w8, #0 (pure-texture Type 0)"),
        (0x13bb7d8, struct.pack("<I", enc_movz_w(9, 0xa4)), "NVN2 Type 1 (compressible RT) flags: 0xa1 -> 0xa4 (CPU_CACHED|GPU_CACHED|COMPRESSIBLE so Free uses Map, not GetBufferAddress)"),
        (0x13bb84c, struct.pack("<I", enc_bl(0x13bb84c, STARTUP_PC)), "NVN2 pool-table init tail: bl #0xac4e0 to enable Type 0 pure-texture buckets (flags=0x24, cutoff=1 MiB, no SHADER_CODE)"),
        (0x13ba620, struct.pack("<I", enc_b(0x13ba620, SITE1_PC)), "FNVN2Memory::Allocate dedicated: skip nvnMemoryPoolGetBufferAddress for pure-texture pool_type < 2"),
        (0x13d02d4, struct.pack("<I", enc_b(0x13d02d4, SITE2_PC)), "SubAllocator::Allocate path 1: skip nvnMemoryPoolGetBufferAddress for pure-texture pool_type < 2"),
        (0x13d0540, struct.pack("<I", enc_b(0x13d0540, SITE3_PC)), "SubAllocator::Allocate path 2 (new chunk): skip nvnMemoryPoolGetBufferAddress for pure-texture pool_type < 2"),
        (0x13d0650, struct.pack("<I", enc_b(0x13d0650, SITE4_PC)), "SubAllocator::Allocate path 3 (fallback): skip nvnMemoryPoolGetBufferAddress for pure-texture pool_type < 2"),
        (CAVE, cave_bytes, "Pure-texture NVN2 pool init + skip-GetBufferAddress trampolines in dead cut FMallocBinned3 ctor space (0xac4e0..0xac588)"),
    ]
    return entries, CAVE, cave_end

def main():
    n = nup.open_nup(NUP_PATH)
    ex = {k: v for k, v in n.children(n.node("base/exefs"))}
    mod = nso.load(n.read(ex["main"]), "main")
    img = bytes(mod.image)
    md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)

    entries, cave_start, cave_end = build_patches(img)
    print(f"Cave {cave_start:#x}..{cave_end:#x} ({cave_end - cave_start} bytes, {0xac638 - cave_end} bytes free before 0xac638):")
    for ins in md.disasm(entries[-1][1], cave_start):
        print(f"  {ins.address:#x}: {ins.mnemonic:8s} {ins.op_str}")
    print("\nFormatted patches.py tuples:")
    for off, new_b, desc in entries:
        old_b = img[off:off+len(new_b)]
        print(f"        ({off:#x}, '{old_b.hex()}', '{new_b.hex()}', '{desc}'),")

if __name__ == "__main__":
    main()
