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

def dis(va, count=70, title=""):
    print(f"\n=== {title} @ 0x{va:08x} ({count} insns) ===")
    adrp_regs = {}
    for insn in md.disasm(data[va:va + count*4], va):
        note = ""
        if insn.mnemonic == "adrp":
            parts = insn.op_str.split(",")
            adrp_regs[parts[0].strip()] = int(parts[1].strip().lstrip("#"), 16)
        elif insn.mnemonic == "add" and "#" in insn.op_str:
            parts = [p.strip() for p in insn.op_str.split(",")]
            if len(parts) == 3 and parts[1] in adrp_regs:
                try:
                    tva = adrp_regs[parts[1]] + int(parts[2].lstrip("#"), 0)
                    if 0x7a30000 <= tva < 0x863a000:
                        s = read_cstr(tva, 80)
                        if s and len(s) >= 2 and all(32 <= ord(c) < 127 for c in s[:10]):
                            note = f"  ; ASCII '{s}'"
                except ValueError:
                    pass
        print(f"0x{insn.address:08x}: {insn.mnemonic:8s} {insn.op_str}{note}")

# 1. Inspect lambda vtable 0x098b1c18!
print("=== Lambda vtable at 0x098b1c18 ===")
for i in range(8):
    ptr = struct.unpack_from("<Q", data, 0x098b1c18 + i*8)[0]
    print(f"  [+{i*8:02x}]: 0x{ptr:016x}")

# Disassemble the invoke slot (usually +0x30 or +0x10 or +0x00)
for slot in [0, 1, 2, 3, 4, 5, 6]:
    ptr = struct.unpack_from("<Q", data, 0x098b1c18 + slot*8)[0]
    if 0x1000 < ptr < 0x7a00000:
        dis(ptr, 55, f"Lambda slot +{slot*8:02x}")

# 2. Inspect URetryLoginFsmState's class struct at 0x0975a840 and its ctor/properties (at 0x50ba300 / 0x50ba244 / 0x4ff5ca0 / 0x50bac88)
print("\n=== URetryLoginFsmState Z_Construct strings around 0x0975a840 ===")
for off in range(-0x80, 0x100, 8):
    val = struct.unpack_from("<Q", data, 0x0975a840 + off)[0]
    if 0x7a30000 <= val < 0x863a000:
        s = read_cstr(val, 60)
        if s and all(32 <= ord(c) < 127 for c in s[:6]):
            print(f"  {off:+04x}: 0x{val:08x} '{s}'")

# 3. Inspect UCheckConnectionStatusFsmState::0x0530aaec (called if [x19+0x58]!=0 when not connected!)
dis(0x0530aaec, 65, "UCheckConnectionStatusFsmState::ShowDialog? (0x0530aaec)")
