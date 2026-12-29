#!/usr/bin/env python3
"""Fast parallel SPIR-V scanner over dmsh_vk.lib for:
1) Graphics (vs/ps/gs) TEX_UBO 2D float images whose OpImageFetch results are ONLY consumed by OpBitcast f32->i32/u32
2) Any-stage TEX_UBO 2D images fetched with wrapped 1D coords (x & 0x3FFF, x >> 14) -> BF_FETCH1D
"""
import collections
import concurrent.futures as cf
import json
import mmap
import struct
import sys
import time
from pathlib import Path
from backports import zstd

sys.path.insert(0, r'd:\playground\swap2-hotwheels\Swap2-Native\dm\gfx\tools')
import vk_android_spv as spv

LIB = Path(r'd:\playground\swap2-hotwheels\work\pack\shaders\lib\v-56169c5a249b\dmsh_vk.lib')
IDX_PATH = Path(r'd:\playground\swap2-hotwheels\work\pack\shaders\lib\v-56169c5a249b\index.json')

OP_LOAD = 61
OP_IMAGE = 100
OP_IMAGE_FETCH = 95
OP_COMPOSITE_EXTRACT = 81
OP_BITCAST = 124
OP_BITWISE_AND = 199
OP_SHIFT_RIGHT_LOG = 194
OP_SHIFT_RIGHT_ARITH = 195
OP_COMPOSITE_CONSTRUCT = 80
OP_TYPE_INT = 21
OP_TYPE_VECTOR = 23
OP_CONSTANT = 43
OP_DECORATE = 71


def scan_chunk(jobs):
    u_out, f1_out, spot = [], [], {}
    with open(LIB, 'rb') as f:
        d = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
        for key, stg, src, at, stored, codec, binds in jobs:
            raw = d[at:at + stored]
            if codec == 1:
                raw = zstd.decompress(raw)
            # Fast word scan (no full spv.Module overhead!): check if OpImageFetch (95) even exists
            words = memoryview(raw).cast('I')
            nw = len(words)
            # Parse instructions in one linear pass
            decos = {}   # id -> {dec: val}
            int_types = set()
            vec_elem = {}
            consts = {}
            defs = {}
            uses = collections.defaultdict(list)
            i = 5
            has_fetch = False
            while i < nw:
                w0 = words[i]
                ln = w0 >> 16
                op = w0 & 0xFFFF
                if op == OP_IMAGE_FETCH:
                    has_fetch = True
                if op == OP_DECORATE and ln >= 4:
                    dec = words[i + 2]
                    if dec in (33, 34):
                        decos.setdefault(words[i + 1], {})[dec] = words[i + 3]
                elif op == OP_TYPE_INT and ln >= 4:
                    int_types.add(words[i + 1])
                elif op == OP_TYPE_VECTOR and ln >= 4:
                    vec_elem[words[i + 1]] = words[i + 2]
                elif op == OP_CONSTANT and ln >= 4:
                    consts[words[i + 2]] = words[i + 3]
                elif op in (OP_LOAD, OP_IMAGE, OP_IMAGE_FETCH, OP_COMPOSITE_EXTRACT, OP_BITCAST, OP_BITWISE_AND, OP_SHIFT_RIGHT_LOG, OP_SHIFT_RIGHT_ARITH, OP_COMPOSITE_CONSTRUCT):
                    ins = tuple(words[i:i + ln])
                    defs[ins[2]] = ins
                    if op == OP_LOAD:
                        uses[ins[3]].append(ins)
                    elif op == OP_IMAGE:
                        uses[ins[3]].append(ins)
                    elif op == OP_IMAGE_FETCH:
                        uses[ins[3]].append(ins)
                    elif op == OP_COMPOSITE_EXTRACT:
                        uses[ins[3]].append(ins)
                    elif op == OP_BITCAST:
                        uses[ins[3]].append(ins)
                elif op in (87, 88, 89, 90, 91, 92, 93, 94, 96, 97, 98, 99, 103, 104, 105, 106, 313):
                    # Other image ops referencing image/sampled-image at operand 3 (or 1 for ImageWrite)
                    ins = tuple(words[i:i + ln])
                    uses[ins[1] if op == 99 else ins[3]].append(ins)
                else:
                    # Record non-bitcast consumers of fetch/extract results (for all_bc check)
                    if has_fetch and ln >= 4:
                        ins = tuple(words[i:i + ln])
                        # operands after result id
                        start_op = 1 if op in (62, 249, 250, 251, 253, 254) else 3
                        for k in range(start_op, ln):
                            oid = ins[k]
                            if oid in defs and (defs[oid][0] & 0xFFFF) in (OP_IMAGE_FETCH, OP_COMPOSITE_EXTRACT):
                                uses[oid].append(ins)
                i += ln
            if not has_fetch:
                continue
            by_bind = {dc[33]: vid for vid, dc in decos.items() if dc.get(34) == 0 and 33 in dc}

            def is_int_ty(ty):
                return ty in int_types or vec_elem.get(ty) in int_types

            u_hits, f1_hits = [], []
            for binding, name in binds:
                vid = by_bind.get(binding)
                if not vid:
                    continue
                fetches = []
                non_fetch = False
                for u in uses.get(vid, ()):
                    if (u[0] & 0xFFFF) != OP_LOAD:
                        continue
                    for u2 in uses.get(u[2], ()):
                        op2 = u2[0] & 0xFFFF
                        if op2 == OP_IMAGE:
                            for u3 in uses.get(u2[2], ()):
                                op3 = u3[0] & 0xFFFF
                                if op3 == OP_IMAGE_FETCH:
                                    fetches.append(u3)
                                elif op3 not in (103, 104, 105, 106):
                                    non_fetch = True
                        elif op2 == OP_IMAGE_FETCH:
                            fetches.append(u2)
                        elif op2 not in (103, 104, 105, 106):
                            non_fetch = True
                if not fetches or non_fetch:
                    continue
                is_f1 = False
                for fe in fetches:
                    coord = defs.get(fe[4])
                    if coord and (coord[0] & 0xFFFF) == OP_COMPOSITE_CONSTRUCT and len(coord) >= 5:
                        cx, cy = defs.get(coord[3]), defs.get(coord[4])
                        if cx and cy and (cx[0] & 0xFFFF) == OP_BITWISE_AND and (cy[0] & 0xFFFF) in (OP_SHIFT_RIGHT_LOG, OP_SHIFT_RIGHT_ARITH):
                            if (consts.get(cx[4]) == 0x3FFF or consts.get(cx[3]) == 0x3FFF) and consts.get(cy[4]) == 14:
                                is_f1 = True
                                break
                if is_f1:
                    f1_hits.append((binding, name))
                if stg != 'cs':
                    all_bc, saw_bc = True, False
                    for fe in fetches:
                        for fu in uses.get(fe[2], ()):
                            fop = fu[0] & 0xFFFF
                            if fop == OP_COMPOSITE_EXTRACT:
                                for eu in uses.get(fu[2], ()):
                                    if (eu[0] & 0xFFFF) == OP_BITCAST and is_int_ty(eu[1]):
                                        saw_bc = True
                                    else:
                                        all_bc = False
                            elif fop == OP_BITCAST and is_int_ty(fu[1]):
                                saw_bc = True
                            else:
                                all_bc = False
                    if saw_bc and all_bc:
                        u_hits.append((binding, name, is_f1))
            if u_hits:
                u_out.append((key, stg, src, u_hits))
            if f1_hits:
                f1_out.append((key, stg, src, f1_hits))
            if key in ('4dd87ffbbbd7bc24', '60ac2962f0c345b0', '4088316610fc8b84', '016a3350bb52b81a', '2cc04610ad5f94ea'):
                spot[key] = (stg, src, u_hits, f1_hits)
        d.close()
    return u_out, f1_out, spot


