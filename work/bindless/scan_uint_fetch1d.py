import os, sys, json, struct, time
from concurrent.futures import ProcessPoolExecutor
from backports import zstd

PACK_DIR = r"d:\playground\swap2-hotwheels\work\pack\shaders\lib\v-56169c5a249b"
RES_DIR = os.path.join(PACK_DIR, "results")
IDX_PATH = os.path.join(PACK_DIR, "index.json")

OpTypeInt = 21
OpTypeFloat = 22
OpTypeVector = 23
OpTypeImage = 25
OpTypeSampledImage = 27
OpTypePointer = 32
OpConstant = 43
OpVariable = 59
OpLoad = 61
OpStore = 62
OpDecorate = 71
OpVectorShuffle = 79
OpCompositeConstruct = 80
OpCompositeExtract = 81
OpCopyObject = 83
OpImageFetch = 95
OpImage = 100
OpBitcast = 124
OpShiftRightLogical = 194
OpShiftRightArithmetic = 195
OpBitwiseAnd = 199
SAMPLE_OPS = {87, 88, 89, 90, 96, 97}
NO_RES_OPS = {62, 99, 246, 247, 248, 249, 250, 251, 252, 253, 254, 255}
# Direct float ops (if a fetched value is used directly in any of these, it's a FLOAT texture!)
FLOAT_USE_OPS = {12, 109, 110, 115, 127, 129, 131, 133, 136, 142, 145, 148, 156, 157, 180, 181, 182, 183, 184, 185, 186, 187, 188, 189, 190, 191, 207, 208, 209}

