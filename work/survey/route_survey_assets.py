#!/usr/bin/env python3
"""Route survey: what is inside the game's containers (pak v12 + IoStore v8), for the native-port feasibility study.

1. Pak v12 entry census by extension, and extraction of AssetRegistry.bin / uproject / plugin manifests.
2. IoStore directory index -> package census by folder and extension (how many Blueprints, maps, textures ...).
3. AssetRegistry.bin -> asset class breakdown (how much of the game is Blueprint vs native C++).

Nothing from the game is written outside the gitignored work/survey/route_survey_out/ folder.
"""
import os
import struct
import sys
import hashlib
from collections import Counter

ROOT = r'd:\playground\swap2-hotwheels'
sys.path.insert(0, ROOT + r'\Swap2-Native\dm\tools')
sys.path.insert(0, ROOT + r'\Swap2-Native\dm\gfx\tools')
import romfs
import uepak
import ooz

NUP = r'C:\Users\new\Downloads\HOT WHEELS INFINITE RUSH [0400DBB02626E000](v1.0.9)(10 DLC).nup'
OUT = ROOT + r'\work\survey\route_survey_out'
os.makedirs(OUT, exist_ok=True)


def fstr_v12(rd):
    n = rd.take('<i')
    if n < 0:
        raw = rd.raw(-2 * n)
        return raw[:-2].decode('utf-16-le') if raw.endswith(b'\0\0') else raw.decode('utf-16-le')
    if not n:
        return ''
    raw = rd.raw(n)
    return raw[:-1].decode('utf-8', 'replace') if raw.endswith(b'\0') else raw.decode('utf-8', 'replace')


class Pak12:
    def __init__(self, vpath):
        self.f = romfs.open(vpath, 'rb')
        f = self.f
        self.sz = f.seek(0, 2)
        f.seek(-(0xcc + 21), 2)
        ft = f.read(0xcc + 21)
        k = 21
        ioff, isz = struct.unpack_from('<QQ', ft, k + 8)
        self.methods = [ft[k + 44 + 32 * i:k + 76 + 32 * i].rstrip(b'\0').decode('latin1') for i in range(5)]
        r = uepak.R(uepak.read_range(f, ioff, isz, 'index', length=self.sz), what='index')
        self.mount = fstr_v12(r)
        self.count = r.take('<i')
        r.take('<Q')
        if r.take('<i'):
            r.take('<QQ'); r.raw(20)
        assert r.take('<i')
        fdi_off, fdi_sz = r.take('<QQ'); r.raw(20)
        self.enc_entries = r.raw(r.take('<i'))
        d = uepak.R(uepak.read_range(f, fdi_off, fdi_sz, 'fdi', length=self.sz), what='fdi')
        self.files = {}
        for _ in range(d.take('<i')):
            dn = fstr_v12(d)
            for _ in range(d.take('<i')):
                fn = fstr_v12(d)
                self.files[(dn + fn).lstrip('/')] = d.take('<i')

    def read(self, path):
        er = uepak.R(self.enc_entries, self.files[path], what=path)
        v = er.take('<I')
        bsz = (v & 0x3f) << 11
        if (v & 0x3f) == 0x3f:
            bsz = er.take('<I')
        nblk, eflag, meth = (v >> 6) & 0xffff, (v >> 22) & 1, (v >> 23) & 0x3f
        off = er.take('<I' if (v >> 31) & 1 else '<Q')
        raw = er.take('<I' if (v >> 30) & 1 else '<Q')
        size = er.take('<I' if (v >> 29) & 1 else '<Q') if meth else raw
        cur, blocks = 53 + (4 + 16 * nblk if meth else 0), []
        if nblk == 1 and not bsz:
            bsz = raw
        if nblk == 1 and not eflag:
            blocks = [(cur, size)]
        else:
            for _ in range(nblk):
                s = er.take('<I')
                blocks.append((cur, s))
                cur += (s + 15) & ~15 if eflag else s
        mname = self.methods[meth - 1] if meth else ''
        f = self.f
        if not mname:
            return uepak.read_range(f, off + 53, size, path, length=self.sz)
        if mname == 'Oodle':
            out, left = [], raw
            for s, n in blocks:
                want = min(left, bsz)
                dec = ooz.decompress(uepak.read_range(f, off + s, n, path, length=self.sz), want)
                if len(dec) != want:
                    raise ValueError(f'{path}: decoded {len(dec)} != {want}')
                out.append(dec); left -= want
            return b''.join(out)
        raise ValueError(f'{path}: method {mname}')


