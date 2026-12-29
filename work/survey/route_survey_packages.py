#!/usr/bin/env python3
"""Route survey: census of IoStore Package chunks by parsing their package header.

STATUS (2026-12-29): the classic FPackageFileSummary parser below does NOT match this build. UE 5.7.4 cooked
Package chunks (EIoChunkType 1) start with a compact header {int32 0, int32 size, int32 header size, int32 0},
then PackageFlags and section offsets, then a 16-byte GUID, then FName batches stored as a u16 length array
followed by one concatenated string blob; the 0x9E2A83C1 tag sits in the last 4 bytes of the chunk. umodel,
UAssetAPI and FModel do not know this format either, so a 5.7 reader has to be written before assets can be
inspected or repacked. head_bytes() (partial, block-wise Oodle decode of a chunk head) is the reusable part.

Nothing is written outside work/survey/route_survey_out/.
"""
import os
import struct
import sys
import time
from collections import Counter, defaultdict

ROOT = r'd:\playground\swap2-hotwheels'
sys.path.insert(0, ROOT + r'\Swap2-Native\dm\tools')
sys.path.insert(0, ROOT + r'\Swap2-Native\dm\gfx\tools')
import romfs
import uepak
import ooz

NUP = r'C:\Users\new\Downloads\HOT WHEELS INFINITE RUSH [0400DBB02626E000](v1.0.9)(10 DLC).nup'
OUT = ROOT + r'\work\survey\route_survey_out'
SAMPLE = int(os.environ.get('SURVEY_SAMPLE', '0'))  # 0 = all


def head_bytes(t, i, n):
    """First n bytes of chunk i (only the compression blocks covering them are decoded)."""
    off, ln = t.ranges[i]
    n = min(n, ln)
    first = off // t.block_size
    last = (off + n - 1) // t.block_size
    out = []
    for k in range(first, last + 1):
        at, size, raw, m = t.blocks[k]
        f = t.ucas(at // t.part_size)
        f.seek(at % t.part_size)
        d = f.read(size)
        meth = t.methods[m - 1] if m else ''
        out.append(ooz.decompress(d, raw) if meth == 'Oodle' else d[:raw])
    s = off - first * t.block_size
    return b''.join(out)[s:s + n]


def fstr(b, o):
    n = struct.unpack_from('<i', b, o)[0]
    if n == 0:
        return '', o + 4
    if n < 0:
        return b[o + 4:o + 4 - 2 * n].decode('utf-16-le', 'replace'), o + 4 - 2 * n
    return b[o + 4:o + 4 + n - 1].decode('utf-8', 'replace'), o + 4 + n


def parse_summary(b):
    """Minimal FPackageFileSummary reader for UE 5.x cooked packages. Returns (names, imports, exports) or None."""
    if len(b) < 64 or struct.unpack_from('<I', b, 0)[0] != 0x9E2A83C1:
        return None
    o = 4
    legacy, _, ue4, ue5, lic = struct.unpack_from('<5i', b, o); o += 20
    if legacy != -9 or ue5 < 1000:
        return None
    ncv = struct.unpack_from('<i', b, o)[0]; o += 4 + ncv * 20
    o += 4  # TotalHeaderSize
    _, o = fstr(b, o)  # FolderName
    o += 4  # PackageFlags
    name_count, name_off = struct.unpack_from('<2i', b, o); o += 8
    if ue5 >= 1008:  # ADD_SOFTOBJECTPATH_LISTS
        o += 4 + 4  # SoftObjectPathsCount, LocalizationId
    if ue4 >= 516:  # VER_UE4_ADDED_PACKAGE_SUMMARY_LOCALIZATIONID
        pass
    o += 8  # GatherableTextDataCount/Offset
    export_count, export_off = struct.unpack_from('<2i', b, o); o += 8
    import_count, import_off = struct.unpack_from('<2i', b, o); o += 8
    names = []
    for k in range(name_count):
        s, p = fstr(b, name_off)
        name_off = p + 4  # two uint16 hashes
        names.append(s)
    fn = lambda idx: names[idx] if 0 <= idx < len(names) else f'<{idx}>'

    def imp(k):
        q = import_off + k * 28  # ClassPackage, ClassName, OuterIndex, ObjectName (5 int32) [+ 4 when UE5 >= 1004 nonouter import]
        cp, cn, outer, nm = struct.unpack_from('<4i', b, q)
        extra = struct.unpack_from('<i', b, q + 20)[0]
        # VER_UE5_NONOUTER_PACKAGE_IMPORT (1004): an int32 bImportOptional follows for every import, and a PackageName FName for package imports
        has_pkgname = (cn == 0 and False)
        return fn(cp), fn(cn), outer, fn(nm)

    def exp(k):
        q = export_off + k * 104  # FObjectExport is 104 bytes with 4 FNames + 9 int32/uint32 + FGuid... we only read the first 20 bytes
        cls, sup, tmpl, outer, nm = struct.unpack_from('<5i', b, q)
        return cls, outer, fn(nm)

    imports = [imp(k) for k in range(import_count)]
    tops = []
    for k in range(export_count):
        cls, outer, nm = exp(k)
        if outer != 0:
            continue
        if cls < 0:
            cp, cn, _, _ = imports[-cls - 1]
            tops.append(f'{cp}.{cn}')
        else:
            tops.append('<native-export>')
    return names, imports, tops


def main():
    t = uepak.Toc(f'{NUP}:base/romfs/hotwheels3/Content/Paks/pakchunk0-Switch2.utoc')
    pk = t.of_type(1)
    if SAMPLE:
        step = max(1, len(pk) // SAMPLE); pk = pk[::step]
    cls_count = Counter(); folder_count = Counter(); parents = Counter(); bad = 0; rows = []
    t0 = time.time()
    for n, i in enumerate(pk):
        try:
            b = head_bytes(t, i, 256 * 1024)
            r = parse_summary(b)
        except Exception as ex:
            r = None
        if not r:
            bad += 1; continue
        names, imports, tops = r
        pkg = next((s for s in names if s.startswith('/')), '')
        c = tops[0] if tops else '<no-export>'
        cls_count[c] += 1
        folder_count['/'.join(pkg.split('/')[:3])] += 1
        for cp, cn, _, _ in imports:
            if cp.startswith('/Script/') and cp.split('.')[0] not in ('/Script/CoreUObject', '/Script/Engine'):
                parents[f'{cp}.{cn}'] += 1
        rows.append((pkg, c, len(tops)))
        if n % 5000 == 0:
            print(f'  {n}/{len(pk)} {time.time() - t0:.0f}s', flush=True)
    print(f'\npackages parsed={len(rows)} bad={bad}')
    print('\n== top-level asset class ==')
    for k, v in cls_count.most_common(45):
        print(f'{v:7d}  {k}')
    print('\n== package folder (depth 3) ==')
    for k, v in folder_count.most_common(30):
        print(f'{v:7d}  {k}')
    print('\n== native (non-Engine) classes imported by content ==')
    for k, v in parents.most_common(60):
        print(f'{v:7d}  {k}')
    mods = Counter(k.split('.')[0] for k in parents)
    print('\n== native modules referenced ==', mods.most_common())
    with open(os.path.join(OUT, 'package_census.tsv'), 'w', encoding='utf-8') as w:
        w.write('package\tclass\ttop_level_exports\n')
        for r in rows:
            w.write('\t'.join(map(str, r)) + '\n')


if __name__ == '__main__':
    main()
