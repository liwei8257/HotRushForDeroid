#!/usr/bin/env python3
"""
Post-processor for Swap2-Native Android Vulkan shader result files (*.r) that fixes
two UE5 Switch 2 graphics-pipeline shader ABI gaps without modifying the 0.2.7-beta APK:

  1. DMSH_VK_BF_FETCH1D (flags |= 4) on KIND_TEX_UBO bindings fetched via wrapped 1D
     coordinates (x & 0x3FFF, x >> 14). Upstream vk_android_build.py:470 only flags
     KIND_TEX, leaving all UE5 Manual Vertex Fetch tangents/UVs and graphics buffer
     tables unbound under default DM_VK_TBUF_IMG_ANY=2.
  2. Graphics OpTypeImage(f32) -> OpTypeImage(u32) + DMSH_VK_DIM_UINT (dim.type=[32,False])
     on KIND_TEX_UBO bindings fetched via OpImageFetch whose results are consumed as
     integers via OpBitcast (excluding depth/stencil .y readers like 2cc04610ad5f94ea
     where vka_tex.c:4128 id_view expects have=0). Mirrors vka_spvpatch.c:vka_spv_img_retype.

Usage:
  python patch_vk_results.py --res-dir <results_dir> --index <index.json> --spirv-val <spirv-val.exe> [--apply] [--jobs 12]
"""
import argparse, json, os, struct, subprocess, sys, tempfile, time
from concurrent.futures import ProcessPoolExecutor
from backports import zstd

# SPIR-V opcodes
OpTypeInt = 21
OpTypeFloat = 22
OpTypeVector = 23
OpTypeImage = 25
OpTypeSampledImage = 27
OpTypeArray = 28
OpTypeRuntimeArray = 29
OpTypeStruct = 30
OpTypePointer = 32
OpConstant = 43
OpFunction = 54
OpVariable = 59
OpLoad = 61
OpStore = 62
OpAccessChain = 65
OpInBoundsAccessChain = 66
OpDecorate = 71
OpVectorShuffle = 79
OpCompositeConstruct = 80
OpCompositeExtract = 81
OpCopyObject = 83
OpSampledImage = 86
OpImageFetch = 95
OpImageRead = 98
OpImageWrite = 99
OpImage = 100
OpImageQueryLod = 105
OpBitcast = 124
OpShiftRightLogical = 194
OpShiftRightArithmetic = 195
OpBitwiseAnd = 199
OpImageSparseFetch = 313
OpImageSparseRead = 320

SAMPLE_OPS = {87, 88, 89, 90, 96, 97}
DREF_OPS = {89, 90, 93, 94, 97, 307, 308, 311, 312, 315}
NO_RES_OPS = {62, 99, 246, 247, 248, 249, 250, 251, 252, 253, 254, 255}
FLOAT_USE_OPS = {
    12, 109, 110, 115, 127, 129, 131, 133, 136, 142, 145, 148, 156, 157,
    180, 181, 182, 183, 184, 185, 186, 187, 188, 189, 190, 191, 207, 208, 209,
}

# Exact img_op() from vka_spvpatch.c:593
def img_op(op):
    if op in (87, 88, 91, 92, 96): return 1, True
    if op in (305, 306, 309, 310, 314): return 2, True
    if op in DREF_OPS: return 3, True
    if op == OpImageQueryLod: return 4, True
    if op in (OpImageFetch, OpImageRead): return 1, False
    if op in (OpImageSparseFetch, OpImageSparseRead): return 2, False
    if op in (101, 102, 103, 104, 106, 107): return 4, False
    return 0, False

def maybe_id(op, nlen, k):
    if op == 12: return k != 4
    if op == OpCompositeExtract: return k <= 3
    if op in (82, OpVectorShuffle): return k <= 4
    if op == 251: return k <= 2 or (k >= 4 and k % 2 == 0)
    mask_at = 0
    if op in (87, 88, 91, 92, 95, 98, 305, 306, 309, 310, 313, 320): mask_at = 5
    elif op in (89, 90, 93, 94, 96, 97, 307, 308, 311, 312, 314, 315): mask_at = 6
    elif op == 99: mask_at = 4
    return not (mask_at and k == mask_at and nlen > mask_at)

