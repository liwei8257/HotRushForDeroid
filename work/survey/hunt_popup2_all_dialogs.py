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

# Map every function in 0x4600000..0x5700000 back to its UClass if it appears in a vtable!
# Build vtable -> UClass name map by finding UTF-16LE "U*FsmState" ptrs in 0x8a00000..0x9e00000!
# Wait: earlier we saw that at vtable +0x308 (offset +0x20 after OnEnter at +0x2e8) is a ptr to the UTF-16LE UClass name!
# Let's map EVERY code pointer in 0x8c00000..0x9e00000 that has a UTF-16LE 'U' string nearby (+0x10..+0x30)!
vtable_fn_to_class = {}
for off in range(0x8c00000, 0x9e00000, 8):
    ptr = struct.unpack_from("<Q", data, off)[0]
    if 0x7a30000 <= ptr < 0x8050000:
        # check if UTF-16LE starting with 'U'
        c0 = struct.unpack_from("<H", data, ptr)[0]
        if c0 == ord('U'):
            s = read_utf16(ptr, 80)
            if s.endswith("FsmState") or "Dialog" in s or "Error" in s or "Login" in s:
                # look backwards -0x40..0 for code pointers in 0x4000000..0x5800000
                for back in range(-0x40, 0, 8):
                    fn = struct.unpack_from("<Q", data, off + back)[0]
                    if 0x4000000 <= fn < 0x5800000:
                        vtable_fn_to_class[fn] = (s, back, off)

print(f"Mapped {len(vtable_fn_to_class)} vtable methods to FsmState/Dialog classes")

def find_enclosing_class(va):
    # find nearest preceding pacibsp (0xd503237f)
    cur = va & ~3
    for _ in range(500):
        w = struct.unpack_from("<I", data, cur)[0]
        if w == 0xd503237f:
            if cur in vtable_fn_to_class:
                return (cur, vtable_fn_to_class[cur])
            # also check if cur is called by a vtable fn
            return (cur, None)
        cur -= 4
    return (0, None)

# 1. Inspect the 7 callers of 0x052fb7e0!
print("\n=== All 7 callers of 0x052fb7e0 (CreateDialog) ===")
for c in [0x052db340, 0x052e19e0, 0x052fa0a0, 0x05312684, 0x0531f604, 0x05342340, 0x0538af94]:
    fn, info = find_enclosing_class(c)
    # Also find any mov w?, #imm (button arrays) near fn..c
    movs = []
    for insn in md.disasm(data[fn:c], fn):
        if insn.mnemonic == "mov" and "#0x" in insn.op_str:
            movs.append(f"{insn.op_str}")
    print(f"  caller 0x{c:08x} in fn 0x{fn:08x} class={info}  movs={movs[:8]}")

# 2. Search for mov w*, #0x804 or #0x408 or #0x204 or #0x402 or #0xd04 or #0x802 in 0x4500000..0x5700000!
# MOVZ Wd, #imm16: (w & 0xffe00000) == 0x52800000, imm16 = (w >> 5) & 0xffff
print("\n=== Searching 0x4500000..0x5700000 for 2-byte button pair constants (0x0804, 0x0408, 0x0204, 0x0802, 0x0402, 0x0d04, 0x040d) ===")
interesting = {0x0804, 0x0408, 0x0204, 0x0402, 0x0802, 0x0208, 0x0d04, 0x040d, 0x0801, 0x0108, 0x0401, 0x0104}
for off in range(0x4500000, 0x5700000, 4):
    w = struct.unpack_from("<I", data, off)[0]
    if (w & 0xffe00000) == 0x52800000:
        imm = (w >> 5) & 0xffff
        if imm in interesting:
            # verify next 6 insns contain strh!
            has_strh = False
            for j in range(1, 8):
                w2 = struct.unpack_from("<I", data, off + j*4)[0]
                if (w2 & 0xffc00000) == 0x79000000: # STRH unsigned imm
                    has_strh = True
                    break
            if has_strh:
                fn, info = find_enclosing_class(off)
                print(f"  0x{off:08x}: mov w{w&31}, #0x{imm:04x}  in fn 0x{fn:08x} class={info}")

# 3. Also check ALL callers of 0x046a2da0 in 0x4600000..0x5500000 that are inside a mapped FsmState!
print("\n=== Mapped FsmState callers of 0x046a2da0 ===")
for off in range(0x4600000, 0x5500000, 4):
    w = struct.unpack_from("<I", data, off)[0]
    if (w >> 26) == 0x25:
        imm = w & 0x03ffffff
        if imm & 0x02000000: imm -= 0x04000000
        if off + (imm << 2) == 0x046a2da0:
            fn, info = find_enclosing_class(off)
            if info:
                print(f"  0x{off:08x} in fn 0x{fn:08x} class={info}")
