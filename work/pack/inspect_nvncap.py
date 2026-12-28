#!/usr/bin/env python3
"""Offline inspector for work/verify/garage.nvncap (Swap2-Native NVNCAP v1, CAP_RAW)."""
import struct
from collections import defaultdict

CAP_PATH = r'C:\Users\Wei\Desktop\hotapk\work\verify\garage.nvncap'
OPS = [
    'OP_END', 'OP_JUMP', 'OP_BEGIN', 'OP_CALL',
    'OP_SIGNAL_EVENT', 'OP_REPORT_COUNTER', 'OP_COPY_B2B', 'OP_UPDATE_UB',
    'OP_SET_RT', 'OP_CLEAR_COLOR', 'OP_CLEAR_DS', 'OP_VIEWPORTS', 'OP_SCISSOR', 'OP_DEPTH_RANGE',
    'OP_BIND_PROGRAM', 'OP_BIND_STATE', 'OP_BIND_VATTR', 'OP_BIND_VSTREAM', 'OP_BIND_VBUF',
    'OP_BIND_UBO', 'OP_BIND_SSBO', 'OP_BIND_TEX', 'OP_BIND_SAMP',
    'OP_STENCIL', 'OP_POLY_OFFSET', 'OP_DRAW', 'OP_DRAW_IDX', 'OP_DISPATCH', 'OP_BARRIER',
    'OP_SET_TEX_POOL', 'OP_SET_SAMP_POOL', 'OP_COPY_B2T', 'OP_COPY_STRIDE', 'OP_BLEND_COLOR',
    'OP_COPY_T2B', 'OP_BIND_IMG', 'OP_COPY_T2T', 'OP_RESET_COUNTER', 'OP_CLEAR_TEX', 'OP_CLEAR_BUF',
    'OP_DEPTH_CLAMP', 'OP_RENDER_COND', 'OP_FENCE_SYNC', 'OP_TF_BIND', 'OP_TF_STATE', 'OP_RAST_DISCARD',
    'OP_VP_SWIZZLE', 'OP_BIND_TEX1', 'OP_PRIM_RESTART', 'OP_BIND_UBO_SMALL', 'OP_BIND_VBUF1',
    'OP_DRAW_TEX', 'OP_ALPHA_REF', 'OP_PUSH_CONST',
    'OP_WAIT_EVENT', 'OP_WAIT_SYNC', 'OP_DLSS', 'OP_DEPTH_BOUNDS', 'OP_SRATE_IMG', 'OP_SRATE_PAL',
]
CMP = {0: '0', 1: 'NEVER', 2: 'LESS', 3: 'EQUAL', 4: 'LEQUAL', 5: 'GREATER', 6: 'NOTEQUAL', 7: 'GEQUAL', 8: 'ALWAYS'}
SOP = {0: '0', 1: 'KEEP', 2: 'ZERO', 3: 'REPLACE', 4: 'INCR', 5: 'DECR', 6: 'INVERT', 7: 'INCR_WRAP', 8: 'DECR_WRAP'}


def decode_addr(v):
    if (v >> 56) == 0xCA:
        return ((v >> 36) & 0xFFFFF, v & 0xFFFFFFFFF)
    return None


