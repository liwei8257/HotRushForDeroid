#!/usr/bin/env python3
"""Assemble & Capstone-verify the CPU packaged-mip-tail copy hook for Hot Wheels (main e23ebab4466a4e0105140f2196f75e67).
Also tests ue_malloc.find() on the patched image to prove zero interaction with FMallocBinned3 detection!
"""
import struct
import sys
from pathlib import Path
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

REPO = Path(r"d:\playground\swap2-hotwheels\Swap2-Native")
NUP_PATH = r"C:\Users\new\Desktop\playground\hot\HOT WHEELS INFINITE RUSH [0400DBB02626E000](v1.0.9)(10 DLC).nup"

sys.path.insert(0, str(REPO / "dm/tools"))
import nup, nso, nso_asm, ue_malloc

HOOK_ADDR = 0x141a980
CAVE_ADDR = 0xac200
MEMCPY_PLT = 0x7a2b400

# Verified BSS addresses of NVN function pointers in main (e23ebab4466a4e0105140f2196f75e67)
NVN_BSS = {
    "GetTarget":       0xbd01a80,
    "GetFlags":        0xbd01a78,
    "GetFormat":       0xbd01aa8,
    "GetLevels":       0xbd01aa0,
    "GetStorageSize":  0xbd01b20,
    "ViewSetDefaults": 0xbd019d8,
    "ViewSetLevels":   0xbd019e0,
    "GetViewOffset":   0xbd01a70,
}

# Minimal ARM64 encoders supplementing nso_asm
def BL(frm, to):
    off = to - frm
    assert -(1 << 27) <= off < (1 << 27) and off % 4 == 0
    return 0x94000000 | ((off >> 2) & 0x3FFFFFF)

def MOVX(d, m): return 0xAA0003E0 | (m << 16) | d
def MOVW(d, m): return 0x2A0003E0 | (m << 16) | d
def MOVZ_X(d, imm16): return 0xD2800000 | (imm16 << 5) | d
def MOVZ_W(d, imm16): return 0x52800000 | (imm16 << 5) | d
def LDRB(t, n, imm12=0): return 0x39400000 | (imm12 << 10) | (n << 5) | t
def ANDW(d, n, m): return 0x0A000000 | (m << 16) | (n << 5) | d
def ORRW(d, n, m): return 0x2A000000 | (m << 16) | (n << 5) | d
def SUBW(d, n, m): return 0x4B000000 | (m << 16) | (n << 5) | d
def SUBX(d, n, m): return 0xCB000000 | (m << 16) | (n << 5) | d
def CMPW_IMM(n, imm12): return 0x7100001F | (imm12 << 10) | (n << 5)
def CMPW_REG(n, m): return 0x6B00001F | (m << 16) | (n << 5)
def CMPX_REG(n, m): return 0xEB00001F | (m << 16) | (n << 5)
def CSEL_W(d, n, m, cond): return 0x1A800000 | (m << 16) | (cond << 12) | (n << 5) | d
def TSTW_IMM_0x7C(n):
    # tst wn, #0x7c -> ands wzr, wn, #0x7c: 5 ones at bits 6..2 -> N=0, immr=30 (32-2), imms=4 (5-1)
    # Excludes IMAGE(0x4) | COMPRESSIBLE(0x8) | LINEAR(0x10) | SPARSE(0x20) | LINEAR_RT(0x40)
    return 0x7200001F | (30 << 16) | (4 << 10) | (n << 5)
def CBZ_X(t, frm, to):
    off = to - frm; assert -(1 << 20) <= off < (1 << 20) and off % 4 == 0
    return 0xB4000000 | (((off >> 2) & 0x7FFFF) << 5) | t
def CBZ_W(t, frm, to):
    off = to - frm; assert -(1 << 20) <= off < (1 << 20) and off % 4 == 0
    return 0x34000000 | (((off >> 2) & 0x7FFFF) << 5) | t
def CBNZ_W(t, frm, to):
    off = to - frm; assert -(1 << 20) <= off < (1 << 20) and off % 4 == 0
    return 0x35000000 | (((off >> 2) & 0x7FFFF) << 5) | t
def TBZ_W(t, bit, frm, to):
    off = to - frm; assert -(1 << 15) <= off < (1 << 15) and off % 4 == 0
    return 0x36000000 | ((bit & 31) << 19) | (((off >> 2) & 0x3FFF) << 5) | t
