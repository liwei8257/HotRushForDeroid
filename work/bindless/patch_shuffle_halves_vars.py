#!/usr/bin/env python3
"""
patch_shuffle_halves_vars.py — 100%-lossless SPIR-V SSA promotion for spilled
(SubgroupLocalInvocationId & 0xFFFFFFE0) | k subgroup shuffle indices.

Root cause (#180/#181/#182):
  Large Ryujinx-translated compute shaders (notably UE5 LocalExposure Bilateral
  Grid CS `3dbb0b2e5a3c11e6`, 393 KiB SPIR-V, 20.1-21.1 ms/frame on Adreno 740
  Turnip) spill `(SubgroupLocalInvocationId & -32) | k` through single-store
  StorageClassFunction OpVariables (`OpStore %tmp; OpLoad %tmp`).
  Swap2-Native's `vka_spv_shuffle_halves` (vka_spvpatch.c:1385) only traces SSA
  registers (OpLoad of lane -> OpBitcast -> OpBitwiseAnd -32 -> OpBitwiseOr k)
  and misses all 512/512 shuffles in `3dbb0b2e5a3c11e6` (and 14,656 shuffles
  across 141 compute shaders in dmsh_vk.lib). Turnip ir3 has no arbitrary-index
  shuffle instruction and compiles each missed shuffle into a 32-iteration
  rotate loop.

Fix (100% bit-exact, GPU-agnostic, idempotent):
  For each OpGroupNonUniformShuffle whose lane index resolves through
  single-store Function-scope variables to `(SubgroupLocalInvocationId & -32) | k`
  (0 <= k < 32), emit 2-3 pure-SSA instructions right before the shuffle:
      %l   = OpLoad %u32 %lane_var
      %h   = OpBitwiseAnd %u32 %l, %c_neg32
      %id  = OpBitwiseOr %u32 %h, %c_k        (omitted when k == 0)
      %res = OpGroupNonUniformShuffle %type %scope %val %id
  Keeps standard OpGroupNonUniformShuffle (safe on S23 Turnip, Y900 Adreno 830,
  Qualcomm proprietary, and Mali) while automatically unlocking Swap2-Native's
  built-in `vka_spv_shuffle_halves` on Turnip for all 512/512 (and 14,656/14,656)
  shuffles.

Usage:
  # Dry-run on vk_android_build results/ (default paths, validates with spirv-val):
  python patch_shuffle_halves_vars.py

  # Apply in-place to results/ before @packer repacks dmsh_vk.lib:
  python patch_shuffle_halves_vars.py --apply

  # Optional dry-run / override dump directly from dmsh_vk.lib:
  python patch_shuffle_halves_vars.py --lib <dmsh_vk.lib> [--dump-override <dir> --only 3dbb0b2e5a3c11e6]
"""

import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor, as_completed
import json
import os
import pathlib
import struct
import subprocess
import sys
import tempfile
import time
from backports import zstd

OpTypeInt = 21
OpTypeFloat = 22
OpTypeVector = 23
OpConstant = 43
OpFunction = 54
OpVariable = 59
OpLoad = 61
OpStore = 62
OpDecorate = 71
OpBitcast = 124
OpBitwiseOr = 197
OpBitwiseAnd = 199
OpGNUShuffle = 345

DecBuiltIn = 11
BISubgroupLocalInvocationId = 41
SCInput = 1
SCFunction = 7


