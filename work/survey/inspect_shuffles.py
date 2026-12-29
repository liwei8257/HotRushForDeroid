import pathlib
import struct
from backports import zstd

LIB = pathlib.Path(r'd:\playground\swap2-hotwheels\work\pack\android-pack\shaders\v-ae007b6c56ae\dmsh_vk.lib')

def dump_shuffles(spv, label):
    w = struct.unpack(f'<{len(spv)//4}I', spv)
    defs = {}
    consts = {}
    i = 5
    shfls = []
    while i < len(w):
        wc = w[i] >> 16
        op = w[i] & 0xFFFF
        if wc == 0:
            break
        ins = w[i:i+wc]
        if op == 43 and wc >= 4:  # OpConstant
            consts[ins[2]] = ins[3]
            defs[ins[2]] = ('Const', ins[3])
        elif op in (51, 52, 54, 55, 61, 65, 81, 124, 128, 129, 130, 132, 133, 134, 169, 170, 171, 194, 195, 196, 197, 198, 199, 200, 201, 202, 203, 339, 345, 346, 347, 348):
            if wc >= 3:
                defs[ins[2]] = (op, ins[3:])
        if op == 345:  # OpGroupNonUniformShuffle
            # [op|wc, res_type, res_id, exec_scope, value, id]
            shfls.append((ins[2], ins[4], ins[5]))
        i += wc

    def fmt(tid, depth=0):
        if depth > 4:
            return f'%{tid}'
        if tid in consts:
            return f'{consts[tid]}'
        d = defs.get(tid)
        if not d:
            return f'%{tid}'
        op, args = d
        opn = {128:'IAdd', 130:'ISub', 199:'BitwiseOr', 200:'BitwiseXor', 201:'BitwiseAnd', 194:'ShiftR', 196:'ShiftL', 61:'Load', 169:'Select', 81:'Extract', 339:'Ballot'}.get(op, f'op{op}')
        return f'{opn}(' + ', '.join(fmt(a, depth+1) for a in args) + ')'

    print(f'=== {label}: {len(shfls)} OpGroupNonUniformShuffle ===')
    patterns = {}
    for rid, val, idx in shfls:
        s = fmt(idx)
        # normalize %ids to %X
        import re
        sn = re.sub(r'%\d+', '%X', s)
        patterns[sn] = patterns.get(sn, 0) + 1
    for p, c in sorted(patterns.items(), key=lambda x: -x[1])[:12]:
        print(f'  {c:4d}x  idx = {p}')
    # Print first 5 raw idx expressions
    for rid, val, idx in shfls[:5]:
        print(f'  sample: %{rid} = Shuffle(%{val}, {fmt(idx)})')

with open(LIB, 'rb') as f:
    hdr = f.read(128)
    ec, eo, bc, bo, mc, mo, blob_off, blob_sz = struct.unpack_from('<IIIIIIQQ', hdr, 72)
    f.seek(eo); ent_buf = f.read(ec * 64)
    f.seek(mo); mod_buf = f.read(mc * 16)
    want = {0x3dbb0b2e5a3c11e6: '3dbb0b2e5a3c11e6 (393K)', 0xb5dcb4db7ca90362: 'b5dcb4db7ca90362', 0x9f96e2f0a7ce836e: '9f96e2f0a7ce836e (TAAU_A)'}
    for i in range(ec):
        key = struct.unpack_from('<Q', ent_buf, i*64)[0]
        if key in want:
            rec = struct.unpack_from('<QQBBHIIHH3HBBIIIIII', ent_buf, i*64)
            mcnt, midx = rec[3], rec[5]
            for mi in range(mcnt):
                off, sz, stored, var, codec, off_hi = struct.unpack_from('<IIIBBH', mod_buf, (midx+mi)*16)
                f.seek(blob_off + ((off_hi << 32) | off))
                raw = f.read(stored)
                spv = zstd.decompress(raw) if codec == 1 else raw
                dump_shuffles(spv, f'{want[key]} v{var}')
