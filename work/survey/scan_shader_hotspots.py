#!/usr/bin/env python3
"""
scan_shader_hotspots.py — Fast parallel static scan across all DMVKRES1 `.r`
shader modules in `work/pack/shaders/lib/v-56169c5a249b/results/`.

Reports:
  1. Unpack / stage coverage summary (tagged global vs game via shader_map.tsv).
  2. Subgroup ops (OpGroupNonUniform* 333..364), breaking OpGroupNonUniformShuffle
     (345) into direct-SSA half-shuffles, Function-var spilled half-shuffles
     (covered by patch_shuffle_halves_vars.py), constant-index shuffles, and
     remaining unlowered dynamic/non-half shuffles.
  3. Dynamically-indexed StorageClassFunction arrays/matrices (Adreno ir3
     private-scratch DRAM spill candidates).
  4. Top-30 heaviest Compute and Top-30 heaviest Fragment shaders by SPIR-V
     word count (with loop, texture, atomic, barrier counts, and tag).
  5. OpTypeInt 64 / OpTypeFloat 64 usage in CS/FS (BDA-only vs ALU-heavy).

Output goes to stdout only (no multi-MB artifacts written to disk).
"""

from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor, as_completed
import json
import os
import pathlib
import struct
import sys
import time
from backports import zstd

DEFAULT_RES_DIR = r"d:\playground\swap2-hotwheels\work\pack\shaders\lib\v-56169c5a249b\results"
DEFAULT_MAP_TSV = r"d:\playground\swap2-hotwheels\work\pack\shaders\shader_map.tsv"

# SPIR-V opcodes
OpExtInst = 12
OpEntryPoint = 15
OpTypeInt = 21
OpTypeFloat = 22
OpTypeVector = 23
OpTypeMatrix = 24
OpTypeArray = 28
OpTypeRuntimeArray = 29
OpTypeStruct = 30
OpTypePointer = 32
OpConstant = 43
OpConstantNull = 46
OpSpecConstant = 50
OpFunction = 54
OpVariable = 59
OpLoad = 61
OpStore = 62
OpAccessChain = 65
OpInBoundsAccessChain = 66
OpDecorate = 71
OpConvertUToPtr = 120
OpBitcast = 124
OpBitwiseOr = 197
OpBitwiseAnd = 199
OpControlBarrier = 224
OpMemoryBarrier = 225
OpLoopMerge = 246

# Texture sample / fetch / read / write / gather ops
TEX_OPS = set(range(87, 100)) | set(range(305, 314))
# Atomic ops
ATOMIC_OPS = set(range(227, 244)) | {318, 319}

# Subgroup ops (OpGroupNonUniform*, 333..364)
GNU_NAMES = {
    333: "Elect",
    334: "All",
    335: "Any",
    336: "AllEqual",
    337: "Broadcast",
    338: "BroadcastFirst",
    339: "Ballot",
    340: "InverseBallot",
    341: "BallotBitExtract",
    342: "BallotBitCount",
    343: "BallotFindLSB",
    344: "BallotFindMSB",
    345: "Shuffle",
    346: "ShuffleXor",
    347: "ShuffleUp",
    348: "ShuffleDown",
    349: "IAdd",
    350: "FAdd",
    351: "IMul",
    352: "FMul",
    353: "SMin",
    354: "UMin",
    355: "FMin",
    356: "SMax",
    357: "UMax",
    358: "FMax",
    359: "BitwiseAnd",
    360: "BitwiseOr",
    361: "BitwiseXor",
    362: "LogicalAnd",
    363: "LogicalOr",
    364: "LogicalXor",
    365: "QuadBroadcast",
    366: "QuadSwap",
}
OpGNUShuffle = 345

# Integer / Float ALU opcodes for 64-bit classification
I64_ALU_OPS = {
    126, 128, 130, 132, 134, 135, 137, 138, 139,
    149, 150, 151, 152,
    170, 171, 172, 173, 174, 175, 176, 177, 178, 179,
    194, 195, 196, 197, 198, 199, 200, 201, 202, 203, 205,
}
I64_MULDIV_OPS = {132, 134, 135, 137, 138, 139, 151, 152}
F64_ALU_OPS = {
    127, 129, 131, 133, 136, 140, 141, 142, 143, 144, 145,
    180, 181, 182, 183, 184, 185, 186, 187, 188, 189, 190, 191,
}