def _parse_module(w):
    """Parse declarations, constants, single-store Function vars, and defs."""
    nw = len(w)
    if nw < 5 or w[0] != 0x07230203:
        return None
    bound = w[3]
    lane_dec = 0
    lane_var = 0
    t_u32 = 0
    tyk = {}
    consts = {}
    var_sc = {}
    stores = {}
    defs = {}
    first_fn = nw

    i = 5
    while i < nw:
        wc = w[i] >> 16
        op = w[i] & 0xFFFF
        if wc == 0 or i + wc > nw:
            return None
        if op == OpDecorate and wc >= 4 and w[i + 2] == DecBuiltIn and w[i + 3] == BISubgroupLocalInvocationId:
            lane_dec = w[i + 1]
        elif op == OpTypeInt and wc >= 4:
            tyk[w[i + 1]] = 1 if w[i + 2] == 32 else 3
            if w[i + 2] == 32 and w[i + 3] == 0 and not t_u32:
                t_u32 = w[i + 1]
        elif op == OpTypeFloat and wc >= 3:
            tyk[w[i + 1]] = 1 if w[i + 2] == 32 else 3
        elif op == OpTypeVector and wc >= 4:
            tyk[w[i + 1]] = 2
        elif op == OpConstant and wc == 4 and tyk.get(w[i + 1]) == 1:
            consts[w[i + 2]] = w[i + 3]
        elif op == OpVariable and wc >= 4:
            var_sc[w[i + 2]] = w[i + 3]
            if lane_dec and w[i + 2] == lane_dec and w[i + 3] == SCInput:
                lane_var = w[i + 2]
        elif op == OpFunction and first_fn == nw:
            first_fn = i
        elif i >= first_fn:
            if op == OpStore and wc >= 3:
                stores.setdefault(w[i + 1], []).append(w[i + 2])
            elif op in (OpLoad, OpBitcast, OpBitwiseOr, OpBitwiseAnd) and wc >= 4:
                defs[w[i + 2]] = (op, w[i + 3 : i + wc])
        i += wc

    return {
        "bound": bound,
        "lane_var": lane_var,
        "t_u32": t_u32,
        "tyk": tyk,
        "consts": consts,
        "var_sc": var_sc,
        "stores": stores,
        "defs": defs,
        "first_fn": first_fn,
    }


def _resolve_half_k(info, tid, allow_var, depth=0):
    if depth > 14:
        return None
    d = info["defs"].get(tid)
    if not d:
        return None
    op, args = d
    if op == OpBitcast:
        return _resolve_half_k(info, args[0], allow_var, depth + 1)
    if op == OpLoad:
        ptr = args[0]
        if ptr == info["lane_var"]:
            return ("LANE",)
        if allow_var and info["var_sc"].get(ptr) == SCFunction:
            sts = info["stores"].get(ptr)
            if sts and len(sts) == 1:
                return _resolve_half_k(info, sts[0], allow_var, depth + 1)
        return None
    if op == OpBitwiseAnd:
        a, b = args[0], args[1]
        c = info["consts"]
        if b in c and c[b] == 0xFFFFFFE0 and _resolve_half_k(info, a, allow_var, depth + 1) == ("LANE",):
            return ("HALF", 0)
        if a in c and c[a] == 0xFFFFFFE0 and _resolve_half_k(info, b, allow_var, depth + 1) == ("LANE",):
            return ("HALF", 0)
        return None
    if op == OpBitwiseOr:
        a, b = args[0], args[1]
        c = info["consts"]
        if _resolve_half_k(info, a, allow_var, depth + 1) == ("HALF", 0) and b in c and c[b] < 32:
            return ("HALF", c[b])
        if _resolve_half_k(info, b, allow_var, depth + 1) == ("HALF", 0) and a in c and c[a] < 32:
            return ("HALF", c[a])
        return None
    return None


