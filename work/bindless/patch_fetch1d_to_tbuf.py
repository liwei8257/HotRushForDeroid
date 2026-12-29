#!/usr/bin/env python3
"""
100%-lossless post-processor for Swap2-Native Android Vulkan shader result files (*.r)
that converts VS + FS DMSH_VK_BF_FETCH1D (16384-texel row-wrapped 2D OpImageFetch)
bindings from sampled 2D images (KIND_TEX_UBO -> vka_tbuf.c 16384xH VkImage copies)
to native zero-copy uniform texel buffers (KIND_IMG_UBO + VK_DESCRIPTOR_TYPE_UNIFORM_TEXEL_BUFFER
+ OpTypeImage(... Buffer ...) -> vka_buf_view VkBufferView, 0.00 MiB VkImage VRAM).

Idempotent: only converts bindings with kind == 'tex_ubo', desc == 1, (flags & 4) != 0,
and 100% pure (x & 16383, x >> 14) OpImageFetch uses across ALL module variants.
Validates EVERY modified SPIR-V module with `spirv-val --target-env vulkan1.3`.

Usage:
  python patch_fetch1d_to_tbuf.py --res-dir <results_dir> --index <index.json> --spirv-val <spirv-val.exe> [--apply] [--jobs 12]
"""
import argparse, json, os, struct, subprocess, sys, tempfile, time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from backports import zstd

# SPIR-V opcodes
OpCapability = 17
OpTypeInt = 21
OpTypeFloat = 22
OpTypeImage = 25
OpTypeSampledImage = 27
OpTypePointer = 32
OpConstant = 43
OpFunction = 54
OpVariable = 59
OpLoad = 61
OpDecorate = 71
OpCompositeConstruct = 80
OpImageFetch = 95
OpImage = 100
OpBitcast = 124
OpShiftRightLogical = 194
OpShiftRightArithmetic = 195
OpShiftLeftLogical = 196
OpBitwiseOr = 197
OpBitwiseAnd = 199

CAP_SAMPLED_BUFFER = 25
NO_RES_OPS = {62, 99, 246, 247, 248, 249, 250, 251, 252, 253, 254, 255}


