#!/usr/bin/env python3
"""Inspect Hot Wheels Infinite Rush Switch 2 RomFS (.pak v12 + .utoc/.ucas) without unpacking 15 GB."""
import os
import sys
import struct
from collections import Counter

sys.path.insert(0, r'd:\playground\swap2-hotwheels\Swap2-Native\dm\tools')
sys.path.insert(0, r'd:\playground\swap2-hotwheels\Swap2-Native\dm\gfx\tools')
import nup
import romfs
import uepak
import lz4.block

NUP_PATH = r'C:\Users\new\Desktop\playground\hot\HOT WHEELS INFINITE RUSH [0400DBB02626E000](v1.0.9)(10 DLC).nup'
OUT_DIR = r'd:\playground\swap2-hotwheels\work\ue5-config\extracted'

def fstr_v12(rd):
    n = rd.take('<i')
    if n < 0:
        raw = rd.raw(-2 * n)
        return raw[:-2].decode('utf-16-le') if raw.endswith(b'\0\0') else raw.decode('utf-16-le')
    if not n:
        return ''
    raw = rd.raw(n)
    return raw[:-1].decode('utf-8', 'replace') if raw.endswith(b'\0') else raw.decode('utf-8', 'replace')

def inspect_pak():
    print('=== 1. PAK v12 INSPECTION ===')
    pak_vpath = f'{NUP_PATH}:base/romfs/hotwheels3/Content/Paks/pakchunk0-Switch2.pak'
    with romfs.open(pak_vpath, 'rb') as f:
        sz = f.seek(0, 2)
        f.seek(-(0xcc + 21), 2)
        ft = f.read(0xcc + 21)
        k = 21
        guid = ft[:16]
        enc = ft[k - 1]
        magic, ver, ioff, isz = struct.unpack_from('<IIQQ', ft, k)
        methods = [ft[k + 44 + 32 * i:k + 76 + 32 * i].rstrip(b'\0').decode('latin1') for i in range(5)]
        print(f'size={sz:,} ({sz:#x}), version={ver}, encrypted_index={enc}, guid={guid.hex()}')
        print(f'index_off={ioff:#x}, index_size={isz:#x}, methods={methods}')

        r = uepak.R(uepak.read_range(f, ioff, isz, 'pak', length=sz), what='index')
        mount = fstr_v12(r)
        count = r.take('<i')
        seed = r.take('<Q')
        if r.take('<i'):
            r.take('<QQ'); r.raw(20)
        assert r.take('<i')
        fdi_off, fdi_sz = r.take('<QQ'); r.raw(20)
        enc_entries = r.raw(r.take('<i'))
        unenc_cnt = r.take('<i')
        print(f'mount={mount!r}, count={count}, seed={seed:#x}, unenc_cnt={unenc_cnt}, index_rem={len(r.b)-r.o}')

        fdi_bytes = uepak.read_range(f, fdi_off, fdi_sz, 'fdi', length=sz)
        print('FDI first 96 bytes:', repr(fdi_bytes[:96]))
        d = uepak.R(fdi_bytes, what='fdi')
        files = {}
        ndirs = d.take('<i')
        for _ in range(ndirs):
            dn = fstr_v12(d)
            for _ in range(d.take('<i')):
                fn = fstr_v12(d)
                files[(dn + fn).lstrip('/')] = d.take('<i')
        print(f'ndirs={ndirs}, files={len(files)}, fdi_rem={len(d.b)-d.o}')

        def get_entry(path):
            er = uepak.R(enc_entries, files[path], what=path)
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
            return dict(off=off, raw=raw, size=size, method=methods[meth - 1] if meth else '', encrypted=eflag, block_size=bsz, nblk=nblk, blocks=blocks)

        meth_counts = Counter()
        inis = []
        for p in sorted(files):
            e = get_entry(p)
            meth_counts[(e['method'], e['encrypted'])] += 1
            if p.lower().endswith('.ini'):
                inis.append((p, e))
        print('All pak entries (method, encrypted):', dict(meth_counts))
        print(f'Total .ini files: {len(inis)}')
        ini_meth = Counter(e['method'] for _, e in inis)
        print('INI compression methods:', dict(ini_meth))
        for p, e in inis:
            print(f'  {p}  raw={e["raw"]}  size={e["size"]}  meth={e["method"]!r}  nblk={e["nblk"]}  off={e["off"]:#x}')

        # Verify raw read of an uncompressed INI (if any) and inspect first bytes of Oodle INI (if any)
        os.makedirs(OUT_DIR, exist_ok=True)
        extracted = 0
        for p, e in inis:
            if not e['method']:
                data = uepak.read_range(f, e['off'] + 53, e['size'], p, length=sz)
                out_p = os.path.join(OUT_DIR, p.replace('/', os.sep))
                os.makedirs(os.path.dirname(out_p), exist_ok=True)
                with open(out_p, 'wb') as out_f:
                    out_f.write(data)
                extracted += 1
        print(f'Extracted {extracted} uncompressed .ini files to {OUT_DIR}')
        # Check first few bytes of an Oodle INI if any
        for p, e in inis:
            if e['method']:
                s, n = e['blocks'][0]
                blk = uepak.read_range(f, e['off'] + s, min(n, 32), p, length=sz)
                # Also check FPakEntry header at e['off']!
                hdr = uepak.read_range(f, e['off'], 64, p, length=sz)
                print(f'Sample compressed INI {p}: block0_off={s}, block0_len={n}, blk_head={blk[:16].hex()}, entry_hdr_head={hdr[:32].hex()}')
                break

