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

def dis(va, count=55, title=""):
    print(f"\n=== {title} @ 0x{va:08x} ({count} insns) ===")
    for insn in md.disasm(data[va:va + count*4], va):
        print(f"0x{insn.address:08x}: {insn.mnemonic:8s} {insn.op_str}")

# Fast BL/B scanner in 0x4000000..0x5800000 (where all Ignition/hotwheels3 UI & FSM code lives!)
targets = {
    0x052fb7e0: "CreateDialog_52fb7e0 (used by URetryLoginFsmState)",
    0x046a2da0: "CreateDialog_46a2da0 (used by ShowErrorDialog & UCheckConnectionStatus)",
    0x042307a4: "PushDialog_42307a4",
    0x04256224: "CreateDialog_4256224 (branch in URetryLoginFsmState)",
}
hits = {t: [] for t in targets}
for off in range(0x4000000, 0x5800000, 4):
    w = struct.unpack_from("<I", data, off)[0]
    op = w >> 26
    if op in (0x25, 0x05):
        imm = w & 0x03ffffff
        if imm & 0x02000000: imm -= 0x04000000
        dest = off + (imm << 2)
        if dest in hits:
            hits[dest].append((off, "BL" if op == 0x25 else "B"))

for t, name in targets.items():
    print(f"\n=== Callers of 0x{t:08x} ({name}): {len(hits[t])} ===")
    for c, kind in hits[t]:
        print(f"  0x{c:08x} ({kind})")

# Disassemble UDialogToTransitionFsmState (0x052bf940..0x052bfce0) and its properties (0x094e55d8..0x094e5638)
print("\n=== Properties of UDialogToTransitionFsmState (0x094e55d8..0x094e5638) ===")
for addr in range(0x094e55d8, 0x094e5638, 8):
    p = struct.unpack_from("<Q", data, addr)[0]
    if 0x8000000 <= p < len(data):
        pname_va = struct.unpack_from("<Q", data, p)[0]
        print(f"  0x{p:08x}: '{read_cstr(pname_va, 80)}'")

# Also check UMpErrorFsmState vtable & methods!
print("\n=== UMpErrorFsmState (0x092eb378) properties (0x092eb320..0x092eb338) ===")
for addr in range(0x092eb320, 0x092eb338, 8):
    p = struct.unpack_from("<Q", data, addr)[0]
    if 0x8000000 <= p < len(data):
        pname_va = struct.unpack_from("<Q", data, p)[0]
        print(f"  0x{p:08x}: '{read_cstr(pname_va, 80)}'")

# Also check Ignition::URetryLoginFsmState (vtable 0x09357be8, OnEnter 0x04bd117c)
print("\n=== Disasm UDialogToTransitionFsmState::ShowDialog (0x052bf9a0..0x052bfce0) ===")
dis(0x052bf9a0, 90, "UDialogToTransitionFsmState 0x052bf9a0")