DecBuiltIn = 11
BISubgroupLocalInvocationId = 41
SCInput = 1
SCFunction = 7
SCPhysicalStorageBuffer = 5349

EXEC_MODEL = {
    0: "VS",
    1: "TCS",
    2: "TES",
    3: "GS",
    4: "FS",
    5: "CS",
    5267: "Task",
    5364: "Task",
    5268: "Mesh",
    5365: "Mesh",
}


def load_shader_map(tsv_path):
    """Map dm_ctl_sha16 -> (pkg_tag, source_short)."""
    info = {}
    if not os.path.exists(tsv_path):
        return info
    with open(tsv_path, "r", encoding="utf-8", errors="replace") as f:
        for line in f:
            if line.startswith("#") or line.startswith("package\t"):
                continue
            parts = line.rstrip("\n").split("\t")
            if len(parts) < 5:
                continue
            pkg, _idx, _stage, key, src = parts[:5]
            if key in info:
                continue
            low_pkg = pkg.lower()
            low_src = src.lower()
            if "global" in low_pkg or "global" in low_src:
                tag = "global"
            elif "game" in low_pkg or "hotwheels3" in low_src:
                tag = "game"
            else:
                tag = pkg
            info[key] = tag
    return info


def _resolve_half_k(defs, consts, var_sc, stores, lane_var, tid, allow_var, depth=0):
    if depth > 14:
        return None
    d = defs.get(tid)
    if not d:
        return None
    op, args = d
    if op == OpBitcast:
        return _resolve_half_k(defs, consts, var_sc, stores, lane_var, args[0], allow_var, depth + 1)
    if op == OpLoad:
        ptr = args[0]
        if ptr == lane_var:
            return ("LANE",)
        if allow_var and var_sc.get(ptr) == SCFunction:
            sts = stores.get(ptr)
            if sts and len(sts) == 1:
                return _resolve_half_k(defs, consts, var_sc, stores, lane_var, sts[0], allow_var, depth + 1)
        return None
    if op == OpBitwiseAnd:
        a, b = args[0], args[1]
        if b in consts and consts[b] == 0xFFFFFFE0 and _resolve_half_k(defs, consts, var_sc, stores, lane_var, a, allow_var, depth + 1) == ("LANE",):
            return ("HALF", 0)
        if a in consts and consts[a] == 0xFFFFFFE0 and _resolve_half_k(defs, consts, var_sc, stores, lane_var, b, allow_var, depth + 1) == ("LANE",):
            return ("HALF", 0)
        return None
    if op == OpBitwiseOr:
        a, b = args[0], args[1]
        if _resolve_half_k(defs, consts, var_sc, stores, lane_var, a, allow_var, depth + 1) == ("HALF", 0) and b in consts and consts[b] < 32:
            return ("HALF", consts[b])
        if _resolve_half_k(defs, consts, var_sc, stores, lane_var, b, allow_var, depth + 1) == ("HALF", 0) and a in consts and consts[a] < 32:
            return ("HALF", consts[a])
        return None
    return None