def toc_dir_index(t):
    """FIoDirectoryIndexResource sits after the compression method names (TOC v3+)."""
    with romfs.open(t.path, 'rb') as f:
        b = f.read()
    hsz, n, nblk, bsz, nmeth, mlen, block_size, dirsz, nparts = struct.unpack_from('<9I', b, 20)
    flags = b[80]
    if not flags & 8:
        return None
    nseeds = struct.unpack_from('<I', b, 84)[0]
    nover = struct.unpack_from('<I', b, 96)[0]
    o = hsz + 12 * n + 10 * n + 4 * nseeds + 4 * nover + 12 * nblk + mlen * nmeth
    r = uepak.R(b[o:o + dirsz], what='dir index')
    mount = r.fstr() if hasattr(r, 'fstr') else None
    return mount, r


def read_fstring(r):
    n = r.take('<i')
    if n < 0:
        return r.raw(-2 * n)[:-2].decode('utf-16-le')
    if n == 0:
        return ''
    return r.raw(n)[:-1].decode('utf-8', 'replace')


def survey_pak():
    pak = Pak12(f'{NUP}:base/romfs/hotwheels3/Content/Paks/pakchunk0-Switch2.pak')
    print(f'[pak] mount={pak.mount!r} entries={len(pak.files)}')
    ext = Counter()
    size_by_top = Counter()
    for p in pak.files:
        ext[os.path.splitext(p)[1].lower() or '<none>'] += 1
        size_by_top['/'.join(p.split('/')[:2])] += 1
    print('[pak] extensions:', ext.most_common(25))
    print('[pak] top folders:', size_by_top.most_common(15))
    for p in pak.files:
        if p.endswith(('AssetRegistry.bin', '.uproject', '.uplugin', 'DefaultGame.ini', 'DefaultEngine.ini', 'DefaultInput.ini')) \
                and 'Localization' not in p:
            data = pak.read(p)
            dst = os.path.join(OUT, 'pak', p.replace('/', os.sep))
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            with open(dst, 'wb') as w:
                w.write(data)
            print(f'[pak] extracted {p} ({len(data):,} B)')
    return pak


def survey_iostore():
    t = uepak.Toc(f'{NUP}:base/romfs/hotwheels3/Content/Paks/pakchunk0-Switch2.utoc')
    types = Counter(c[11] for c in t.ids)
    print(f'[iostore] chunks={len(t.ids)} block_size={t.block_size:#x} types={dict(types)}')
    di = toc_dir_index(t)
    if not di:
        print('[iostore] no directory index (flags without Indexed bit)')
        return
    mount, r = di
    mount = read_fstring(r)
    # UE 5.7 stores the directory index as a path-component trie (sparse array + hash table, then
    # "DirName\0" FString + its "File.ext\0" / int32 chunk entries inline); the UE 4/5.0-5.3 flat layout
    # (all dirs, then all files) is gone, so the directory index is not parsed here.
    print(f'[iostore] mount={mount!r} dir-index size={len(r.b):#x} (UE 5.7 trie layout, not parsed; '
          f'use the AssetRegistry name blob or a package-summary reader for package paths)')
    return


if __name__ == '__main__':
    if 'iostore' not in sys.argv:
        survey_pak()
    survey_iostore()
