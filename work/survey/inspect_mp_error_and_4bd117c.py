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

# 1. Class name of 0x04bd117c (from 0x04a86d50..)
dis(0x04a86d50, 25, "0x04a86d50 (class name of 0x04bd117c)")

# 2. UMpErrorFsmState ctor (0x04bc6e98) and its vtable + methods!
dis(0x04bc6e98, 25, "UMpErrorFsmState ctor (0x04bc6e98)")

# Find vtable stored in 0x04bc6e98!
adrp = {}
vt = 0
for insn in md.disasm(data[0x04bc6e98:0x04bc6f00], 0x04bc6e98):
    if insn.mnemonic == "adrp":
        p = insn.op_str.split(",")
        adrp[p[0].strip()] = int(p[1].strip().lstrip("#"), 16)
    elif insn.mnemonic == "add" and "#" in insn.op_str:
        p = [x.strip() for x in insn.op_str.split(",")]
        if len(p) == 3 and p[1] in adrp:
            try:
                tva = adrp[p[1]] + int(p[2].lstrip("#"), 0)
                if 0x9000000 <= tva < 0x9c00000:
                    vt = tva
            except ValueError:
                pass
print(f"\nUMpErrorFsmState vtable = 0x{vt:08x}")
if vt:
    for off in range(0x2c0, 0x320, 8):
        fn = struct.unpack_from("<Q", data, vt + off)[0]
        print(f"  +0x{off:03x}: 0x{fn:016x}")
    on_enter = struct.unpack_from("<Q", data, vt + 0x2e8)[0]
    if 0x1000 < on_enter < 0x7a00000:
        dis(on_enter, 70, f"UMpErrorFsmState::OnEnter (0x{on_enter:08x})")