def analyze_spv(spv_bytes, json_stage):
    nw = len(spv_bytes) // 4
    if nw < 5 or (len(spv_bytes) & 3):
        return None
    w = struct.unpack(f"<{nw}I", spv_bytes)
    if w[0] != 0x07230203:
        return None

    stage = None
    lane_dec = 0
    lane_var = 0
    tyk = {}           # type_id -> 1 (scalar32), 2 (vec), 3 (other scalar)
    int_width = {}     # type_id -> width
    float_width = {}   # type_id -> width
    vec_base = {}      # vec_type_id -> base scalar type_id
    arr_len_id = {}    # arr_type_id -> len constant id
    arr_elem = {}      # arr_type_id -> elem type id
    mat_cols = {}      # mat_type_id -> cols
    struct_mem = {}    # struct_type_id -> tuple(member_type_ids)
    ptr_info = {}      # ptr_type_id -> (sc, pointee_type_id)
    consts = {}        # const_id -> u32 val (32-bit int/float)
    const_ids = set()
    var_sc = {}        # var_id -> sc
    var_pt = {}        # var_id -> ptr_type_id
    stores = {}        # ptr_id -> [val_id, ...]
    defs = {}          # res_id -> (op, args)

    has_psb = False
    u2ptr_cnt = 0
    loops = 0
    tex_ops = 0
    atomics = 0
    barriers = 0
    gnu_counts = Counter()
    shuffles_idx = []  # (result_type_id, idx_id)
    access_chains = [] # (base_id, idx_ids)
    i64_alu = 0
    i64_muldiv = 0
    f64_alu = 0
    f64_ext = 0
    has_i64_type = False
    has_f64_type = False
    first_fn = nw

    # Pass 1: single linear walk over words
    i = 5
    while i < nw:
        hdr = w[i]
        wc = hdr >> 16
        op = hdr & 0xFFFF
        if wc == 0 or i + wc > nw:
            return None

        if op == OpEntryPoint and wc >= 2 and stage is None:
            stage = EXEC_MODEL.get(w[i + 1], f"M{w[i + 1]}")
        elif op == OpDecorate and wc >= 4 and w[i + 2] == DecBuiltIn and w[i + 3] == BISubgroupLocalInvocationId:
            lane_dec = w[i + 1]
        elif op == OpTypeInt and wc >= 4:
            tid, width = w[i + 1], w[i + 2]
            int_width[tid] = width
            tyk[tid] = 1 if width == 32 else 3
            if width == 64:
                has_i64_type = True
        elif op == OpTypeFloat and wc >= 3:
            tid, width = w[i + 1], w[i + 2]
            float_width[tid] = width
            tyk[tid] = 1 if width == 32 else 3
            if width == 64:
                has_f64_type = True
        elif op == OpTypeVector and wc >= 4:
            tyk[w[i + 1]] = 2
            vec_base[w[i + 1]] = w[i + 2]
        elif op == OpTypeMatrix and wc >= 4:
            mat_cols[w[i + 1]] = w[i + 3]
        elif op == OpTypeArray and wc >= 4:
            arr_elem[w[i + 1]] = w[i + 2]
            arr_len_id[w[i + 1]] = w[i + 3]
        elif op == OpTypeStruct and wc >= 2:
            struct_mem[w[i + 1]] = w[i + 2 : i + wc]
        elif op == OpTypePointer and wc >= 4:
            sc = w[i + 2]
            ptr_info[w[i + 1]] = (sc, w[i + 3])
            if sc == SCPhysicalStorageBuffer:
                has_psb = True
        elif op == OpConstant and wc >= 4:
            const_ids.add(w[i + 2])
            if wc == 4 and tyk.get(w[i + 1]) == 1:
                consts[w[i + 2]] = w[i + 3]
        elif op in (OpSpecConstant, OpConstantNull) and wc >= 3:
            const_ids.add(w[i + 2])
        elif op == OpVariable and wc >= 4:
            pt, vid, sc = w[i + 1], w[i + 2], w[i + 3]
            var_sc[vid] = sc
            var_pt[vid] = pt
            if lane_dec and vid == lane_dec and sc == SCInput:
                lane_var = vid
            if sc == SCPhysicalStorageBuffer:
                has_psb = True
        elif op == OpFunction and first_fn == nw:
            first_fn = i
        elif i >= first_fn:
            if op == OpLoopMerge:
                loops += 1
            elif op in TEX_OPS:
                tex_ops += 1
            elif op in ATOMIC_OPS:
                atomics += 1
            elif op == OpControlBarrier or op == OpMemoryBarrier:
                barriers += 1
            elif op == OpConvertUToPtr:
                u2ptr_cnt += 1
            elif op == OpStore and wc >= 3:
                stores.setdefault(w[i + 1], []).append(w[i + 2])
            elif op in (OpLoad, OpBitcast, OpBitwiseOr, OpBitwiseAnd) and wc >= 4:
                defs[w[i + 2]] = (op, w[i + 3 : i + wc])
            elif op in (OpAccessChain, OpInBoundsAccessChain) and wc >= 5:
                base = w[i + 3]
                if var_sc.get(base) == SCFunction:
                    access_chains.append((base, w[i + 4 : i + wc]))
            elif 333 <= op <= 366:
                gnu_counts[op] += 1
                if op == OpGNUShuffle and wc == 6:
                    shuffles_idx.append((w[i + 1], w[i + 5]))

            if has_i64_type and op in I64_ALU_OPS and wc >= 4:
                rt = w[i + 1]
                bt = vec_base.get(rt, rt)
                if int_width.get(bt) == 64:
                    i64_alu += 1
                    if op in I64_MULDIV_OPS:
                        i64_muldiv += 1
            if has_f64_type and wc >= 4:
                rt = w[i + 1]
                bt = vec_base.get(rt, rt)
                if float_width.get(bt) == 64:
                    if op in F64_ALU_OPS:
                        f64_alu += 1
                    elif op == OpExtInst:
                        f64_ext += 1

        i += wc

    if stage is None:
        stage = str(json_stage or "UNK")

    # Classify OpGroupNonUniformShuffle indices
    shfl_direct_half = 0
    shfl_var_half = 0
    shfl_const = 0
    shfl_dyn_other = 0
    for rt, idx_id in shuffles_idx:
        if idx_id in const_ids:
            shfl_const += 1
        elif lane_var and _resolve_half_k(defs, consts, var_sc, stores, lane_var, idx_id, allow_var=False):
            shfl_direct_half += 1
        elif lane_var and _resolve_half_k(defs, consts, var_sc, stores, lane_var, idx_id, allow_var=True):
            shfl_var_half += 1
        else:
            shfl_dyn_other += 1

    # Classify dynamically-indexed StorageClassFunction arrays/matrices/structs-with-arrays
    dyn_fn_arr_acc = 0
    dyn_fn_vars = set()
    max_fn_arr_len = 0
    fn_arr_details = {}
    for base, idxs in access_chains:
        pi = ptr_info.get(var_pt.get(base, 0))
        if not pi:
            continue
        cur_t = pi[1]
        for idx_id in idxs:
            if cur_t in arr_elem:
                if idx_id not in const_ids:
                    dyn_fn_arr_acc += 1
                    dyn_fn_vars.add(base)
                    alen = consts.get(arr_len_id.get(cur_t, 0), 0)
                    if alen > max_fn_arr_len:
                        max_fn_arr_len = alen
                    fn_arr_details[base] = ("arr", alen)
                cur_t = arr_elem[cur_t]
            elif cur_t in mat_cols:
                if idx_id not in const_ids:
                    dyn_fn_arr_acc += 1
                    dyn_fn_vars.add(base)
                    mc = mat_cols[cur_t]
                    if mc > max_fn_arr_len:
                        max_fn_arr_len = mc
                    fn_arr_details[base] = ("mat", mc)
                break
            elif cur_t in struct_mem:
                mems = struct_mem[cur_t]
                mi = consts.get(idx_id)
                if mi is not None and mi < len(mems):
                    cur_t = mems[mi]
                else:
                    if idx_id not in const_ids:
                        dyn_fn_arr_acc += 1
                        dyn_fn_vars.add(base)
                    break
            else:
                break

    return {
        "stage": stage,
        "words": nw,
        "loops": loops,
        "tex_ops": tex_ops,
        "atomics": atomics,
        "barriers": barriers,
        "gnu_counts": dict(gnu_counts),
        "shfl_direct_half": shfl_direct_half,
        "shfl_var_half": shfl_var_half,
        "shfl_const": shfl_const,
        "shfl_dyn_other": shfl_dyn_other,
        "dyn_fn_arr_acc": dyn_fn_arr_acc,
        "dyn_fn_arr_vars": len(dyn_fn_vars),
        "max_fn_arr_len": max_fn_arr_len,
        "has_psb": has_psb or (u2ptr_cnt > 0),
        "u2ptr": u2ptr_cnt,
        "has_i64": has_i64_type,
        "i64_alu": i64_alu,
        "i64_muldiv": i64_muldiv,
        "has_f64": has_f64_type,
        "f64_alu": f64_alu,
        "f64_ext": f64_ext,
    }


