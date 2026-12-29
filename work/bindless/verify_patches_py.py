#!/usr/bin/env python3
"""Verify work\\profile\\0400DBB02626E000\\patches.py:
1) LF-only, py_compile, SHA-256
2) Zero overlap across all CUTS entries, exact old-bytes match on stock main NSO
3) Apply all CUTS in memory, verify ue_malloc.find() still matches cleanly, and verify game.py loads profile cleanly!
"""
import hashlib, importlib.util, os, py_compile, sys
from pathlib import Path

REPO = Path(r"d:\playground\swap2-hotwheels\Swap2-Native")
PROFILE_ROOT = Path(r"d:\playground\swap2-hotwheels\work\profile")
PATCHES_PY = PROFILE_ROOT / "0400DBB02626E000" / "patches.py"
NUP_PATH = r"C:\Users\new\Desktop\playground\hot\HOT WHEELS INFINITE RUSH [0400DBB02626E000](v1.0.9)(10 DLC).nup"

raw = PATCHES_PY.read_bytes()
assert b"\r" not in raw, "CRLF detected in patches.py!"
py_compile.compile(str(PATCHES_PY), doraise=True)
sha256 = hashlib.sha256(raw).hexdigest()
print(f"patches.py: {len(raw)} B, LF-only OK, py_compile OK, sha256={sha256}")

# Load patches.py
spec = importlib.util.spec_from_file_location("patches", PATCHES_PY)
pmod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pmod)
bid = "e23ebab4466a4e0105140f2196f75e67"
cuts = pmod.CUTS[bid]
print(f"CUTS[{bid}]: {len(cuts)} entries, BINDING: {len(pmod.BINDING)} entries")

# Overlap check
ranges = []
for off, old_hex, new_hex, desc in cuts:
    old_b = bytes.fromhex(old_hex)
    new_b = bytes.fromhex(new_hex)
    assert len(old_b) == len(new_b), f"length mismatch at {off:#x}"
    ranges.append((off, off + len(old_b), desc))
ranges.sort()
for i in range(len(ranges) - 1):
    a0, a1, ad = ranges[i]
    b0, b1, bd = ranges[i+1]
    assert a1 <= b0, f"OVERLAP: [{a0:#x}..{a1:#x}) vs [{b0:#x}..{b1:#x})"
print(f"Zero overlap verified across all {len(ranges)} ranges!")
for a0, a1, ad in ranges:
    if 0xac000 <= a0 < 0xad000:
        print(f"  FMallocBinned3 region: [{a0:#x}..{a1:#x}) ({a1-a0} B) - {ad[:70]}")

# Check old bytes against stock main + apply + run ue_malloc.find()
os.environ["DM_GAMES_DIR"] = str(PROFILE_ROOT)
sys.path.insert(0, str(REPO / "dm/tools"))
sys.path.insert(0, str(REPO / "dm/games"))
import nup, nso, game, ue_malloc

n = nup.open_nup(NUP_PATH)
ex = {k: v for k, v in n.children(n.node("base/exefs"))}
mod = nso.load(n.read(ex["main"]), "main")
assert mod.build_id.hex().startswith(bid) or mod.build_id == bid, f"build_id={mod.build_id!r}"
buf = bytearray(mod.image)

for off, old_hex, new_hex, desc in cuts:
    old_b = bytes.fromhex(old_hex)
    new_b = bytes.fromhex(new_hex)
    actual = bytes(buf[off:off+len(old_b)])
    assert actual == old_b, f"old-bytes mismatch at {off:#x}: expected {old_hex[:32]}, got {actual.hex()[:32]}"
    buf[off:off+len(new_b)] = new_b
print("All 20 old-bytes checks PASSED and applied cleanly to main NSO!")

# Verify game.py loads profile and cuts cleanly
prof = game.load("0400DBB02626E000")
# Verify game.py + ue_malloc.find()
print(f"game.load('0400DBB02626E000'): OK (title={prof.get('name')})")
# Verify ue_malloc.find() on patched main image
um = ue_malloc.find(buf, mod.segments[0][0] + mod.segments[0][1], mod.segments[1][0], mod.segments[2][0])
print(f"ue_malloc.find() on patched main: {um}")
assert um is not None, "ue_malloc.find() failed on patched main!"
print("ALL PRE-CHECKS PASSED 100%!")
