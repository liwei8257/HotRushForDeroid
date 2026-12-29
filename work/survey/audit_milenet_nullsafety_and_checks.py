import struct
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

BIN_PATH = r"d:\playground\swap2-hotwheels\work\pack\android-pack\main.patched.bin"
with open(BIN_PATH, "rb") as f:
    data = f.read()

md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
md.detail = False

def dis(va, count=50, title=""):
    print(f"\n=== {title} @ 0x{va:08x} ({count} insns) ===")
    for insn in md.disasm(data[va:va + count*4], va):
        print(f"0x{insn.address:08x}: {insn.mnemonic:8s} {insn.op_str}")

# 1. Check ALL references to +0xa00 in UIgnitionOnlineSessionManager code region (0x4700000..0x4725000)
print("=== All instructions touching #0xa00 in 0x4700000..0x4725000 ===")
for insn in md.disasm(data[0x4700000:0x4725000], 0x4700000):
    if "#0xa00" in insn.op_str:
        # Print 2 insns before and 4 after to see if there is a cbz!
        ctx = list(md.disasm(data[insn.address - 8:insn.address + 24], insn.address - 8))
        has_cbz = any(c.mnemonic in ("cbz", "cbnz") for c in ctx[2:])
        print(f"  0x{insn.address:08x}: {insn.mnemonic} {insn.op_str:30s}  guard_after={has_cbz}")
        if not has_cbz:
            for c in ctx:
                print(f"      0x{c.address:08x}: {c.mnemonic:8s} {c.op_str}")

# 2. Check UCheckConnectionStatusFsmState::0x0530aaec end & callback
dis(0x0530abec, 70, "UCheckConnectionStatusFsmState::0x0530abec")

# 3. Check ALL callers of 0x470a4fc (IsMileNetEnabled) in 0x4500000..0x5600000
print("\n=== Callers of 0x0470a4fc (IsMileNetEnabled) in 0x4000000..0x5700000 ===")
target = 0x0470a4fc
for off in range(0x4000000, 0x5700000, 4):
    w = struct.unpack_from("<I", data, off)[0]
    op = w >> 26
    if op in (0x25, 0x05):
        imm = w & 0x03ffffff
        if imm & 0x02000000: imm -= 0x04000000
        if off + (imm << 2) == target:
            print(f"  0x{off:08x} ({'BL' if op == 0x25 else 'B'})")

# 4. Check ALL callers of 0x470a504 (IsOnlineOperationsEnabled) in 0x4000000..0x5700000
print("\n=== Callers of 0x0470a504 (IsOnlineOperationsEnabled) in 0x4000000..0x5700000 ===")
target = 0x0470a504
for off in range(0x4000000, 0x5700000, 4):
    w = struct.unpack_from("<I", data, off)[0]
    op = w >> 26
    if op in (0x25, 0x05):
        imm = w & 0x03ffffff
        if imm & 0x02000000: imm -= 0x04000000
        if off + (imm << 2) == target:
            print(f"  0x{off:08x} ({'BL' if op == 0x25 else 'B'})")
