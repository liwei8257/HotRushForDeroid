import py_compile, importlib.util, hashlib
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

PATCHES_PATH = r"d:\playground\swap2-hotwheels\work\profile\0400DBB02626E000\patches.py"
MAIN_BIN = r"d:\playground\swap2-hotwheels\work\pack\android-pack\main.patched.bin"

# 1. py_compile
py_compile.compile(PATCHES_PATH, doraise=True)
print("py_compile: PASS")

# 2. LF-only check
raw = open(PATCHES_PATH, "rb").read()
cr_count = raw.count(b"\r")
print(f"LF-only check: CR count = {cr_count}, bytes = {len(raw)}, sha256 = {hashlib.sha256(raw).hexdigest()[:16]}")
assert cr_count == 0, "CRLF detected!"

# 3. Load CUTS and check overlaps + hex lengths
spec = importlib.util.spec_from_file_location("patches", PATCHES_PATH)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

cuts = mod.CUTS["e23ebab4466a4e0105140f2196f75e67"]
print(f"Total cuts: {len(cuts)}, BINDING entries: {len(mod.BINDING)}")

ranges = []
for idx, (va, old_hex, new_hex, desc) in enumerate(cuts):
    old_b = bytes.fromhex(old_hex)
    new_b = bytes.fromhex(new_hex)
    assert len(old_b) == len(new_b) and len(old_b) > 0, f"Length mismatch at cut {idx}"
    assert va % 4 == 0 and len(old_b) % 4 == 0, f"Alignment error at cut {idx}"
    ranges.append((va, va + len(old_b), idx, desc))

ranges.sort()
for i in range(len(ranges) - 1):
    assert ranges[i][1] <= ranges[i+1][0], f"Overlap between {ranges[i]} and {ranges[i+1]}"
print("Zero-overlap & alignment check: PASS")

# 4. Verify Cut #5 old bytes against current main.patched.bin and disassemble new bytes
with open(MAIN_BIN, "rb") as f:
    main_data = f.read()

md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
for va, old_hex, new_hex, desc in cuts[-2:]:
    old_b = bytes.fromhex(old_hex)
    new_b = bytes.fromhex(new_hex)
    actual = main_data[va:va + len(old_b)]
    assert actual == old_b, f"Old bytes mismatch at 0x{va:08x}: expected {old_hex}, got {actual.hex()}"
    print(f"\nCut @ 0x{va:08x} ({len(old_b)} B): old-bytes MATCH PASS")
    print("  OLD:")
    for insn in md.disasm(old_b, va):
        print(f"    0x{insn.address:08x}: {insn.bytes.hex():8s}  {insn.mnemonic} {insn.op_str}")
    print("  NEW:")
    for insn in md.disasm(new_b, va):
        print(f"    0x{insn.address:08x}: {insn.bytes.hex():8s}  {insn.mnemonic} {insn.op_str}")
