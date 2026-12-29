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

def read_utf16(va, max_chars=90):
    if not (0 <= va < len(data) - 2): return ""
    out = []
    for i in range(max_chars):
        c = struct.unpack_from("<H", data, va + i*2)[0]
        if c == 0: break
        out.append(chr(c) if 32 <= c < 127 else f"\\u{c:04x}")
    return "".join(out)

def dis(va, count=50, title=""):
    print(f"\n=== {title} @ 0x{va:08x} ===")
    for insn in md.disasm(data[va:va + count*4], va):
        print(f"0x{insn.address:08x}: {insn.mnemonic:8s} {insn.op_str}")

# 1. What class IS vtable 0x09357be8 (0x04bd117c)? Find who references 0x09357be8 or 0x04bd1118!
# Search for 0x09357be8+0x10 or 0x09357bf8 in code via ADRP+ADD, or check 0x04bd1118 (its ctor) callers!
print("=== Callers of 0x04bd1118 (ctor of vtable 0x09357be8) ===")
for off in range(0x4a00000, 0x4c00000, 4):
    w = struct.unpack_from("<I", data, off)[0]
    if (w >> 26) in (0x25, 0x05):
        imm = w & 0x03ffffff
        if imm & 0x02000000: imm -= 0x04000000
        if off + (imm << 2) == 0x04bd1118:
            print(f"  0x{off:08x}")
            dis(off - 0x20, 30, f"Around caller 0x{off:08x}")

# 2. Check UMpErrorFsmState ctor (0x04a76cd0) -> find its vtable -> OnEnter!
dis(0x04a76c00, 35, "UMpErrorFsmState ctor / InternalConstructor (0x04a76c00..0x04a76cd8)")
# Check what 0x04a76cd0 jumps to!
dis(0x04a76cd0, 10, "0x04a76cd0")

# 3. Check UDialogToTransitionFsmState callback lambda at 0x098b0698!
print("\n=== UDialogToTransitionFsmState callback vtable 0x098b0698 ===")
for i in range(8):
    ptr = struct.unpack_from("<Q", data, 0x098b0698 + i*8)[0]
    print(f"  [+{i*8:02x}]: 0x{ptr:016x}")
invoke = struct.unpack_from("<Q", data, 0x098b0698 + 0x30)[0]
if 0x1000 < invoke < 0x7a00000:
    dis(invoke, 60, f"UDialogToTransitionFsmState callback 0x{invoke:08x}")

# 4. Also inspect 0x04bc8fa4 (OnExit of 0x04bd117c's class) and 0x04bd1468!
dis(0x04bd1468, 30, "0x04bd1468")
