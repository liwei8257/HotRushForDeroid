import sys, struct, re
sys.path.insert(0, r'd:\playground\swap2-hotwheels\Swap2-Native\dm\tools')
sys.path.insert(0, r'd:\playground\swap2-hotwheels\Swap2-Native\dm\gfx\tools')
import romfs, uepak, ooz

NUP_PATH = r'C:\Users\new\Desktop\playground\hot\HOT WHEELS INFINITE RUSH [0400DBB02626E000](v1.0.9)(10 DLC).nup'
toc_path = f'{NUP_PATH}:base/romfs/hotwheels3/Content/Paks/pakchunk0-Switch2.utoc'
ucas_path = f'{NUP_PATH}:base/romfs/hotwheels3/Content/Paks/pakchunk0-Switch2.ucas'

# CityHash64 (UE5 FPackageId::FromName uses CityHash64 on UTF-16LE lowercase package path!)
# Wait: uepak.Toc might already have chunk lookup or we can implement CityHash64 in 25 lines!
k0 = 0xc3a5c85c97cb3127
k1 = 0xb492b66fbe98f273
k2 = 0x9ae16a3b2f90404f
M = 0xFFFFFFFFFFFFFFFF
def ror(v, s): return ((v >> s) | (v << (64 - s))) & M
def shift_mix(v): return v ^ (v >> 47)
def hash_len_16(u, v, mul=0x9ddfea08eb382d69):
    a = ((u ^ v) * mul) & M
    a ^= (a >> 47)
    b = ((v ^ a) * mul) & M
    b ^= (b >> 47)
    b = (b * mul) & M
    return b
def hash_len_0_to_16(s):
    n = len(s)
    if n >= 8:
        mul = (k2 + n * 2) & M
        a = (struct.unpack_from('<Q', s, 0)[0] + k2) & M
        b = struct.unpack_from('<Q', s, n - 8)[0]
        c = (ror(b, 37) * mul + a) & M
        d = ((ror(a, 25) + b) * mul) & M
        return hash_len_16(c, d, mul)
    if n >= 4:
        mul = (k2 + n * 2) & M
        a = struct.unpack_from('<I', s, 0)[0]
        return hash_len_16((n + (a << 3)) & M, struct.unpack_from('<I', s, n - 4)[0], mul)
    if n > 0:
        a, b, c = s[0], s[n >> 1], s[n - 1]
        y = (a + (b << 8)) & 0xffffffff
        z = (n + (c << 2)) & 0xffffffff
        return (shift_mix(((y * k2) ^ (z * k0)) & M) * k2) & M
    return k2
def hash_len_17_to_32(s):
    n = len(s)
    mul = (k2 + n * 2) & M
    a = (struct.unpack_from('<Q', s, 0)[0] * k1) & M
    b = struct.unpack_from('<Q', s, 8)[0]
    c = (struct.unpack_from('<Q', s, n - 8)[0] * mul) & M
    d = (struct.unpack_from('<Q', s, n - 16)[0] * k2) & M
    return hash_len_16((ror((a + b) & M, 43) + ror(c, 30) + d) & M, (a + ror((b + k2) & M, 18) + c) & M, mul)
def weak_hash_len_32(s, off, a, b):
    w, x, y, z = struct.unpack_from('<QQQQ', s, off)
    a = (a + w) & M
    b = ror((b + a + z) & M, 21)
    c = a
    a = (a + x + y) & M
    b = (b + ror(a, 44)) & M
    return ((a + z) & M, (b + c) & M)
def hash_len_33_to_64(s):
    n = len(s)
    mul = (k2 + n * 2) & M
    a = (struct.unpack_from('<Q', s, 0)[0] * k2) & M
    b = struct.unpack_from('<Q', s, 8)[0]
    c = struct.unpack_from('<Q', s, n - 24)[0]
    d = struct.unpack_from('<Q', s, n - 32)[0]
    e = (struct.unpack_from('<Q', s, 16)[0] * k2) & M
    f = (struct.unpack_from('<Q', s, 24)[0] * 9) & M
    g = struct.unpack_from('<Q', s, n - 8)[0]
    h = (struct.unpack_from('<Q', s, n - 16)[0] * mul) & M
    u = ((ror((a + g) & M, 43) + (ror(b, 30) + c) * 9) & M)
    v = ((((a + g) & M) ^ d) + f + 1) & M
    w = ((struct.unpack('>Q', struct.pack('<Q', ((u + v) * mul) & M))[0] + h) & M)
    x = ror((e + f) & M, 42) + c
    x &= M
    y = ((struct.unpack('>Q', struct.pack('<Q', ((v + w) * mul) & M))[0] + g) * mul) & M
    z = (e + f + c) & M
    a = ((struct.unpack('>Q', struct.pack('<Q', (((x + z) * mul) & M + y) & M))[0] + b) & M)
    b = (shift_mix((((z + a) * mul + d + h) & M)) * mul) & M
    return (b + x) & M
