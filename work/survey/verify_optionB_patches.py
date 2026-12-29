import struct
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

BIN_PATH = r"d:\playground\swap2-hotwheels\work\pack\android-pack\main.patched.bin"
with open(BIN_PATH, "rb") as f:
    data = f.read()

md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
md.detail = False

def dis(va, count=30, title=""):
    print(f"\n=== {title} @ 0x{va:08x} ===")
    for insn in md.disasm(data[va:va + count*4], va):
        print(f"0x{insn.address:08x}: {insn.bytes.hex():8s}  {insn.mnemonic:8s} {insn.op_str}")

# 1. Inspect ALL non-base vtable slots around 0x0975a820 (URetryLoginFsmState::OnEnter)
print("=== URetryLoginFsmState vtable around 0x0975a820 (base 0x0975a538) ===")
for off in range(0x2c0, 0x330, 8):
    va = 0x0975a538 + off
    ptr = struct.unpack_from("<Q", data, va)[0]
    print(f"  +0x{off:03x} (0x{va:08x}): 0x{ptr:016x}")

# Disassemble any custom methods of URetryLoginFsmState (around 0x0531f240)
# Notice earlier at 0x0975a840: -0x20 = 0x0531f240 (OnEnter), -0x18 = 0xd50 (OnExit = empty ret!)
dis(0x00000d50, 4, "0x00000d50 (empty ret)")
dis(0x0405c86c, 20, "0x0405c86c (UFsmState::Transition)")
dis(0x04bcf26c, 12, "0x04bcf26c (UMpProfileInitializationFsmState::ShowErrorDialog bShowErrors check)")
dis(0x04bcd168, 25, "0x04bcd168 (UMpProfileInitializationFsmState State 11)")
dis(0x0531f240, 16, "0x0531f240 (URetryLoginFsmState::OnEnter prologue)")

# 2. Check UCheckConnectionStatusFsmState callback lambda at 0x098b1400
print("\n=== UCheckConnectionStatusFsmState callback vtable 0x098b1400 ===")
for i in range(8):
    ptr = struct.unpack_from("<Q", data, 0x098b1400 + i*8)[0]
    print(f"  [+{i*8:02x}]: 0x{ptr:016x}")
invoke = struct.unpack_from("<Q", data, 0x098b1400 + 0x30)[0]
if 0x1000 < invoke < 0x7a00000:
    dis(invoke, 30, "UCheckConnectionStatusFsmState callback")

# 3. Verify instruction encodings for our proposed patches!
# Patch 1 @ 0x04bcf274: orig = ldrb w8, [x19, #0x49] -> mov w8, wzr (0x52800008 or 0x2a1f03e8)
# Patch 2 @ 0x0531f240:
#   0x0531f240: ldur x1, [x0, #0x64]
#   0x0531f244: mov  w2, wzr
#   0x0531f248: mov  w3, wzr
#   0x0531f24c: b    #0x405c86c  (delta = 0x0405c86c - 0x0531f24c = -0x012c29e0 -> imm26 = -0x4b0a78)
delta = 0x0405c86c - 0x0531f24c
imm26 = (delta >> 2) & 0x03ffffff
b_word = 0x14000000 | imm26
patch2_words = [
    0xf8464001,  # ldur x1, [x0, #0x64]
    0x2a1f03e2,  # mov w2, wzr
    0x2a1f03e3,  # mov w3, wzr
    b_word,      # b #0x0405c86c
]
patch2_bytes = b"".join(struct.pack("<I", w) for w in patch2_words)
print("\n=== Verify Patch 1 encoding @ 0x04bcf274 ===")
p1_bytes = struct.pack("<I", 0x52800008)
for insn in md.disasm(p1_bytes, 0x04bcf274):
    print(f"  0x{insn.address:08x}: {insn.bytes.hex():8s} (u32=0x{struct.unpack('<I', insn.bytes)[0]:08x})  {insn.mnemonic} {insn.op_str}")
print(f"  orig @ 0x04bcf274 = 0x{struct.unpack_from('<I', data, 0x04bcf274)[0]:08x}")

print("\n=== Verify Patch 2 encoding @ 0x0531f240 ===")
for i, insn in enumerate(md.disasm(patch2_bytes, 0x0531f240)):
    orig = struct.unpack_from("<I", data, insn.address)[0]
    new = struct.unpack("<I", insn.bytes)[0]
    print(f"  0x{insn.address:08x}: orig=0x{orig:08x} -> new=0x{new:08x} ({insn.bytes.hex()})  {insn.mnemonic} {insn.op_str}")

# Check if 0x0531f240..0x0531f24c has any branch targets inside it (e.g. loop back)
print("\n=== Verify no branches target 0x0531f244..0x0531f24c inside 0x0531f240..0x0531f794 ===")
hits = 0
for insn in md.disasm(data[0x0531f240:0x0531f794], 0x0531f240):
    if any(t in insn.op_str for t in ("0x531f244", "0x531f248", "0x531f24c")):
        print("  HIT:", insn)
        hits += 1
print(f"  Internal branch hits to +4..+c: {hits}")
