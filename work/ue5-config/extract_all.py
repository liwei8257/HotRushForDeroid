#!/usr/bin/env python3
"""Extract all 112 .ini files from pakchunk0-Switch2.pak (Pak v12) and test decoding all 2,799 IoStore shader groups via pyooz."""
import os
import sys
import struct
import hashlib
from collections import Counter

sys.path.insert(0, r'd:\playground\swap2-hotwheels\Swap2-Native\dm\tools')
sys.path.insert(0, r'd:\playground\swap2-hotwheels\Swap2-Native\dm\gfx\tools')
import romfs
import uepak
import ooz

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

def extract_inis():
    print('=== EXTRACTING ALL 112 .INI FILES FROM PAK v12 ===')
    pak_vpath = f'{NUP_PATH}:base/romfs/hotwheels3/Content/Paks/pakchunk0-Switch2.pak'
    with romfs.open(pak_vpath, 'rb') as f:
        sz = f.seek(0, 2)
        f.seek(-(0xcc + 21), 2)
        ft = f.read(0xcc + 21)
        k = 21
        ioff, isz = struct.unpack_from('<QQ', ft, k + 8)
        methods = [ft[k + 44 + 32 * i:k + 76 + 32 * i].rstrip(b'\0').decode('latin1') for i in range(5)]

        r = uepak.R(uepak.read_range(f, ioff, isz, 'pak', length=sz), what='index')
        mount = fstr_v12(r)
        count = r.take('<i')
        seed = r.take('<Q')
        if r.take('<i'):
            r.take('<QQ'); r.raw(20)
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
            # Read inline FPakEntry SHA-1 (at offset +28..+48 of entry header)
            entry_hdr = uepak.read_range(f, off, 53, path, length=sz)
            expected_sha1 = entry_hdr[28:48]
            mname = methods[meth - 1] if meth else ''
            if not mname:
                data = uepak.read_range(f, off + 53, size, path, length=sz)
                got_sha1 = hashlib.sha1(data).digest()
            elif mname == 'Oodle':
                out = []
                comp_all = []
                left = raw
                for s, n in blocks:
                    want = min(left, bsz)
                    comp = uepak.read_range(f, off + s, n, path, length=sz)
                    comp_all.append(comp)
                    dec = ooz.decompress(comp, want)
                    if len(dec) != want:
                        raise ValueError(f'{path}: decoded {len(dec)} != {want}')
                    out.append(dec)
                    left -= want
                data = b''.join(out)
                got_sha1 = hashlib.sha1(b''.join(comp_all)).digest()
            else:
                raise ValueError(f'Unsupported method {mname}')
            if got_sha1 != expected_sha1:
                raise ValueError(f'{path}: SHA-1 mismatch {got_sha1.hex()} != {expected_sha1.hex()}')
            return data, mname

        inis = sorted(p for p in files if p.lower().endswith('.ini'))
        ok_raw = 0
        ok_oodle = 0
        for p in inis:
            data, mname = read_entry(p)
            out_p = os.path.join(OUT_DIR, p.replace('/', os.sep))
            os.makedirs(os.path.dirname(out_p), exist_ok=True)
            with open(out_p, 'wb') as out_f:
                out_f.write(data)
            if mname:
                ok_oodle += 1
            else:
                ok_raw += 1
        print(f'Successfully extracted & SHA-1 verified all {len(inis)} .ini files (raw={ok_raw}, oodle={ok_oodle})!')

        # Also check hotwheels3/hotwheels3.uproject!
        if 'hotwheels3/hotwheels3.uproject' in files:
            uproj, _ = read_entry('hotwheels3/hotwheels3.uproject')
            out_p = os.path.join(OUT_DIR, 'hotwheels3', 'hotwheels3.uproject')
            with open(out_p, 'wb') as out_f:
                out_f.write(uproj)
            print('Also extracted hotwheels3/hotwheels3.uproject (SHA-1 verified)')

def test_iostore_shaders():
    print('\n=== TESTING PYOOZ ON ALL 2,799 IOSTORE SHADER GROUPS ===')
    utoc_vpath = f'{NUP_PATH}:base/romfs/hotwheels3/Content/Paks/pakchunk0-Switch2.utoc'
    t = uepak.Toc(utoc_vpath)
    names = uepak.archive_names(f'{NUP_PATH}:base/romfs')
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

        ok_groups = 0
        fail_groups = 0
        lslg_cnt = 0
        sage_cnt = 0
        other_cnt = 0
        lslg_tags = Counter()
        ctl_versions = Counter()
        sample_sh = []

        for g, (gid, (first, cnt, raw, stored)) in enumerate(zip(gids, groups)):
            ci = t.index.get(gid)
            gd = t.read(ci)
            try:
                dec = gd if stored == raw else ooz.decompress(gd, raw)
                if len(dec) != raw:
                    fail_groups += 1
                    continue
            except Exception as ex:
                fail_groups += 1
                if fail_groups <= 3:
                    print(f'  FAIL group {g}: {ex}')
                continue
            ok_groups += 1
            mine = sorted(((ents[s] >> 34, s) for s in idx[first:first + cnt]))
            for (at, s), (nxt, _) in zip(mine, mine[1:] + [(raw, None)]):
                sh = dec[at:nxt]
                lg = uepak.lslg(sh)
                if lg is not None:
                    lslg_cnt += 1
                    lslg_tags[lg[0]] += 1
                    ctl_versions[struct.unpack_from('<I', lg[1], 4)[0]] += 1
                else:
                    sg = uepak.sage_sections(sh)
                    if sg is not None:
                        sage_cnt += 1
                        ctl_versions[struct.unpack_from('<I', sg[0], 4)[0]] += 1
                    else:
                        other_cnt += 1
                        if len(sample_sh) < 3:
                            sample_sh.append((s, len(sh), sh[:32], sh.find(b'\x34\x12\x76\x98')))
        print(f'LIB {lib_name}:')
        print(f'  groups: ok={ok_groups}/{ngroups}, fail={fail_groups}')
        print(f'  shaders ({nsh}): lslg={lslg_cnt} (tags={dict(lslg_tags)}), sage={sage_cnt}, other={other_cnt}')
        print(f'  NVN control versions: {[hex(k) + ":" + str(v) for k, v in ctl_versions.items()]}')
        if sample_sh:
            print('  sample other shaders:', [(s, ln, hd.hex(), mg) for s, ln, hd, mg in sample_sh])

if __name__ == '__main__':
    extract_inis()
    test_iostore_shaders()
