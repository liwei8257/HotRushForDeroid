import json, re, struct, os, sys
from backports import zstd
sys.path.insert(0, r"d:\playground\swap2-hotwheels\work\bindless")
import patch_vk_results as pvr

PROBE = r"d:\playground\swap2-hotwheels\work\device\boot8b_probe.log"
RES = r"d:\playground\swap2-hotwheels\work\pack\shaders\lib\v-56169c5a249b\results"
UINT_FMTS = {0x03,0x08,0x0b,0x0f,0x14,0x17,0x23,0x27,0x2c,0x2f,0x3e,0x51,0x53,0x55,0x57,0x59,0x5b,0x61,0x63,0x65,0x67,0x6b,0x6f,0x74,0x77}
SINT_FMTS = {0x04,0x09,0x0c,0x10,0x15,0x18,0x24,0x28,0x2d,0x30,0x52,0x54,0x56,0x58,0x5a,0x5c,0x62,0x64,0x66,0x68,0x6a,0x6c,0x70,0x75,0x78}

lines = open(PROBE, encoding="utf-8", errors="replace").readlines()
cur_vs = cur_fs = None; seen = set(); obs = {}
for l in lines:
    m = re.match(r"^\[dm\] \[vk\] draw (\d+): vs ([0-9a-f]{16}) fs ([0-9a-f]{16})", l)
    if m:
        d = int(m.group(1))
        if d in seen: cur_vs = cur_fs = None; continue
        seen.add(d); cur_vs, cur_fs = m.group(2), m.group(3); continue
    if not cur_vs: continue
    m2 = re.match(r"^\[dm\] \[vk\] draw \d+:\s+stage (\d+) binding (\d+) texture ID \d+ sampler ID -?\d+ dim 0x([0-9a-f]+): serial \d+ target (\d+) format 0x([0-9a-f]+)", l)
    if m2:
        st, b, dim, tgt, fmt = int(m2.group(1)), int(m2.group(2)), int(m2.group(3),16), int(m2.group(4)), int(m2.group(5),16)
        sh = cur_vs if st==0 else cur_fs if st==1 else None
        if sh: obs.setdefault(sh, {})[b] = (tgt, fmt, dim)

ok = bad = 0
for sh, bmap in sorted(obs.items()):
    p = os.path.join(RES, sh + ".r")
    d = open(p,"rb").read(); jl = struct.unpack_from("<I",d,8)[0]
    h = json.loads(d[12:12+jl].decode()); m0 = h["modules"][0]
    spv = zstd.decompress(d[12+jl:12+jl+m0[2]]) if m0[3]==1 else d[12+jl:12+jl+m0[2]]
    tu = {b["binding"] for b in h["refl"]["bindings"] if b.get("kind")=="tex_ubo" and (b.get("dim") or {}).get("type") is None and not (b.get("dim") or {}).get("depth")}
    f1d, ub = pvr.analyze_spv(spv, tu, include_uint=True)
    stg = h["stage"]
    for b in sorted(ub):
        if b in bmap:
            tgt, fmt, dim = bmap[b]
            is_u = fmt in UINT_FMTS
            is_s = fmt in SINT_FMTS
            tag = "OK" if is_u else ("SINT!" if is_s else "NON-UINT!!")
            if is_u: ok += 1
            else: bad += 1
            print(f"  [{tag}] {sh} ({stg}) b={b} f1d={b in f1d}: tgt={tgt} fmt=0x{fmt:x} dim=0x{dim:x}")
print(f"TOTAL live Garage uint bindings checked: {ok} OK, {bad} NON-UINT")
