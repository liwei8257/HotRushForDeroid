import json, re

PROBE = r"d:\playground\swap2-hotwheels\work\device\boot8b_probe.log"
SCAN = r"d:\playground\swap2-hotwheels\work\bindless\scan_uint_fetch1d_v2.json"

# NVN integer formats from vka_tex.c:50-78
UINT_FMTS = {0x03,0x08,0x0b,0x0f,0x14,0x17,0x23,0x27,0x2c,0x2f,0x3e,0x51,0x53,0x55,0x57,0x59,0x5b,0x61,0x63,0x65,0x67,0x6b,0x6f,0x74,0x77}
SINT_FMTS = {0x04,0x09,0x0c,0x10,0x15,0x18,0x24,0x28,0x2d,0x30,0x52,0x54,0x56,0x58,0x5a,0x5c,0x62,0x64,0x66,0x68,0x6a,0x6c,0x70,0x75,0x78}
DS_FMTS = {0x31,0x32,0x33,0x34,0x35,0x36}

sc = json.load(open(SCAN))
f1d_map = {e["key"]: set(e["bindings"]) for e in sc["f1d"]}
ub_map = {}
for e in sc["ub_gfx"]:
    # exclude comps == [1]
    bs = {int(b) for b, info in e["bindings"].items() if info["comps"] != [1]}
    if bs:
        ub_map[e["key"]] = bs

# Parse first 250 draws from probe log
lines = open(PROBE, encoding="utf-8", errors="replace").readlines()
cur_vs = cur_fs = None
seen_draws = set()
obs = {} # (shader, binding) -> set of (target, format, dim)

for l in lines:
    m = re.match(r'^\[dm\] \[vk\] draw (\d+): vs ([0-9a-f]{16}) fs ([0-9a-f]{16})', l)
    if m:
        d = int(m.group(1))
        if d in seen_draws:
            cur_vs = cur_fs = None
            if len(seen_draws) >= 220: break
            continue
        seen_draws.add(d)
        cur_vs, cur_fs = m.group(2), m.group(3)
        continue
    if cur_vs is None: continue
    m2 = re.match(r'^\[dm\] \[vk\] draw \d+:\s+stage (\d+) binding (\d+) texture ID \d+ sampler ID -?\d+ dim 0x([0-9a-f]+): serial \d+ target (\d+) format 0x([0-9a-f]+)', l)
    if m2:
        st, b, dim, tgt, fmt = int(m2.group(1)), int(m2.group(2)), int(m2.group(3), 16), int(m2.group(4)), int(m2.group(5), 16)
        sh = cur_vs if st == 0 else cur_fs if st == 1 else None
        if sh:
            obs.setdefault((sh, b), set()).add((tgt, fmt, dim))

print(f"Observed {len(obs)} distinct (shader, binding) pairs across {len(seen_draws)} draws.")

print("\n=== CHECK 1: ALL OUR FLAGGED UINT BINDINGS SEEN IN LIVE GARAGE ===")
ok_u = bad_u = 0
for (sh, b), vals in sorted(obs.items()):
    if b in ub_map.get(sh, ()):
        for tgt, fmt, dim in sorted(vals):
            cls = "UINT" if fmt in UINT_FMTS else "SINT" if fmt in SINT_FMTS else "DS" if fmt in DS_FMTS else "FLOAT"
            tag = "OK" if cls == "UINT" else "MISMATCH!!"
            if cls == "UINT": ok_u += 1
            else: bad_u += 1
            print(f"  [{tag}] {sh} b={b}: tgt={tgt} fmt=0x{fmt:x} ({cls}) dim=0x{dim:x}")
print(f"UINT check: {ok_u} OK, {bad_u} MISMATCH")

print("\n=== CHECK 2: ANY RUNTIME UINT/SINT NON-BUFFER BINDING WE MISSED? ===")
for (sh, b), vals in sorted(obs.items()):
    for tgt, fmt, dim in sorted(vals):
        if (fmt in UINT_FMTS or fmt in SINT_FMTS) and not (dim & 0xc0):
            in_ub = b in ub_map.get(sh, ())
            in_f1d = b in f1d_map.get(sh, ())
            if not in_ub:
                cls = "UINT" if fmt in UINT_FMTS else "SINT"
                print(f"  [MISSED? f1d={in_f1d}] {sh} b={b}: tgt={tgt} fmt=0x{fmt:x} ({cls}) dim=0x{dim:x}")

print("\n=== CHECK 3: ALL OUR FLAGGED FETCH1D BINDINGS SEEN IN LIVE GARAGE ===")
ok_f = bad_f = 0
for (sh, b), vals in sorted(obs.items()):
    if b in f1d_map.get(sh, ()):
        for tgt, fmt, dim in sorted(vals):
            tag = "OK" if tgt == 10 else "MISMATCH!!"
            if tgt == 10: ok_f += 1
            else: bad_f += 1
            if tgt != 10:
                print(f"  [{tag}] {sh} b={b}: tgt={tgt} fmt=0x{fmt:x} dim=0x{dim:x}")
print(f"FETCH1D check: {ok_f} target=10 OK, {bad_f} MISMATCH")

print("\n=== CHECK 4: ANY RUNTIME target=10 BINDING WE MISSED? ===")
for (sh, b), vals in sorted(obs.items()):
    for tgt, fmt, dim in sorted(vals):
        if tgt == 10 and b not in f1d_map.get(sh, ()):
            print(f"  [MISSED target=10] {sh} b={b}: fmt=0x{fmt:x} dim=0x{dim:x}")