def analyze_spv(buf, want_bindings, include_uint):
    ws = struct.unpack(f"<{len(buf)//4}I", buf[:len(buf)//4*4])
    if len(ws) < 5 or ws[0] != 0x07230203:
        return set(), set()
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
    uint_b = set()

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
        if include_uint and fetches and samples == 0:
            bc_int = 0
            direct_float = 0
            comps = set()
            visited = set()
            def trace(val_id, hops=0):
                nonlocal bc_int, direct_float
                k = (val_id, hops)
                if k in visited: return
                visited.add(k)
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
            # Exclude depth/stencil .y-only readers (e.g. 2cc04610ad5f94ea) where vka_tex.c:4128 has have=0
            if bc_int > 0 and direct_float == 0 and sorted(comps) != [1]:
                uint_b.add(b)
    return fetch1d_b, uint_b

def spv_img_retype_uint(buf, bindings):
    """Exact Python port of vka_spvpatch.c:vka_spv_img_retype for sampled uint images (set=0, cls=1, fmt=0)."""
    w = list(struct.unpack(f"<{len(buf)//4}I", buf[:len(buf)//4*4]))
    nw = len(w)
    if nw < 5 or w[0] != 0x07230203:
        raise ValueError("not SPIR-V")
    bound = w[3]
    dset = {}
    dbind = {}
    defs = {}
    tk = {} # 1=f32, 2=u32, 3=i32
    tn = {} # components 1..4
    t_u32 = 0
    t_uvec = {}
    first_fn = nw

    # Pass 1
    i = 5
    while i < nw:
        op = w[i] & 0xFFFF
        ln = w[i] >> 16
        if not ln or i + ln > nw:
            raise ValueError(f"bad insn at {i}")
        if op == OpFunction and first_fn == nw:
            first_fn = i
        if op == OpDecorate and ln >= 4:
            if w[i+2] == 34: dset[w[i+1]] = w[i+3]
            elif w[i+2] == 33: dbind[w[i+1]] = w[i+3]
        elif op == OpTypeFloat and ln >= 3 and w[i+2] == 32:
            tk[w[i+1]] = 1; tn[w[i+1]] = 1
        elif op == OpTypeInt and ln >= 4 and w[i+2] == 32:
            c = 1 if w[i+3] else 0
            tk[w[i+1]] = 2 + c; tn[w[i+1]] = 1
            if c == 0: t_u32 = w[i+1]
        elif op == OpTypeVector and ln >= 4:
            elem = w[i+2]; cnt = w[i+3]
            if elem in tk and tn.get(elem) == 1 and 2 <= cnt <= 4:
                tk[w[i+1]] = tk[elem]; tn[w[i+1]] = cnt
                if tk[elem] == 2:
                    t_uvec[cnt] = w[i+1]
        if i < first_fn:
            if 19 <= op <= 39 and ln >= 2:
                defs[w[i+1]] = i
            elif op == OpVariable and ln >= 4:
                defs[w[i+2]] = i
        i += ln
    if t_u32:
        t_uvec[1] = t_u32

    TG_PARR, TG_PIMG, TG_IMG, TG_SIMG = 1 << 8, 2 << 8, 3 << 8, 4 << 8
    tag = {}
    sels = []
    for k, b in enumerate(sorted(bindings)):
        v = 0
        for vid, di in defs.items():
            if (w[di] & 0xFFFF) == OpVariable and w[di+3] == 0 and dset.get(vid) == 0 and dbind.get(vid) == b:
                v = vid
                break
        if not v:
            raise ValueError(f"no UniformConstant var at set 0 binding {b}")
        pt = w[defs[v] + 1]
        if pt not in defs or (w[defs[pt]] & 0xFFFF) != OpTypePointer:
            raise ValueError(f"binding {b}: var type not pointer")
        t = w[defs[pt] + 3]
        arr = 0; comb = False
        if t in defs and (w[defs[t]] & 0xFFFF) in (OpTypeArray, OpTypeRuntimeArray):
            arr = t; t = w[defs[t] + 2]
        if t in defs and (w[defs[t]] & 0xFFFF) == OpTypeSampledImage:
            comb = True; t = w[defs[t] + 2]
        if t not in defs or (w[defs[t]] & 0xFFFF) != OpTypeImage or (w[defs[t]] >> 16) < 9:
            raise ValueError(f"binding {b}: not OpTypeImage")
        ti = defs[t]
        if tk.get(w[ti+2]) != 1 or tn.get(w[ti+2]) != 1 or w[ti+7] != 1 or w[ti+8] != 0:
            raise ValueError(f"binding {b}: not float sampled image format Unknown")
        sels.append({
            "b": b, "var": v, "img": t, "arr": arr, "comb": comb,
            "nimg": 0, "nsimg": 0, "elem": 0, "narr": 0, "pvar": 0, "pelem": 0,
            "mk_img": False, "mk_simg": False,
        })
        tag[v] = (k + 1) | (TG_PARR if arr else TG_PIMG)

    # Pass 1b: trace function bodies
    need_n = set([1])
    sp_structs = [] # (orig_struct_ty, new_id)
    i = first_fn
    while i < nw:
        op = w[i] & 0xFFFF
        ln = w[i] >> 16
        if op in (OpAccessChain, OpInBoundsAccessChain) and ln >= 4 and w[i+3] in tag:
            if (tag[w[i+3]] & ~0xFF) != TG_PARR or ln != 5:
                raise ValueError("bad access chain on retyped image")
            tag[w[i+2]] = (tag[w[i+3]] & 0xFF) | TG_PIMG
        elif op == OpLoad and ln >= 4 and w[i+3] in tag:
            if (tag[w[i+3]] & ~0xFF) != TG_PIMG:
                raise ValueError("load of whole retyped image array")
            sel = sels[(tag[w[i+3]] & 0xFF) - 1]
            tag[w[i+2]] = (tag[w[i+3]] & 0xFF) | (TG_SIMG if sel["comb"] else TG_IMG)
        elif op == OpCopyObject and ln == 4 and w[i+3] in tag:
            tag[w[i+2]] = tag[w[i+3]]
        elif op == OpSampledImage and ln == 5 and w[i+3] in tag:
            if (tag[w[i+3]] & ~0xFF) != TG_IMG or w[i+4] in tag:
                raise ValueError("bad OpSampledImage on retyped image")
            tag[w[i+2]] = (tag[w[i+3]] & 0xFF) | TG_SIMG
        elif op == OpImage and ln == 4 and w[i+3] in tag:
            if (tag[w[i+3]] & ~0xFF) != TG_SIMG:
                raise ValueError("bad OpImage on retyped image")
            tag[w[i+2]] = (tag[w[i+3]] & 0xFF) | TG_IMG
        else:
            kind, simg = img_op(op) if (ln >= 4 and w[i+3] in tag) else (0, False)
            if kind:
                if (tag[w[i+3]] & ~0xFF) != (TG_SIMG if simg else TG_IMG):
                    raise ValueError(f"op {op} wrong image kind")
                if kind == 3:
                    raise ValueError(f"Dref op {op} on retyped image")
                if kind == 1:
                    rt = w[i+1]
                    if tk.get(rt) != 1:
                        raise ValueError(f"op {op} result not float")
                    need_n.add(tn[rt])
                elif kind == 2:
                    rt = w[i+1]
                    si = defs.get(rt)
                    if si is None or (w[si] & 0xFFFF) != OpTypeStruct or (w[si] >> 16) != 4 or tk.get(w[si+3]) != 1:
                        raise ValueError(f"bad sparse result struct {rt}")
                    need_n.add(tn[w[si+3]])
                    if not any(x[0] == rt for x in sp_structs):
                        sp_structs.append([rt, 0])
                for k_op in range(4, ln):
                    if maybe_id(op, ln, k_op) and w[i+k_op] in tag:
                        raise ValueError(f"op {op} extra tagged operand")
            else:
                for k_op in range(1, ln):
                    if maybe_id(op, ln, k_op) and w[i+k_op] in tag:
                        raise ValueError(f"unhandled op {op} uses retyped image")
        i += ln

    # Allocate new IDs
    nb = bound
    mk_u32 = 0
    if not t_u32:
        t_u32 = t_uvec[1] = mk_u32 = nb; nb += 1
    mk_vec = {}
    for cnt in sorted(need_n):
        if cnt >= 2 and cnt not in t_uvec:
            t_uvec[cnt] = mk_vec[cnt] = nb; nb += 1

    for idx_s, s in enumerate(sels):
        ti = defs[s["img"]]
        tl = w[ti] >> 16
        # Check earlier sels
        for prev in sels[:idx_s]:
            if prev["img"] == s["img"]:
                s["nimg"] = prev["nimg"]; break
        # Check existing OpTypeImage in module
        if not s["nimg"] and not mk_u32:
            j = 5
            while j < first_fn:
                jop = w[j] & 0xFFFF; jln = w[j] >> 16
                if jop == OpTypeImage and jln == tl and w[j+2] == t_u32 and w[j+8] == 0 and w[j+3:j+8] == w[ti+3:ti+8] and (tl <= 9 or w[j+9:j+tl] == w[ti+9:ti+tl]):
                    s["nimg"] = w[j+1]; break
                j += jln
        if not s["nimg"]:
            s["nimg"] = nb; nb += 1; s["mk_img"] = True
        # SampledImage type
        for prev in sels[:idx_s]:
            if prev["nimg"] == s["nimg"]:
                s["nsimg"] = prev["nsimg"]; break
        if not s["nsimg"] and s["nimg"] < bound:
            j = 5
            while j < first_fn:
                jop = w[j] & 0xFFFF; jln = w[j] >> 16
                if jop == OpTypeSampledImage and jln == 3 and w[j+2] == s["nimg"]:
                    s["nsimg"] = w[j+1]; break
                j += jln
        if not s["nsimg"]:
            s["nsimg"] = nb; nb += 1; s["mk_simg"] = True
        s["elem"] = s["nsimg"] if s["comb"] else s["nimg"]
        if s["arr"]:
            s["narr"] = nb; nb += 1
            s["pelem"] = nb; nb += 1
        s["pvar"] = nb; nb += 1

    for sp in sp_structs:
        sp[1] = nb; nb += 1

    retyped_vars = {s["var"] for s in sels}

    # Pass 2: emit rewritten SPIR-V
    out = w[:5]
    i = 5
    while i < nw:
        op = w[i] & 0xFFFF
        ln = w[i] >> 16
        if i == first_fn:
            if mk_u32:
                out.extend([4 << 16 | OpTypeInt, mk_u32, 32, 0])
            for cnt, vid in sorted(mk_vec.items()):
                out.extend([4 << 16 | OpTypeVector, vid, t_u32, cnt])
            for s in sels:
                if s["mk_img"]:
                    ti = defs[s["img"]]; tl = w[ti] >> 16
                    ins = list(w[ti:ti+tl])
                    ins[1] = s["nimg"]; ins[2] = t_u32; ins[8] = 0
                    out.extend(ins)
                if s["mk_simg"]:
                    out.extend([3 << 16 | OpTypeSampledImage, s["nsimg"], s["nimg"]])
                if s["arr"]:
                    ta = defs[s["arr"]]; tal = w[ta] >> 16
                    ins = list(w[ta:ta+tal])
                    ins[1] = s["narr"]; ins[2] = s["elem"]
                    out.extend(ins)
                    out.extend([4 << 16 | OpTypePointer, s["pvar"], 0, s["narr"]])
                    out.extend([4 << 16 | OpTypePointer, s["pelem"], 0, s["elem"]])
                else:
                    out.extend([4 << 16 | OpTypePointer, s["pvar"], 0, s["elem"]])
            for orig_st, nid in sp_structs:
                si = defs[orig_st]
                out.extend([4 << 16 | OpTypeStruct, nid, w[si+2], t_uvec[tn[w[si+3]]]])
            for s in sels:
                out.extend([4 << 16 | OpVariable, s["pvar"], s["var"], 0])

        if i < first_fn:
            if op == OpVariable and ln >= 4 and w[i+2] in retyped_vars:
                i += ln; continue
            out.extend(w[i:i+ln])
            i += ln; continue

        ins = list(w[i:i+ln])
        kind, _ = img_op(op) if (ln >= 5 and ins[3] in tag) else (0, False)
        if op in (OpAccessChain, OpInBoundsAccessChain) and ln == 5 and ins[3] in tag:
            ins[1] = sels[(tag[ins[3]] & 0xFF) - 1]["pelem"]
            out.extend(ins)
        elif op == OpLoad and ln >= 4 and ins[3] in tag:
            ins[1] = sels[(tag[ins[3]] & 0xFF) - 1]["elem"]
            out.extend(ins)
        elif op == OpCopyObject and ln == 4 and ins[3] in tag:
            g = tag[ins[3]] & ~0xFF
            s = sels[(tag[ins[3]] & 0xFF) - 1]
            ins[1] = s["nimg"] if g == TG_IMG else s["nsimg"] if g == TG_SIMG else (s["pvar"] if (g == TG_PARR or not s["arr"]) else s["pelem"])
            out.extend(ins)
        elif op in (OpSampledImage, OpImage) and ln >= 4 and ins[3] in tag:
            s = sels[(tag[ins[3]] & 0xFF) - 1]
            ins[1] = s["nsimg"] if op == OpSampledImage else s["nimg"]
            out.extend(ins)
        elif kind == 1:
            orig_ty, orig_res = ins[1], ins[2]
            tmp = nb; nb += 1
            ins[1] = t_uvec[tn[orig_ty]]
            ins[2] = tmp
            out.extend(ins)
            out.extend([4 << 16 | OpBitcast, orig_ty, orig_res, tmp])
        elif kind == 2:
            orig_ty, orig_res = ins[1], ins[2]
            si = defs[orig_ty]
            nid = next(x[1] for x in sp_structs if x[0] == orig_ty)
            tmp, code, itx, ftx = nb, nb+1, nb+2, nb+3; nb += 4
            ins[1] = nid; ins[2] = tmp
            out.extend(ins)
            out.extend([
                5 << 16 | OpCompositeExtract, w[si+2], code, tmp, 0,
                5 << 16 | OpCompositeExtract, t_uvec[tn[w[si+3]]], itx, tmp, 1,
                4 << 16 | OpBitcast, w[si+3], ftx, itx,
                5 << 16 | OpCompositeConstruct, orig_ty, orig_res, code, ftx,
            ])
        else:
            out.extend(ins)
        i += ln

    out[3] = nb
    return struct.pack(f"<{len(out)}I", *out)

def process_chunk(args_tuple):
    items, res_dir, spirv_val, apply_changes = args_tuple
    f1d_cnt = 0
    uint_cnt = 0
    both_cnt = 0
    val_ok = 0
    val_fail = []
    retype_err = []
    changed_keys = []
    tmpdir = tempfile.mkdtemp(prefix="spvval_")
    try:
        for key, stage, tex_ubo_bindings in items:
            p = os.path.join(res_dir, key + ".r")
            d = open(p, "rb").read()
            if d[:8] != b"DMVKRES1":
                continue
            jlen = struct.unpack_from("<I", d, 8)[0]
            h = json.loads(d[12:12+jlen].decode())
            mods = h.get("modules") or []
            if not mods:
                continue
            # Extract all module raw SPIR-V blobs
            off = 12 + jlen
            raw_mods = []
            for m in mods:
                variant, size, slen, codec = m
                blob = d[off:off+slen]
                off += slen
                spv = zstd.decompress(blob) if codec == 1 else blob
                raw_mods.append([variant, spv, blob, codec])
            # Analyze variant 0
            f1d_b, uint_b = analyze_spv(raw_mods[0][1], set(tex_ubo_bindings.keys()), include_uint=(stage != "cs"))
            f1d_new = sorted(b for b in f1d_b if not (tex_ubo_bindings[b] & 4))
            uint_new = sorted(uint_b)
            if not f1d_new and not uint_new:
                continue

            new_raw_mods = raw_mods
            if uint_new:
                retyped = []
                ok_retype = True
                for variant, spv, blob, codec in raw_mods:
                    try:
                        nspv = spv_img_retype_uint(spv, uint_new)
                    except Exception as ex:
                        retype_err.append((key, variant, str(ex)))
                        ok_retype = False
                        break
                    # Validate with spirv-val --target-env vulkan1.3
                    if spirv_val:
                        tf = os.path.join(tmpdir, f"{key}_v{variant}.spv")
                        with open(tf, "wb") as f:
                            f.write(nspv)
                        r = subprocess.run([spirv_val, "--target-env", "vulkan1.3", tf], capture_output=True, text=True)
                        os.remove(tf)
                        if r.returncode != 0:
                            val_fail.append((key, variant, (r.stderr or r.stdout).strip()[:300]))
                            ok_retype = False
                            break
                        val_ok += 1
                    c = zstd.compress(nspv, level=3)
                    if len(c) < len(nspv):
                        retyped.append([variant, nspv, c, 1])
                    else:
                        retyped.append([variant, nspv, nspv, 0])
                if not ok_retype:
                    uint_new = []
                else:
                    new_raw_mods = retyped

            if not f1d_new and not uint_new:
                continue

            if f1d_new: f1d_cnt += 1
            if uint_new: uint_cnt += 1
            if f1d_new and uint_new: both_cnt += 1
            changed_keys.append((key, stage, f1d_new, uint_new))

            if apply_changes:
                # Update reflection bindings
                for b in h["refl"]["bindings"]:
                    bid = b["binding"]
                    if bid in f1d_new:
                        b["flags"] = (b.get("flags") or 0) | 4
                    if bid in uint_new:
                        if b.get("dim") is not None:
                            b["dim"]["type"] = [32, False]
                h["modules"] = [[var, len(spv), len(blob), codec] for var, spv, blob, codec in new_raw_mods]
                j = json.dumps(h, separators=(",", ":")).encode()
                tmp = p + ".tmp"
                with open(tmp, "wb") as f:
                    f.write(b"DMVKRES1" + struct.pack("<I", len(j)) + j)
                    for _, _, blob, _ in new_raw_mods:
                        f.write(blob)
                os.replace(tmp, p)
    finally:
        try: os.rmdir(tmpdir)
        except OSError: pass
    return f1d_cnt, uint_cnt, both_cnt, val_ok, val_fail, retype_err, changed_keys

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--res-dir", required=True)
    ap.add_argument("--index", required=True)
    ap.add_argument("--spirv-val", default="")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--jobs", type=int, default=12)
    ap.add_argument("--out-report", default="")
    args = ap.parse_args()

    t0 = time.time()
    idx = json.load(open(args.index, "r", encoding="utf-8"))
    items = []
    for k, e in idx["shaders"].items():
        if not isinstance(e, dict): continue
        tu = {}
        for b in e.get("bindings") or ():
            if b.get("kind") == "tex_ubo":
                dim = b.get("dim") or {}
                if dim.get("type") is None and not dim.get("depth"):
                    tu[b["binding"]] = b.get("flags", 0)
        if tu:
            items.append((k, e.get("stage", ""), tu))

    print(f"Loaded {len(items)} candidate shaders from {args.index} (apply={args.apply}, jobs={args.jobs})", flush=True)
    N = max(1, args.jobs)
    chunks = [(items[i::N], args.res_dir, args.spirv_val, args.apply) for i in range(N)]

    tot_f1d = tot_uint = tot_both = tot_val = 0
    all_val_fail = []
    all_rt_err = []
    all_changed = []
    with ProcessPoolExecutor(max_workers=N) as ex:
        for f1d_c, uint_c, both_c, v_ok, v_fail, rt_err, chg in ex.map(process_chunk, chunks):
            tot_f1d += f1d_c
            tot_uint += uint_c
            tot_both += both_c
            tot_val += v_ok
            all_val_fail.extend(v_fail)
            all_rt_err.extend(rt_err)
            all_changed.extend(chg)

    print(f"Done in {time.time()-t0:.1f}s: changed_shaders={len(all_changed)} (f1d={tot_f1d}, uint_gfx={tot_uint}, both={tot_both})", flush=True)
    print(f"spirv-val vulkan1.3: {tot_val} PASS, {len(all_val_fail)} FAIL; retype_errors={len(all_rt_err)}", flush=True)
    for x in all_val_fail[:10]:
        print("  VAL_FAIL:", x, flush=True)
    for x in all_rt_err[:10]:
        print("  RETYPE_ERR:", x, flush=True)

    known = {"016a3350bb52b81a", "84fa5f2e55033f3b", "4dd87ffbbbd7bc24", "60ac2962f0c345b0", "2cc04610ad5f94ea", "4088316610fc8b84", "c7aeed38343db76d"}
    print("=== KNOWN KEYS ===", flush=True)
    for k, st, f1d, ub in all_changed:
        if k in known:
            print(f"  {k} ({st}): f1d={f1d}, uint={ub}", flush=True)

    if args.out_report:
        with open(args.out_report, "w", encoding="utf-8") as f:
            json.dump({
                "apply": args.apply,
                "changed_shaders": len(all_changed),
                "f1d": tot_f1d,
                "uint_gfx": tot_uint,
                "both": tot_both,
                "spirv_val_pass": tot_val,
                "spirv_val_fail": all_val_fail,
                "retype_err": all_rt_err,
            }, f, indent=2)

    if all_val_fail or all_rt_err:
        sys.exit(2)

if __name__ == "__main__":
    main()
