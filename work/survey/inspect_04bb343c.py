import struct
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

BIN_PATH = r"d:\playground\swap2-hotwheels\work\pack\android-pack\main.patched.bin"
with open(BIN_PATH, "rb") as f:
    data = f.read()

md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
md.detail = False

def read_utf16(va, max_chars=90):
    if not (0 <= va < len(data) - 2): return ""
    out = []
    for i in range(max_chars):
        c = struct.unpack_from("<H", data, va + i*2)[0]
        if c == 0: break
        out.append(chr(c) if 32 <= c < 127 else f"\\u{c:04x}")
    return "".join(out)

def read_cstr(va, max_len=120):
    if not (0 <= va < len(data)): return ""
    end = data.find(b"\x00", va, va + max_len)
    if end == -1: end = va + max_len
    return data[va:end].decode("ascii", errors="replace")

def dis(va, count=50, title=""):
    print(f"\n=== {title} @ 0x{va:08x} ===")
    for insn in md.disasm(data[va:va + count*4], va):
        print(f"0x{insn.address:08x}: {insn.mnemonic:8s} {insn.op_str}")

# 1. What class is 0x049fe100 and 0x049fe210?
dis(0x049fe158, 25, "0x049fe158 (class name of MainState)")
dis(0x049fe210, 35, "0x049fe210 (StaticClass of 0x04bb343c!)")

# Decode strings referenced by 0x049fe158..0x049fe2c0!
for fn_va, label in [(0x049fe100, "0x049fe100"), (0x049fe210, "0x049fe210")]:
    adrp = {}
    print(f"\nStrings in {label}:")
    for insn in md.disasm(data[fn_va:fn_va+0xc0], fn_va):
        if insn.mnemonic == "adrp":
            p = insn.op_str.split(",")
            adrp[p[0].strip()] = int(p[1].strip().lstrip("#"), 16)
        elif insn.mnemonic == "add" and "#" in insn.op_str:
            p = [x.strip() for x in insn.op_str.split(",")]
            if len(p) == 3 and p[1] in adrp:
                try:
                    tva = adrp[p[1]] + int(p[2].lstrip("#"), 0)
                    if 0x7a30000 <= tva < 0x8050000:
                        print(f"  0x{insn.address:08x} -> UTF16 0x{tva:08x}: '{read_utf16(tva, 60)}'")
                    elif 0x8050000 <= tva < 0x863a000:
                        print(f"  0x{insn.address:08x} -> ASCII 0x{tva:08x}: '{read_cstr(tva, 60)}'")
                except ValueError:
                    pass

# 2. Check 0x04bc34a4 (called at 0x04bb34ec) and 0x04bc356c (called at 0x04bb3540)
dis(0x04bc34a4, 25, "0x04bc34a4")
dis(0x04bc356c, 25, "0x04bc356c")

# 3. Check callback lambda at 0x09354c00!
print("\n=== Callback lambda vtable 0x09354c00 (used by 0x04bb343c) ===")
for i in range(8):
    ptr = struct.unpack_from("<Q", data, 0x09354c00 + i*8)[0]
    print(f"  [+{i*8:02x}]: 0x{ptr:016x}")
invoke = struct.unpack_from("<Q", data, 0x09354c00 + 0x30)[0]
if 0x1000 < invoke < 0x7a00000:
    dis(invoke, 45, f"Callback 0x{invoke:08x} (0x04bb343c)")

# 4. Also check UInitializeMonthlyRushFsmState and UInitCrossplayFsmState and UMpErrorFsmState!
for name, str_va in [("UInitializeMonthlyRushFsmState", 0x07d64ce0), ("UInitCrossplayFsmState", 0x07d61c9a), ("UMpErrorFsmState", 0x07d631e2)]:
    p = struct.pack("<Q", str_va)
    idx = data.find(p, 0x8c00000, 0x9e00000)
    print(f"\n=== {name} data_ptr=0x{idx:08x} ===")
    if idx != -1:
        for off in range(-0x28, 0x10, 8):
            val = struct.unpack_from("<Q", data, idx + off)[0]
            print(f"  {off:+04x}: 0x{val:016x}")
