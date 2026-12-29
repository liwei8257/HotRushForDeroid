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

print("String at 0x082a85b9:", repr(read_cstr(0x082a85b9)))

# Disassemble 0x0531f240..0x0531fa00 and annotate any ADRP+ADD string refs!
print("\n=== FULL DISASM of URetryLoginFsmState (0x0531f240..0x0531fa00) ===")
adrp_regs = {}
for insn in md.disasm(data[0x0531f240:0x0531fa00], 0x0531f240):
    note = ""
    if insn.mnemonic == "adrp":
        parts = insn.op_str.split(",")
        reg = parts[0].strip()
        val = int(parts[1].strip().lstrip("#"), 16)
        adrp_regs[reg] = val
    elif insn.mnemonic == "add" and "#" in insn.op_str:
        parts = [p.strip() for p in insn.op_str.split(",")]
        if len(parts) == 3 and parts[1] in adrp_regs:
            try:
                imm = int(parts[2].lstrip("#"), 0)
                va = adrp_regs[parts[1]] + imm
                if 0x7a30000 <= va < 0x863a000:
                    s = read_cstr(va, 80)
                    if s and len(s) >= 2 and all(32 <= ord(c) < 127 for c in s[:10]):
                        note = f"  ; ASCII '{s}'"
            except ValueError:
                pass
    print(f"0x{insn.address:08x}: {insn.mnemonic:8s} {insn.op_str}{note}")
