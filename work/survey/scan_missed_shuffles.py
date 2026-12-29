import pathlib
import struct
from backports import zstd

LIB = pathlib.Path(r'd:\playground\swap2-hotwheels\work\pack\android-pack\shaders\v-ae007b6c56ae\dmsh_vk.lib')

def check_mod(spv):
    w = struct.unpack(f'<{len(spv)//4}I', spv)
    consts = {}; defs = {}; stores = {}; lane_var = 0
    shfls = []
    i = 5
    while i < len(w):
        wc = w[i] >> 16; op = w[i] & 0xFFFF
        if wc == 0: break
        ins = w[i:i+wc]
        if op == 71 and wc >= 4 and ins[2] == 11 and ins[3] == 41: lane_var = ins[1]
        elif op == 43 and wc >= 4: consts[ins[2]] = ins[3]
        elif op == 62 and wc >= 3: stores.setdefault(ins[1], []).append(ins[2])
        elif op in (61, 124, 197, 199) and wc >= 3: defs[ins[2]] = (op, ins[3:])
        elif op == 345: shfls.append(ins[5])
        i += wc
    if not shfls or not lane_var:
        return len(shfls), 0, 0

    def res(tid, allow_var, d=0):
        if d > 12: return None
        x = defs.get(tid)
        if not x: return None
        op, args = x
        if op == 124: return res(args[0], allow_var, d+1)
        if op == 61:
            ptr = args[0]
            if ptr == lane_var: return ('L',)
            if allow_var:
                sts = stores.get(ptr)
                if sts and len(sts) == 1: return res(sts[0], allow_var, d+1)
            return None
        if op == 199:
            a, b = args
            if b in consts and consts[b] == 0xffffffe0 and res(a, allow_var, d+1) == ('L',): return ('H', 0)
            if a in consts and consts[a] == 0xffffffe0 and res(b, allow_var, d+1) == ('L',): return ('H', 0)
            return None
        if op == 197:
            a, b = args
            if res(a, allow_var, d+1) == ('H', 0) and b in consts and consts[b] < 32: return ('H', consts[b])
            if res(b, allow_var, d+1) == ('H', 0) and a in consts and consts[a] < 32: return ('H', consts[a])
            return None
        return None

    direct = sum(1 for x in shfls if (r := res(x, False)) and r[0] == 'H')
    via_var = sum(1 for x in shfls if (r := res(x, True)) and r[0] == 'H')
    return len(shfls), direct, via_var

with open(LIB, 'rb') as f:
    hdr = f.read(128)
    ec, eo, bc, bo, mc, mo, blob_off, blob_sz = struct.unpack_from('<IIIIIIQQ', hdr, 72)
    f.seek(eo); ent_buf = f.read(ec * 64)
    f.seek(mo); mod_buf = f.read(mc * 16)

    missed = []
    sg_cnt = 0
    for i in range(ec):
        rec = struct.unpack_from('<QQBBHIIHH3HBBIIIIII', ent_buf, i*64)
        key, stage, mcnt, flags, midx = rec[0], rec[2], rec[3], rec[4], rec[5]
        if not (flags & 4):  # DMSH_VK_F_SUBGROUP
            continue
        sg_cnt += 1
        for mi in range(mcnt):
            off, sz, stored, var, codec, off_hi = struct.unpack_from('<IIIBBH', mod_buf, (midx+mi)*16)
            if var != 0: continue
            f.seek(blob_off + ((off_hi << 32) | off))
            raw = f.read(stored)
            spv = zstd.decompress(raw) if codec == 1 else raw
            tot, direct, via_var = check_mod(spv)
            if via_var > direct:
                missed.append((via_var - direct, tot, direct, via_var, stage, mcnt, key))

missed.sort(reverse=True)
print(f'Total F_SUBGROUP shaders: {sg_cnt}; shaders with var-spilled half-shuffles missed by vka_spv_shuffle_halves: {len(missed)}')
print(f'Total missed shuffles across library: {sum(x[0] for x in missed)}')
for diff, tot, direct, via_var, st, mc_, k in missed[:25]:
    print(f'  {k:016x} stage={st} mods={mc_} total={tot} direct={direct} via_var={via_var} (+{diff} newly fixable!)')
