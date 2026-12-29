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

def dis(va, count=60, title=""):
    print(f"\n=== {title} @ 0x{va:08x} ===")
    for insn in md.disasm(data[va:va + count*4], va):
        print(f"0x{insn.address:08x}: {insn.bytes.hex():8s}  {insn.mnemonic:8s} {insn.op_str}")

# 1. Full 0x04bb343c..0x04bb3728 (especially 0x04bb34a0..0x04bb3510 and 0x04bb3640..0x04bb3728)
dis(0x04bb343c, 45, "0x04bb343c part 1 (OnEnter -> MainState lookup)")
dis(0x04bb3648, 55, "0x04bb3648 part 2 (MainState match + tail)")

# 2. Full 0x04bc3bc0..0x04bc3c60 (MainState->OnOperationsCancelled)
dis(0x04bc3bc0, 40, "0x04bc3bc0 (MainState->OnOperationsCancelled)")

# 3. Check 0x04bb33c8 (vtable -0x20 of 0x04bb343c) and all vtable slots of 0x04bb343c's class!
dis(0x04bb33c8, 30, "0x04bb33c8 (ctor or method)")

# 4. Check UIgnitionOnlineOperationsWithLoginState properties (find FClassParams via Z_Construct or search near 0x0923a000)
# Earlier 0x049fe210 had FClassParams @ 0x0923a3b8 (for 0x04bb343c's class)
print("\n=== FClassParams @ 0x0923a3b8 (0x04bb343c's class) ===")
for off in range(0, 0x48, 8):
    print(f"  +{off:02x}: 0x{struct.unpack_from('<Q', data, 0x0923a3b8+off)[0]:016x}")

# Also find who enters 0x04bb343c's class (search for callers of 0x049fe390 or 0x049fe210)!
print("\n=== Callers of 0x049fe390 / 0x049fe210 (StaticClass of 0x04bb343c) in 0x4900000..0x4d00000 ===")
for t in [0x049fe390, 0x049fe210]:
    for off in range(0x4900000, 0x4d00000, 4):
        w = struct.unpack_from("<I", data, off)[0]
        if (w >> 26) in (0x25, 0x05):
            imm = w & 0x03ffffff
            if imm & 0x02000000: imm -= 0x04000000
            if off + (imm << 2) == t:
                print(f"  0x{off:08x} -> 0x{t:08x}")