def analyze_spv(buf, want_bindings):
    ws = struct.unpack(f"<{len(buf)//4}I", buf[:len(buf)//4*4])
    if len(ws) < 5 or ws[0] != 0x07230203:
        return set(), {}
    binding_of = {}
    int_types = set()
    float_types = set()
    vec_elem = {}
    img_sample_ty = {}
    simg_img_ty = {}
    ptr_pointee = {}
    const_val = {}
    uc_vars = {}
    fn_vars = set()
    defs = {}
    uses = {}

    i = 5
    n = len(ws)
    while i < n:
        w = ws[i]
        wc = w >> 16
        op = w & 0xFFFF
        if wc == 0 or i + wc > n: break
        if op == OpDecorate and wc >= 4 and ws[i+2] == 33:
            binding_of[ws[i+1]] = ws[i+3]
        elif op == OpTypeInt and wc >= 4:
            int_types.add(ws[i+1])
        elif op == OpTypeFloat and wc >= 3:
            float_types.add(ws[i+1])
        elif op == OpTypeVector and wc >= 4:
            vec_elem[ws[i+1]] = ws[i+2]
        elif op == OpTypeImage and wc >= 4:
            img_sample_ty[ws[i+1]] = ws[i+2]
        elif op == OpTypeSampledImage and wc >= 3:
            simg_img_ty[ws[i+1]] = ws[i+2]
        elif op == OpTypePointer and wc >= 4:
            ptr_pointee[ws[i+1]] = ws[i+3]
        elif op == OpConstant and wc >= 4:
            if ws[i+1] in int_types:
                const_val[ws[i+2]] = ws[i+3]
        elif op == OpVariable and wc >= 4:
            if ws[i+3] == 0: uc_vars[ws[i+2]] = ws[i+1]
            elif ws[i+3] == 7: fn_vars.add(ws[i+2])
        elif op == OpStore and wc >= 3:
            ptr, obj = ws[i+1], ws[i+2]
            uses.setdefault(obj, []).append((62, ptr, 0, (ptr, obj)))
        elif op >= 57 and op not in (71, 72):
            if op not in NO_RES_OPS and wc >= 3:
                ty, res = ws[i+1], ws[i+2]
                ops = ws[i+3:i+wc]
                defs[res] = (op, ty, ops)
                for a in ops:
                    uses.setdefault(a, []).append((op, res, ty, ops))
            else:
                ops = ws[i+1:i+wc]
                for a in ops:
                    uses.setdefault(a, []).append((op, 0, 0, ops))
        i += wc

    def unwrap_bc(nid):
        d = defs.get(nid)
        while d and d[0] == OpBitcast:
            nid = d[2][0]
            d = defs.get(nid)
        return d

    fetch1d_b = set()
    uint_b = {}

    for vid, pty in uc_vars.items():
        b = binding_of.get(vid)
        if b not in want_bindings: continue
        simg = ptr_pointee.get(pty)
        ity = simg_img_ty.get(simg) if simg in simg_img_ty else simg
        if ity not in img_sample_ty: continue
        if img_sample_ty[ity] not in float_types: continue

        fetches = []
        samples = 0
        is_f1d = False
        for uop, ures, _, _ in uses.get(vid, ()):
            if uop != OpLoad: continue
            for u2op, u2res, _, _ in uses.get(ures, ()):
                if u2op in SAMPLE_OPS:
                    samples += 1
                elif u2op == OpImage:
                    for u3op, u3res, _, u3ops in uses.get(u2res, ()):
                        if u3op == OpImageFetch:
                            fetches.append(u3res)
                            cd = defs.get(u3ops[1])
                            if cd and cd[0] == OpCompositeConstruct and len(cd[2]) == 2:
                                dx = unwrap_bc(cd[2][0])
                                dy = unwrap_bc(cd[2][1])
                                if dx and dx[0] == OpBitwiseAnd and any(const_val.get(a) == 16383 for a in dx[2]):
                                    if dy and dy[0] in (OpShiftRightLogical, OpShiftRightArithmetic) and len(dy[2]) == 2 and const_val.get(dy[2][1]) == 14:
                                        is_f1d = True
        if is_f1d:
            fetch1d_b.add(b)
        if fetches and samples == 0 and not is_f1d:
            bc_int = 0
            direct_float = 0
            comps = set()
            visited = set()
            # Follow direct uses + at most 1 local var hop (Ryujinx SSA-to-var phi for conditional OpImageFetch like %405 in 4dd87ffbbbd7bc24)
            def trace(val_id, hops=0):
                nonlocal bc_int, direct_float
                key = (val_id, hops)
                if key in visited: return
                visited.add(key)
                for uop, ures, uty, uops in uses.get(val_id, ()):
                    if uop == OpBitcast:
                        et = vec_elem.get(uty, uty)
                        if et in int_types: bc_int += 1
                    elif uop == OpCompositeExtract:
                        if len(uops) >= 2: comps.add(uops[1])
                        trace(ures, hops)
                    elif uop == OpVectorShuffle:
                        for c in uops[2:]: comps.add(c)
                        trace(ures, hops)
                    elif uop == OpCopyObject:
                        trace(ures, hops)
                    elif uop == OpStore:
                        ptr = ures
                        if ptr in fn_vars and hops < 1:
                            for l_op, l_res, _, _ in uses.get(ptr, ()):
                                if l_op == OpLoad:
                                    trace(l_res, hops + 1)
                    elif uop in FLOAT_USE_OPS:
                        direct_float += 1
            for fid in fetches:
                trace(fid, 0)
            if bc_int > 0 and direct_float == 0:
                uint_b[b] = {"fetches": len(fetches), "bc_int": bc_int, "comps": sorted(comps)}
    return fetch1d_b, uint_b

def scan_chunk(items):
    out = []
    for key, stage, src, tex_ubo in items:
        p = os.path.join(RES_DIR, key + ".r")
        d = open(p, "rb").read()
        jlen = struct.unpack_from("<I", d, 8)[0]
        h = json.loads(d[12:12+jlen].decode())
        mods = h.get("modules") or []
        if not mods: continue
        m0_len = mods[0][2]
        m0_codec = mods[0][3]
        raw = d[12+jlen:12+jlen+m0_len]
        spv = zstd.decompress(raw) if m0_codec == 1 else raw
        f1d, ub = analyze_spv(spv, set(tex_ubo.keys()))
        f1d_ubo = sorted(b for b in f1d if not (tex_ubo[b][0] & 4))
        if f1d_ubo or ub:
            out.append((key, stage, src, f1d_ubo, ub, {b: tex_ubo[b] for b in set(f1d_ubo) | set(ub)}))
    return out

if __name__ == "__main__":
    t0 = time.time()
    idx = json.load(open(IDX_PATH, "r", encoding="utf-8"))
    shaders = idx["shaders"]
    items = []
    for k, e in shaders.items():
        if not isinstance(e, dict): continue
        tu = {}
        for b in e.get("bindings") or ():
            if b.get("kind") == "tex_ubo":
                dim = b.get("dim") or {}
                if dim.get("type") is None and not dim.get("depth"):
                    tu[b["binding"]] = (b.get("flags", 0), b.get("off", 0), b.get("soff"), b.get("name", ""))
        if tu:
            items.append((k, e.get("stage", ""), e.get("source", ""), tu))

    N = 12
    chunks = [items[i::N] for i in range(N)]
    results = []
    with ProcessPoolExecutor(max_workers=N) as ex:
        for part in ex.map(scan_chunk, chunks):
            results.extend(part)
    print(f"Scanned {len(items)} shaders in {time.time()-t0:.1f}s, hits={len(results)}", flush=True)

    f1d_by_stage = {}
    ub_by_stage = {}
    ub_gfx = []
    f1d_all = []
    for key, stage, src, f1d_ubo, ub_ubo, bmeta in results:
        if f1d_ubo:
            f1d_by_stage[stage] = f1d_by_stage.get(stage, 0) + 1
            f1d_all.append((key, stage, src, f1d_ubo))
        if ub_ubo:
            ub_by_stage[stage] = ub_by_stage.get(stage, 0) + 1
            if stage != "cs":
                ub_gfx.append((key, stage, src, ub_ubo, bmeta))

    print("FETCH1D unflagged tex_ubo shaders by stage:", f1d_by_stage, "total:", len(f1d_all), flush=True)
    print("UINT-only fetch tex_ubo shaders by stage:", ub_by_stage, "graphics total:", len(ub_gfx), flush=True)

    comp_hist = {}
    for key, stage, src, ub_ubo, bmeta in ub_gfx:
        for b, info in ub_ubo.items():
            ck = (stage, tuple(info["comps"]))
            comp_hist[ck] = comp_hist.get(ck, 0) + 1
    print("Graphics UINT-only (stage, comps) histogram:", comp_hist, flush=True)

    known = {"016a3350bb52b81a", "84fa5f2e55033f3b", "4dd87ffbbbd7bc24", "60ac2962f0c345b0", "2cc04610ad5f94ea", "4088316610fc8b84", "c7aeed38343db76d"}
    print("\n=== KNOWN KEYS ===", flush=True)
    for key, stage, src, f1d_ubo, ub_ubo, bmeta in results:
        if key in known:
            print(f"  {key} ({stage}, {src}): f1d={f1d_ubo}, uint={ub_ubo}", flush=True)

    # Check ALL graphics bindings with comps == [1] (stencil readers!)
    print("\n=== ALL GRAPHICS UINT WITH comps==[1] (EXCLUDED AS STENCIL READERS) ===", flush=True)
    c1 = 0
    for key, stage, src, ub_ubo, bmeta in ub_gfx:
        for b, info in ub_ubo.items():
            if info["comps"] == [1]:
                print(f"  {key} ({stage}, {src}) b={b} off={bmeta[b][1]} name={bmeta[b][3]} info={info}", flush=True)
                c1 += 1
    print(f"Total comps==[1]: {c1}", flush=True)

    # Also check ALL active Garage shaders from boot8b_probe.log to verify ZERO false positives!
    outp = r"d:\playground\swap2-hotwheels\work\bindless\scan_uint_fetch1d_v2.json"
    with open(outp, "w", encoding="utf-8") as f:
        json.dump({
            "f1d_by_stage": f1d_by_stage,
            "ub_by_stage": ub_by_stage,
            "f1d": [{"key": k, "stage": st, "src": src, "bindings": bl} for k, st, src, bl in f1d_all],
            "ub_gfx": [{"key": k, "stage": st, "src": src, "bindings": {str(b): info for b, info in ub.items()}, "meta": {str(b): bm[b] for b in ub}} for k, st, src, ub, bm in ub_gfx],
        }, f, indent=1)
    print("Saved", outp, flush=True)