def scan_chunk(args):
    files, res_dir = args
    stage_files = Counter()
    stage_mods = Counter()
    bad_magic = 0
    bad_spv = 0
    no_mods = 0
    err_mods = 0

    gnu_by_stage = defaultdict(Counter)
    gnu_shaders_by_stage = defaultdict(Counter)
    shfl_totals = defaultdict(Counter)
    shfl_dyn_top = []          # (dyn_other, key, stage, var_half, direct_half, const, words)
    shfl_xud_top = []          # (xud_total, key, stage, xor, up, down, bcast, words)
    fn_arr_counts = Counter()  # stage -> shaders with dyn fn array
    fn_arr_top = []            # (max_len, acc, nvars, key, stage, words)
    top_cs = []                # (words, key, loops, tex, atomics, barriers, shfl_all, dyn_arr, i64_alu, f64_alu)
    top_fs = []
    i64_stats = defaultdict(Counter)
    i64_alu_top = []           # (i64_alu, i64_muldiv, key, stage, has_psb, u2ptr, words)
    f64_alu_top = []           # (f64_alu + f64_ext, f64_alu, f64_ext, key, stage, words)
    word_hist = defaultdict(list)

    for fname in files:
        key = fname[:-2]
        p = os.path.join(res_dir, fname)
        try:
            d = open(p, "rb").read()
        except OSError:
            bad_magic += 1
            continue
        if d[:8] != b"DMVKRES1":
            bad_magic += 1
            continue
        jlen = struct.unpack_from("<I", d, 8)[0]
        try:
            h = json.loads(d[12 : 12 + jlen].decode())
        except Exception:
            bad_magic += 1
            continue
        if h.get("err"):
            err_mods += 1
        mods = h.get("modules") or []
        if not mods:
            no_mods += 1
            continue

        off = 12 + jlen
        file_stage = None
        # Track max per-shader metrics across variants (usually variant 0 is primary, keep max for worst-case)
        best = None
        file_gnu_seen = set()

        for mi, m in enumerate(mods):
            variant, size, slen, codec = m
            blob = d[off : off + slen]
            off += slen
            try:
                spv = zstd.decompress(blob) if codec == 1 else blob
            except Exception:
                bad_spv += 1
                continue
            res = analyze_spv(spv, h.get("stage"))
            if not res:
                bad_spv += 1
                continue
            st = res["stage"]
            if file_stage is None:
                file_stage = st
            stage_mods[st] += 1
            for op, cnt in res["gnu_counts"].items():
                gnu_by_stage[st][op] += cnt
                file_gnu_seen.add((st, op))
            if best is None or res["words"] > best["words"]:
                best = res

        if not best:
            continue

        st = file_stage
        stage_files[st] += 1
        for st_k, op in file_gnu_seen:
            gnu_shaders_by_stage[st_k][op] += 1

        # Subgroup shuffle breakdown (using max-word variant to avoid double-counting identical variants)
        shfl_totals[st]["direct_half"] += best["shfl_direct_half"]
        shfl_totals[st]["var_half"] += best["shfl_var_half"]
        shfl_totals[st]["const"] += best["shfl_const"]
        shfl_totals[st]["dyn_other"] += best["shfl_dyn_other"]
        if best["shfl_dyn_other"] > 0:
            shfl_dyn_top.append((
                best["shfl_dyn_other"], key, st,
                best["shfl_var_half"], best["shfl_direct_half"], best["shfl_const"], best["words"]
            ))
        gc = best["gnu_counts"]
        x_xor, x_up, x_dn, x_bc = gc.get(346, 0), gc.get(347, 0), gc.get(348, 0), gc.get(337, 0)
        if x_xor + x_up + x_dn + x_bc > 0:
            shfl_xud_top.append((x_xor + x_up + x_dn + x_bc, key, st, x_xor, x_up, x_dn, x_bc, best["words"]))

        # Dynamic Function array indexing
        if best["dyn_fn_arr_acc"] > 0:
            fn_arr_counts[st] += 1
            if st in ("CS", "FS"):
                fn_arr_top.append((
                    best["max_fn_arr_len"], best["dyn_fn_arr_acc"], best["dyn_fn_arr_vars"],
                    key, st, best["words"]
                ))

        # Int64 / Float64
        if st in ("CS", "FS"):
            if best["has_i64"]:
                i64_stats[st]["decl"] += 1
                if best["has_psb"]:
                    i64_stats[st]["psb"] += 1
                if best["i64_alu"] > 0:
                    i64_stats[st]["alu_shaders"] += 1
                    i64_stats[st]["alu_ops"] += best["i64_alu"]
                if best["i64_alu"] > 0 and not best["has_psb"]:
                    i64_stats[st]["alu_no_psb"] += 1
                if best["i64_muldiv"] > 0:
                    i64_stats[st]["muldiv_shaders"] += 1
                    i64_stats[st]["muldiv_ops"] += best["i64_muldiv"]
                if best["i64_alu"] >= 8 or best["i64_muldiv"] > 0:
                    i64_alu_top.append((
                        best["i64_alu"], best["i64_muldiv"], key, st,
                        1 if best["has_psb"] else 0, best["u2ptr"], best["words"]
                    ))
            if best["has_f64"]:
                i64_stats[st]["f64_decl"] += 1
                ftot = best["f64_alu"] + best["f64_ext"]
                if ftot > 0:
                    i64_stats[st]["f64_alu_shaders"] += 1
                    i64_stats[st]["f64_alu_ops"] += ftot
                    f64_alu_top.append((ftot, best["f64_alu"], best["f64_ext"], key, st, best["words"]))

            shfl_all = best["shfl_direct_half"] + best["shfl_var_half"] + best["shfl_const"] + best["shfl_dyn_other"]
            entry = (
                best["words"], key, best["loops"], best["tex_ops"],
                best["atomics"], best["barriers"], shfl_all, best["dyn_fn_arr_acc"],
                best["i64_alu"], best["f64_alu"] + best["f64_ext"],
            )
            if st == "CS":
                top_cs.append(entry)
                word_hist["CS"].append(best["words"])
            else:
                top_fs.append(entry)
                word_hist["FS"].append(best["words"])

    # Keep bounded lists per chunk to save IPC overhead
    top_cs.sort(reverse=True)
    top_fs.sort(reverse=True)
    shfl_dyn_top.sort(reverse=True)
    shfl_xud_top.sort(reverse=True)
    fn_arr_top.sort(key=lambda x: (x[0], x[1]), reverse=True)
    i64_alu_top.sort(reverse=True)
    f64_alu_top.sort(reverse=True)

    return {
        "stage_files": stage_files,
        "stage_mods": stage_mods,
        "bad_magic": bad_magic,
        "bad_spv": bad_spv,
        "no_mods": no_mods,
        "err_mods": err_mods,
        "gnu_by_stage": {k: dict(v) for k, v in gnu_by_stage.items()},
        "gnu_shaders_by_stage": {k: dict(v) for k, v in gnu_shaders_by_stage.items()},
        "shfl_totals": {k: dict(v) for k, v in shfl_totals.items()},
        "shfl_dyn_top": shfl_dyn_top[:40],
        "shfl_xud_top": shfl_xud_top[:30],
        "fn_arr_counts": dict(fn_arr_counts),
        "fn_arr_top": fn_arr_top[:40],
        "top_cs": top_cs[:40],
        "top_fs": top_fs[:40],
        "i64_stats": {k: dict(v) for k, v in i64_stats.items()},
        "i64_alu_top": i64_alu_top[:30],
        "f64_alu_top": f64_alu_top[:20],
        "word_hist": {k: sorted(v) for k, v in word_hist.items()},
    }


