import sys, struct, re
sys.path.insert(0, r'd:\playground\swap2-hotwheels\Swap2-Native\dm\tools')
sys.path.insert(0, r'd:\playground\swap2-hotwheels\Swap2-Native\dm\gfx\tools')
import romfs, uepak, ooz

NUP_PATH = r'C:\Users\new\Desktop\playground\hot\HOT WHEELS INFINITE RUSH [0400DBB02626E000](v1.0.9)(10 DLC).nup'
toc_path = f'{NUP_PATH}:base/romfs/hotwheels3/Content/Paks/pakchunk0-Switch2.utoc'
ucas_path = f'{NUP_PATH}:base/romfs/hotwheels3/Content/Paks/pakchunk0-Switch2.ucas'

# Reuse CityHash64 from dump_startup_zen_packages
sys.path.insert(0, r'd:\playground\swap2-hotwheels\work\survey')
from dump_startup_zen_packages import cityhash64

toc = uepak.Toc(toc_path)
cid_map = {}
for idx, cid in enumerate(toc.ids):
    pid = struct.unpack_from('<Q', cid, 0)[0]
    ctype = cid[11]
    cid_map[(pid, ctype)] = idx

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
        out.extend(raw[:usz] if meth == 0 else ooz.decompress(raw, usz))
        cur_blk += 1
    return bytes(out[blk_off:blk_off + length])

# 1. Scan EVERY FSM .uasset in Manifest_UFSFiles_Switch2.txt for "MILENET-CONTENTS-LOCKED" or "CONTENTS-LOCKED"!
manifest = romfs.open(f'{NUP_PATH}:base/romfs/Manifest_UFSFiles_Switch2.txt', 'rb').read().decode('utf-8', errors='ignore')
fsm_assets = []
for line in manifest.splitlines():
    p = line.split('\t')[0]
    if p.endswith('.uasset') and ('/FSM/' in p or '/datatables/' in p.lower() or 'Dialog' in p):
        # Convert hotwheels3/Content/X.uasset -> /Game/X
        if p.startswith('hotwheels3/Content/'):
            gp = '/Game/' + p[len('hotwheels3/Content/'):-len('.uasset')]
            fsm_assets.append(gp)

print(f"Scanning {len(fsm_assets)} FSM/Dialog/DataTable Zen packages for 'CONTENTS-LOCKED'...")
matches = []
for gp in fsm_assets:
    pid = cityhash64(gp.lower().encode('utf-16-le'))
    key = (pid, 1)
    if key in cid_map:
        raw = read_chunk(cid_map[key])
        if b'CONTENTS-LOCKED' in raw or b'CONTENTS_LOCKED' in raw:
            matches.append((gp, raw))
            print(f"  *** HIT: {gp} ({len(raw)} B) ***")

# Dump all ASCII strings from every hit AND from MenuInitializationFSM + InviteAndDLCInitFSM + FSMS_EpicPairOnStartup + AfterTutorialFSMBP!
extra = [
    '/Game/assets/data/FSM/Menu/Initialization/MenuInitializationFSM',
    '/Game/assets/data/FSM/Menu/Initialization/InviteAndDLCInitFSM',
    '/Game/assets/data/FSM/Menu/Initialization/FSMS_EpicPairOnStartup',
    '/Game/assets/data/FSM/Menu/Initialization/FetchDLCStateFsmStateBP',
    '/Game/assets/data/FSM/Menu/Initialization/AfterTutorialFSMBP',
]
for gp in extra:
    pid = cityhash64(gp.lower().encode('utf-16-le'))
    if (pid, 1) in cid_map:
        matches.append((gp, read_chunk(cid_map[(pid, 1)])))

for gp, raw in matches:
    print(f"\n=== {gp} ({len(raw)} B) ===")
    strs = re.findall(rb'[A-Za-z0-9_/:\-\.]{4,120}', raw)
    seen = []
    for s in strs:
        ds = s.decode('ascii', errors='ignore')
        if ds not in seen:
            seen.append(ds)
    for s in seen[:60]:
        print("  ", s)