def main():
    t0 = time.monotonic()
    idx = json.loads(IDX_PATH.read_text(encoding='utf-8'))['shaders']
    jobs = []
    with open(LIB, 'rb') as f:
        d = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
        _, _, _, _, _, _, ne, eo, _, _, _, mo, blob_off, _, _, _ = struct.unpack_from('<II16s16s16s16sIIIIIIQQHH', d, 0)
        for i in range(ne):
            key_u64, _, _, _, _, m0, _, _ = struct.unpack_from('<QQBBHIIH', d, eo + 64 * i)
            key = f'{key_u64:016x}'
            meta = idx[key]
            binds = [(b['binding'], b['name']) for b in meta['bindings']
                     if b.get('kind') == 'tex_ubo' and b.get('dim') and b['dim']['dim'] == 1
                     and not b['dim']['array'] and not b['dim']['depth'] and not b['dim']['type']]
            if not binds:
                continue
            off, _, stored, _, codec, off_hi = struct.unpack_from('<IIIBBH', d, mo + 16 * m0)
            jobs.append((key, meta['stage'], meta['source'], blob_off + (off | (off_hi << 32)), stored, codec, binds))
        d.close()

    n_workers = 16
    chunks = [jobs[i::n_workers] for i in range(n_workers)]
    u_all, f1_all, spot_all = [], [], {}
    with cf.ProcessPoolExecutor(n_workers) as ex:
        for u, f1, sp in ex.map(scan_chunk, chunks):
            u_all.extend(u)
            f1_all.extend(f1)
            spot_all.update(sp)

    print(f'Scanned {len(jobs)} shaders in {time.monotonic() - t0:.2f}s')
    print(f'Graphics UINT-bitcast-only TEX_UBO: {len(u_all)} shaders ({sum(len(x[3]) for x in u_all)} bindings)')
    print('  by stage:', dict(collections.Counter(x[1] for x in u_all)))
    print('  with fetch1d=False:', sum(1 for x in u_all for b in x[3] if not b[2]), 'with fetch1d=True:', sum(1 for x in u_all for b in x[3] if b[2]))
    print('  sample:', u_all[:8])
    print(f'TEX_UBO FETCH1D (&0x3fff, >>14): {len(f1_all)} shaders ({sum(len(x[3]) for x in f1_all)} bindings)')
    print('  by stage:', dict(collections.Counter(x[1] for x in f1_all)))
    print('  sample:', f1_all[:8])
    print('Spot-checks:')
    for k, v in sorted(spot_all.items()):
        print(f'  {k}: stage={v[0]} src={v[1]} uint_hits={v[2]} f1_hits={v[3]}')

    out = Path(r'd:\playground\swap2-hotwheels\work\pack\uint_fetch1d_scan.json')
    out.write_text(json.dumps({'uint': u_all, 'fetch1d': f1_all}, indent=1), encoding='utf-8')
    print('Wrote', out)


if __name__ == '__main__':
    main()
