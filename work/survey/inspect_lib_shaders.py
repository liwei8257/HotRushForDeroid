import pathlib
import struct
from backports import zstd

LIB = pathlib.Path(r'd:\playground\swap2-hotwheels\work\pack\android-pack\shaders\v-ae007b6c56ae\dmsh_vk.lib')
TARGETS = [
    ('pass42_FS', 0x733f2349d87798db),
    ('disp01_1280x720', 0xd2cb3ad9e2c8c50f),
    ('disp02_1280x720+60x34', 0x79b07f43b32ee408),
    ('disp03_60x34', 0x5b329bfe72b123b6),
    ('disp04_TAAU_A', 0x9f96e2f0a7ce836e),
    ('disp05_TAAU_B', 0xbc8632d43ef3c9bc),
    ('disp06_TAAU_C', 0xd7fc090066aee316),
    ('disp07_TAAU_D', 0x705ac1fdc7991072),
    ('disp08_10x6_393K', 0x3dbb0b2e5a3c11e6),
    ('disp09_128x1_A', 0x7e0225fac0cb8dc1),
    ('disp10_128x1_B', 0xb5dcb4db7ca90362),
    ('disp11_16x2', 0x338fad0ea6ce3657),
    ('pass43_FS', 0xc1fbf87a488c85ac),
    ('pass43_VS', 0xd1cd2c364ece564d),
]

OP_NAMES = {
    87: 'SampleImp', 88: 'SampleExp', 89: 'SampleDrefImp', 90: 'SampleDrefExp',
    95: 'Fetch', 96: 'Gather', 97: 'DrefGather',
    98: 'ImgRead', 99: 'ImgWrite',
    224: 'CtrlBarrier', 225: 'MemBarrier',
    227: 'AtomicLoad', 228: 'AtomicStore', 229: 'AtomicXchg', 230: 'AtomicCAS',
    234: 'AtomicIAdd', 235: 'AtomicISub', 236: 'AtomicSMin', 237: 'AtomicUMin',
    238: 'AtomicSMax', 239: 'AtomicUMax', 240: 'AtomicAnd', 241: 'AtomicOr', 242: 'AtomicXor',
    246: 'LoopMerge',
    333: 'SG_Elect', 334: 'SG_All', 335: 'SG_Any',
    337: 'SG_Bcast', 338: 'SG_BcastFirst', 339: 'SG_Ballot',
    345: 'SG_Shfl', 346: 'SG_ShflXor', 347: 'SG_ShflUp', 348: 'SG_ShflDown',
    349: 'SG_IAdd', 350: 'SG_FAdd', 357: 'SG_UMin', 358: 'SG_FMin', 360: 'SG_UMax', 361: 'SG_FMax',
}

def analyze_spv(spv):
    w = struct.unpack(f'<{len(spv)//4}I', spv)
    cnt = {}
    local = None
    wg_vars = 0
    insns = 0
    alu = 0
    # Also detect LDS array sizes (OpTypeArray of OpTypeInt/Float pointed to by Workgroup var)
    types = {}
    consts = {}
    wg_types = []
    i = 5
    while i < len(w):
        wc = w[i] >> 16
        op = w[i] & 0xFFFF
        if wc == 0:
            break
        insns += 1
        if op == 16 and wc >= 6 and w[i+2] == 17:
            local = (w[i+3], w[i+4], w[i+5])
        elif op == 21 and wc >= 4: # OpTypeInt
            types[w[i+1]] = ('int', w[i+2]//8)
        elif op == 22 and wc >= 3: # OpTypeFloat
            types[w[i+1]] = ('flt', w[i+2]//8)
        elif op == 23 and wc >= 4: # OpTypeVector
            bt = types.get(w[i+2], ('?', 4))
            types[w[i+1]] = ('vec', bt[1]*w[i+3])
        elif op == 43 and wc >= 4: # OpConstant
            consts[w[i+2]] = w[i+3]
        elif op == 28 and wc >= 4: # OpTypeArray
            et = types.get(w[i+2], ('?', 4))
            ln = consts.get(w[i+3], 0)
            types[w[i+1]] = ('arr', et[1]*ln)
        elif op == 32 and wc >= 4: # OpTypePointer
            types[w[i+1]] = ('ptr', w[i+2], w[i+3])
        elif op == 59 and wc >= 4 and w[i+3] == 4: # Workgroup var
            wg_vars += 1
            pt = types.get(w[i+1])
            if pt and pt[0] == 'ptr':
                et = types.get(pt[2], ('?', 0))
                wg_types.append(et[1])
        elif op in OP_NAMES:
            n = OP_NAMES[op]
            cnt[n] = cnt.get(n, 0) + 1
        elif 128 <= op <= 155 or 194 <= op <= 207:
            alu += 1
        i += wc
    return len(spv), insns, alu, local, wg_vars, sum(wg_types), cnt

with open(LIB, 'rb') as f:
    hdr = f.read(128)
    ec, eo, bc, bo, mc, mo, blob_off, blob_sz = struct.unpack_from('<IIIIIIQQ', hdr, 72)
    print(f'entries={ec} eo={eo} binds={bc} bo={bo} mods={mc} mo={mo} blob_off={blob_off}')
    f.seek(eo)
    ent_buf = f.read(ec * 64)
    f.seek(mo)
    mod_buf = f.read(mc * 16)
    f.seek(bo)
    bind_buf = f.read(bc * 24)

    # Index target entries
    want = {h: lbl for lbl, h in TARGETS}
    found = {}
    for i in range(ec):
        key = struct.unpack_from('<Q', ent_buf, i*64)[0]
        if key in want:
            found[key] = struct.unpack_from('<QQBBHIIHH3HBBIIIIII', ent_buf, i*64)

    for lbl, h in TARGETS:
        rec = found.get(h)
        if not rec:
            print(f'[{lbl}] {h:016x}: NOT FOUND')
            continue
        key, vin_t, stage, mcnt, flags, midx, bidx, bcnt, fout_t, lx, ly, lz, fmask, umask, shared, c1o, c1l, vmask, c1h, res = rec
        # Check bindings summary
        bkinds = []
        for bi in range(bcnt):
            k, d, bnd, st, bf, cnt, reg, off, sk, dm, sr, so, rsv, bts = struct.unpack_from('<BBHBBHhHBBhHHI', bind_buf, (bidx+bi)*24)
            bkinds.append((bnd, k, bf, dm))
        print(f'\n[{lbl}] {h:016x} stage={stage} flags={flags:#x} local=({lx},{ly},{lz}) shared={shared} mods={mcnt} binds={bcnt}')
        print(f'  binds(bnd,kind,bf,dim): {bkinds[:16]}')
        for mi in range(mcnt):
            off, sz, stored, var, codec, off_hi = struct.unpack_from('<IIIBBH', mod_buf, (midx+mi)*16)
            abs_off = blob_off + ((off_hi << 32) | off)
            f.seek(abs_off)
            raw = f.read(stored)
            spv = zstd.decompress(raw) if codec == 1 else raw
            nbytes, insns, alu, local, wgv, wgb, cnt = analyze_spv(spv)
            print(f'  mod v{var} ({nbytes} B, {insns} insns, {alu} alu, wg={wgv}/{wgb}B): {cnt}')
