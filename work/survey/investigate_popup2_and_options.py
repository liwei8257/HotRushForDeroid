import struct, re
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

BIN_PATH = r"d:\playground\swap2-hotwheels\work\pack\android-pack\main.patched.bin"
with open(BIN_PATH, "rb") as f:
    data = f.read()

md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
md.detail = False

def dis(va, count=60):
    print(f"\n=== DISASM 0x{va:08x} ({count} insns) ===")
    chunk = data[va:va + count * 4]
    for insn in md.disasm(chunk, va):
        s = f"0x{insn.address:08x}: {insn.mnemonic:8s} {insn.op_str}"
        print(s)

def find_bl_callers(target_va, start=0x1000, end=0x7800000):
    callers = []
    # BL imm26: top 6 bits = 100101 (0x94000000 .. 0x97ffffff)
    # B  imm26: top 6 bits = 000101 (0x14000000 .. 0x17ffffff)
    for off in range(start, min(end, len(data) - 4), 4):
        w = struct.unpack_from("<I", data, off)[0]
        op = w >> 26
        if op == 0x25 or op == 0x05:
            imm = w & 0x03ffffff
            if imm & 0x02000000:
                imm -= 0x04000000
            dest = off + (imm << 2)
            if dest == target_va:
                callers.append((off, "BL" if op == 0x25 else "B"))
    return callers

def find_str_offsets(needle_bytes):
    res = []
    idx = 0
    while True:
        idx = data.find(needle_bytes, idx)
        if idx == -1:
            break
        res.append(idx)
        idx += 1
    return res

def find_adrp_xrefs(target_va, start=0x1000, end=0x7800000):
    page = target_va & ~0xfff
    off12 = target_va & 0xfff
    hits = []
    for off in range(start, min(end, len(data) - 8), 4):
        w = struct.unpack_from("<I", data, off)[0]
        if (w & 0x9f000000) == 0x90000000:
            immlo = (w >> 29) & 3
            immhi = (w >> 5) & 0x7ffff
            imm = (immhi << 2) | immlo
            if imm & (1 << 20):
                imm -= (1 << 21)
            pc_page = off & ~0xfff
            adrp_target = pc_page + (imm << 12)
            if adrp_target == page:
                rd = w & 0x1f
                # check next 6 insns for ADD xd, xd, #off12 or LDR
                for j in range(1, 7):
                    if off + j*4 >= len(data): break
                    w2 = struct.unpack_from("<I", data, off + j*4)[0]
                    # ADD Xd, Xn, #imm12: (w2 & 0xffc00000) == 0x91000000
                    if (w2 & 0xffc00000) == 0x91000000:
                        rn = (w2 >> 5) & 0x1f
                        imm12 = (w2 >> 10) & 0xfff
                        if rn == rd and imm12 == off12:
                            hits.append(off)
                            break
    return hits

print("--- Callers of 0x04bcf1f0 (ShowErrorDialog) ---")
for c, kind in find_bl_callers(0x04bcf1f0):
    print(f"  0x{c:08x} ({kind})")

print("--- Callers of 0x04be1c14 ---")
for c, kind in find_bl_callers(0x04be1c14):
    print(f"  0x{c:08x} ({kind})")

print("--- Callers of 0x04bd117c (URetryLoginFsmState::OnEnter) ---")
for c, kind in find_bl_callers(0x04bd117c):
    print(f"  0x{c:08x} ({kind})")

print("--- Callers of 0x0470b2f0 (called by URetryLoginFsmState::OnEnter) ---")
for c, kind in find_bl_callers(0x0470b2f0):
    print(f"  0x{c:08x} ({kind})")

# Find strings related to Dialog / Retry / LoginError / ConnectionError / MileNet / CheckLogin / Offline
for kw in [b"DIALOG_OL_", b"RetryLogin", b"MpCheckLogin", b"ConnectionErrorMenu", b"IgnitionErrorDialog", b"CheckMileNet", b"bForceOfflineMode", b"NativePlatformService", b"DefaultPlatformService"]:
    hits = find_str_offsets(kw)
    print(f"\nKeyword {kw!r}: {len(hits)} hits")
    for h in hits[:15]:
        # grab surrounding printable ASCII
        s = h
        while s > 0 and 32 <= data[s-1] < 127:
            s -= 1
        e = h
        while e < len(data) and 32 <= data[e] < 127:
            e += 1
        print(f"  0x{s:08x}: {data[s:e].decode('ascii', errors='replace')[:100]}")

# Disassemble key functions
dis(0x04be1c14, 70)
dis(0x04bd117c, 80)
dis(0x04bd13b0, 45)
dis(0x0470b2f0, 60)