def BCOND(cond, frm, to):
    off = to - frm; assert -(1 << 20) <= off < (1 << 20) and off % 4 == 0
    return 0x54000000 | (((off >> 2) & 0x7FFFF) << 5) | cond

COND_EQ, COND_NE, COND_HS, COND_LO, COND_HI, COND_LS, COND_GE, COND_LT, COND_GT, COND_LE = 0, 1, 2, 3, 8, 9, 10, 11, 12, 13
PACIBSP = 0xD503237F
RET = 0xD65F03C0

class Asm:
    def __init__(self, base):
        self.base = base
        self.words = []
        self.labels = {}
        self.fixups = []

    def pc(self):
        return self.base + len(self.words) * 4

    def label(self, name):
        self.labels[name] = self.pc()

    def emit(self, w):
        self.words.append(w)

    def emit_fixup(self, fn, target_label):
        idx = len(self.words)
        pc = self.pc()
        self.words.append(0)
        self.fixups.append((idx, pc, fn, target_label))

    def call_nvn(self, name):
        """Load function pointer from BSS[name] into x16 and blr x16."""
        addr = NVN_BSS[name]
        assert addr % 8 == 0
        self.emit(nso_asm.ADRP(16, self.pc(), addr))
        self.emit(nso_asm.LDRX(16, 16, (addr & 0xFFF) // 8))
        self.emit(nso_asm.BLR(16))

    def finalize(self):
        for idx, pc, fn, lbl in self.fixups:
            self.words[idx] = fn(pc, self.labels[lbl])
        return b"".join(struct.pack("<I", w) for w in self.words)

def assemble_cave():
    a = Asm(CAVE_ADDR)
    # Stack frame: 0xb0 bytes (16-byte aligned)
    #   [sp + 0x00 .. 0x3f]: NVNtextureView (64 bytes, sizeof=0x28)
    #   [sp + 0x40 .. 0x4f]: saved x0, x1
    #   [sp + 0x50 .. 0x5f]: saved x2, x3
    #   [sp + 0x60 .. 0x6f]: x19, x20
    #   [sp + 0x70 .. 0x7f]: x21, x22
    #   [sp + 0x80 .. 0x8f]: x23, x24
    #   [sp + 0x90 .. 0x9f]: x25, x26
    #   [sp + 0xa0 .. 0xaf]: x27, x28
    #   [sp + 0xb0 .. 0xbf]: x29, x30  -> total 0xc0 bytes!
    a.emit(nso_asm.SUBI(31, 31, 0xc0))
    a.emit(nso_asm.STP(29, 30, 31, 0xb0))
    a.emit(nso_asm.STP(27, 28, 31, 0xa0))
    a.emit(nso_asm.STP(25, 26, 31, 0x90))
    a.emit(nso_asm.STP(23, 24, 31, 0x80))
    a.emit(nso_asm.STP(21, 22, 31, 0x70))
    a.emit(nso_asm.STP(19, 20, 31, 0x60))
    a.emit(nso_asm.STP(0, 1, 31, 0x40))
    a.emit(nso_asm.STP(2, 3, 31, 0x50))

    # Guard: x1 != 0 && x2 != 0 && x1 != x2
    a.emit_fixup(lambda p, t: CBZ_X(1, p, t), "fallback")
    a.emit_fixup(lambda p, t: CBZ_X(2, p, t), "fallback")
    a.emit(CMPX_REG(1, 2))
    a.emit_fixup(lambda p, t: BCOND(COND_EQ, p, t), "fallback")

    a.emit(MOVX(19, 1))   # x19 = old_arg
    a.emit(MOVX(20, 2))   # x20 = new_arg
    a.emit(MOVW(21, 3))   # w21 = w3 (NumMipsToSkip)

    # Unwrap old_tex = old_arg->vtable[+0x40]()
    a.emit(MOVX(0, 19))
    a.emit(nso_asm.LDRX(8, 0, 0))
    a.emit(nso_asm.LDRX(8, 8, 0x40 // 8))
    a.emit(nso_asm.BLR(8))
    a.emit_fixup(lambda p, t: CBZ_X(0, p, t), "fallback")
    a.emit(MOVX(19, 0))   # x19 = old FNVN2Texture*

    # Unwrap new_tex = new_arg->vtable[+0x40]()
    a.emit(MOVX(0, 20))
    a.emit(nso_asm.LDRX(8, 0, 0))
    a.emit(nso_asm.LDRX(8, 8, 0x40 // 8))
    a.emit(nso_asm.BLR(8))
    a.emit_fixup(lambda p, t: CBZ_X(0, p, t), "fallback")
    a.emit(MOVX(20, 0))   # x20 = new FNVN2Texture*

    a.emit(CMPX_REG(19, 20))
    a.emit_fixup(lambda p, t: BCOND(COND_EQ, p, t), "fallback")

    # Check BOTH have bHasPackagedLayout (bit 2 of [tex + 0xe8])
    a.emit(LDRB(8, 19, 0xe8))
    a.emit(LDRB(9, 20, 0xe8))
    a.emit(ANDW(8, 8, 9))
    a.emit_fixup(lambda p, t: TBZ_W(8, 2, p, t), "fallback")

    # Load FNVN2TextureResource* ([tex + 0x80]) and cpu_ptr ([res + 0x90])
    a.emit(nso_asm.LDRX(22, 19, 0x80 // 8))   # x22 = old_res
    a.emit_fixup(lambda p, t: CBZ_X(22, p, t), "fallback")
    a.emit(nso_asm.LDRX(23, 20, 0x80 // 8))   # x23 = new_res
    a.emit_fixup(lambda p, t: CBZ_X(23, p, t), "fallback")

    a.emit(nso_asm.LDRX(24, 22, 0x90 // 8))   # x24 = old_cpu
    a.emit_fixup(lambda p, t: CBZ_X(24, p, t), "fallback")
    a.emit(nso_asm.LDRX(25, 23, 0x90 // 8))   # x25 = new_cpu
    a.emit_fixup(lambda p, t: CBZ_X(25, p, t), "fallback")

    # x22 = ot (&old_res->nvn_tex = old_res + 8), x23 = nt (new_res + 8)
    a.emit(nso_asm.ADDI(22, 22, 8))
    a.emit(nso_asm.ADDI(23, 23, 8))

    # Check target == 1 (NVN_TEXTURE_TARGET_2D) for both
    a.emit(MOVX(0, 22))
    a.call_nvn("GetTarget")
    a.emit(CMPW_IMM(0, 1))
    a.emit_fixup(lambda p, t: BCOND(COND_NE, p, t), "fallback")

    a.emit(MOVX(0, 23))
    a.call_nvn("GetTarget")
    a.emit(CMPW_IMM(0, 1))
    a.emit_fixup(lambda p, t: BCOND(COND_NE, p, t), "fallback")

    # Check (flags_old | flags_new) & 0x7c == 0 (not IMAGE / COMPRESSIBLE / LINEAR / SPARSE / LINEAR_RT)
    a.emit(MOVX(0, 22))
    a.call_nvn("GetFlags")
    a.emit(MOVW(26, 0))
    a.emit(MOVX(0, 23))
    a.call_nvn("GetFlags")
    a.emit(ORRW(8, 26, 0))
    a.emit(TSTW_IMM_0x7C(8))
    a.emit_fixup(lambda p, t: BCOND(COND_NE, p, t), "fallback")

    # Check same NVN format
    a.emit(MOVX(0, 22))
    a.call_nvn("GetFormat")
    a.emit(MOVW(26, 0))
    a.emit(MOVX(0, 23))
    a.call_nvn("GetFormat")
    a.emit(CMPW_REG(26, 0))
    a.emit_fixup(lambda p, t: BCOND(COND_NE, p, t), "fallback")

    # Query old_lv (w26), new_lv (w27)
    a.emit(MOVX(0, 22))
    a.call_nvn("GetLevels")
    a.emit(CMPW_IMM(0, 0))
    a.emit_fixup(lambda p, t: BCOND(COND_LE, p, t), "fallback")
    a.emit(MOVW(26, 0))   # w26 = old_lv

    a.emit(MOVX(0, 23))
    a.call_nvn("GetLevels")
    a.emit(CMPW_IMM(0, 0))
    a.emit_fixup(lambda p, t: BCOND(COND_LE, p, t), "fallback")
    a.emit(MOVW(27, 0))   # w27 = new_lv

    # Guard w21 (w3) < new_lv
    a.emit(CMPW_REG(21, 27))
    a.emit_fixup(lambda p, t: BCOND(COND_HS, p, t), "fallback")

    # w28 = n = min(min(old_lv, new_lv), new_lv - w21)
    a.emit(CMPW_REG(26, 27))
    a.emit(CSEL_W(28, 26, 27, COND_LO))   # min(old_lv, new_lv)
    a.emit(SUBW(8, 27, 21))               # new_lv - w21
    a.emit(CMPW_REG(28, 8))
    a.emit(CSEL_W(28, 28, 8, COND_LO))    # w28 = n
    a.emit_fixup(lambda p, t: CBZ_W(28, p, t), "fallback")

    # src_base = old_lv - n (w19), dst_base = new_lv - n (w20)
    a.emit(SUBW(19, 26, 28))
    a.emit(SUBW(20, 27, 28))

    # Query old_sz (x26) and new_sz (x27)
    a.emit(MOVX(0, 22))
    a.call_nvn("GetStorageSize")
    a.emit(CMPW_IMM(0, 0))
    a.emit_fixup(lambda p, t: BCOND(COND_LE, p, t), "fallback")
    a.emit(MOVW(26, 0))   # x26 = zero-extended old_sz

    a.emit(MOVX(0, 23))
    a.call_nvn("GetStorageSize")
    a.emit(CMPW_IMM(0, 0))
    a.emit_fixup(lambda p, t: BCOND(COND_LE, p, t), "fallback")
    a.emit(MOVW(27, 0))   # x27 = zero-extended new_sz

    # Compute old_off -> x21 (0 if src_base == 0, else GetViewOffset(ot, view(src_base, n)))
    a.emit(MOVZ_X(21, 0))
    a.emit_fixup(lambda p, t: CBZ_W(19, p, t), "old_off_done")
    a.emit(nso_asm.ADDI(0, 31, 0))        # &view at sp
    a.call_nvn("ViewSetDefaults")
    a.emit(nso_asm.ADDI(0, 31, 0))
    a.emit(MOVW(1, 19))                   # src_base
    a.emit(MOVW(2, 28))                   # n
    a.call_nvn("ViewSetLevels")
    a.emit(MOVX(0, 22))                   # ot
    a.emit(nso_asm.ADDI(1, 31, 0))        # &view
    a.call_nvn("GetViewOffset")
    a.emit(MOVX(21, 0))                   # x21 = old_off
    a.label("old_off_done")

    # Compute new_off -> x19 (0 if dst_base == 0, else GetViewOffset(nt, view(dst_base, n)))
    a.emit(MOVZ_X(19, 0))
    a.emit_fixup(lambda p, t: CBZ_W(20, p, t), "new_off_done")
    a.emit(nso_asm.ADDI(0, 31, 0))
    a.call_nvn("ViewSetDefaults")
    a.emit(nso_asm.ADDI(0, 31, 0))
    a.emit(MOVW(1, 20))                   # dst_base
    a.emit(MOVW(2, 28))                   # n
    a.call_nvn("ViewSetLevels")
    a.emit(MOVX(0, 23))                   # nt
    a.emit(nso_asm.ADDI(1, 31, 0))
    a.call_nvn("GetViewOffset")
    a.emit(MOVX(19, 0))                   # x19 = new_off
    a.label("new_off_done")

    # Safety assertion: old_off < old_sz && new_off < new_sz && (old_sz - old_off) == (new_sz - new_off)
    a.emit(CMPX_REG(21, 26))
    a.emit_fixup(lambda p, t: BCOND(COND_HS, p, t), "fallback")
    a.emit(CMPX_REG(19, 27))
    a.emit_fixup(lambda p, t: BCOND(COND_HS, p, t), "fallback")
    a.emit(SUBX(2, 26, 21))               # x2 = old_sz - old_off (copy_sz)
    a.emit(SUBX(8, 27, 19))               # x8 = new_sz - new_off
    a.emit(CMPX_REG(2, 8))
    a.emit_fixup(lambda p, t: BCOND(COND_NE, p, t), "fallback")

    # memcpy(dst = new_cpu + new_off, src = old_cpu + old_off, len = copy_sz)
    a.emit(nso_asm.ADDR(0, 25, 19))       # x0 = new_cpu + new_off
    a.emit(nso_asm.ADDR(1, 24, 21))       # x1 = old_cpu + old_off
    a.emit(BL(a.pc(), MEMCPY_PLT))

    # Epilogue (CPU copy succeeded — return cleanly to caller of 0x141a980!)
    a.emit(nso_asm.LDP(19, 20, 31, 0x60))
    a.emit(nso_asm.LDP(21, 22, 31, 0x70))
    a.emit(nso_asm.LDP(23, 24, 31, 0x80))
    a.emit(nso_asm.LDP(25, 26, 31, 0x90))
    a.emit(nso_asm.LDP(27, 28, 31, 0xa0))
    a.emit(nso_asm.LDP(29, 30, 31, 0xb0))
    a.emit(nso_asm.ADDI(31, 31, 0xc0))
    a.emit(RET)

    # Fallback: restore EVERY register identically to 0x141a980 entry, execute displaced 2 insns, jump to 0x141a988!
    a.label("fallback")
    a.emit(nso_asm.LDP(0, 1, 31, 0x40))
    a.emit(nso_asm.LDP(2, 3, 31, 0x50))
    a.emit(nso_asm.LDP(19, 20, 31, 0x60))
    a.emit(nso_asm.LDP(21, 22, 31, 0x70))
    a.emit(nso_asm.LDP(23, 24, 31, 0x80))
    a.emit(nso_asm.LDP(25, 26, 31, 0x90))
    a.emit(nso_asm.LDP(27, 28, 31, 0xa0))
    a.emit(nso_asm.LDP(29, 30, 31, 0xb0))
    a.emit(nso_asm.ADDI(31, 31, 0xc0))
    a.emit(PACIBSP)
    a.emit(nso_asm.SUBI(31, 31, 0xb0))
    a.emit(nso_asm.B(a.pc(), HOOK_ADDR + 8))

    return a.finalize()

def main():
    cave_bytes = assemble_cave()
    hook_word = struct.pack("<I", nso_asm.B(HOOK_ADDR, CAVE_ADDR))
    print(f"Cave size: {len(cave_bytes)} bytes ({len(cave_bytes)//4} insns) at {CAVE_ADDR:#x}..{CAVE_ADDR+len(cave_bytes):#x} (limit 0xac638)")
    assert CAVE_ADDR + len(cave_bytes) <= 0xac638, "Cave overflows 0xac638!"

    # Capstone-verify EVERY instruction of hook and cave!
    md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
    print("\n=== HOOK DISASM ===")
    for ins in md.disasm(hook_word, HOOK_ADDR):
        print(f"  {ins.address:#x}: {ins.mnemonic:8s} {ins.op_str}")
    print("\n=== CAVE DISASM ===")
    dis = list(md.disasm(cave_bytes, CAVE_ADDR))
    assert len(dis) == len(cave_bytes) // 4, f"Capstone failed to decode some instruction ({len(dis)} vs {len(cave_bytes)//4})!"
    for ins in dis:
        print(f"  {ins.address:#x}: {ins.mnemonic:8s} {ins.op_str}")

    # Load real main NSO, apply existing cuts + our new cuts, and verify ue_malloc.find() still passes!
    n = nup.open_nup(NUP_PATH)
    ex = {k: v for k, v in n.children(n.node("base/exefs"))}
    mod = nso.load(n.read(ex["main"]), "main")
    orig_hook = bytes(mod.image[HOOK_ADDR:HOOK_ADDR + 4])
    orig_cave = bytes(mod.image[CAVE_ADDR:CAVE_ADDR + len(cave_bytes)])
    print(f"\nOriginal hook bytes @ {HOOK_ADDR:#x}: {orig_hook.hex()} -> new: {hook_word.hex()}")

    # Apply existing cuts from patches.py + new cuts to a copy of mod.image and test ue_malloc.find!
    img = bytearray(mod.image)
    img[HOOK_ADDR:HOOK_ADDR + 4] = hook_word
    img[CAVE_ADDR:CAVE_ADDR + len(cave_bytes)] = cave_bytes
    call, vt, slot, why = ue_malloc.find(bytes(img), mod.text_end, mod.segments[1][0], mod.segments[2][0])
    print(f"\nue_malloc.find() on patched image: call={call:#x} vt={vt:#x} slot={slot} | {why}")
    assert call == 0x13570, f"ue_malloc.find() broke! got {call}"

    # Emit ready-to-paste CUTS entries!
    print("\n=== CUTS ENTRIES (hex) ===")
    print(f"  ({HOOK_ADDR:#x}, '{orig_hook.hex()}', '{hook_word.hex()}', ...)")
    print(f"  ({CAVE_ADDR:#x}, '{orig_cave.hex()[:32]}...' ({len(orig_cave)} B), '{cave_bytes.hex()[:32]}...')")

if __name__ == "__main__":
    main()
