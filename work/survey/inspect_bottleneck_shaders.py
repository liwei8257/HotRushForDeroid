import json
import pathlib
import struct

IDX_PATH = pathlib.Path(r'd:\playground\swap2-hotwheels\work\pack\shaders\lib\v-56169c5a249b\index.json')
RES_DIR = IDX_PATH.parent / 'results'

TARGETS = [
    ('pass42_FS', '733f2349d87798db'),
    ('disp01_1280x720', 'd2cb3ad9e2c8c50f'),
    ('disp02_1280x720+60x34', '79b07f43b32ee408'),
    ('disp03_60x34', '5b329bfe72b123b6'),
    ('disp04_TAAU_A', '9f96e2f0a7ce836e'),
    ('disp05_TAAU_B', 'bc8632d43ef3c9bc'),
    ('disp06_TAAU_C', 'd7fc090066aee316'),
    ('disp07_TAAU_D', '705ac1fdc7991072'),
    ('disp08_10x6', '3dbb0b2e5a3c11e6'),
    ('disp09_128x1_A', '7e0225fac0cb8dc1'),
    ('disp10_128x1_B', 'b5dcb4db7ca90362'),
    ('disp11_16x2', '338fad0ea6ce3657'),
    ('pass43_FS', 'c1fbf87a488c85ac'),
    ('pass43_VS', 'd1cd2c364ece564d'),
]

OP_NAMES = {
    16: 'OpExecutionMode',
    87: 'SampleImp', 88: 'SampleExp', 89: 'SampleDrefImp', 90: 'SampleDrefExp',
    95: 'Fetch', 96: 'Gather', 97: 'DrefGather',
    98: 'ImgRead', 99: 'ImgWrite',
    224: 'CtrlBarrier', 225: 'MemBarrier',
    227: 'AtomicLoad', 228: 'AtomicStore', 229: 'AtomicXchg', 230: 'AtomicCAS',
    234: 'AtomicIAdd', 235: 'AtomicISub', 236: 'AtomicSMin', 237: 'AtomicUMin',
    238: 'AtomicSMax', 239: 'AtomicUMax', 240: 'AtomicAnd', 241: 'AtomicOr', 242: 'AtomicXor',
    246: 'LoopMerge',
}

def extract_spvs(r_bytes):
    # Find all SPIR-V magic 0x07230203 in .r file (dmsh .r format)
    # Check header first
    out = []
    pos = 0
    magic = struct.pack('<I', 0x07230203)
    while True:
        idx = r_bytes.find(magic, pos)
        if idx < 0:
            break
        # Check if 4 bytes before it is length
        if idx >= 4:
            sz = struct.unpack_from('<I', r_bytes, idx - 4)[0]
            if 20 <= sz <= len(r_bytes) - idx and sz % 4 == 0:
                out.append(r_bytes[idx:idx+sz])
                pos = idx + sz
                continue
        out.append(r_bytes[idx:])
        break
    return out

def analyze_spv(spv):
    w = struct.unpack(f'<{len(spv)//4}I', spv)
    cnt = {}
    local = None
    wg_vars = 0
    insns = 0
    math_ops = 0
    i = 5
    while i < len(w):
        wc = w[i] >> 16
        op = w[i] & 0xFFFF
        if wc == 0:
            break
        insns += 1
        if op == 16 and wc >= 6 and w[i+2] == 17:
            local = (w[i+3], w[i+4], w[i+5])
        elif op == 59 and wc >= 4 and w[i+3] == 4:
            wg_vars += 1
        elif op in OP_NAMES:
            n = OP_NAMES[op]
            cnt[n] = cnt.get(n, 0) + 1
        elif 128 <= op <= 155:  # arithmetic ops
            math_ops += 1
        i += wc
    return insns, math_ops, local, wg_vars, cnt

idx = json.loads(IDX_PATH.read_text(encoding='utf-8'))
shaders = idx.get('shaders', idx)

for label, h in TARGETS:
    meta = shaders.get(h, {})
    rp = RES_DIR / f'{h}.r'
    spvs = extract_spvs(rp.read_bytes()) if rp.exists() else []
    print(f'\n=== [{label}] {h} (stage={meta.get("stage")} local={meta.get("local")} shared={meta.get("shared")} nspv={len(spvs)}) ===')
    if meta:
        b = meta.get('bindings', [])
        print(f'  source={meta.get("source")} pc={meta.get("pc_paired")} nbind={len(b)} notes={meta.get("notes")}')
    for si, spv in enumerate(spvs[:1]):
        insns, math_ops, local, wgv, cnt = analyze_spv(spv)
        print(f'  spv[{si}]: {len(spv)} B, {insns} insns, {math_ops} alu, local={local}, wg_vars={wgv}, ops={cnt}')