def patch_spv(spv_bytes):
    """Promote spilled half-shuffle indices to pure SSA so vka_spv_shuffle_halves matches them.

    Returns (new_spv_bytes, n_promoted, n_direct_before, n_direct_after).
    If n_promoted == 0, returns (spv_bytes, 0, n_direct_before, n_direct_before).
    """
    if len(spv_bytes) < 20 or len(spv_bytes) % 4 != 0:
        return spv_bytes, 0, 0, 0
    w = struct.unpack(f"<{len(spv_bytes)//4}I", spv_bytes)
    info = _parse_module(w)
    if not info or not info["lane_var"] or not info["t_u32"]:
        return spv_bytes, 0, 0, 0

    nw = len(w)
    first_fn = info["first_fn"]
    tyk = info["tyk"]
    spv_ver = w[1]

    to_promote = {}  # word_offset -> k (0..31)
    direct_before = 0
    i = first_fn
    while i < nw:
        wc = w[i] >> 16
        op = w[i] & 0xFFFF
        if op == OpGNUShuffle and wc == 6:
            rt = w[i + 1]
            if tyk.get(rt) == 1 or (tyk.get(rt) == 2 and spv_ver >= 0x10400):
                idx_id = w[i + 5]
                rd = _resolve_half_k(info, idx_id, allow_var=False)
                if rd and rd[0] == "HALF":
                    direct_before += 1
                else:
                    rv = _resolve_half_k(info, idx_id, allow_var=True)
                    if rv and rv[0] == "HALF":
                        to_promote[i] = rv[1]
        i += wc

    if not to_promote:
        return spv_bytes, 0, direct_before, direct_before

    nb = info["bound"]
    t_u32 = info["t_u32"]
    lane_var = info["lane_var"]

    c_neg32 = nb
    nb += 1
    needed_ks = sorted({k for k in to_promote.values() if k > 0})
    c_k = {}
    for k in needed_ks:
        c_k[k] = nb
        nb += 1

    out = list(w[:5])
    i = 5
    while i < nw:
        wc = w[i] >> 16
        if i == first_fn:
            out.extend([4 << 16 | OpConstant, t_u32, c_neg32, 0xFFFFFFE0])
            for k in needed_ks:
                out.extend([4 << 16 | OpConstant, t_u32, c_k[k], k])
        if i in to_promote:
            k = to_promote[i]
            id_lane = nb
            nb += 1
            id_half = nb
            nb += 1
            out.extend([4 << 16 | OpLoad, t_u32, id_lane, lane_var])
            out.extend([5 << 16 | OpBitwiseAnd, t_u32, id_half, id_lane, c_neg32])
            if k > 0:
                id_idx = nb
                nb += 1
                out.extend([5 << 16 | OpBitwiseOr, t_u32, id_idx, id_half, c_k[k]])
            else:
                id_idx = id_half
            out.extend([w[i], w[i + 1], w[i + 2], w[i + 3], w[i + 4], id_idx])
        else:
            out.extend(w[i : i + wc])
        i += wc

    out[3] = nb
    new_bytes = struct.pack(f"<{len(out)}I", *out)

    # Self-verify exact vka_spv_shuffle_halves direct-SSA matching
    info2 = _parse_module(out)
    direct_after = 0
    j = info2["first_fn"]
    while j < len(out):
        wc = out[j] >> 16
        op = out[j] & 0xFFFF
        if op == OpGNUShuffle and wc == 6:
            rd = _resolve_half_k(info2, out[j + 5], allow_var=False)
            if rd and rd[0] == "HALF":
                direct_after += 1
        j += wc

    assert direct_after == direct_before + len(to_promote), (
        f"Self-check failed: direct_before={direct_before} promoted={len(to_promote)} direct_after={direct_after}"
    )
    return new_bytes, len(to_promote), direct_before, direct_after


def validate_spv(spv_bytes, spirv_val_exe, tmpdir=None):
    with tempfile.NamedTemporaryFile(suffix=".spv", dir=tmpdir, delete=False) as tf:
        tf.write(spv_bytes)
        tmp_path = tf.name
    try:
        r = subprocess.run(
            [spirv_val_exe, "--target-env", "vulkan1.3", tmp_path],
            capture_output=True,
            text=True,
            timeout=60,
        )
        return r.returncode == 0, (r.stderr or r.stdout).strip()
    finally:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass


