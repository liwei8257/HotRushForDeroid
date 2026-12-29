#!/usr/bin/env python3
"""Audit ALL FETCH1D bindings in work\\pack\\android-pack\\shaders\\v-ae007b6c56ae\\dmsh_vk.lib:
Verify how many have 100% pure (x & 16383, x >> 14) OpImageFetch uses (0 sample/query/other fetches)
and are 100% cleanly convertible to zero-copy VK_DESCRIPTOR_TYPE_UNIFORM_TEXEL_BUFFER (KIND_IMG_UBO + OpTypeImage Buffer)!
"""
import struct, sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from backports import zstd

LIB_PATH = Path(r"d:\playground\swap2-hotwheels\work\pack\android-pack\shaders\v-ae007b6c56ae\dmsh_vk.lib")

OpTypeInt = 21
OpTypeImage = 25
OpTypeSampledImage = 27
OpTypePointer = 32
OpConstant = 43
OpVariable = 59
OpLoad = 61
OpDecorate = 71
OpCompositeConstruct = 80
OpImageFetch = 95
OpImage = 100
OpBitcast = 124
OpShiftRightLogical = 194
OpShiftRightArithmetic = 195
OpBitwiseAnd = 199

def check_batch(items):
    # items: list of (stage, spv_bytes, [(binding, dim, kind, desc, flags), ...])
    stats = Counter()
    examples_impure = []
    for st, spv, bnds in items:
        ws = struct.unpack(f"<{len(spv)//4}I", spv)
        binding_of = {}
        int_types = set()
        const_val = {}
        img_tys = {}
        simg_tys = {}
        ptr_pointee = {}
        uc_vars = {}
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
            elif op == OpConstant and wc >= 4 and ws[i+1] in int_types:
                const_val[ws[i+2]] = ws[i+3]
            elif op == OpTypeImage and wc >= 9:
                img_tys[ws[i+1]] = (ws[i+2], ws[i+3], ws[i+4], ws[i+5], ws[i+6], ws[i+7], ws[i+8])
            elif op == OpTypeSampledImage and wc >= 3:
                simg_tys[ws[i+1]] = ws[i+2]
            elif op == OpTypePointer and wc >= 4:
                ptr_pointee[ws[i+1]] = ws[i+3]
            elif op == OpVariable and wc >= 4 and ws[i+3] == 0:
                uc_vars[ws[i+2]] = ws[i+1]
            elif op >= 57 and op not in (71, 72):
                if op not in (62, 99, 246, 247, 248, 249, 250, 251, 252, 253, 254, 255) and wc >= 3:
                    defs[ws[i+2]] = (op, ws[i+1], ws[i+3:i+wc])
                    for a in ws[i+3:i+wc]:
                        uses.setdefault(a, []).append((op, ws[i+2], ws[i+3:i+wc]))
                else:
                    for a in ws[i+1:i+wc]:
                        uses.setdefault(a, []).append((op, 0, ws[i+1:i+wc]))
            i += wc

        def unwrap_bc(nid):
            while nid in defs and defs[nid][0] == OpBitcast:
                nid = defs[nid][2][0]
            return nid

        want = {b[0] for b in bnds}
        for vid, pty in uc_vars.items():
            b = binding_of.get(vid)
            if b not in want: continue
            simg = ptr_pointee.get(pty)
            ity = simg_tys.get(simg, simg)
            it = img_tys.get(ity)
            if not it or it[1] != 1 or it[2] != 0 or it[3] != 0 or it[4] != 0 or it[5] != 1:
                stats[(st, "bad_img_type")] += 1
                continue
            pure = True
            fetches = 0
            reason = None
            for uop, ures, uops in uses.get(vid, ()):
                if uop != OpLoad:
                    pure = False; reason = f"var_use_{uop}"; break
                for u2op, u2res, u2ops in uses.get(ures, ()):
                    if simg in simg_tys:
                        if u2op != OpImage:
                            pure = False; reason = f"simg_use_{u2op}"; break
                        img_val = u2res
                    else:
                        img_val = ures
                    for u3op, u3res, u3ops in (uses.get(img_val, ()) if simg in simg_tys else [(u2op, u2res, u2ops)]):
                        if u3op != OpImageFetch:
                            pure = False; reason = f"img_use_{u3op}"; break
                        # Check coord is CompositeConstruct(x & 16383, x >> 14) with same base x
                        cd = defs.get(u3ops[1])
                        if not cd or cd[0] != OpCompositeConstruct or len(cd[2]) != 2:
                            pure = False; reason = "coord_not_cc"; break
                        dx_id = unwrap_bc(cd[2][0])
                        dy_id = unwrap_bc(cd[2][1])
                        dx = defs.get(dx_id)
                        dy = defs.get(dy_id)
                        if not dx or dx[0] != OpBitwiseAnd or not dy or dy[0] not in (OpShiftRightLogical, OpShiftRightArithmetic):
                            pure = False; reason = "coord_not_and_shr"; break
                        # Identify x from dx and dy
                        if const_val.get(dx[2][1]) == 16383: x1 = dx[2][0]
                        elif const_val.get(dx[2][0]) == 16383: x1 = dx[2][1]
                        else: pure = False; reason = "and_not_16383"; break
                        if const_val.get(dy[2][1]) != 14:
                            pure = False; reason = "shr_not_14"; break
                        x2 = dy[2][0]
                        if unwrap_bc(x1) != unwrap_bc(x2):
                            pure = False; reason = "x_mismatch"; break
                        fetches += 1
                    if not pure: break
                if not pure: break
            if pure and fetches > 0:
                stats[(st, "pure_tbuf_ok")] += 1
            else:
                stats[(st, f"impure_{reason or 'zero'}")] += 1
                if len(examples_impure) < 5:
                    examples_impure.append((st, b, reason))
    return stats, examples_impure

