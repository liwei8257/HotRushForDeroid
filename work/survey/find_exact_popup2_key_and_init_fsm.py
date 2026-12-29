import sys, struct, re
sys.path.insert(0, r'd:\playground\swap2-hotwheels\Swap2-Native\dm\tools')
sys.path.insert(0, r'd:\playground\swap2-hotwheels\Swap2-Native\dm\gfx\tools')
import romfs, uepak, ooz

NUP_PATH = r'C:\Users\new\Desktop\playground\hot\HOT WHEELS INFINITE RUSH [0400DBB02626E000](v1.0.9)(10 DLC).nup'
pak_vpath = f'{NUP_PATH}:base/romfs/hotwheels3/Content/Paks/pakchunk0-Switch2.pak'
toc_path = f'{NUP_PATH}:base/romfs/hotwheels3/Content/Paks/pakchunk0-Switch2.utoc'
ucas_path = f'{NUP_PATH}:base/romfs/hotwheels3/Content/Paks/pakchunk0-Switch2.ucas'

# 1. Search ALL en-US .archive files in pak for "Milestone services can not be reached" or "Some contents will not be accessible"
def fstr_v12(rd):
    n = rd.take('<i')
    if n < 0:
        raw = rd.raw(-2 * n)
        return raw[:-2].decode('utf-16-le') if raw.endswith(b'\0\0') else raw.decode('utf-16-le')
    if not n: return ''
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
        if not mname: return uepak.read_range(f, off + 53, size, path, length=sz)
        out = []; left = raw
        for s, n in blocks:
            want = min(left, bsz)
            out.append(ooz.decompress(uepak.read_range(f, off + s, n, path, length=sz), want))
            left -= want
        return b''.join(out)

    print("=== Searching all en-US .archive files for 'Some contents will not be accessible' ===")
    for p in sorted(files):
        if p.endswith('.archive') and ('/en-US/' in p or '/en/' in p):
            raw = read_entry(p)
            txt = raw.decode('utf-16') if raw[:2] in (b'\xff\xfe', b'\xfe\xff') else raw.decode('utf-8', errors='replace')
            if 'some contents will not be accessible' in txt.lower() or 'can not be reached' in txt.lower():
                lines = txt.splitlines()
                print(f"MATCH IN {p}:")
                for i, l in enumerate(lines):
                    if 'some contents will not be accessible' in l.lower() or 'can not be reached' in l.lower():
                        for j in range(max(0, i-4), min(len(lines), i+5)):
                            print(f"  L{j+1}: {lines[j][:180]}")

# 2. List ALL /FSM/Menu/Initialization/ assets from Manifest!
manifest = romfs.open(f'{NUP_PATH}:base/romfs/Manifest_UFSFiles_Switch2.txt', 'rb').read().decode('utf-8', errors='ignore')
print("\n=== /FSM/Menu/Initialization/ and /FSM/Menu/Start* assets ===")
for line in manifest.splitlines():
    p = line.split('\t')[0]
    if p.endswith('.uasset') and ('/FSM/Menu/Initialization/' in p or 'StartPage' in p or 'LoginError' in p or 'ErrorDialog' in p or 'NoConnection' in p or 'MultiplayerDialogError' in p):
        print(" ", p)
