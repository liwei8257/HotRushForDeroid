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

def dis(va, count=30, title=""):
    print(f"\n=== {title} @ 0x{va:08x} ===")
    for insn in md.disasm(data[va:va + count*4], va):
        print(f"0x{insn.address:08x}: {insn.mnemonic:8s} {insn.op_str}")

# Find Z_Construct_UClass_URetryLoginFsmState (the one referencing 0x0975a840 or 0x050ba300/0x050ba244/0x04ff5ca0/0x050bac88)
# Let's disassemble 0x050ba244 and 0x050ba300 and 0x04ff5ca0 and 0x050bac88, plus 0x0531f240's ctor!
dis(0x050ba244, 30, "0x050ba244 (URetryLoginFsmState -0x08)")
dis(0x050ba300, 30, "0x050ba300 (URetryLoginFsmState -0x10)")
dis(0x04ff5ca0, 30, "0x04ff5ca0 (URetryLoginFsmState +0x18)")
dis(0x050bac88, 30, "0x050bac88 (URetryLoginFsmState +0x28)")

# Also check what class 0x05175d80 returns (used in 0x0532a4e8 before setting [x20 + 0x492] = 1)
dis(0x05175d80, 20, "0x05175d80 (StaticClass for [x20+0x492]=1)")

# Also check what 0x055d5a40 is (called at 0x0531f274)
dis(0x055d5a40, 25, "0x055d5a40 (called at URetryLoginFsmState::OnEnter)")

# Scan for "RetryLoginFsmState" in ASCII or UTF-16 across the whole binary
for enc, name in [("ascii", "ASCII"), ("utf-16le", "UTF16")]:
    for needle in ["RetryLoginFsmState", "CheckConnectionStatusFsmState", "DialogToTransitionFsmState", "CheckMileNetAllowedFsmState", "COMMON_OFFLINE"]:
        b = needle.encode(enc)
        idx = 0
        hits = []
        while True:
            idx = data.find(b, idx)
            if idx == -1: break
            hits.append(hex(idx))
            idx += 1
        if hits:
            print(f"{name} {needle!r}: {hits}")

# Also search for UE5 FPropertyParams arrays referencing URetryLoginFsmState's offsets (0x48, 0x50, 0x51, 0x54, 0x5c, 0x64)
# In UE5.7, FClassParams has PropPointers array; let's find pointer to "RetryLoginFsmState" or search Z_Construct around 0x0975a000..0x0975b000
print("\n=== Scanning 0x050b9e00..0x050baf00 for ADRP+ADD to rodata ===")
for va in [0x0975a840, 0x094770d0]:
    # find pointers to 0x0531f240 (URetryLoginFsmState::OnEnter) in vtables!
    p = struct.pack("<Q", 0x0531f240)
    idx = 0x8500000
    while True:
        idx = data.find(p, idx, 0xa400000)
        if idx == -1: break
        print(f"Vtable entry for 0x0531f240 at 0x{idx:08x}")
        idx += 8
    break

# Check 0x0531f240's class constructor by finding who loads its vtable!
