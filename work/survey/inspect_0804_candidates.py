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

def find_callers(target_va, start=0x4000000, end=0x5800000):
    out = []
    for off in range(start, end, 4):
        w = struct.unpack_from("<I", data, off)[0]
        op = w >> 26
        if op in (0x25, 0x05):
            imm = w & 0x03ffffff
            if imm & 0x02000000: imm -= 0x04000000
            if off + (imm << 2) == target_va:
                out.append(off)
    return out

def find_vtable_refs(target_va):
    p = struct.pack("<Q", target_va)
    out = []
    idx = 0x8600000
    while True:
        idx = data.find(p, idx, 0xa000000)
        if idx == -1: break
        # scan nearby for UTF-16LE U* string
        cls_name = ""
        for d in range(-0x40, 0x80, 8):
            q = struct.unpack_from("<Q", data, idx + d)[0]
            if 0x7a30000 <= q < 0x8050000 and struct.unpack_from("<H", data, q)[0] == ord('U'):
                s = read_utf16(q, 60)
                if len(s) > 4:
                    cls_name = f"{s} (delta {d:+x})"
                    break
        out.append((idx, cls_name))
        idx += 8
    return out

def dis(va, count=50, title=""):
    print(f"\n=== {title} @ 0x{va:08x} ===")
    adrp = {}
    for insn in md.disasm(data[va:va + count*4], va):
        note = ""
        if insn.mnemonic == "adrp":
            parts = insn.op_str.split(",")
            adrp[parts[0].strip()] = int(parts[1].strip().lstrip("#"), 16)
        elif insn.mnemonic == "add" and "#" in insn.op_str:
            parts = [p.strip() for p in insn.op_str.split(",")]
            if len(parts) == 3 and parts[1] in adrp:
                try:
                    tva = adrp[parts[1]] + int(parts[2].lstrip("#"), 0)
                    if 0x7a30000 <= tva < 0x863a000:
                        s = read_cstr(tva, 60)
                        if s and len(s) >= 2 and all(32 <= ord(c) < 127 for c in s[:8]):
                            note = f"  ; ASCII '{s}'"
                        else:
                            u = read_utf16(tva, 40)
                            if u and len(u) >= 3:
                                note = f"  ; UTF16 '{u}'"
                except ValueError:
                    pass
        print(f"0x{insn.address:08x}: {insn.mnemonic:8s} {insn.op_str}{note}")

for fn in [0x04bb343c, 0x053352d8, 0x05335bcc, 0x05390ea0]:
    callers = find_callers(fn)
    vrefs = find_vtable_refs(fn)
    print(f"\n*** Candidate 0x{fn:08x}: callers={[hex(c) for c in callers]}, vtable_refs={[(hex(a), n) for a, n in vrefs]} ***")
    for c in callers[:5]:
        # find enclosing fn
        cur = c & ~3
        while cur > 0x4000000 and struct.unpack_from("<I", data, cur)[0] != 0xd503237f:
            cur -= 4
        cv = find_vtable_refs(cur)
        print(f"    caller 0x{c:08x} in fn 0x{cur:08x}, vtable_refs={[(hex(a), n) for a, n in cv]}")
    dis(fn, 65, f"Candidate 0x{fn:08x}")
