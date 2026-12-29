import struct
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

BIN_PATH = r"d:\playground\swap2-hotwheels\work\pack\android-pack\main.patched.bin"
with open(BIN_PATH, "rb") as f:
    data = f.read()

md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
md.detail = False

def read_cstr(va, max_len=120):
    if not (0 <= va < len(data)): return ""
    end = data.find(b"\x00", va, va + max_len)
    if end == -1: end = va + max_len
    return data[va:end].decode("ascii", errors="replace")

def dis(va, count=50, title=""):
    print(f"\n=== {title} @ 0x{va:08x} ===")
    adrp = {}
    for insn in md.disasm(data[va:va + count*4], va):
        note = ""
        if insn.mnemonic == "adrp":
            p = insn.op_str.split(",")
            adrp[p[0].strip()] = int(p[1].strip().lstrip("#"), 16)
        elif insn.mnemonic == "add" and "#" in insn.op_str:
            p = [x.strip() for x in insn.op_str.split(",")]
            if len(p) == 3 and p[1] in adrp:
                try:
                    tva = adrp[p[1]] + int(p[2].lstrip("#"), 0)
                    if 0x8050000 <= tva < 0x863a000:
                        s = read_cstr(tva, 50)
                        if s and len(s) >= 2 and all(32 <= ord(c) < 127 for c in s[:8]):
                            note = f"  ; ASCII '{s}'"
                except ValueError:
                    pass
        print(f"0x{insn.address:08x}: {insn.bytes.hex():8s}  {insn.mnemonic:8s} {insn.op_str}{note}")

# 1. Disasm 0x04bb2800..0x04bb2960 (UIgnitionOnlineOperationsWithLoginState sub-FSM wiring!)
dis(0x04bb2830, 55, "UIgnitionOnlineOperationsWithLoginState FSM wiring (0x04bb2830)")
dis(0x04bb3710, 8, "0x04bb343c epilogue (0x04bb3710)")

# 2. Verify string at 0x0813430d
print(f"\nString at 0x0813430d: {read_cstr(0x0813430d)!r}")

# 3. Assemble & Capstone-verify the 16-instruction (64 B) inline patch at 0x04bb34b4!
def enc_b(pc, target):
    imm26 = ((target - pc) >> 2) & 0x03ffffff
    return 0x14000000 | imm26

def enc_bl(pc, target):
    imm26 = ((target - pc) >> 2) & 0x03ffffff
    return 0x94000000 | imm26

def enc_cbz(pc, rt, target):
    imm19 = ((target - pc) >> 2) & 0x7ffff
    return 0xb4000000 | (imm19 << 5) | rt

def enc_adrp(pc, rd, target_page):
    delta_pages = (target_page - (pc & ~0xfff)) >> 12
    immlo = delta_pages & 3
    immhi = (delta_pages >> 2) & 0x7ffff
    return 0x90000000 | (immlo << 29) | (immhi << 5) | rd

def enc_add_imm(rd, rn, imm12):
    return 0x91000000 | ((imm12 & 0xfff) << 10) | (rn << 5) | rd

base = 0x04bb34b4
words = [
    0x52800028,                           # +00 (0x4bb34b4): mov  w8, #1
    0x39016268,                           # +04 (0x4bb34b8): strb w8, [x19, #0x58]
    0xf9002a7f,                           # +08 (0x4bb34bc): str  xzr, [x19, #0x50]
    enc_cbz(base + 0x0c, 20, base + 0x18),# +0c (0x4bb34c0): cbz  x20, #0x4bb34cc
    0xaa1403e0,                           # +10 (0x4bb34c4): mov  x0, x20
    enc_bl(base + 0x14, 0x04bc3bc0),      # +14 (0x4bb34c8): bl   #0x4bc3bc0 (MainState->OnOperationsCancelled)
    enc_adrp(base + 0x18, 1, 0x08134000), # +18 (0x4bb34cc): adrp x1, #0x8134000
    enc_add_imm(1, 1, 0x30d),             # +1c (0x4bb34d0): add  x1, x1, #0x30d ("Error")
    0x910003e0,                           # +20 (0x4bb34d4): mov  x0, sp
    enc_bl(base + 0x24, 0x00221000),      # +24 (0x4bb34d8): bl   #0x221000 (FName ctor)
    0xf94003e1,                           # +28 (0x4bb34dc): ldr  x1, [sp]
    0xaa1303e0,                           # +2c (0x4bb34e0): mov  x0, x19
    0x2a1f03e2,                           # +30 (0x4bb34e4): mov  w2, wzr
    0x2a1f03e3,                           # +34 (0x4bb34e8): mov  w3, wzr
    enc_bl(base + 0x38, 0x0405c86c),      # +38 (0x4bb34ec): bl   #0x405c86c (UFsmState::Transition)
    enc_b(base + 0x3c, 0x04bb3710),       # +3c (0x4bb34f0): b    #0x4bb3710 (epilogue)
]

new_bytes = b"".join(struct.pack("<I", w) for w in words)
old_bytes = data[base:base + len(new_bytes)]

print(f"\n=== Inline Cut #5B @ 0x{base:08x} ({len(new_bytes)} B) ===")
print("OLD HEX:", old_bytes.hex())
print("NEW HEX:", new_bytes.hex())
print("\nNEW DISASM:")
for insn in md.disasm(new_bytes, base):
    print(f"  0x{insn.address:08x}: {insn.bytes.hex():8s}  {insn.mnemonic:8s} {insn.op_str}")

# 4. Verify ZERO internal branches in 0x04bb343c..0x04bb3728 target 0x04bb34b4..0x04bb34f3!
print("\n=== Checking branch targets into 0x04bb34b4..0x04bb34f3 ===")
bad = 0
for insn in md.disasm(data[0x04bb343c:0x04bb3728], 0x04bb343c):
    if insn.address >= base and insn.address < base + len(new_bytes):
        continue
    if insn.mnemonic.startswith("b") or insn.mnemonic in ("cbz", "cbnz", "tbz", "tbnz"):
        # extract hex target
        for tok in insn.op_str.split(","):
            tok = tok.strip()
            if tok.startswith("#0x"):
                t = int(tok[1:], 16)
                if base <= t < base + len(new_bytes):
                    print(f"  BAD BRANCH: 0x{insn.address:08x}: {insn.mnemonic} {insn.op_str}")
                    bad += 1
print(f"Bad branch count: {bad}")