def cityhash64(s):
    n = len(s)
    if n <= 32:
        return hash_len_0_to_16(s) if n <= 16 else hash_len_17_to_32(s)
    elif n <= 64:
        return hash_len_33_to_64(s)
    x = struct.unpack_from('<Q', s, n - 40)[0]
    y = (struct.unpack_from('<Q', s, n - 16)[0] + struct.unpack_from('<Q', s, n - 56)[0]) & M
    z = hash_len_16((struct.unpack_from('<Q', s, n - 48)[0] + n) & M, struct.unpack_from('<Q', s, n - 24)[0])
    v0, v1 = weak_hash_len_32(s, n - 64, n, z)
    w0, w1 = weak_hash_len_32(s, n - 32, (y + k1) & M, x)
    x = (x * k1 + struct.unpack_from('<Q', s, 0)[0]) & M
    pos = 0
    rem = (n - 1) & ~63
    while True:
        x = (ror((x + y + v0 + struct.unpack_from('<Q', s, pos + 8)[0]) & M, 37) * k1) & M
        y = (ror((y + v1 + struct.unpack_from('<Q', s, pos + 48)[0]) & M, 42) * k1) & M
        x ^= w1
        y = (y + v0 + struct.unpack_from('<Q', s, pos + 40)[0]) & M
        z = (ror((z + w0) & M, 33) * k1) & M
        v0, v1 = weak_hash_len_32(s, pos, (v1 * k1) & M, (x + w0) & M)
        w0, w1 = weak_hash_len_32(s, pos + 32, (z + w1) & M, (y + struct.unpack_from('<Q', s, pos + 16)[0]) & M)
        z, x = x, z
        pos += 64
        rem -= 64
        if rem == 0:
            break
    return hash_len_16((hash_len_16(v0, w0) + shift_mix(y) * k1 + z) & M, (hash_len_16(v1, w1) + x) & M)

toc = uepak.Toc(toc_path)
# Build chunk_id -> index map from toc
print("Toc attrs:", [a for a in dir(toc) if not a.startswith('_')])
cid_map = {}
for idx, cid in enumerate(toc.ids):
    pid = struct.unpack_from('<Q', cid, 0)[0]
    ctype = cid[11]
    cid_map[(pid, ctype)] = idx

# Load global.ucas name table so we can print FNames inside Zen packages!
# Even without parsing FNames, Zen packages store local name map strings right inside the package!
ucas = romfs.open(ucas_path, 'rb')

def read_chunk(idx):
    off, length = toc.ranges[idx]
    bsize = toc.block_size
    first_blk = off // bsize
    blk_off = off % bsize
    out = bytearray()
    cur_blk = first_blk
    need = blk_off + length
    while len(out) < need:
        boff, csz, usz, meth = toc.blocks[cur_blk]
        ucas.seek(boff)
        raw = ucas.read(csz)
        if meth == 0:
            out.extend(raw[:usz])
        else:
            out.extend(ooz.decompress(raw, usz))
        cur_blk += 1
    return bytes(out[blk_off:blk_off + length])

# Check our Startup & Milenet FSM packages!
pkgs = [
    '/Game/assets/data/FSM/Startup/StartupFSM',
    '/Game/assets/data/FSM/Startup/States/StartupState',
    '/Game/assets/data/FSM/Menu/Milenet/MileNetInitializationContainerFsmStateBP',
    '/Game/assets/data/FSM/Menu/Milenet/MilenetInitializationFSM',
    '/Game/assets/data/FSM/Menu/Milenet/OfflineLoginFsmState',
    '/Game/assets/data/FSM/Menu/Milenet/LoginFsmState',
    '/Game/assets/data/FSM/Menu/Milenet/SwitchLoginFsmState',
    '/Game/assets/data/FSM/Menu/Milenet/FSM_GameModeMenuLogin',
    '/Game/assets/data/FSM/Menu/Milenet/FSMS_ReconnectLogin',
    '/Game/assets/data/FSM/Menu/Milenet/AlwaysRetryUGCFlowLoginFsmStateBP',
    '/Game/assets/data/FSM/Menu/Milenet/RetryUGCFlowLoginFsmStateBP',
]

for p in pkgs:
    pid = cityhash64(p.lower().encode('utf-16-le'))
    key = (pid, 1) # ExportBundleData = 1
    if key in cid_map:
        raw = read_chunk(cid_map[key])
        # Extract printable ASCII strings (local FName batch in Zen package!)
        strs = re.findall(rb'[A-Za-z0-9_/:\-\.]{4,80}', raw)
        # filter unique interesting strings
        seen = []
        for s in strs:
            ds = s.decode('ascii', errors='ignore')
            if ds not in seen:
                seen.append(ds)
        print(f'\n=== {p} (pid=0x{pid:016x}, {len(raw)} B) ===')
        for s in seen:
            print('  ', s)
    else:
        print(f'\n=== {p} (pid=0x{pid:016x}): NOT FOUND ===')