def pct(vals, p):
    if not vals:
        return 0
    idx = min(len(vals) - 1, int(len(vals) * p))
    return vals[idx]


def main():
    res_dir = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_RES_DIR
    tsv_path = sys.argv[2] if len(sys.argv) > 2 else DEFAULT_MAP_TSV
    t0 = time.time()

    smap = load_shader_map(tsv_path)
    files = sorted(f for f in os.listdir(res_dir) if f.endswith(".r"))
    workers = min(20, max(1, (os.cpu_count() or 4) - 2))
    chunk_sz = max(200, (len(files) + workers * 4 - 1) // (workers * 4))
    chunks = [(files[i : i + chunk_sz], res_dir) for i in range(0, len(files), chunk_sz)]
    print(f"Scanning {len(files)} .r files across {workers} workers ({len(chunks)} chunks), shader_map entries={len(smap)}")

    stage_files = Counter()
    stage_mods = Counter()
    bad_magic = bad_spv = no_mods = err_mods = 0
    gnu_by_stage = defaultdict(Counter)
    gnu_shaders_by_stage = defaultdict(Counter)
    shfl_totals = defaultdict(Counter)
    shfl_dyn_top = []
    shfl_xud_top = []
    fn_arr_counts = Counter()
    fn_arr_top = []
    top_cs = []
    top_fs = []
    i64_stats = defaultdict(Counter)
    i64_alu_top = []
    f64_alu_top = []
    cs_words = []
    fs_words = []

    with ProcessPoolExecutor(max_workers=workers) as ex:
        futs = [ex.submit(scan_chunk, c) for c in chunks]
        for fut in as_completed(futs):
            r = fut.result()
            stage_files.update(r["stage_files"])
            stage_mods.update(r["stage_mods"])
            bad_magic += r["bad_magic"]
            bad_spv += r["bad_spv"]
            no_mods += r["no_mods"]
            err_mods += r["err_mods"]
            for st, d in r["gnu_by_stage"].items():
                gnu_by_stage[st].update(d)
            for st, d in r["gnu_shaders_by_stage"].items():
                gnu_shaders_by_stage[st].update(d)
            for st, d in r["shfl_totals"].items():
                shfl_totals[st].update(d)
            shfl_dyn_top.extend(r["shfl_dyn_top"])
            shfl_xud_top.extend(r["shfl_xud_top"])
            fn_arr_counts.update(r["fn_arr_counts"])
            fn_arr_top.extend(r["fn_arr_top"])
            top_cs.extend(r["top_cs"])
            top_fs.extend(r["top_fs"])
            for st, d in r["i64_stats"].items():
                i64_stats[st].update(d)
            i64_alu_top.extend(r["i64_alu_top"])
            f64_alu_top.extend(r["f64_alu_top"])
            cs_words.extend(r["word_hist"].get("CS", []))
            fs_words.extend(r["word_hist"].get("FS", []))

    dt = time.time() - t0
    cs_words.sort()
    fs_words.sort()
    top_cs.sort(reverse=True)
    top_fs.sort(reverse=True)
    shfl_dyn_top.sort(reverse=True)
    shfl_xud_top.sort(reverse=True)
    fn_arr_top.sort(key=lambda x: (x[0], x[1]), reverse=True)
    i64_alu_top.sort(reverse=True)
    f64_alu_top.sort(reverse=True)

    def tag_of(k):
        return smap.get(k, "unmapped")

    print(f"\n=== 1. COVERAGE ({dt:.1f}s) ===")
    print(f"files={len(files)}, bad_magic={bad_magic}, no_mods={no_mods}, err_flag={err_mods}, bad_spv={bad_spv}")
    print("stage_files:", dict(stage_files.most_common()))
    print("stage_mods :", dict(stage_mods.most_common()))
    if cs_words:
        print(f"CS words: p50={pct(cs_words,0.5)} p90={pct(cs_words,0.9)} p99={pct(cs_words,0.99)} max={cs_words[-1]}")
    if fs_words:
        print(f"FS words: p50={pct(fs_words,0.5)} p90={pct(fs_words,0.9)} p99={pct(fs_words,0.99)} max={fs_words[-1]}")

    print("\n=== 2. SUBGROUP OPS (OpGroupNonUniform* 333..366) ===")
    for st in ("CS", "FS", "VS", "GS", "Mesh", "Task"):
        if not gnu_by_stage[st]:
            continue
        items = ", ".join(
            f"{GNU_NAMES.get(op, op)}={cnt}({gnu_shaders_by_stage[st][op]}sh)"
            for op, cnt in gnu_by_stage[st].most_common()
        )
        print(f"  {st}: {items}")

    print("\n--- OpGroupNonUniformShuffle (345) index breakdown (max-word variant per shader) ---")
    for st in ("CS", "FS", "VS", "GS", "Mesh", "Task"):
        if shfl_totals[st]:
            print(f"  {st}: {dict(shfl_totals[st])}")

    print(f"\n--- Top-20 remaining unlowered dynamic/non-half Shuffle shaders (total={len(shfl_dyn_top)} clipped/chunk) ---")
    for row in shfl_dyn_top[:20]:
        dyn, key, st, vh, dh, ci, words = row
        print(f"  {key} [{st}] tag={tag_of(key)} dyn_other={dyn} var_half={vh} direct_half={dh} const={ci} words={words}")

    print(f"\n--- Top-15 ShuffleXor/Up/Down/Broadcast shaders ---")
    for row in shfl_xud_top[:15]:
        tot, key, st, xx, xu, xd, xb, words = row
        print(f"  {key} [{st}] tag={tag_of(key)} tot={tot} xor={xx} up={xu} down={xd} bcast={xb} words={words}")

    print("\n=== 3. DYNAMICALLY-INDEXED StorageClassFunction ARRAYS/MATRICES ===")
    print("shaders with dyn fn-array access by stage:", dict(fn_arr_counts.most_common()))
    print("--- Top-25 CS/FS by (max_array_len, dyn_access_count) ---")
    for row in fn_arr_top[:25]:
        mlen, acc, nvars, key, st, words = row
        print(f"  {key} [{st}] tag={tag_of(key)} max_len={mlen} dyn_acc={acc} nvars={nvars} words={words}")

    print("\n=== 4a. TOP-30 HEAVIEST COMPUTE SHADERS (by SPIR-V words) ===")
    print("rank | key              | tag      | words  | KiB   | loops | tex  | atom | bar | shfl | dynFn | i64 | f64")
    for idx, row in enumerate(top_cs[:30], 1):
        words, key, loops, tex, atom, bar, shfl, dfn, i64, f64 = row
        print(f"{idx:4d} | {key} | {tag_of(key):8s} | {words:6d} | {words*4/1024:5.1f} | {loops:5d} | {tex:4d} | {atom:4d} | {bar:3d} | {shfl:4d} | {dfn:5d} | {i64:3d} | {f64:3d}")

    print("\n=== 4b. TOP-30 HEAVIEST FRAGMENT SHADERS (by SPIR-V words) ===")
    print("rank | key              | tag      | words  | KiB   | loops | tex  | atom | bar | shfl | dynFn | i64 | f64")
    for idx, row in enumerate(top_fs[:30], 1):
        words, key, loops, tex, atom, bar, shfl, dfn, i64, f64 = row
        print(f"{idx:4d} | {key} | {tag_of(key):8s} | {words:6d} | {words*4/1024:5.1f} | {loops:5d} | {tex:4d} | {atom:4d} | {bar:3d} | {shfl:4d} | {dfn:5d} | {i64:3d} | {f64:3d}")

    print("\n=== 5. INT64 / FLOAT64 USAGE IN CS/FS ===")
    for st in ("CS", "FS"):
        print(f"  {st}: {dict(i64_stats[st])}")
    print("--- Top-20 Int64 ALU CS/FS ---")
    for row in i64_alu_top[:20]:
        ialu, imd, key, st, psb, u2p, words = row
        print(f"  {key} [{st}] tag={tag_of(key)} i64_alu={ialu} muldiv={imd} psb={psb} u2p={u2p} words={words}")
    print("--- Top-15 Float64 ALU CS/FS ---")
    for row in f64_alu_top[:15]:
        ftot, fa, fe, key, st, words = row
        print(f"  {key} [{st}] tag={tag_of(key)} f64_tot={ftot} alu={fa} ext={fe} words={words}")

    # Double-check 3dbb0b2e5a3c11e6 explicitly
    cs_rank = next((i + 1 for i, r in enumerate(top_cs) if r[1] == "3dbb0b2e5a3c11e6"), None)
    print(f"\n[CHECK] 3dbb0b2e5a3c11e6 rank in top_cs: {cs_rank}")


if __name__ == "__main__":
    main()
