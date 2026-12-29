import struct
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

BIN_PATH = r"d:\playground\swap2-hotwheels\work\pack\android-pack\main.patched.bin"
with open(BIN_PATH, "rb") as f:
    data = f.read()

md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
md.detail = False

def read_cstr(va, max_len=100):
    end = data.find(b"\x00", va, va + max_len)
    if end == -1: end = va + max_len
    return data[va:end].decode("ascii", errors="replace")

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

# Find FClassParams / Z_Construct pointers to class name strings (ASCII) in rodata/data
def find_uclass_info(name):
    b = (name + "\x00").encode("ascii")
    hits = []
    idx = 0
    while True:
        idx = data.find(b, idx)
        if idx == -1: break
        if idx == 0 or data[idx-1] == 0:
            hits.append(idx)
        idx += 1
    print(f"\n*** Class {name}: ASCII hits = {[hex(h) for h in hits]} ***")
    for h in hits:
        # find 8-byte pointers to h in data/rodata (0x8500000..0xa400000)
        p = struct.pack("<Q", h)
        pidx = 0x8500000
        while True:
            pidx = data.find(p, pidx, 0xa400000)
            if pidx == -1: break
            print(f"  ptr to 0x{h:x} at 0x{pidx:08x}")
            # Dump surrounding qwords
            for off in range(-0x18, 0x38, 8):
                val = struct.unpack_from("<Q", data, pidx + off)[0]
                if 0x1000 < val < len(data):
                    s_try = read_cstr(val, 40) if val > 0x7800000 else ""
                    print(f"    {off:+04x}: 0x{val:08x} {repr(s_try) if s_try and s_try.isprintable() else ''}")
            pidx += 8

for cls in ["MpErrorFsmState", "MpCheckLoginFsmState", "CheckConnectionStatusFsmState", "EnableOnlineOperationsFsmState", "DialogToTransitionFsmState", "CheckMileNetAllowedFsmState", "RetryLoginFsmState", "MpProfileLoadedFsmState"]:
    find_uclass_info(cls)

# Also decode the strings passed by the 7 callers of 0x04bcf1f0!
print("\n=== Strings at 0x04bcf6cc and 0x04bd0300 ===")
for va in [0x8133f73, 0x7c9044e, 0x7c9050e, 0x7d87638, 0x7e270a4, 0x7e1cfa4, 0x7e1d104, 0x7e233ee, 0x7c93b82, 0x7db8350, 0x7e218bc, 0x7ae397e, 0x7e1cc42, 0x7c37916, 0x7e16f48, 0x7cae75a]:
    if va > 0x8000000:
        print(f"  0x{va:08x} (ASCII): {read_cstr(va)}")
    else:
        print(f"  0x{va:08x} (UTF16): {read_utf16(va)}")

# Check strings in 0x04bcd518..0x04bcd544
print("\n=== Strings at 0x4bcd518 ===")
for va in [0x82c6a33, 0x82c685a]:
    print(f"  0x{va:08x}: {read_cstr(va)}")
