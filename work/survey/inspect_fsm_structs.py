import struct
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

BIN_PATH = r"d:\playground\swap2-hotwheels\work\pack\android-pack\main.patched.bin"
with open(BIN_PATH, "rb") as f:
    data = f.read()

md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
md.detail = False

def dis(va, count=45):
    print(f"  --- DISASM 0x{va:08x} ({count} insns) ---")
    for insn in md.disasm(data[va:va + count*4], va):
        print(f"  0x{insn.address:08x}: {insn.mnemonic:8s} {insn.op_str}")

def read_cstr(va, max_len=80):
    if not (0 <= va < len(data)): return ""
    end = data.find(b"\x00", va, va + max_len)
    if end == -1: end = va + max_len
    return data[va:end].decode("ascii", errors="replace")

# Each Data ptr found earlier is inside a Z_Construct / FClassParams or similar struct.
# Let's inspect what's around each data ptr, and find the class constructor / vtable!
ptrs = {
    "UDialogToTransitionFsmState": 0x94e5980,
    "UMpErrorFsmState": 0x92eb428,
    "UMpCheckLoginFsmState": 0x92ea5a0,
    "UCheckConnectionStatusFsmState": 0x94770d0,
    "UEnableOnlineOperationsFsmState": 0x9509dc0,
    "UMpProfileLoadedFsmState": 0x92f42f8,
    "URetryLoginFsmState": 0x975a840,
    "UCheckMileNetAllowedFsmState": 0x9478308,
    "UMpProfileInitializationFsmState": 0x92f3f58,
}

# For UMpProfileInitializationFsmState we already know vtable=0x93578d0, Tick=0x4bccf54.
# Let's see how 0x92f3f58 relates to its vtable/ctor!
for name, p in ptrs.items():
    print(f"\n=== {name} (data_ptr=0x{p:08x}) ===")
    for off in range(-0x20, 0x40, 8):
        val = struct.unpack_from("<Q", data, p + off)[0]
        print(f"  {off:+04x}: 0x{val:016x}")
    # Look for a code pointer in the struct (e.g. InternalConstructor at -0x10 or +0x8 or similar)
    # Also find xrefs to p itself or nearby struct base
    for delta in [0, -8, -0x10, -0x18, -0x20]:
        target = p + delta
        b = struct.pack("<Q", target)
        hits = []
        idx = 0x8500000
        while True:
            idx = data.find(b, idx, 0xa400000)
            if idx == -1: break
            hits.append(hex(idx))
            idx += 8
        if hits:
            print(f"  ptr to 0x{target:08x} (delta {delta:+x}): {hits}")

# Also inspect 0x4bd00b4 (WithEditor & NullSubsystem) and State 5 / 0x153 references in 0x4bcc000..0x4bd1000
print("\n=== Disasm 0x4bd00b4 ===")
dis(0x4bd00b4, 25)

print("\n=== Instructions referencing #0x153 or #0x130 in 0x4bcc000..0x4bd1000 ===")
for insn in md.disasm(data[0x4bcc000:0x4bd1000], 0x4bcc000):
    if "#0x153" in insn.op_str or "#0x130" in insn.op_str:
        print(f"  0x{insn.address:08x}: {insn.mnemonic:8s} {insn.op_str}")
