import py_compile, importlib.util, hashlib
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

PATCHES_PATH = r"d:\playground\swap2-hotwheels\work\profile\0400DBB02626E000\patches.py"
MAIN_BIN = r"d:\playground\swap2-hotwheels\work\pack\android-pack\main.patched.bin"

py_compile.compile(PATCHES_PATH, doraise=True)
print("py_compile: PASS")

raw = open(PATCHES_PATH, "rb").read()
assert raw.count(b"\r") == 0, "CRLF detected!"
print(f"LF-only: PASS, bytes={len(raw)}, sha256={hashlib.sha256(raw).hexdigest()}")

spec = importlib.util.spec_from_file_location("patches", PATCHES_PATH)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

cuts = mod.CUTS["e23ebab4466a4e0105140f2196f75e67"]
print(f"Total cuts: {len(cuts)}, BINDING entries: {len(mod.BINDING)}")

ranges = []
for idx, (va, old_hex, new_hex, desc) in enumerate(cuts):
    old_b = bytes.fromhex(old_hex)
    new_b = bytes.fromhex(new_hex)
    assert len(old_b) == len(new_b) and len(old_b) > 0
    assert va % 4 == 0 and len(old_b) % 4 == 0
    ranges.append((va, va + len(old_b), idx, desc))

ranges.sort()
for i in range(len(ranges) - 1):
    assert ranges[i][1] <= ranges[i+1][0], f"Overlap: {ranges[i]} vs {ranges[i+1]}"
print("Zero-overlap & alignment: PASS")

with open(MAIN_BIN, "rb") as f:
    main_data = f.read()

md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
va, old_hex, new_hex, desc = cuts[-1]
old_b, new_b = bytes.fromhex(old_hex), bytes.fromhex(new_hex)
assert main_data[va:va + len(old_b)] == old_b, "Old bytes mismatch at 0x4bb34b4!"
print(f"\nCut #5B @ 0x{va:08x} ({len(old_b)} B): old-bytes MATCH PASS")
for insn in md.disasm(new_b, va):
    print(f"  0x{insn.address:08x}: {insn.bytes.hex():8s}  {insn.mnemonic:8s} {insn.op_str}")