def process_res_chunk(args_tuple):
    items, res_dir, spirv_val, apply_changes = args_tuple
    stats = Counter()
    val_ok = 0
    val_fail = []
    rw_err = []
    details = []
    tmpdir = tempfile.mkdtemp(prefix="spvshfl_")
    try:
        for key, stage in items:
            p = os.path.join(res_dir, key + ".r")
            if not os.path.exists(p):
                continue
            d = open(p, "rb").read()
            if d[:8] != b"DMVKRES1":
                continue
            jlen = struct.unpack_from("<I", d, 8)[0]
            h = json.loads(d[12 : 12 + jlen].decode())
            mods = h.get("modules") or []
            if not mods:
                continue

            off = 12 + jlen
            new_raw_mods = []
            shader_prom = 0
            shader_mods = 0
            ok = True

            for m in mods:
                variant, size, slen, codec = m
                blob = d[off : off + slen]
                off += slen
                spv = zstd.decompress(blob) if codec == 1 else blob
                try:
                    nspv, nprom, db, da = patch_spv(spv)
                except Exception as ex:
                    rw_err.append((key, stage, variant, str(ex)))
                    ok = False
                    break

                if nprom > 0:
                    if spirv_val:
                        vok, verr = validate_spv(nspv, spirv_val, tmpdir=tmpdir)
                        if not vok:
                            val_fail.append((key, stage, variant, verr[:300]))
                            ok = False
                            break
                        val_ok += 1
                    shader_prom += nprom
                    shader_mods += 1
                    details.append((nprom, key, stage, variant, db, da, len(nspv)))
                    if apply_changes:
                        c = zstd.compress(nspv, level=3)
                        if len(c) < len(nspv):
                            new_raw_mods.append([variant, nspv, c, 1])
                        else:
                            new_raw_mods.append([variant, nspv, nspv, 0])
                    else:
                        new_raw_mods.append([variant, nspv, blob, codec])
                else:
                    new_raw_mods.append([variant, spv, blob, codec])

            if not ok or shader_prom == 0:
                continue

            stats[(stage, "shaders")] += 1
            stats[(stage, "modules")] += shader_mods
            stats[(stage, "shuffles")] += shader_prom

            if apply_changes:
                h["modules"] = [[var, len(spv), len(blob), codec] for var, spv, blob, codec in new_raw_mods]
                j = json.dumps(h, separators=(",", ":")).encode()
                tmp = p + ".tmp"
                with open(tmp, "wb") as f:
                    f.write(b"DMVKRES1" + struct.pack("<I", len(j)) + j)
                    for _, _, blob, _ in new_raw_mods:
                        f.write(blob)
                os.replace(tmp, p)
    finally:
        try:
            os.rmdir(tmpdir)
        except OSError:
            pass
    return stats, val_ok, val_fail, rw_err, details


def run_lib_mode(args):
    lib = pathlib.Path(args.lib)
    only = {int(x, 16) for x in args.only.split(",")} if args.only else None
    dump_dir = pathlib.Path(args.dump_override) if args.dump_override else None
    if dump_dir:
        dump_dir.mkdir(parents=True, exist_ok=True)

    t0 = time.time()
    work = []
    with open(lib, "rb") as f:
        hdr = f.read(128)
        ec, eo, bc, bo, mc, mo, blob_off, blob_sz = struct.unpack_from("<IIIIIIQQ", hdr, 72)
        f.seek(eo)
        ent_buf = f.read(ec * 64)
        f.seek(mo)
        mod_buf = f.read(mc * 16)

        for i in range(ec):
            rec = struct.unpack_from("<QQBBHIIHH3HBBIIIIII", ent_buf, i * 64)
            key, stage, mcnt, flags, midx = rec[0], rec[2], rec[3], rec[4], rec[5]
            if only and key not in only:
                continue
            if not (flags & 4):
                continue
            for mi in range(mcnt):
                off, sz, stored, var, codec, off_hi = struct.unpack_from("<IIIBBH", mod_buf, (midx + mi) * 16)
                f.seek(blob_off + ((off_hi << 32) | off))
                raw = f.read(stored)
                spv = zstd.decompress(raw) if codec == 1 else raw
                new_spv, nprom, db, da = patch_spv(spv)
                if nprom > 0:
                    work.append((key, stage, var, nprom, db, da, new_spv))
                    if dump_dir:
                        (dump_dir / f"{key:016x}_{var}.spv").write_bytes(new_spv)

    print(
        f"Scanned {lib.name} in {time.time()-t0:.2f}s: {len(work)} modules patched, "
        f"{sum(x[3] for x in work)} shuffles promoted to pure SSA.",
        flush=True,
    )
    if args.spirv_val and work:
        t1 = time.time()
        ok_cnt = 0
        fail_list = []
        with ThreadPoolExecutor(max_workers=args.jobs) as ex:
            futs = {ex.submit(validate_spv, x[6], args.spirv_val): x for x in work}
            for fut in as_completed(futs):
                key, stage, var, nprom, db, da, _ = futs[fut]
                ok, err = fut.result()
                if ok:
                    ok_cnt += 1
                else:
                    fail_list.append((key, var, err))
        print(
            f"spirv-val --target-env vulkan1.3: {ok_cnt}/{len(work)} PASS, {len(fail_list)} FAIL ({time.time()-t1:.2f}s)",
            flush=True,
        )
        for key, var, err in fail_list[:10]:
            print(f"  FAIL {key:016x} v{var}: {err}", flush=True)
        if fail_list:
            sys.exit(1)

    for key, stage, var, nprom, db, da, new_spv in sorted(work, key=lambda x: -x[3])[:15]:
        print(f"  {key:016x} stage={stage} v{var}: promoted={nprom} (direct {db}->{da}), size={len(new_spv)} B")
    if dump_dir:
        print(f"Wrote {len(work)} override .spv file(s) to {dump_dir}")


