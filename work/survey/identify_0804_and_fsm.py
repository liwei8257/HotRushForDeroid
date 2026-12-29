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

# 1. Identify class for vtable entry at 0x0923a2c8 (0x04bb343c)
print("=== Around vtable 0x0923a2c8 ===")
for off in range(-0x20, 0x60, 8):
    val = struct.unpack_from("<Q", data, 0x0923a2c8 + off)[0]
    s = ""
    if 0x7a30000 <= val < 0x8050000:
        s = "UTF16=" + repr(read_utf16(val, 50))
    elif 0x8050000 <= val < 0x863a000:
        s = "ASCII=" + repr(read_cstr(val, 50))
    print(f"  {off:+04x} (0x{0x0923a2c8+off:08x}): 0x{val:016x} {s}")

# Check 0x049fe100 (called at 0x04bb347c) and 0x04bc34a4 (called at 0x04bb34ec)
dis(0x049fe100, 25, "0x049fe100 (StaticClass in 0x04bb343c)")
dis(0x04bb3538, 70, "0x04bb3538 (rest of 0x04bb343c)")

# 2. Identify class for 0x05334c00 and 0x05354c24!
# Search vtables for anything in 0x05334000..0x05336000!
print("\n=== Vtable entries pointing into 0x05334000..0x05336500 ===")
for off in range(0x8c00000, 0x9e00000, 8):
    val = struct.unpack_from("<Q", data, off)[0]
    if 0x05334000 <= val < 0x05336500:
        # look nearby for UTF16 class name
        cname = ""
        for d in range(-0x40, 0x80, 8):
            q = struct.unpack_from("<Q", data, off + d)[0]
            if 0x7a30000 <= q < 0x8050000 and struct.unpack_from("<H", data, q)[0] == ord('U'):
                cname = read_utf16(q, 50)
                break
        print(f"  0x{off:08x}: 0x{val:08x}  class='{cname}'")

# Also check what 0x053352d8's callback is!
dis(0x05335408, 65, "0x05335408 (rest of 0x053352d8)")

# 3. Also inspect ALL U*FsmState classes whose name contains Boot / Title / Init / Start / Login / Connection / Profile / Error / Dialog / Retry / Offline / Service / MileNet!
print("\n=== Searching ALL UTF-16LE U*FsmState names in 0x7a30000..0x8050000 for Boot/Title/Start/Service/MileNet/Offline/Retry/Error/Login/Dialog ===")
import re
pat = re.compile(rb"U\x00(?:[A-Za-z0-9_]\x00){3,80}F\x00s\x00m\x00S\x00t\x00a\x00t\x00e\x00\x00\x00")
for m in pat.finditer(data, 0x7a30000, 0x8050000):
    s = m.group(0)[:-2].decode("utf-16le", errors="ignore")
    sl = s.lower()
    if any(k in sl for k in ["boot", "title", "start", "service", "milenet", "offline", "retry", "error", "login", "dialog", "conn", "press", "save", "init", "flow"]):
        print(f"  0x{m.start():08x}: {s}")
