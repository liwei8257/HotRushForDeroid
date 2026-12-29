import sys, struct, hashlib
sys.path.insert(0, r'd:\playground\swap2-hotwheels\Swap2-Native\dm\tools')
sys.path.insert(0, r'd:\playground\swap2-hotwheels\Swap2-Native\dm\gfx\tools')
import romfs, uepak, ooz

NUP_PATH = r'C:\Users\new\Desktop\playground\hot\HOT WHEELS INFINITE RUSH [0400DBB02626E000](v1.0.9)(10 DLC).nup'
pak_vpath = f'{NUP_PATH}:base/romfs/hotwheels3/Content/Paks/pakchunk0-Switch2.pak'

def fstr_v12(rd):
    n = rd.take('<i')
    if n < 0:
        raw = rd.raw(-2 * n)
        return raw[:-2].decode('utf-16-le') if raw.endswith(b'\0\0') else raw.decode('utf-16-le')
    if not n:
        return ''
    raw = rd.raw(n)
    return raw[:-1].decode('utf-8', 'replace') if raw.endswith(b'\0') else raw.decode('utf-8', 'replace')

with romfs.open(pak_vpath, 'rb') as f:
    sz = f.seek(0, 2)
    f.seek(-(0xcc + 21), 2); ft = f.read(0xcc + 21)
    k = 21
    ioff, isz = struct.unpack_from('<QQ', ft, k + 8)
    methods = [ft[k + 44 + 32 * i:k + 76 + 32 * i].rstrip(b'\0').decode('latin1') for i in range(5)]
    r = uepak.R(uepak.read_range(f, ioff, isz, 'pak', length=sz), what='index')
    fstr_v12(r); r.take('<i'); r.take('<Q')
    if r.take('<i'): r.take('<QQ'); r.raw(20)
    assert r.take('<i')
    fdi_off, fdi_sz = r.take('<QQ'); r.raw(20)
    enc_entries = r.raw(r.take('<i'))
    d = uepak.R(uepak.read_range(f, fdi_off, fdi_sz, 'fdi', length=sz), what='fdi')
    files = {}
    for _ in range(d.take('<i')):
        dn = fstr_v12(d)
        for _ in range(d.take('<i')):
            fn = fstr_v12(d)
            files[(dn + fn).lstrip('/')] = d.take('<i')

    def read_entry(path):
        er = uepak.R(enc_entries, files[path], what=path)
        v = er.take('<I')
        bsz = (v & 0x3f) << 11
        if (v & 0x3f) == 0x3f: bsz = er.take('<I')
        nblk, eflag, meth = (v >> 6) & 0xffff, (v >> 22) & 1, (v >> 23) & 0x3f
        off = er.take('<I' if (v >> 31) & 1 else '<Q')
        raw = er.take('<I' if (v >> 30) & 1 else '<Q')
        size = er.take('<I' if (v >> 29) & 1 else '<Q') if meth else raw
        cur, blocks = 53 + (4 + 16 * nblk if meth else 0), []
        if nblk == 1 and not bsz: bsz = raw
        if nblk == 1 and not eflag: blocks = [(cur, size)]
        else:
            for _ in range(nblk):
                s = er.take('<I')
                blocks.append((cur, s))
                cur += (s + 15) & ~15 if eflag else s
        mname = methods[meth - 1] if meth else ''
        if not mname:
            return uepak.read_range(f, off + 53, size, path, length=sz)
        assert mname == 'Oodle', mname
        out = []
        left = raw
        for s, n in blocks:
            want = min(left, bsz)
            comp = uepak.read_range(f, off + s, n, path, length=sz)
            out.append(ooz.decompress(comp, want))
            left -= want
        return b''.join(out)

    # 1. Search dialog CSVs / archives for "Milestone services can not be reached" and "communication error"!
    for p in [
        'hotwheels3/Content/Localization/common_dialogs/common_dialogs.csv',
        'hotwheels3/Content/Localization/game_specific_dialogs/game_specific_dialogs.csv',
        'hotwheels3/Content/Localization/common_dialogs/en-US/common_dialogs.archive',
        'hotwheels3/Content/Localization/game_specific_dialogs/en-US/game_specific_dialogs.archive',
    ]:
        raw = read_entry(p)
        try:
            txt = raw.decode('utf-16') if raw[:2] in (b'\xff\xfe', b'\xfe\xff') else raw.decode('utf-8', errors='replace')
        except Exception:
            txt = raw.decode('utf-8', errors='replace')
        print(f'\n=== Matches in {p} ({len(txt)} chars) ===')
        lines = txt.splitlines()
        for i, line in enumerate(lines):
            ll = line.lower()
            if 'milestone services' in ll or 'can not be reached' in ll or 'cannot be reached' in ll or 'communication error' in ll:
                for j in range(max(0, i-4), min(len(lines), i+6)):
                    print(f'  L{j+1}: {lines[j][:180]}')
                print('  ---')

    # 2. Search AssetRegistry.bin for OfflineLoginFsmState, MilenetInitializationFSM, StartupFSM, LoginFsmState!
    ar = read_entry('hotwheels3/AssetRegistry.bin')
    print(f'\n=== AssetRegistry.bin decompressed: {len(ar)} bytes ===')
    for kw in [b'OfflineLoginFsmState', b'MilenetInitializationFSM', b'SwitchLoginFsmState', b'LoginFsmState', b'StartupFSM', b'MileNetInitializationContainerFsmStateBP']:
        idx = 0
        hits = []
        while True:
            idx = ar.find(kw, idx)
            if idx == -1: break
            hits.append(idx)
            idx += 1
        print(f'  {kw.decode()}: {len(hits)} hits')
        for h in hits[:3]:
            ctx = ar[max(0, h-40):min(len(ar), h+200)]
            printable = ''.join(chr(b) if 32 <= b < 127 else '.' for b in ctx)
            print(f'    @ 0x{h:x}: {printable}')
