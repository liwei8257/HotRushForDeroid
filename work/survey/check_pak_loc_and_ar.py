import sys, struct, hashlib
sys.path.insert(0, r'd:\playground\swap2-hotwheels\Swap2-Native\dm\tools')
sys.path.insert(0, r'd:\playground\swap2-hotwheels\Swap2-Native\dm\gfx\tools')
import romfs, uepak

NUP = r'C:\Users\new\Desktop\playground\hot\HOT WHEELS INFINITE RUSH [0400DBB02626E000](v1.0.9)(10 DLC).nup'
pak_vpath = f'{NUP}:base/romfs/hotwheels3/Content/Paks/pakchunk0-Switch2.pak'

def fstr_raw(rd):
    n = rd.take('<i')
    raw = rd.raw(n)
    return n, raw

with romfs.open(pak_vpath, 'rb') as f:
    sz = f.seek(0, 2)
    f.seek(-(0xcc + 21), 2); ft = f.read(0xcc + 21)
    ioff, isz = struct.unpack_from('<QQ', ft, 29)
    idx_bytes = uepak.read_range(f, ioff, isz, 'idx', length=sz)
    r = uepak.R(idx_bytes)
    fstr_raw(r)
    cnt = r.take('<i'); seed = r.take('<Q')
    has_phi = r.take('<i'); phi_off, phi_sz = r.take('<QQ'); phi_sha = r.raw(20)
    has_fdi = r.take('<i'); fdi_off, fdi_sz = r.take('<QQ'); fdi_sha = r.raw(20)
    enc_sz = r.take('<i'); enc_bytes = r.raw(enc_sz)
    fdi_bytes = uepak.read_range(f, fdi_off, fdi_sz, 'fdi', length=sz)
    dr = uepak.R(fdi_bytes)
    ndirs = dr.take('<i')
    for _ in range(ndirs):
        _, draw = fstr_raw(dr)
        fc = dr.take('<i')
        dn = draw[:-1].decode('utf-8') if draw.endswith(b'\0') else draw.decode('utf-8')
        for _ in range(fc):
            _, fraw = fstr_raw(dr)
            eoff = dr.take('<i')
            fn = fraw[:-1].decode('utf-8') if fraw.endswith(b'\0') else fraw.decode('utf-8')
            full = (dn + fn).lstrip('/')
            fl = full.lower()
            if 'assetregistry' in fl or (fl.endswith('.locres') and '/en/' in fl and 'hotwheels' in fl) or 'offline' in fl or 'milenet' in fl or 'dialog' in fl:
                er = uepak.R(enc_bytes, eoff)
                v = er.take('<I')
                cm = (v >> 23) & 0x3f
                off = er.take('<I' if v >> 31 & 1 else '<Q')
                raw = er.take('<I' if v >> 30 & 1 else '<Q')
                print(f'  cm={cm} off=0x{off:x} raw={raw:10d}  {full}')
