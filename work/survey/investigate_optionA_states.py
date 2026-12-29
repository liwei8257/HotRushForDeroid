import struct
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

BIN_PATH = r"d:\playground\swap2-hotwheels\work\pack\android-pack\main.patched.bin"
with open(BIN_PATH, "rb") as f:
    data = f.read()

md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
md.detail = False

def dis(va, count=80):
    print(f"\n=== DISASM 0x{va:08x} ({count} insns) ===")
    chunk = data[va:va + count * 4]
    for insn in md.disasm(chunk, va):
        print(f"0x{insn.address:08x}: {insn.mnemonic:8s} {insn.op_str}")

def read_utf16(va, max_chars=80):
    out = []
    for i in range(max_chars):
        c = struct.unpack_from("<H", data, va + i*2)[0]
        if c == 0:
            break
        out.append(chr(c) if 32 <= c < 127 else f"\\u{c:04x}")
    return "".join(out)

# Check UTF-16LE strings for DIALOG_ / Retry / ConnectionError / bForceOfflineMode / OnlineSubsystemNull
for kw in ["bForceOfflineMode", "NativePlatformService", "DefaultPlatformService", "MileNetOnline", "bOnlineOperationsEnabled", "NoNetworkConnection", "Milestone", "RETRY", "CANCEL", "Offline"]:
    b = kw.encode("utf-16le")
    idx = 0
    hits = []
    while True:
        idx = data.find(b, idx)
        if idx == -1:
            break
        hits.append(idx)
        idx += 2
    print(f"UTF16 {kw!r}: {len(hits)} hits")
    for h in hits[:8]:
        s = h
        while s >= 2:
            c = struct.unpack_from("<H", data, s-2)[0]
            if 32 <= c < 127:
                s -= 2
            else:
                break
        print(f"  0x{s:08x}: {read_utf16(s, 90)}")

# Disassemble:
# 1. OnlineSubsystemModule (0x35f7fac, 0x35f8340)
# 2. FOnlineSubsystemNull bForceOfflineMode (0x4263fec)
# 3. State 5 in UMpProfileInitializationFsmState (0x4bcd0a4, 0x4bcd79c, 0x4bcd518)
# 4. 0x0530b490 (UCheckMileNetAllowedFsmState?)
dis(0x035f7fac, 80)
dis(0x04263f80, 70)
dis(0x04bcd518, 120)
dis(0x04bcd060, 60)
dis(0x0530b490, 50)
