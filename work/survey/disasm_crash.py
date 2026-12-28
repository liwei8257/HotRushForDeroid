#!/usr/bin/env python3
"""Disassemble crash site main+0x14a610 and its backtrace & vtable in Hot Wheels Infinite Rush main NSO."""
import struct, sys
from pathlib import Path
import capstone

REPO = Path(r"d:\playground\swap2-hotwheels\Swap2-Native")
NUP_PATH = r"C:\Users\new\Desktop\playground\hot\HOT WHEELS INFINITE RUSH [0400DBB02626E000](v1.0.9)(10 DLC).nup"
sys.path.insert(0, str(REPO / "dm/tools"))
import nup, nso

def read_cstr(img, off, maxlen=160):
    if not (0 <= off < len(img)): return None
    end = img.find(b"\0", off, min(len(img), off + maxlen))
    if end < 0: end = min(len(img), off + maxlen)
    s = img[off:end]
    if s and all(32 <= b < 127 or b in (9, 10, 13) for b in s):
        return s.decode("ascii")
    # try UTF-16LE
    if off + 4 <= len(img):
        out = []
        p = off
        while p + 1 < min(len(img), off + maxlen * 2):
            ch = struct.unpack_from("<H", img, p)[0]
            if ch == 0: break
            if 32 <= ch < 127 or ch in (9, 10, 13):
                out.append(chr(ch)); p += 2
            else:
                out = []; break
        if len(out) >= 3:
            return "L" + repr("".join(out))
    return None

def disasm_range(md, img, start, end, mark=None):
    print(f"\n--- disasm {start:#x}..{end:#x} ---")
    adrp = {}
    for insn in md.disasm(img[start:end], start):
        note = ""
        if insn.mnemonic == "adrp":
            parts = insn.op_str.split(",")
            if len(parts) == 2:
                adrp[parts[0].strip()] = int(parts[1].strip().lstrip("#"), 0)
        elif insn.mnemonic in ("add", "ldr") and "," in insn.op_str:
            # try resolve adrp+add string
            for reg, page in list(adrp.items()):
                if f" {reg}," in insn.op_str or f"[{reg}," in insn.op_str:
                    # find #0x...
                    import re
                    m = re.search(r"#(0x[0-9a-f]+|\d+)", insn.op_str)
                    if m:
                        addr = page + int(m.group(1), 0)
                        s = read_cstr(img, addr)
                        if s: note = f"  ; {addr:#x} -> {s!r}"
                        else: note = f"  ; {addr:#x}"
                        break
        prefix = ">>> " if mark and insn.address == mark else "    "
        print(f"{prefix}{insn.address:#010x}:  {insn.mnemonic:8s} {insn.op_str}{note}")

def main():
    n = nup.open_nup(NUP_PATH)
    m = nso.load(n.read(n.node("base/exefs/main")), "main")
    img = bytes(m.image)
    md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM)

    # 1. Inspect vtable at 0x8647520 (x26 = 0x7ba6a8f520, main_base = 0x7b9e448000 -> diff = 0x8647520)
    vt = 0x8647520
    print(f"=== VTABLE at main+{vt:#x} ===")
    for i in range(-4, 34):
        off = vt + i * 8
        val = struct.unpack_from("<Q", img, off)[0]
        print(f"  slot {i:2d} (+{i*8:#4x}, {off:#x}): {val:#018x}")

    # Also inspect FMallocBinned3 vtable at 0x8644090 for comparison
    print(f"\n=== FMallocBinned3 VTABLE at main+0x8644090 ===")
    for i in range(0, 32):
        off = 0x8644090 + i * 8
        val = struct.unpack_from("<Q", img, off)[0]
        print(f"  slot {i:2d} (+{i*8:#4x}): {val:#018x}")

    # 2. Disassemble crash site and callers
    disasm_range(md, img, 0x14a5b0, 0x14a6c0, mark=0x14a610)
    disasm_range(md, img, 0x14a370, 0x14a460, mark=0x14a420)
    disasm_range(md, img, 0x121e60, 0x121f20, mark=0x121eb4)
    disasm_range(md, img, 0x122860, 0x122920, mark=0x1228b8)
    disasm_range(md, img, 0x14ac20, 0x14ad00)
    disasm_range(md, img, 0x1176ca0, 0x1176d60, mark=0x1176d04)
    disasm_range(md, img, 0x1179540, 0x11795e0, mark=0x1179590)

if __name__ == "__main__":
    main()
