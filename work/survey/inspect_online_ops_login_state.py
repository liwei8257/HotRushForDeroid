import struct, sys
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
                    if 0x7a30000 <= tva < 0x8050000:
                        u = read_utf16(tva, 50)
                        if u and len(u) >= 3: note = f"  ; UTF16 '{u}'"
                    elif 0x8050000 <= tva < 0x863a000:
                        s = read_cstr(tva, 50)
                        if s and len(s) >= 2 and all(32 <= ord(c) < 127 for c in s[:8]): note = f"  ; ASCII '{s}'"
                except ValueError:
                    pass
        print(f"0x{insn.address:08x}: {insn.mnemonic:8s} {insn.op_str}{note}")

# 1. What is the class name of 0x04bb343c? (FClassParams @ 0x0923a3b8 -> +0x00 is GetPrivateStaticClass!)
gpsc = struct.unpack_from("<Q", data, 0x0923a3b8)[0]
print(f"0x04bb343c GetPrivateStaticClass = 0x{gpsc:08x}")
dis(gpsc, 35, "0x04bb343c GetPrivateStaticClass")

# 2. Disassemble 0x04bb73c0..0x04bb7440 (rest of callback) and 0x04bc3b40 / 0x04bc3bc0!
dis(0x04bb73c0, 35, "0x04bb73c0 (callback rest)")
dis(0x04bc3b40, 40, "0x04bc3b40 (Retry on MainState) & 0x04bc3bc0 (Cancel on MainState)")

# 3. Also check 0x04bb3728 (vtable -0x10 before 0x04bb343c!) and 0x04bb33c8 (-0x20)
dis(0x04bb3728, 30, "0x04bb3728")

# 4. Also check 0x052b1b5c (UInitCrossplayFsmState) and 0x05300e64 (UInitializeMonthlyRushFsmState)
dis(0x052b1b5c, 45, "UInitCrossplayFsmState::OnEnter")
dis(0x05300e64, 45, "UInitializeMonthlyRushFsmState::OnEnter")

# 5. Also check UIgnitionOnlineOperationsWithLoginState (0x04bc3000..0x04bc3500) to see what sub-states it has!
# Find all UTF-16LE strings near 0x07d61a2c ('IgnitionOnlineOperationsWithLoginState')
print("\n=== UTF16 strings around 0x07d61a2c ===")
cur = 0x07d61800
while cur < 0x07d61d00:
    s = read_utf16(cur, 80)
    if len(s) >= 6:
        print(f"  0x{cur:08x}: {s}")
        cur += (len(s) + 1) * 2
    else:
        cur += 2
