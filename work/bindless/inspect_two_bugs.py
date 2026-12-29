import json, os, re, shutil, subprocess

PACK_INDEX = r"d:\playground\swap2-hotwheels\work\pack\shaders\lib\v-56169c5a249b\index.json"
PACK_LIB = r"d:\playground\swap2-hotwheels\work\pack\shaders\lib\v-56169c5a249b"
PROBE_LOG = r"d:\playground\swap2-hotwheels\work\device\boot8b_probe.log"
APP_LOG = r"d:\playground\swap2-hotwheels\work\device\app_logs\0400DBB02626E000-20261229-111757.log"

KEYS = [
    "016a3350bb52b81a", # draw 19 VS
    "84fa5f2e55033f3b", # draw 19/20 FS (rainbow skybox)
    "de12608ccd728a8f", # draw 138/139/140/144/148 VS (deferred lighting)
    "4dd87ffbbbd7bc24", # draw 138/139/140/148 FS (deferred lighting)
    "60ac2962f0c345b0", # draw 144 FS (deferred lighting)
    "2cc04610ad5f94ea", # pass 43 FS (writes serial 9613 R8UI)
    "c7aeed38343db76d", # draw 156 FS (SRC1 dual-source blend)
]

with open(PACK_INDEX, "r", encoding="utf-8") as f:
    idx = json.load(f)

print("index.json top keys:", list(idx.keys()))
shaders = idx.get("entries", idx.get("shaders", idx))
if isinstance(shaders, list):
    by_key = {e.get("key") or e.get("hash"): e for e in shaders if isinstance(e, dict)}
else:
    by_key = shaders

print("Total entries:", len(by_key))
for k in KEYS:
    e = by_key.get(k)
    print(f"\n=== KEY {k} ===")
    print(json.dumps(e, indent=2) if e else "NOT FOUND")

print("\n=== PROBE LOG: DRAWS 19, 20, 138, 139, 140, 144, 148, 156 & 2cc04610ad5f94ea ===")
with open(PROBE_LOG, "r", encoding="utf-8", errors="replace") as f:
    lines = f.readlines()

# Find draw header pattern
hdr_re = re.compile(r'draw (\d+)\b')
draw_blocks = []
cur_num = None
cur_lines = []
for i, l in enumerate(lines):
    m = re.search(r'\[vk\]\s+draw\s+(\d+)\b', l)
    if m:
        if cur_num is not None:
            draw_blocks.append((cur_num, cur_lines))
        cur_num = int(m.group(1))
        cur_lines = [l]
    elif cur_num is not None:
        if '[vk]' in l and not l.startswith('[dm] [vk]   ') and 'draw ' not in l and '  ' not in l[:15]:
            # still append up to 120 lines per draw
            pass
        if len(cur_lines) < 200:
            cur_lines.append(l)
if cur_num is not None:
    draw_blocks.append((cur_num, cur_lines))

print(f"Found {len(draw_blocks)} draw blocks. First 15 lines of probe log:")
for l in lines[:15]:
    print("  ", l.rstrip())

target_draws = {19, 20, 138, 139, 140, 144, 148, 156}
for num, blines in draw_blocks:
    joined = "".join(blines)
    if num in target_draws or "2cc04610ad5f94ea" in joined:
        print(f"\n--- DRAW {num} ({len(blines)} lines) ---")
        for l in blines[:120]:
            print(l.rstrip())

print("\n=== APP LOG: 9817 / 9613 / gob / DeviceBuilder / swizzle / bc_decode / flags ===")
with open(APP_LOG, "r", encoding="utf-8", errors="replace") as f:
    for lineno, line in enumerate(f, 1):
        if any(tok in line for tok in ["9817", "9613", "gob_order", "gob ", "bc_decode", "BC_DECODE", "DeviceBuilder", "0x4e", "0x4d", "dualSrc", "packaged", "deswizzle", "tbuf"]):
            print(f"L{lineno}: {line.rstrip()}")
