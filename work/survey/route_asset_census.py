#!/usr/bin/env python3
"""Native-port route census: IoStore package inventory + UFS manifest + AssetRegistry peek.

Read-only against the .nup; writes only into the gitignored work/survey/route_survey_out/.
Reuses the Pak v12 / IoStore v8 readers proven by route_survey_assets.py and uepak.py.
"""
import os
import struct
import sys
from collections import Counter

ROOT = r'd:\playground\swap2-hotwheels'
sys.path.insert(0, ROOT + r'\Swap2-Native\dm\tools')
sys.path.insert(0, ROOT + r'\Swap2-Native\dm\gfx\tools')
import romfs
import uepak
import ooz

NUP = r'C:\Users\new\Desktop\playground\hot\HOT WHEELS INFINITE RUSH [0400DBB02626E000](v1.0.9)(10 DLC).nup'
OUT = ROOT + r'\work\survey\route_survey_out'
os.makedirs(OUT, exist_ok=True)


def read_fstring(r):
    n = r.take('<i')
    if n < 0:
        raw = r.raw(-2 * n)
        return raw[:-2].decode('utf-16-le') if raw.endswith(b'\0\0') else raw.decode('utf-16-le')
    if n == 0:
        return ''
    raw = r.raw(n)
    return raw[:-1].decode('utf-8', 'replace') if raw.endswith(b'\0') else raw.decode('utf-8', 'replace')


def toc_dir_index(t):
    b = romfs.open(t.path, 'rb').read()
    hsz, n, nblk, bsz, nmeth, mlen, block_size, dirsz, nparts = struct.unpack_from('<9I', b, 20)
    flags = b[80]
    if not flags & 8:
        return None
    nseeds = struct.unpack_from('<I', b, 84)[0]
    nover = struct.unpack_from('<I', b, 96)[0]
    o = hsz + 12 * n + 10 * n + 4 * nseeds + 4 * nover + 12 * nblk + mlen * nmeth
    return uepak.R(b[o:o + dirsz], what='dir index')


def survey_iostore():
    t = uepak.Toc(f'{NUP}:base/romfs/hotwheels3/Content/Paks/pakchunk0-Switch2.utoc')
    types = Counter(c[11] for c in t.ids)
    print(f'[iostore] version={t.version} chunks={len(t.ids)} block_size={t.block_size:#x} methods={t.methods}')
    print(f'[iostore] chunk types (EIoChunkType): {dict(sorted(types.items()))}')
    # type names: 0=ExportBundleData 1=BulkData 2=OptionalBulkData 3=MemoryMappedBulkData
    # 4=ScriptObjects 5=ContainerHeader 6=ExternalFile 7=ShaderCodeLibrary 8=ShaderCode 9=PackageStoreEntry
    r = toc_dir_index(t)
    if r is None:
        print('[iostore] no directory index (Indexed flag clear)')
        return
    try:
        mount = read_fstring(r)
        ndirs = r.take('<i')
        pkgs = []
        for _ in range(ndirs):
            dn = read_fstring(r)
            for _ in range(r.take('<i')):
                fn = read_fstring(r)
                ci = r.take('<i')
                pkgs.append((dn, fn, ci))
    except (ValueError, struct.error) as e:
        print(f'[iostore] directory index is a tree (FIoDirectoryIndexEntry), flat parse stopped: {e}')
        print('[iostore] -> use Manifest_UFSFiles + AssetRegistry for the package census instead')
        return
    print(f'[iostore] mount={mount!r} dirs={ndirs} files={len(pkgs)} trailing={len(r.b) - r.o}')
    ext = Counter(os.path.splitext(fn)[1].lower() for _, fn, _ in pkgs)
    print('[iostore] extensions:', ext.most_common())
    folders = Counter('/'.join(dn.strip('/').split('/')[:3]) for dn, fn, _ in pkgs)
    print('[iostore] package folders (depth 3, top 40):')
    for k, v in folders.most_common(40):
        print(f'    {v:6d}  {k}')
    with open(os.path.join(OUT, 'iostore_files.tsv'), 'w', encoding='utf-8') as w:
        w.write('dir\tfile\tchunk\ttype\n')
        for dn, fn, ci in pkgs:
            w.write(f'{dn}\t{fn}\t{ci}\t{t.ids[ci][11]}\n')
    print(f'[iostore] wrote iostore_files.tsv ({len(pkgs)} rows)')
    return pkgs


def survey_manifest():
    import nup
    n = nup.open_nup(NUP)
    rnode = n.node('base/romfs')
    node = n.find('Manifest_UFSFiles_Switch2.txt', rnode)
    data = n.read(node)
    dst = os.path.join(OUT, 'Manifest_UFSFiles_Switch2.txt')
    with open(dst, 'wb') as w:
        w.write(data)
    lines = data.decode('utf-8', 'replace').splitlines()
    print(f'\n[manifest] {len(lines)} lines, {len(data):,} B -> {dst}')
    ext = Counter()
    top = Counter()
    for ln in lines:
        # format: <path>\t<timestamp>  (UE UFS manifest) — path is the first column
        p = ln.split('\t', 1)[0].strip()
        if not p:
            continue
        ext[os.path.splitext(p)[1].lower() or '<none>'] += 1
        top['/'.join(p.split('/')[:3])] += 1
    print('[manifest] extensions (top 30):', ext.most_common(30))
    print('[manifest] top folders (depth 3, top 25):')
    for k, v in top.most_common(25):
        print(f'    {v:6d}  {k}')


def peek_asset_registry():
    p = os.path.join(OUT, 'pak', 'hotwheels3', 'AssetRegistry.bin')
    if not os.path.exists(p):
        print('\n[assetreg] not extracted yet')
        return
    b = open(p, 'rb').read()
    print(f'\n[assetreg] {len(b):,} B; first 64 bytes: {b[:64].hex()}')
    # UE5 asset registry name map / class census heuristic: count readable class-like strings
    import re
    strs = re.findall(rb'[\x20-\x7e]{4,}', b[:4_000_000])
    cls = Counter(s.decode() for s in strs if s.startswith((b'/Script/', b'/Game/')) is False
                  and s.endswith((b'Blueprint', b'Mesh', b'Texture2D', b'AnimSequence', b'World', b'Material', b'SoundWave')) is False)
    # Instead: count /Script/<Module>.<Class> package references which reveal native classes
    script = Counter(m.group().decode() for m in re.finditer(rb'/Script/[A-Za-z0-9_]+\.[A-Za-z0-9_]+', b))
    print('[assetreg] /Script class refs (top 40):')
    for k, v in script.most_common(40):
        print(f'    {v:6d}  {k}')


if __name__ == '__main__':
    survey_iostore()
    survey_manifest()
    peek_asset_registry()
