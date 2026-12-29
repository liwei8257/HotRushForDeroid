import struct, re
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

BIN_PATH = r"d:\playground\swap2-hotwheels\work\pack\android-pack\main.patched.bin"
with open(BIN_PATH, "rb") as f:
    data = f.read()

md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
md.detail = False

def dis(va, count=40):
    print(f"\n=== DISASM 0x{va:08x} ({count} insns) ===")
    chunk = data[va:va + count * 4]
    for insn in md.disasm(chunk, va):
        print(f"0x{insn.address:08x}: {insn.mnemonic:8s} {insn.op_str}")

def read_utf16(va, max_chars=90):
    if va < 0 or va >= len(data) - 2:
        return "<OOB>"
    out = []
    for i in range(max_chars):
        c = struct.unpack_from("<H", data, va + i*2)[0]
        if c == 0:
            break
        out.append(chr(c) if 32 <= c < 127 else f"\\u{c:04x}")
    return "".join(out)

# 1. List ALL UTF-16LE FsmState class names matching Login/MileNet/Online/Connection/Error/Retry/Profile/Offline/Network/Dialog
print("=== Relevant FsmState / Dialog / Connection UClass names (UTF-16LE) ===")
pat = re.compile(rb"(?:[A-Za-z0-9_]\x00){4,80}(?:F\x00s\x00m\x00S\x00t\x00a\x00t\x00e\x00|E\x00r\x00r\x00o\x00r\x00D\x00i\x00a\x00l\x00o\x00g\x00|C\x00o\x00n\x00n\x00e\x00c\x00t\x00i\x00o\x00n\x00E\x00r\x00r\x00o\x00r\x00)")
seen = set()
for m in pat.finditer(data, 0x7a00000, 0x8500000):
    s = m.group(0).decode("utf-16le", errors="ignore")
    if s not in seen and any(k in s.lower() for k in ["login", "milenet", "online", "conn", "err", "retry", "profile", "offline", "net", "dialog", "eos", "auth", "policy", "eula", "privacy", "session", "mp"]):
        seen.add(s)
        print(f"  0x{m.start():08x}: {s}")

# Also search ASCII for FsmState / Dialog / ConnectionError (UE5 FName/Z_Construct uses ASCII!)
print("\n=== Relevant FsmState / Dialog / Connection names (ASCII) ===")
pat_a = re.compile(rb"[A-Za-z0-9_]{3,80}(?:FsmState|ErrorDialog|ConnectionError|RetryLogin|CheckMileNet|OnlineSession)[A-Za-z0-9_]{0,30}")
seen_a = set()
for m in pat_a.finditer(data, 0x7a00000, 0x8500000):
    s = m.group(0).decode("ascii", errors="ignore")
    if s not in seen_a and any(k in s.lower() for k in ["login", "milenet", "online", "conn", "err", "retry", "profile", "offline", "net", "dialog", "eos", "auth", "policy", "session", "mp"]):
        seen_a.add(s)
        print(f"  0x{m.start():08x}: {s}")

# 2. Inspect ALL 7 callers of 0x04bcf1f0 (ShowErrorDialog)
print("\n=== All 7 callers of 0x04bcf1f0 ===")
for c in [0x04bcd394, 0x04bcd72c, 0x04bcd8a8, 0x04bced24, 0x04bcf0cc, 0x04bcf6cc, 0x04bd0300]:
    dis(c - 0x40, 24)

# 3. Inspect 0x04bcf1f0 itself (ShowErrorDialog)
dis(0x04bcf1f0, 85)