def main():
    regn_meta = {}   # id -> (kind, old_lo, size, file_off)
    segs = {}        # seg_idx -> bytes
    subms = []       # list of (submit, [seg_idx])
    progs = {}       # idx -> dict
    tobj = {}        # idx -> (serial, w, h, fmt, mem_enc)
    pdifs = defaultdict(list)  # submit -> list of (regn, off, data)

    with open(CAP_PATH, 'rb') as f:
        f.read(16)
        while True:
            hdr = f.read(32)
            if len(hdr) < 32:
                break
            tag = hdr[:4].decode('latin1')
            codec, raw, stored, submit, _ = struct.unpack_from('<IQQII', hdr, 4)
            pos = f.tell()
            if tag == 'REGN':
                rid, kind, old_lo, sz = struct.unpack('<IIQQ', f.read(24))
                regn_meta[rid] = (kind, old_lo, sz, pos + 24)
                f.seek(pos + stored)
            elif tag == 'SEGM':
                data = f.read(stored)
                sidx, slen = struct.unpack_from('<II', data, 0)
                segs[(submit, sidx)] = data[8:8 + slen]
            elif tag == 'SUBM':
                data = f.read(stored)
                n = struct.unpack_from('<I', data, 0)[0]
                sids = list(struct.unpack_from(f'<{n}I', data, 4))
                subms.append((submit, sids))
            elif tag == 'PROG':
                data = f.read(stored)
                # cap_prog: u32 index, u32 nstage, u64 serial, u8 key[6][8], u8 ok, u8 pad[7], u64 iface[6]
                psz = 4 + 4 + 8 + 48 + 8 + 48
                for off in range(0, len(data), psz):
                    idx, nst, ser = struct.unpack_from('<IIQ', data, off)
                    keys = [data[off + 16 + i * 8:off + 24 + i * 8][::-1].hex() for i in range(6)]
                    ok = data[off + 64]
                    progs[idx] = dict(nstage=nst, serial=ser, keys=keys, ok=ok)
            elif tag == 'TOBJ':
                data = f.read(stored)
                # {u32 idx, u32 0, tex_t(128)}
                stride = 8 + 128
                for off in range(0, len(data), stride):
                    idx = struct.unpack_from('<I', data, off)[0]
                    t = data[off + 8:off + 136]
                    # tex_t: u32 magic, nvn_texdesc d (offset 4), ..., mem at 88, pool at 96, serial at 120
                    fmt = struct.unpack_from('<I', t, 28)[0] if len(t) >= 32 else 0
                    w, h = struct.unpack_from('<II', t, 16)
                    mem = struct.unpack_from('<Q', t, 88)[0]
                    ser = struct.unpack_from('<Q', t, 120)[0]
                    tobj[idx] = (ser, w, h, fmt, mem)
            elif tag == 'PDIF':
                data = f.read(stored)
                o = 0
                while o + 24 <= len(data):
                    rid, _, roff, rlen = struct.unpack_from('<IIQQ', data, o)
                    o += 24
                    pdifs[submit].append((rid, roff, data[o:o + rlen]))
                    o += rlen
            elif tag == 'END ':
                break
            else:
                f.seek(pos + stored)

        def read_mem(enc, n):
            da = decode_addr(enc)
            if not da:
                return None
            rid, roff = da
            if rid not in regn_meta:
                return None
            _, _, sz, foff = regn_meta[rid]
            if roff + n > sz:
                n = max(0, sz - roff)
            f.seek(foff + roff)
            return f.read(n)

        def read_old_addr(addr, n):
            for rid, (kind, old_lo, sz, foff) in regn_meta.items():
                if old_lo <= addr < old_lo + sz:
                    roff = addr - old_lo
                    f.seek(foff + roff)
                    return (rid, roff, f.read(min(n, sz - roff)))
            return None

        # Walk all submits in order and track state
        state = {
            'ds': None, 'poly': None, 'st_ref': [0, 0], 'st_vmask': [0xFF, 0xFF], 'st_wmask': [0xFF, 0xFF],
            'vp': None, 'sc': None, 'dr': (0, 1), 'prog': None, 'chmask': None, 'color': None,
            'vattr': {}, 'vstream': {}, 'vbuf': {}, 'ubo': {}, 'ssbo': {}, 'rt': None,
            'dbnd': None, 'dclamp': None, 'rcond': None, 'rast_discard': 0,
        }
        draw_num = 0
        pass_clears = []
        shown_draws = 0
        for sub, sids in subms:
            for sid in sids:
                buf = segs.get((sub, sid), b'')
                o = 0
                while o + 8 <= len(buf):
                    op, sz = struct.unpack_from('<II', buf, o)
                    if sz < 8 or o + sz > len(buf):
                        break
                    pl = buf[o + 8:o + sz]
                    o += sz
                    if op == 0:  # OP_END
                        break
                    name = OPS[op] if op < len(OPS) else f'OP_{op}'
                    if name == 'OP_CLEAR_DS':
                        d, dm, st, sm = struct.unpack_from('<fiIi', pl, 0)
                        print(f'[sub {sub}] CLEAR_DS depth={d} dmask={dm} stencil={st} smask={sm:#x} (rt={state["rt"]})')
                    elif name == 'OP_CLEAR_COLOR':
                        idx, msk, r, g, b, a = struct.unpack_from('<ii4f', pl, 0)
                        if idx == 0:
                            pass_clears.append((sub, idx, msk, (r, g, b, a)))
                    elif name == 'OP_SET_RT':
                        nrt = struct.unpack_from('<i', pl, 0)[0]
                        c_ids = [struct.unpack_from('<Q', pl, 8 + i * 8)[0] for i in range(nrt)]
                        dp = struct.unpack_from('<Q', pl, 200)[0]
                        state['rt'] = (nrt, [(x & 0xFFFF) for x in c_ids], dp & 0xFFFF if dp else 0)
                    elif name == 'OP_BIND_STATE':
                        kind = struct.unpack_from('<i', pl, 0)[0]
                        bs = pl[4:]
                        if kind == 4:  # poly
                            w = struct.unpack_from('<I', bs, 0)[0]
                            state['poly'] = dict(cull=w & 3, front=(w >> 2) & 1, mode=(w >> 3) & 3, off=(w >> 5) & 7)
                        elif kind == 5:  # ds
                            w = struct.unpack_from('<Q', bs, 0)[0]
                            state['ds'] = dict(
                                dt=w & 1, dw=(w >> 1) & 1, df=(w >> 2) & 15,
                                st=(w >> 6) & 1, sf_f=(w >> 7) & 15, sf_b=(w >> 11) & 15,
                                fail_f=(w >> 15) & 15, zfail_f=(w >> 19) & 15, zpass_f=(w >> 23) & 15,
                                fail_b=(w >> 27) & 15, zfail_b=(w >> 31) & 15, zpass_b=(w >> 35) & 15,
                            )
                        elif kind == 1:
                            w = struct.unpack_from('<I', bs, 0)[0]
                            state['color'] = dict(blend_en=w & 0xFF, logic=(w >> 8) & 15, alpha_func=(w >> 12) & 15)
                        elif kind == 2:
                            state['chmask'] = struct.unpack_from('<I', bs, 0)[0]
                    elif name == 'OP_STENCIL':
                        face, vm, wm, ref, which = struct.unpack_from('<5i', pl, 0)
                        for fi in ([0, 1] if face == 3 else ([0] if face == 1 else ([1] if face == 2 else []))):
                            if which == 0: state['st_vmask'][fi] = vm
                            elif which == 1: state['st_wmask'][fi] = wm
                            elif which == 2: state['st_ref'][fi] = ref
                    elif name == 'OP_VIEWPORTS':
                        first, n = struct.unpack_from('<2i', pl, 0)
                        if first == 0 and n >= 1:
                            state['vp'] = struct.unpack_from('<6f', pl, 8)
                    elif name == 'OP_SCISSOR':
                        state['sc'] = struct.unpack_from('<4i', pl, 0)
                    elif name == 'OP_DEPTH_RANGE':
                        state['dr'] = struct.unpack_from('<2f', pl, 0)
                    elif name == 'OP_DEPTH_BOUNDS':
                        state['dbnd'] = struct.unpack_from('<iff', pl, 0)
                    elif name == 'OP_DEPTH_CLAMP':
                        state['dclamp'] = struct.unpack_from('<i', pl, 0)[0]
                    elif name == 'OP_RENDER_COND':
                        mode, _, addr = struct.unpack_from('<iiQ', pl, 0)
                        state['rcond'] = (mode, addr)
                    elif name == 'OP_RAST_DISCARD':
                        state['rast_discard'] = struct.unpack_from('<i', pl, 0)[0]
                    elif name == 'OP_BIND_PROGRAM':
                        pptr, stages = struct.unpack_from('<Qi', pl, 0)
                        state['prog'] = (pptr & 0xFFFFFF, stages)
                    elif name == 'OP_BIND_VBUF1':
                        idx, vsz, addr = struct.unpack_from('<IIQ', pl, 0)
                        state['vbuf'][idx] = (addr, vsz)
                    elif name == 'OP_BIND_VBUF':
                        first, n = struct.unpack_from('<2i', pl, 0)
                        for i in range(n):
                            addr, vsz = struct.unpack_from('<QQ', pl, 8 + i * 16)
                            state['vbuf'][first + i] = (addr, vsz)
                    elif name == 'OP_BIND_VATTR':
                        first, n = struct.unpack_from('<2i', pl, 0)
                        for i in range(n):
                            state['vattr'][first + i] = struct.unpack_from('<I', pl, 8 + i * 4)[0]
                    elif name == 'OP_BIND_VSTREAM':
                        first, n = struct.unpack_from('<2i', pl, 0)
                        for i in range(n):
                            state['vstream'][first + i] = struct.unpack_from('<II', pl, 8 + i * 8)
                    elif name == 'OP_BIND_UBO_SMALL':
                        stg, idx, usz, addr = struct.unpack_from('<HHIQ', pl, 0)
                        state['ubo'][(stg, idx)] = (addr, usz)
                    elif name == 'OP_BIND_UBO':
                        stg, idx, addr, usz = struct.unpack_from('<iiQQ', pl, 0)
                        state['ubo'][(stg, idx)] = (addr, usz)
                    elif name == 'OP_DRAW_IDX':
                        prim, itype, cnt, bv, bi, inst = struct.unpack_from('<6i', pl, 0)
                        ibuf = struct.unpack_from('<Q', pl, 24)[0] if len(pl) >= 32 else 0
                        ind = struct.unpack_from('<Q', pl, 32)[0] if len(pl) >= 40 else 0
                        # Print first 15 draws AND any draw with nrt >= 4 (pass 0!)
                        pidx = state['prog'][0] if state['prog'] else -1
                        pinfo = progs.get(pidx, {})
                        vs = pinfo.get('keys', ['?']*6)[0]
                        fs = pinfo.get('keys', ['?']*6)[1]
                        if shown_draws < 10 or (state['rt'] and state['rt'][0] >= 4 and shown_draws < 25):
                            ds = state['ds'] or {}
                            ds_str = f"dt={ds.get('dt')} dw={ds.get('dw')} df={CMP.get(ds.get('df',0))} st={ds.get('st')} sf_f={CMP.get(ds.get('sf_f',0))}({SOP.get(ds.get('fail_f',0))}/{SOP.get(ds.get('zfail_f',0))}/{SOP.get(ds.get('zpass_f',0))}) sf_b={CMP.get(ds.get('sf_b',0))}"
                            print(f'\n[sub {sub} draw {draw_num}] vs={vs} fs={fs} prim={prim} itype={itype} cnt={cnt} inst={inst} bv={bv} bi={bi} rt={state["rt"]}')
                            print(f'  poly={state["poly"]} color={state["color"]} chmask={state["chmask"]}')
                            print(f'  ds: {ds_str} ref={state["st_ref"]} vmask={[hex(x) for x in state["st_vmask"]]} wmask={[hex(x) for x in state["st_wmask"]]}')
                            print(f'  vp={state["vp"]} dr={state["dr"]} sc={state["sc"]} dbnd={state["dbnd"]} dclamp={state["dclamp"]} rcond={state["rcond"]} rd={state["rast_discard"]}')
                            if ind:
                                raw_ind = read_mem(ind, 20)
                                if raw_ind and len(raw_ind) == 20:
                                    print('  INDIRECT 5xU32:', struct.unpack('<5I', raw_ind), f'(enc={ind:#x})')
                                else:
                                    print(f'  INDIRECT unreadable (enc={ind:#x})')
                            if ibuf and cnt > 0:
                                isz = 2 if itype == 1 else 4
                                raw_ib = read_mem(ibuf, min(cnt, 12) * isz)
                                if raw_ib:
                                    fmt = f'<{len(raw_ib)//isz}{"H" if isz==2 else "I"}'
                                    print(f'  IB first idx: {struct.unpack(fmt, raw_ib)}')
                            for vbi in (0, 1):
                                if vbi in state['vbuf']:
                                    va, vsz = state['vbuf'][vbi]
                                    raw_vb = read_mem(va, 48)
                                    if raw_vb:
                                        if vbi == 0:
                                            print(f'  VB0 first 12 floats ({decode_addr(va)}):', [round(x, 3) for x in struct.unpack('<12f', raw_vb)])
                                        else:
                                            print(f'  VB1 first 8 u32 ({decode_addr(va)}):', [hex(x) for x in struct.unpack('<8I', raw_vb[:32])])
                            # Check VS cbuf 0 (binding 1 -> GPUScene pointers!) and dump sbuf pointers!
                            u3 = state['ubo'].get((0, 0))
                            if u3:
                                uaddr, usz = u3
                                raw_u = read_mem(uaddr, min(usz or 64, 64))
                                if raw_u:
                                    b32 = raw_u[:32]
                                    print(f'  VS cbuf0 (usz={usz}):', [hex(x) for x in struct.unpack(f'<{len(b32)//4}I', b32)])
                            shown_draws += 1
                        draw_num += 1
                    elif name == 'OP_DRAW':
                        draw_num += 1

        print(f'\nTotal draws walked: {draw_num}; clears sample: {pass_clears[:5]}')
        # Also inspect the GPUScene sbufs from Run5: 0x40923c8200 (s0), 0x4064cb4000 (s1), 0x40609a2a00 (s2), 0x4090e40000 (ind), 0x4090e50018 (loc13)
        print('\n=== Direct region probe for Run5 addresses ===')
        for label, addr in [('ind', 0x4090e40000), ('loc13', 0x4090e50018), ('s0', 0x40923c8200), ('s1', 0x4064cb4000), ('s2', 0x40609a2a00)]:
            res = read_old_addr(addr, 64)
            if res:
                rid, roff, b = res
                print(f'  {label} {addr:#x} (regn {rid}+{roff:#x}): nonzero={sum(1 for x in b if x)}/{len(b)} u32={[hex(x) for x in struct.unpack("<8I", b[:32])]}')
            else:
                print(f'  {label} {addr:#x}: not in regns')


if __name__ == '__main__':
    main()
