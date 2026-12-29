import os, re, struct, json

DUMP = r"d:\playground\swap2-hotwheels\work\bindless\two_bugs_dump.txt"
PROBE = r"d:\playground\swap2-hotwheels\work\device\boot8b_probe.log"
PACK_LIB = r"d:\playground\swap2-hotwheels\work\pack\shaders\lib\v-56169c5a249b"

with open(PROBE, "r", encoding="utf-8", errors="replace") as f:
    lines = f.readlines()

print(f"Probe total lines: {len(lines)}")
for i, l in enumerate(lines[:30]):
    print(f"L{i+1}: {l.rstrip()}")

# Find exact draw header format
hdrs = [(i, l.rstrip()) for i, l in enumerate(lines) if "draw " in l.lower() and ("vs=" in l or "fs=" in l or "indexed" in l or "non-indexed" in l or "arrays" in l or "indirect" in l)]
print(f"\nMatched {len(hdrs)} draw headers; first 5:")
for i, l in hdrs[:5]:
    print(f"  L{i+1}: {l}")

# Extract exact blocks for draws 19, 20, 138, 139, 140, 144, 148, 156 and any draw with 2cc04610ad5f94ea
# Let's check what lines start a draw block
draw_idx = []
for i, l in enumerate(lines):
    if re.search(r'\[vk\]\s+draw\s+\d+[:\s]', l):
        m = re.search(r'\[vk\]\s+draw\s+(\d+)', l)
        draw_idx.append((i, int(m.group(1))))

print(f"\n[vk] draw N count: {len(draw_idx)}")
out = []
targets = {19, 20, 138, 139, 140, 144, 148, 156}
for idx_pos, (start, dnum) in enumerate(draw_idx):
    end = draw_idx[idx_pos+1][0] if idx_pos + 1 < len(draw_idx) else len(lines)
    blk = "".join(lines[start:end])
    if dnum in targets or "2cc04610ad5f94ea" in blk or "84fa5f2e55033f3b" in blk or "4dd87ffbbbd7bc24" in blk or "60ac2962f0c345b0" in blk:
        out.append(f"\n================ DRAW {dnum} (L{start+1}..L{end}, {end-start} lines) ================\n")
        out.append(blk)

with open(r"d:\playground\swap2-hotwheels\work\bindless\target_draws.txt", "w", encoding="utf-8") as f:
    f.writelines(out)
print(f"Wrote target_draws.txt ({sum(len(x) for x in out)} chars)")

# Also check files in PACK_LIB for our 7 keys
KEYS = [
    "016a3350bb52b81a",
    "84fa5f2e55033f3b",
    "de12608ccd728a8f",
    "4dd87ffbbbd7bc24",
    "60ac2962f0c345b0",
    "2cc04610ad5f94ea",
    "c7aeed38343db76d",
]
print("\n=== PACK_LIB FILES FOR 7 KEYS ===")
for k in KEYS:
    d = os.path.join(PACK_LIB, k[:2])
    if os.path.isdir(d):
        matches = [fn for fn in os.listdir(d) if fn.startswith(k)]
        print(f"  {k}: {matches}")
    else:
        matches = [fn for fn in os.listdir(PACK_LIB) if fn.startswith(k)]
        print(f"  {k} (root): {matches}")