def main():
    lib = LIB_PATH.read_bytes()
    ec, eo, bc, bo, mc, mo = struct.unpack_from("<6I", lib, 72)
    blob_off, blob_sz = struct.unpack_from("<2Q", lib, 96)
    stages = {0: "VS", 1: "TCS", 2: "TES", 3: "GS", 4: "FS", 5: "CS", 6: "TS", 7: "MS"}

    work = []
    for i in range(ec):
        off = eo + i * 64
        st = lib[off + 16]
        m0 = struct.unpack_from("<I", lib, off + 20)[0]
        b0 = struct.unpack_from("<I", lib, off + 24)[0]
        bn = struct.unpack_from("<H", lib, off + 28)[0]
        f1d = []
        for j in range(bn):
            boff = bo + (b0 + j) * 24
            kind, desc, bnd, bset, flags, cnt, reg, boff2, skind, dim = struct.unpack_from("<BBHBBHhHBB", lib, boff)
            if flags & 4:
                f1d.append((bnd, dim, kind, desc, flags))
        if not f1d: continue
        # read base module (m0)
        moff = mo + m0 * 16
        d_off, d_sz, d_st, var, codec, off_hi = struct.unpack_from("<3IBBH", lib, moff)
        abs_off = blob_off + (off_hi << 32 | d_off)
        raw = lib[abs_off:abs_off + d_st]
        spv = zstd.decompress(raw) if codec == 1 else raw
        work.append((stages.get(st, str(st)), spv, f1d))

    print(f"Checking {len(work)} shaders with FETCH1D bindings...")
    chunks = [work[i::12] for i in range(12)]
    total = Counter()
    ex = []
    with ProcessPoolExecutor(max_workers=12) as pool:
        for st, e in pool.map(check_batch, chunks):
            total.update(st)
            ex.extend(e)
    for k, v in sorted(total.items()):
        print(f"  {k}: {v}")
    if ex:
        print("  Impure examples:", ex[:10])

if __name__ == "__main__":
    main()
