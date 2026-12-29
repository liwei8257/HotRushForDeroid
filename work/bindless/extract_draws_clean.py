import os, re, json

PROBE = r"d:\playground\swap2-hotwheels\work\device\boot8b_probe.log"
PACK_LIB = r"d:\playground\swap2-hotwheels\work\pack\shaders\lib\v-56169c5a249b"

print("PACK_LIB contents:", os.listdir(PACK_LIB)[:30])

with open(PROBE, "r", encoding="utf-8", errors="replace") as f:
    lines = f.readlines()

# Group lines by `[dm] [vk] draw N:` header (lines with `vs ` or `fs `)
blocks = {}
cur_d = None
cur_lines = []
seen_draws = set()
for l in lines:
    m = re.match(r'^\[dm\] \[vk\] draw (\d+): (vs |cs )', l)
    if m:
        if cur_d is not None and cur_d not in blocks:
            blocks[cur_d] = cur_lines
        cur_d = int(m.group(1))
        cur_lines = [l]
        if len(blocks) >= 250:
            break
    elif cur_d is not None:
        if re.match(r'^\[dm\] \[vk\] draw \d+:', l):
            cur_lines.append(l)
        else:
            if cur_d not in blocks:
                blocks[cur_d] = cur_lines
            cur_d = None
if cur_d is not None and cur_d not in blocks:
    blocks[cur_d] = cur_lines

print(f"Parsed {len(blocks)} distinct draws in frame.")

targets = [19, 20, 138, 139, 140, 144, 148, 156]
# Also find any draw with 2cc04610ad5f94ea
for d, bl in sorted(blocks.items()):
    if "2cc04610ad5f94ea" in "".join(bl) and d not in targets:
        targets.append(d)
targets = sorted(set(targets))
print("Target draws:", targets)

out_path = r"d:\playground\swap2-hotwheels\work\bindless\target_draws_clean.txt"
with open(out_path, "w", encoding="utf-8") as out:
    for d in targets:
        out.write(f"\n================ DRAW {d} ================\n")
        for l in blocks.get(d, []):
            out.write(l)
print("Wrote", out_path)
