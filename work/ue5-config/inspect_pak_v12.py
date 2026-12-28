#!/usr/bin/env python3
"""Inspect exact Pak v12 PathHashIndex, FullDirectoryIndex, and inline FPakEntry bytes in pakchunk0-Switch2.pak."""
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
    isha = ft[45:65]
    idx_bytes = uepak.read_range(f, ioff, isz, 'idx', length=sz)
    print('Index SHA-1 match:', hashlib.sha1(idx_bytes).digest() == isha)
    r = uepak.R(idx_bytes)
    mlen, mraw = fstr_raw(r)
    cnt = r.take('<i'); seed = r.take('<Q')
    has_phi = r.take('<i'); phi_off, phi_sz = r.take('<QQ'); phi_sha = r.raw(20)
    has_fdi = r.take('<i'); fdi_off, fdi_sz = r.take('<QQ'); fdi_sha = r.raw(20)
    enc_sz = r.take('<i'); enc_bytes = r.raw(enc_sz)
    unenc_cnt = r.take('<i')
    print(f'mount: len={mlen} raw={mraw!r}, cnt={cnt}, seed={seed:#x}, unenc_cnt={unenc_cnt}')
    phi_bytes = uepak.read_range(f, phi_off, phi_sz, 'phi', length=sz)
    fdi_bytes = uepak.read_range(f, fdi_off, fdi_sz, 'fdi', length=sz)
    print(f'PHI: off={phi_off:#x} sz={phi_sz:#x} sha_ok={hashlib.sha1(phi_bytes).digest() == phi_sha}')
    print(f'FDI: off={fdi_off:#x} sz={fdi_sz:#x} sha_ok={hashlib.sha1(fdi_bytes).digest() == fdi_sha}')

    # Parse PHI: TMap<uint64, FPakEntryLocation> => i32 count, then (u64 hash, i32 enc_off)
    pr = uepak.R(phi_bytes)
    phi_cnt = pr.take('<i')
    print(f'PHI entry count={phi_cnt}, remaining={len(phi_bytes)-pr.o}, expected={phi_cnt*12}')
    phi_map = {}
    for _ in range(phi_cnt):
        h, eoff = pr.take('<Qi')
        phi_map[eoff] = h

    # Parse FDI and check FNV64 hash algorithm!
    dr = uepak.R(fdi_bytes)
    ndirs = dr.take('<i')
    files = {}
    print('First 3 FDI dirs raw:')
    for di in range(ndirs):
        dlen, draw = fstr_raw(dr)
        fc = dr.take('<i')
        dn = draw[:-1].decode('utf-8') if draw.endswith(b'\0') else draw.decode('utf-8')
        if di < 3:
            print(f'  dir[{di}]: len={dlen} raw={draw!r} fc={fc}')
        for fi in range(fc):
            flen, fraw = fstr_raw(dr)
            eoff = dr.take('<i')
            fn = fraw[:-1].decode('utf-8') if fraw.endswith(b'\0') else fraw.decode('utf-8')
            if di < 3 and fi < 2:
                print(f'    file[{fi}]: len={flen} raw={fraw!r} eoff={eoff:#x}')
            files[(dn + fn).lstrip('/')] = eoff

    # Verify Unreal's HashPath(path, seed) = FNV1a-64 over UTF-16LE lowercase of path!
    def fnv64_ue(path_str, seed_u64):
        # UE5 FPakFile::HashPath: Fnv64(seed, UTF-16LE(path.ToLower()))
        # Fnv64Offset = 0xcbf29ce484222325, Fnv64Prime = 0x00000100000001b3
        h = (0xcbf29ce484222325 + seed_u64) & 0xFFFFFFFFFFFFFFFF
        for ch in path_str.lower().encode('utf-16-le'):
            # wait: does UE Fnv64 process per-byte or per-UTF16-code-unit? Let's test both!
            h = ((h ^ ch) * 0x00000100000001b3) & 0xFFFFFFFFFFFFFFFF
        return h

    def fnv64_ue_char(path_str, seed_u64):
        # UE5: Fnv64(Data, Size, Offset): Fnv = Offset + Seed; for byte in Data: Fnv ^= byte; Fnv *= Prime (or Fnv *= Prime; Fnv ^= byte!)
        # Actually UE5 FPakFile::HashPath uses FNV-1 (multiply BEFORE xor) or FNV-1a (xor BEFORE multiply)! Let's test all 4 variants!
        data = path_str.lower().encode('utf-16-le')
        # Variant 1: FNV-1a (Offset + Seed), byte
        h1 = (0xcbf29ce484222325 + seed_u64) & 0xFFFFFFFFFFFFFFFF
        for b in data: h1 = ((h1 ^ b) * 0x00000100000001b3) & 0xFFFFFFFFFFFFFFFF
        # Variant 2: FNV-1 (Offset + Seed), byte
        h2 = (0xcbf29ce484222325 + seed_u64) & 0xFFFFFFFFFFFFFFFF
        for b in data: h2 = ((h2 * 0x00000100000001b3) ^ b) & 0xFFFFFFFFFFFFFFFF
        # Variant 3: FNV-1 (Offset + Seed), uint16
        h3 = (0xcbf29ce484222325 + seed_u64) & 0xFFFFFFFFFFFFFFFF
        for c in path_str.lower(): h3 = ((h3 * 0x00000100000001b3) ^ ord(c)) & 0xFFFFFFFFFFFFFFFF
        # Variant 4: FNV-1a (Offset ^ Seed), byte
        h4 = (0xcbf29ce484222325 ^ seed_u64) & 0xFFFFFFFFFFFFFFFF
        for b in data: h4 = ((h4 ^ b) * 0x00000100000001b3) & 0xFFFFFFFFFFFFFFFF
        # Variant 5: FNV-1 (Offset + Seed), UTF-8 bytes
        h5 = (0xcbf29ce484222325 + seed_u64) & 0xFFFFFFFFFFFFFFFF
        for b in path_str.lower().encode('utf-8'): h5 = ((h5 * 0x00000100000001b3) ^ b) & 0xFFFFFFFFFFFFFFFF
        # Variant 6: FNV-1a (Offset + Seed), UTF-8 bytes
        h6 = (0xcbf29ce484222325 + seed_u64) & 0xFFFFFFFFFFFFFFFF
        for b in path_str.lower().encode('utf-8'): h6 = ((h6 ^ b) * 0x00000100000001b3) & 0xFFFFFFFFFFFFFFFF
        # Variant 7: FNV-1 with seed added AFTER or Fnv64(Offset + Seed) on UTF-16LE with 0x100000001b3
        return h1, h2, h3, h4, h5, h6

    test_p = 'hotwheels3/Config/UserEngine.ini'
    eoff = files[test_p]
    want_h = phi_map[eoff]
    cands = fnv64_ue_char(test_p, seed)
    print(f'PHI hash for {test_p}: want={want_h:#018x}')
    for vi, hv in enumerate(cands, 1):
        print(f'  variant {vi}: {hv:#018x} match={hv == want_h}')
    # Also test with leading slash
    cands_sl = fnv64_ue_char('/' + test_p, seed)
    for vi, hv in enumerate(cands_sl, 1):
        if hv == want_h:
            print(f'  MATCH WITH LEADING SLASH variant {vi}!')

    # Inspect inline FPakEntry of UserEngine.ini
    er = uepak.R(enc_bytes, eoff)
    v = er.take('<I')
    off = er.take('<I' if v >> 31 & 1 else '<Q')
    raw = er.take('<I' if v >> 30 & 1 else '<Q')
    hdr = uepak.read_range(f, off, 53, test_p, length=sz)
    print(f'Uncompressed entry {test_p}: enc_bytes={enc_bytes[eoff:eoff+16].hex()}, v={v:#010x}, off={off:#x}, raw={raw}')
    print(f'  inline FPakEntry (53B): {hdr.hex()}')
    print(f'  unpacked <qqqi20sBI: {struct.unpack("<qqqi20sBI", hdr)}')