def run_res_mode(args):
    t0 = time.time()
    want_stages = {s.strip() for s in args.stages.split(",") if s.strip()}
    only = {x.strip().lower() for x in args.only.split(",")} if args.only else None
    idx = json.load(open(args.index, "r", encoding="utf-8"))
    items = []
    for k, e in idx["shaders"].items():
        if not isinstance(e, dict):
            continue
        if only and k.lower() not in only:
            continue
        st = e.get("stage", "")
        if want_stages and st not in want_stages:
            continue
        items.append((k, st))

    print(
        f"Scanning {len(items)} {sorted(want_stages)} shaders in {args.res_dir} "
        f"(apply={args.apply}, jobs={args.jobs}, spirv_val={bool(args.spirv_val)})...",
        flush=True,
    )
    n = max(1, args.jobs)
    chunks = [(items[i::n], args.res_dir, args.spirv_val, args.apply) for i in range(n)]

    tot_stats = Counter()
    tot_val = 0
    all_val_fail = []
    all_rw_err = []
    all_details = []
    with ProcessPoolExecutor(max_workers=n) as ex:
        for st, vok, vfail, rerr, det in ex.map(process_res_chunk, chunks):
            tot_stats.update(st)
            tot_val += vok
            all_val_fail.extend(vfail)
            all_rw_err.extend(rerr)
            all_details.extend(det)

    print(f"Done in {time.time()-t0:.2f}s:", flush=True)
    for k, v in sorted(tot_stats.items()):
        print(f"  {k}: {v}", flush=True)
    print(
        f"spirv-val --target-env vulkan1.3: {tot_val} PASS, {len(all_val_fail)} FAIL; rewrite_errors={len(all_rw_err)}",
        flush=True,
    )
    for nprom, key, stage, var, db, da, sz in sorted(all_details, reverse=True)[:10]:
        print(f"  {key} ({stage} v{var}): promoted={nprom} (direct {db}->{da}), size={sz} B", flush=True)
    for x in all_val_fail[:10]:
        print("  VAL_FAIL:", x, flush=True)
    for x in all_rw_err[:10]:
        print("  RW_ERR:", x, flush=True)
    if all_val_fail or all_rw_err:
        sys.exit(2)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lib", help="Optional dmsh_vk.lib path for dry-run / dump-override mode")
    ap.add_argument("--dump-override", help="Directory to write <key>_<var>.spv override files (lib mode)")
    ap.add_argument("--only", help="Optional comma-separated hex keys to process")
    ap.add_argument("--res-dir", default=r"d:\playground\swap2-hotwheels\work\pack\shaders\lib\v-56169c5a249b\results")
    ap.add_argument("--index", default=r"d:\playground\swap2-hotwheels\work\pack\shaders\lib\v-56169c5a249b\index.json")
    ap.add_argument("--spirv-val", default=r"d:\playground\swap2-hotwheels\tools\spirv-val.exe")
    ap.add_argument("--stages", default="cs,ps", help="Comma-separated stages to scan in res-dir mode (default: cs,ps)")
    ap.add_argument("--apply", action="store_true", help="Write patched .r files in-place (res-dir mode)")
    ap.add_argument("--jobs", type=int, default=12)
    args = ap.parse_args()

    if args.lib:
        run_lib_mode(args)
    else:
        run_res_mode(args)


if __name__ == "__main__":
    main()