def rewrite_spv_fetch1d_to_tbuf(buf, want_bindings):
    """Rewrite all pure FETCH1D bindings in `want_bindings` from 2D sampled image to Buffer uniform texel buffer.
    Returns (new_spv_bytes, converted_bindings_set, skipped_reasons_dict).
    """
    w = list(struct.unpack(f"<{len(buf)//4}I", buf[:len(buf)//4*4]))
    nw = len(w)
    if nw < 5 or w[0] != 0x07230203:
        raise ValueError("not SPIR-V")

    bound = w[3]
    binding_of = {}
    set_of = {}
    int_types = {}       # tid -> (width, signedness)
    const_val = {}       # cid -> (tid, val)
    img_tys = {}         # tid -> (sampled_ty, dim, depth, arrayed, ms, sampled, fmt, full_words)
    simg_tys = {}        # tid -> img_ty
    ptr_tys = {}         # tid -> (sc, pointee)
    uc_vars = {}         # vid -> ptr_ty
    defs = {}            # rid -> (op, ty, ops_tuple)
    uses = {}            # id -> list of (op, rid, ops_tuple)
    has_sampled_buf_cap = False
    last_cap_end = 5
    first_fn = nw

    # Pass 1: parse module structure
    i = 5
    while i < nw:
        op = w[i] & 0xFFFF
        ln = w[i] >> 16
        if not ln or i + ln > nw:
            raise ValueError(f"bad insn at {i}")
        if op == OpFunction and first_fn == nw:
            first_fn = i
        if op == OpCapability and ln >= 2:
            if w[i+1] == CAP_SAMPLED_BUFFER:
                has_sampled_buf_cap = True
            last_cap_end = i + ln
        elif op == OpDecorate and ln >= 4:
            if w[i+2] == 33:
                binding_of[w[i+1]] = w[i+3]
            elif w[i+2] == 34:
                set_of[w[i+1]] = w[i+3]
        elif op == OpTypeInt and ln >= 4:
            int_types[w[i+1]] = (w[i+2], w[i+3])
        elif op == OpConstant and ln >= 4 and w[i+1] in int_types:
            const_val[w[i+2]] = (w[i+1], w[i+3])
        elif op == OpTypeImage and ln >= 9:
            img_tys[w[i+1]] = (w[i+2], w[i+3], w[i+4], w[i+5], w[i+6], w[i+7], w[i+8], w[i:i+ln])
        elif op == OpTypeSampledImage and ln >= 3:
            simg_tys[w[i+1]] = w[i+2]
        elif op == OpTypePointer and ln >= 4:
            ptr_tys[w[i+1]] = (w[i+2], w[i+3])
        elif op == OpVariable and ln >= 4 and w[i+3] == 0:
            uc_vars[w[i+2]] = w[i+1]
        elif i >= first_fn and op >= 57 and op not in (71, 72):
            if op not in NO_RES_OPS and ln >= 3:
                ops = tuple(w[i+3:i+ln])
                defs[w[i+2]] = (op, w[i+1], ops)
                for a in ops:
                    uses.setdefault(a, []).append((op, w[i+2], ops))
            else:
                ops = tuple(w[i+1:i+ln])
                for a in ops:
                    uses.setdefault(a, []).append((op, 0, ops))
        i += ln

    def unwrap_bc(nid):
        while nid in defs and defs[nid][0] == OpBitcast:
            nid = defs[nid][2][0]
        return nid

    # Identify convertible variables and validate 100% purity of every use
    conv_vars = {}        # vid -> {b, sampled_ty, is_simg, loads: set, opimages: dict(img_id -> load_id), fetches: dict(res_id -> info)}
    skipped = {}

    for vid, pty in uc_vars.items():
        if set_of.get(vid, 0) != 0:
            continue
        b = binding_of.get(vid)
        if b not in want_bindings:
            continue
        pt = ptr_tys.get(pty)
        if not pt or pt[0] != 0:
            skipped[b] = "not_uc_ptr"
            continue
        pointee = pt[1]
        is_simg = pointee in simg_tys
        ity = simg_tys[pointee] if is_simg else pointee
        it = img_tys.get(ity)
        if not it or it[1] != 1 or it[2] != 0 or it[3] != 0 or it[4] != 0 or it[5] != 1 or it[6] != 0:
            skipped[b] = "not_2d_sampled_unknown"
            continue

        pure = True
        reason = None
        loads = set()
        opimages = {}    # img_id -> load_id
        fetches = {}     # fetch_res_id -> (load_id, mode, ...)

        for uop, ures, uops in uses.get(vid, ()):
            if uop != OpLoad:
                pure = False; reason = f"var_use_{uop}"; break
            loads.add(ures)
            if is_simg:
                for u2op, u2res, u2ops in uses.get(ures, ()):
                    if u2op != OpImage:
                        pure = False; reason = f"simg_use_{u2op}"; break
                    opimages[u2res] = ures
                    for u3op, u3res, u3ops in uses.get(u2res, ()):
                        if u3op != OpImageFetch:
                            pure = False; reason = f"img_use_{u3op}"; break
                        # Check image operands: allow none or Lod (0x2) only
                        if len(u3ops) > 2:
                            mask = u3ops[2]
                            if mask != 0x2:
                                pure = False; reason = f"fetch_mask_{mask:#x}"; break
                        cd = defs.get(u3ops[1])
                        if not cd or cd[0] != OpCompositeConstruct or len(cd[2]) != 2:
                            pure = False; reason = "coord_not_cc"; break
                        cx, cy = cd[2][0], cd[2][1]
                        dx = defs.get(unwrap_bc(cx))
                        dy = defs.get(unwrap_bc(cy))
                        if not dx or dx[0] != OpBitwiseAnd or not dy or dy[0] not in (OpShiftRightLogical, OpShiftRightArithmetic):
                            pure = False; reason = "coord_not_and_shr"; break
                        if const_val.get(dx[2][1], (0, -1))[1] == 16383:
                            x1 = dx[2][0]
                        elif const_val.get(dx[2][0], (0, -1))[1] == 16383:
                            x1 = dx[2][1]
                        else:
                            pure = False; reason = "and_not_16383"; break
                        c14_id = dy[2][1]
                        if const_val.get(c14_id, (0, -1))[1] != 14:
                            pure = False; reason = "shr_not_14"; break
                        x2 = dy[2][0]
                        if unwrap_bc(x1) == unwrap_bc(x2):
                            fetches[u3res] = (ures, "direct", x1, None, None)
                        else:
                            # Reconstruct x = cx | (cy << 14)
                            cx_ty = defs[cx][1] if cx in defs else const_val[cx][0]
                            cy_ty = defs[cy][1] if cy in defs else const_val[cy][0]
                            if cx_ty not in int_types or cy_ty not in int_types:
                                pure = False; reason = "split_non_int"; break
                            fetches[u3res] = (ures, "reconstruct", (cx, cx_ty), (cy, cy_ty), c14_id)
                    if not pure: break
            else:
                for u3op, u3res, u3ops in uses.get(ures, ()):
                    if u3op != OpImageFetch:
                        pure = False; reason = f"img_use_{u3op}"; break
                    if len(u3ops) > 2 and u3ops[2] != 0x2:
                        pure = False; reason = f"fetch_mask_{u3ops[2]:#x}"; break
                    cd = defs.get(u3ops[1])
                    if not cd or cd[0] != OpCompositeConstruct or len(cd[2]) != 2:
                        pure = False; reason = "coord_not_cc"; break
                    cx, cy = cd[2][0], cd[2][1]
                    dx = defs.get(unwrap_bc(cx))
                    dy = defs.get(unwrap_bc(cy))
                    if not dx or dx[0] != OpBitwiseAnd or not dy or dy[0] not in (OpShiftRightLogical, OpShiftRightArithmetic):
                        pure = False; reason = "coord_not_and_shr"; break
                    if const_val.get(dx[2][1], (0, -1))[1] == 16383:
                        x1 = dx[2][0]
                    elif const_val.get(dx[2][0], (0, -1))[1] == 16383:
                        x1 = dx[2][1]
                    else:
                        pure = False; reason = "and_not_16383"; break
                    c14_id = dy[2][1]
                    if const_val.get(c14_id, (0, -1))[1] != 14:
                        pure = False; reason = "shr_not_14"; break
                    x2 = dy[2][0]
                    if unwrap_bc(x1) == unwrap_bc(x2):
                        fetches[u3res] = (ures, "direct", x1, None, None)
                    else:
                        cx_ty = defs[cx][1] if cx in defs else const_val[cx][0]
                        cy_ty = defs[cy][1] if cy in defs else const_val[cy][0]
                        if cx_ty not in int_types or cy_ty not in int_types:
                            pure = False; reason = "split_non_int"; break
                        fetches[u3res] = (ures, "reconstruct", (cx, cx_ty), (cy, cy_ty), c14_id)
            if not pure: break

        if pure and fetches:
            conv_vars[vid] = {
                "b": b,
                "sampled_ty": it[0],
                "is_simg": is_simg,
                "loads": loads,
                "opimages": opimages,
                "fetches": fetches,
            }
        else:
            skipped[b] = reason or "no_fetches"

    if not conv_vars:
        return buf, set(), skipped

    # Allocate (or reuse) Buffer OpTypeImage and OpTypePointer per sampled_ty
    nb = bound
    buf_img_ty_of = {}
    buf_ptr_ty_of = {}
    new_type_insns = []

    # Check if matching Buffer OpTypeImage already exists
    for tid, it in img_tys.items():
        if it[1] == 5 and it[2] == 0 and it[3] == 0 and it[4] == 0 and it[5] == 1 and it[6] == 0 and len(it[7]) == 9:
            buf_img_ty_of[it[0]] = tid
    for tid, (sc, pointee) in ptr_tys.items():
        if sc == 0:
            for sty, bity in buf_img_ty_of.items():
                if pointee == bity:
                    buf_ptr_ty_of[sty] = tid

    for info in conv_vars.values():
        sty = info["sampled_ty"]
        if sty not in buf_img_ty_of:
            bity = nb; nb += 1
            buf_img_ty_of[sty] = bity
            # OpTypeImage %bity %sty Buffer(5) 0 0 0 1 Unknown(0)
            new_type_insns.extend([9 << 16 | OpTypeImage, bity, sty, 5, 0, 0, 0, 1, 0])
        if sty not in buf_ptr_ty_of:
            bpty = nb; nb += 1
            buf_ptr_ty_of[sty] = bpty
            new_type_insns.extend([4 << 16 | OpTypePointer, bpty, 0, buf_img_ty_of[sty]])

    # Build fast lookup maps for pass 2
    load_to_bity = {}
    drop_opimage = set()
    fetch_map = {}
    for vid, info in conv_vars.items():
        bity = buf_img_ty_of[info["sampled_ty"]]
        for lid in info["loads"]:
            load_to_bity[lid] = bity
        drop_opimage.update(info["opimages"].keys())
        fetch_map.update(info["fetches"])

    # Pass 2: emit rewritten SPIR-V
    out = w[:5]
    i = 5
    cap_inserted = has_sampled_buf_cap
    while i < nw:
        op = w[i] & 0xFFFF
        ln = w[i] >> 16

        if not cap_inserted and i == last_cap_end:
            out.extend([2 << 16 | OpCapability, CAP_SAMPLED_BUFFER])
            cap_inserted = True

        if i == first_fn:
            # Emit new buffer image/pointer types and rewritten OpVariable declarations
            out.extend(new_type_insns)
            for vid, info in conv_vars.items():
                out.extend([4 << 16 | OpVariable, buf_ptr_ty_of[info["sampled_ty"]], vid, 0])

        if i < first_fn:
            if op == OpVariable and ln >= 4 and w[i+2] in conv_vars:
                i += ln
                continue
            out.extend(w[i:i+ln])
            i += ln
            continue

        # Function body
        if op == OpLoad and ln >= 4 and w[i+2] in load_to_bity:
            ins = list(w[i:i+ln])
            ins[1] = load_to_bity[w[i+2]]
            out.extend(ins)
        elif op == OpImage and ln >= 4 and w[i+2] in drop_opimage:
            pass  # dropped; OpImageFetch uses load_id directly
        elif op == OpImageFetch and ln >= 5 and w[i+2] in fetch_map:
            res_ty = w[i+1]
            res_id = w[i+2]
            load_id, mode, a1, a2, c14_id = fetch_map[res_id]
            if mode == "direct":
                coord_id = a1
            else:
                (cx, cx_ty), (cy, cy_ty) = a1, a2
                cy_use = cy
                if cy_ty != cx_ty:
                    cy_use = nb; nb += 1
                    out.extend([4 << 16 | OpBitcast, cx_ty, cy_use, cy])
                hi_shl = nb; nb += 1
                out.extend([5 << 16 | OpShiftLeftLogical, cx_ty, hi_shl, cy_use, c14_id])
                coord_id = nb; nb += 1
                out.extend([5 << 16 | OpBitwiseOr, cx_ty, coord_id, cx, hi_shl])
            # OpImageFetch %res_ty %res_id %load_id %coord_id (NO ImageOperands / NO Lod for Buffer!)
            out.extend([5 << 16 | OpImageFetch, res_ty, res_id, load_id, coord_id])
        else:
            out.extend(w[i:i+ln])
        i += ln

    out[3] = nb
    converted = {info["b"] for info in conv_vars.values()}
    return struct.pack(f"<{len(out)}I", *out), converted, skipped


def process_chunk(args_tuple):
    items, res_dir, spirv_val, apply_changes = args_tuple
    stats = Counter()
    val_ok = 0
    val_fail = []
    rw_err = []
    tmpdir = tempfile.mkdtemp(prefix="spvtbuf_")
    try:
        for key, stage in items:
            p = os.path.join(res_dir, key + ".r")
            d = open(p, "rb").read()
            if d[:8] != b"DMVKRES1":
                continue
            jlen = struct.unpack_from("<I", d, 8)[0]
            h = json.loads(d[12:12+jlen].decode())
            mods = h.get("modules") or []
            if not mods:
                continue
            # Find candidate FETCH1D bindings in reflection (idempotent: only kind=='tex_ubo' & desc==1 & (flags&4))
            cand = {
                b["binding"]
                for b in h["refl"]["bindings"]
                if b.get("kind") == "tex_ubo" and b.get("desc") == 1 and (b.get("flags", 0) & 4) and b.get("count", 1) == 1
            }
            if not cand:
                continue

            off = 12 + jlen
            raw_mods = []
            for m in mods:
                variant, size, slen, codec = m
                blob = d[off:off+slen]
                off += slen
                spv = zstd.decompress(blob) if codec == 1 else blob
                raw_mods.append([variant, spv, blob, codec])

            # Rewrite EVERY module variant and intersect converted bindings (must succeed across all variants)
            new_raw_mods = []
            common_conv = None
            ok = True
            for variant, spv, blob, codec in raw_mods:
                try:
                    nspv, conv, skip = rewrite_spv_fetch1d_to_tbuf(spv, cand)
                except Exception as ex:
                    rw_err.append((key, stage, variant, str(ex)))
                    ok = False
                    break
                if common_conv is None:
                    common_conv = conv
                elif conv != common_conv:
                    rw_err.append((key, stage, variant, f"variant conv mismatch {sorted(conv)} vs {sorted(common_conv)}"))
                    ok = False
                    break
                if conv and spirv_val:
                    tf = os.path.join(tmpdir, f"{key}_v{variant}.spv")
                    with open(tf, "wb") as f:
                        f.write(nspv)
                    r = subprocess.run([spirv_val, "--target-env", "vulkan1.3", tf], capture_output=True, text=True)
                    os.remove(tf)
                    if r.returncode != 0:
                        val_fail.append((key, stage, variant, (r.stderr or r.stdout).strip()[:300]))
                        ok = False
                        break
                    val_ok += 1
                if apply_changes and conv:
                    c = zstd.compress(nspv, level=3)
                    if len(c) < len(nspv):
                        new_raw_mods.append([variant, nspv, c, 1])
                    else:
                        new_raw_mods.append([variant, nspv, nspv, 0])
                else:
                    new_raw_mods.append([variant, nspv, blob, codec])

            if not ok or not common_conv:
                continue

            stats[(stage, "shaders")] += 1
            stats[(stage, "bindings")] += len(common_conv)
            stats[(stage, "modules")] += len(new_raw_mods)
            for b in cand - common_conv:
                stats[(stage, "skipped_binding")] += 1

            if apply_changes:
                for b in h["refl"]["bindings"]:
                    if b["binding"] in common_conv:
                        b["kind"] = "img_ubo"
                        b["desc"] = 4  # VK_DESCRIPTOR_TYPE_UNIFORM_TEXEL_BUFFER
                        b["flags"] = (b.get("flags") or 0) & ~4
                        b["skind"] = None
                        b["sreg"] = None
                        b["soff"] = None
                        if b.get("dim") is not None:
                            b["dim"]["dim"] = 5  # SPIR-V Dim Buffer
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
    return stats, val_ok, val_fail, rw_err


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--res-dir", default=r"d:\playground\swap2-hotwheels\work\pack\shaders\lib\v-56169c5a249b\results")
    ap.add_argument("--index", default=r"d:\playground\swap2-hotwheels\work\pack\shaders\lib\v-56169c5a249b\index.json")
    ap.add_argument("--spirv-val", default=r"d:\playground\swap2-hotwheels\tools\spirv-val.exe")
    ap.add_argument("--stages", default="vs,ps", help="Comma-separated stages to convert (default: vs,ps)")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--jobs", type=int, default=12)
    args = ap.parse_args()

    t0 = time.time()
    want_stages = {s.strip() for s in args.stages.split(",") if s.strip()}
    idx = json.load(open(args.index, "r", encoding="utf-8"))
    items = []
    for k, e in idx["shaders"].items():
        if not isinstance(e, dict):
            continue
        st = e.get("stage", "")
        if st not in want_stages:
            continue
        if any(b.get("kind") == "tex_ubo" and b.get("desc") == 1 and (b.get("flags", 0) & 4) for b in (e.get("bindings") or ())):
            items.append((k, st))

    print(f"Scanning {len(items)} {sorted(want_stages)} FETCH1D shaders (apply={args.apply}, jobs={args.jobs}, spirv_val={bool(args.spirv_val)})...", flush=True)
    N = max(1, args.jobs)
    chunks = [(items[i::N], args.res_dir, args.spirv_val, args.apply) for i in range(N)]

    tot_stats = Counter()
    tot_val = 0
    all_val_fail = []
    all_rw_err = []
    with ProcessPoolExecutor(max_workers=N) as ex:
        for st, vok, vfail, rerr in ex.map(process_chunk, chunks):
            tot_stats.update(st)
            tot_val += vok
            all_val_fail.extend(vfail)
            all_rw_err.extend(rerr)

    print(f"Done in {time.time()-t0:.1f}s:", flush=True)
    for k, v in sorted(tot_stats.items()):
        print(f"  {k}: {v}", flush=True)
    print(f"spirv-val --target-env vulkan1.3: {tot_val} PASS, {len(all_val_fail)} FAIL; rewrite_errors={len(all_rw_err)}", flush=True)
    for x in all_val_fail[:10]:
        print("  VAL_FAIL:", x, flush=True)
    for x in all_rw_err[:10]:
        print("  RW_ERR:", x, flush=True)
    if all_val_fail or all_rw_err:
        sys.exit(2)


if __name__ == "__main__":
    main()
