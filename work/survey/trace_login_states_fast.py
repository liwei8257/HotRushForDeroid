import struct
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

BIN_PATH = r"d:\playground\swap2-hotwheels\work\pack\android-pack\main.patched.bin"
with open(BIN_PATH, "rb") as f:
    data = f.read()

md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
md.detail = False

def read_utf16(va, max_chars=90):
    out = []
    for i in range(max_chars):
        c = struct.unpack_from("<H", data, va + i*2)[0]
        if c == 0: break
        out.append(chr(c) if 32 <= c < 127 else f"\\u{c:04x}")
    return "".join(out)

def dis(va, count=50):
    print(f"\n=== DISASM 0x{va:08x} ({count} insns) ===")
    for insn in md.disasm(data[va:va + count*4], va):
        print(f"0x{insn.address:08x}: {insn.mnemonic:8s} {insn.op_str}")

print("Prefix strings at 0x7c00642 and 0x7b187ec:")
print(f"  0x07c00642: {read_utf16(0x07c00642)}")
print(f"  0x07b187ec: {read_utf16(0x07b187ec)}")

# Find data pointers (8-byte) to our interesting UTF-16LE / ASCII strings in rodata/data (0x8500000..0xa400000)
targets = {
    "UDialogToTransitionFsmState": 0x07c23f80,
    "UMpErrorFsmState": 0x07d631e2,
    "UMpCheckLoginFsmState": 0x07d648b6,
    "UCheckConnectionStatusFsmState": 0x07d627ee,
    "UEnableOnlineOperationsFsmState": 0x07d62b0c,
    "UMpProfileLoadedFsmState": 0x07d6607e,
    "URetryLoginFsmState": 0x07d6488e,
    "UCheckMileNetAllowedFsmState": 0x07d65f36,
    "UMpProfileInitializationFsmState": 0x07d64444,
    "ConnectionLostErrorDialogId": 0x08284a85,
    "NoConnectionErrorDialogId": 0x08284ad5,
    "ConnectionErrorDialogMessageId": 0x08285252,
}

# Scan rodata/data for 8-byte pointers to these VAs (or VA-2 for 'U'?)
ptr_map = {}
for name, va in targets.items():
    p = struct.pack("<Q", va)
    idx = 0x8500000
    hits = []
    while True:
        idx = data.find(p, idx, 0xa400000)
        if idx == -1: break
        hits.append(idx)
        idx += 8
    print(f"Data ptrs to {name} (0x{va:08x}): {[hex(h) for h in hits]}")

# Also scan code (0x4500000..0x5600000) for ADRP+ADD referencing any of these targets!
target_pages = {va & ~0xfff: [] for va in targets.values()}
for name, va in targets.items():
    target_pages[va & ~0xfff].append((name, va & 0xfff, va))

print("\n=== ADRP+ADD xrefs in 0x4000000..0x5600000 ===")
for off in range(0x4000000, 0x5600000, 4):
    w = struct.unpack_from("<I", data, off)[0]
    if (w & 0x9f000000) == 0x90000000:
        immlo = (w >> 29) & 3
        immhi = (w >> 5) & 0x7ffff
        imm = (immhi << 2) | immlo
        if imm & (1 << 20): imm -= (1 << 21)
        page = (off & ~0xfff) + (imm << 12)
        if page in target_pages:
            rd = w & 0x1f
            for j in range(1, 6):
                w2 = struct.unpack_from("<I", data, off + j*4)[0]
                if (w2 & 0xffc00000) == 0x91000000:
                    rn = (w2 >> 5) & 0x1f
                    imm12 = (w2 >> 10) & 0xfff
                    if rn == rd:
                        for name, lo, va in target_pages[page]:
                            if imm12 == lo:
                                print(f"  0x{off:08x} -> {name} (0x{va:08x})")

# Also inspect 0x04bcd36c..0x04bcd460 and 0x04bcd750..0x04bcd950 (the rest of UMpProfileInitializationFsmState!)
dis(0x04bcd36c, 60)
dis(0x04bcd748, 80)