def inspect_utoc():
    print('\n=== 2. IOSTORE SHADER INSPECTION ===')
    utoc_vpath = f'{NUP_PATH}:base/romfs/hotwheels3/Content/Paks/pakchunk0-Switch2.utoc'
    t = uepak.Toc(utoc_vpath)
    names = uepak.archive_names(f'{NUP_PATH}:base/romfs')
    print(f'UTOC ver={t.version}, encrypted={t.encrypted}, block_size={t.block_size}, methods={t.methods}')
    print('Manifest archive names:', names)
    for lib_idx in t.of_type(uepak.IO_SHADER_LIBRARY):
        lib_name = uepak.io_library_name(t, lib_idx, names)
        data = t.read(lib_idx)
        r = uepak.R(data, what=lib_name)
        ver = r.take('<I')
        nmaph = r.take('<I'); r.raw(20 * nmaph)
        nsh = r.take('<I'); r.raw(20 * nsh)
        ngids = r.take('<I'); gids = [r.raw(12) for _ in range(ngids)]
        nmaps = r.take('<I'); maps = [r.take('<II') for _ in range(nmaps)]
        nents = r.take('<I'); ents = r.array('Q', nents)
        ngroups = r.take('<I'); groups = [r.take('<IIII') for _ in range(ngroups)]
        nidx = r.take('<I'); idx = r.array('I', nidx)
        print(f'\nLIB {lib_name} (chunk idx={lib_idx}, id={t.ids[lib_idx].hex()}):')
        print(f'  ver={ver}, maps={nmaps}, shaders={nsh}, groups={ngroups}, indices={nidx}, rem={len(r.b)-r.o}')
        freqs = Counter(uepak.FREQ.get(e & 0xF, f'unk{e&0xF}') for e in ents)
        print(f'  shader frequencies: {dict(sorted(freqs.items()))}')
        uncomp_g = sum(1 for _, _, raw, stored in groups if stored == raw)
        comp_g = sum(1 for _, _, raw, stored in groups if stored < raw)
        tot_raw = sum(raw for _, _, raw, _ in groups)
        tot_stored = sum(stored for _, _, _, stored in groups)
        print(f'  groups: uncomp={uncomp_g}, comp={comp_g}, total_raw={tot_raw:,}, total_stored={tot_stored:,}')

        hdr_bytes = Counter()
        lz4_ok = 0
        oodle_magic = 0
        raw_ok = 0
        sage_ok = 0
        lslg_ok = 0
        sample_printed = 0
        for g, (gid, (first, cnt, raw, stored)) in enumerate(zip(gids, groups)):
            ci = t.index.get(gid)
            gd = t.read(ci)
            assert len(gd) == stored, f'group {g} len {len(gd)} != {stored}'
            if stored == raw:
                raw_ok += 1
                dec = gd
            else:
                hdr_bytes[gd[:2].hex()] += 1
                dec = None
                try:
                    cand = lz4.block.decompress(gd, uncompressed_size=raw)
                    if len(cand) == raw:
                        dec = cand
                        lz4_ok += 1
                except Exception:
                    pass
                if dec is None:
                    if gd[0] in (0x8c, 0xcc) and gd[1] in (0x06, 0x0a, 0x0c, 0x02, 0x04):
                        oodle_magic += 1
                    if sample_printed < 5:
                        print(f'    sample non-LZ4 group {g}: stored={stored} -> raw={raw}, cnt={cnt}, head={gd[:20].hex()}')
                        sample_printed += 1
                    continue
            # Inspect decoded shaders in this group
            mine = sorted(((ents[s] >> 34, s) for s in idx[first:first + cnt]))
            for (at, s), (nxt, _) in zip(mine, mine[1:] + [(raw, None)]):
                sh = dec[at:nxt]
                if uepak.lslg(sh) is not None:
                    lslg_ok += 1
                elif uepak.sage_sections(sh) is not None:
                    sage_ok += 1
            if sample_printed < 3:
                sh0 = dec[mine[0][0]:(mine[1][0] if len(mine) > 1 else raw)]
                print(f'    sample decoded group {g}: stored={stored} -> raw={raw}, cnt={cnt}, sh0_len={len(sh0)}, sh0_head={sh0[:24].hex()} {sh0[:24]!r}')
                sample_printed += 1
        print(f'  decode summary: raw_groups={raw_ok}, lz4_ok_groups={lz4_ok}, oodle_2byte_groups={oodle_magic}, lslg_shaders={lslg_ok}, sage_shaders={sage_ok}')
        print(f'  top 2-byte headers of compressed groups: {hdr_bytes.most_common(10)}')

if __name__ == '__main__':
    inspect_pak()
    inspect_utoc()
