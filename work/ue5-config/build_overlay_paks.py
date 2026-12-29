#!/usr/bin/env python3
"""Build and independently verify UE 5.7.4 Pak v12 uncompressed unencrypted _P.pak config overlays.

Matches the exact binary structure verified from hotwheels3/Content/Paks/pakchunk0-Switch2.pak:
- Pak Version 12, magic 0x5A6F12E1 at EOF - 0xcc (footer 221 = 0xDD bytes)
- Mount point: '../../../' (NUL-terminated FString)
- Inline 53-byte FPakEntry (<qqqi20sBI) + raw data (16-byte aligned)
- EncodedPakEntries: 0xE0000000 (<I) + offset (<I) + raw_size (<I)
- PathHashIndex: TMap<u64, i32> using FNV1a-64(0xcbf29ce484222325 + seed, UTF-16LE(path.lower()))
  followed by PrunedDirectoryIndex (dir names NUL-terminated, file names non-NUL UTF-8)
- FullDirectoryIndex: root '/' + directory entries (dir names NUL-terminated, file names non-NUL UTF-8)
- SHA-1 verified on every file payload, PHI, FDI, and Primary Index.
"""
import hashlib
import os
import struct
from collections import defaultdict

PAK_MAGIC = 0x5A6F12E1
PAK_VERSION = 12
MOUNT_POINT = '../../../'
PATH_HASH_SEED = 0x7B015B0E  # same seed format as pakchunk0-Switch2.pak


def fstr_nul(s: str) -> bytes:
    b = s.encode('utf-8') + b'\x00'
    return struct.pack('<i', len(b)) + b


def fstr_v12_file(s: str) -> bytes:
    b = s.encode('utf-8')
    return struct.pack('<i', len(b)) + b


def fnv64_ue(path_str: str, seed: int) -> int:
    """Exact UE5 FPakFile::HashPath verified against pakchunk0-Switch2.pak."""
    h = (0xCBF29CE484222325 + seed) & 0xFFFFFFFFFFFFFFFF
    for byte in path_str.lower().encode('utf-16-le'):
        h = ((h ^ byte) * 0x00000100000001B3) & 0xFFFFFFFFFFFFFFFF
    return h


def serialize_dir_index(dir_map: dict[str, list[tuple[str, int]]]) -> bytes:
    out = bytearray()
    out += struct.pack('<i', len(dir_map))
    for dn, entries in dir_map.items():
        out += fstr_nul(dn)
        out += struct.pack('<i', len(entries))
        for fn, enc_off in entries:
            out += fstr_v12_file(fn)
            out += struct.pack('<i', enc_off)
    return bytes(out)


def build_pak_v12(out_path: str, file_list: list[tuple[str, bytes]]) -> None:
    """Write an uncompressed, unencrypted UE 5.7.4 Pak v12 file."""
    body = bytearray()
    enc_entries = bytearray()
    phi_pairs: list[tuple[int, int]] = []
    fdi_dirs: dict[str, list[tuple[str, int]]] = {'/': []}
    pruned_dirs: dict[str, list[tuple[str, int]]] = defaultdict(list)

    for rel_path, data in file_list:
        rel_path = rel_path.replace('\\', '/').lstrip('/')
        # Align each entry to 16 bytes
        if len(body) % 16:
            body += b'\x00' * (16 - (len(body) % 16))
        entry_off = len(body)
        sha1 = hashlib.sha1(data).digest()
        # Inline FPakEntry (53 bytes): offset=0, size, raw, method=0, sha1, flags=0, block_size=0
        body += struct.pack('<qqqi20sBI', 0, len(data), len(data), 0, sha1, 0, 0)
        body += data

        # EncodedPakEntry (12 bytes): uncompressed, unencrypted, 32-bit off/raw/size flags
        enc_off = len(enc_entries)
        assert entry_off < (1 << 31) and len(data) < (1 << 31)
        flags_word = (1 << 31) | (1 << 30) | (1 << 29)  # 0xE0000000
        enc_entries += struct.pack('<III', flags_word, entry_off, len(data))

        phi_pairs.append((fnv64_ue(rel_path, PATH_HASH_SEED), enc_off))

        if '/' in rel_path:
            dpart, fpart = rel_path.rsplit('/', 1)
            dn = dpart + '/'
        else:
            dn, fpart = '/', rel_path
        fdi_dirs.setdefault(dn, []).append((fpart, enc_off))
        pruned_dirs[dn].append((fpart, enc_off))

    # Align Primary Index to 16 bytes
    if len(body) % 16:
        body += b'\x00' * (16 - (len(body) % 16))

    # Build PHI & FDI payloads first so we know their exact sizes and SHA-1s
    phi_buf = bytearray(struct.pack('<i', len(phi_pairs)))
    for h, eoff in phi_pairs:
        phi_buf += struct.pack('<Qi', h, eoff)
    phi_buf += serialize_dir_index(dict(pruned_dirs))
    phi_bytes = bytes(phi_buf)
    phi_sha1 = hashlib.sha1(phi_bytes).digest()

    fdi_bytes = serialize_dir_index(fdi_dirs)
    fdi_sha1 = hashlib.sha1(fdi_bytes).digest()

    # Primary Index size is fixed once mount/enc_entries are known; compute exact offsets
    def make_primary_index(phi_off: int, fdi_off: int) -> bytes:
        idx = bytearray()
        idx += fstr_nul(MOUNT_POINT)
        idx += struct.pack('<iQ', len(file_list), PATH_HASH_SEED)
        idx += struct.pack('<iQQ', 1, phi_off, len(phi_bytes)) + phi_sha1
        idx += struct.pack('<iQQ', 1, fdi_off, len(fdi_bytes)) + fdi_sha1
        idx += struct.pack('<i', len(enc_entries)) + enc_entries
        idx += struct.pack('<i', 0)  # unencoded entries count
        return bytes(idx)

    index_off = len(body)
    dummy_idx = make_primary_index(0, 0)
    phi_off = index_off + len(dummy_idx)
    fdi_off = phi_off + len(phi_bytes)
    index_bytes = make_primary_index(phi_off, fdi_off)
    assert len(index_bytes) == len(dummy_idx)
    index_sha1 = hashlib.sha1(index_bytes).digest()

    # Footer (221 = 0xDD bytes = 16 GUID + 1 bEncryptedIndex + 4 magic + 4 version + 8 off + 8 size + 20 sha1 + 160 methods)
    footer = (
        b'\x00' * 16
        + struct.pack('<BIIQQ', 0, PAK_MAGIC, PAK_VERSION, index_off, len(index_bytes))
        + index_sha1
        + b'\x00' * 160
    )
    assert len(footer) == 0xCC + 17

    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, 'wb') as f:
        f.write(body)
        f.write(index_bytes)
        f.write(phi_bytes)
        f.write(fdi_bytes)
        f.write(footer)


def verify_pak_v12(pak_path: str, expected_files: dict[str, bytes]) -> None:
    """Independently parse and validate every table, hash, and payload of a Pak v12 file."""
    raw = open(pak_path, 'rb').read()
    sz = len(raw)
    assert sz >= 0xCC + 17
    ft = raw[-(0xCC + 17):]
    guid = ft[:16]
    enc = ft[16]
    magic, ver, ioff, isz = struct.unpack_from('<IIQQ', ft, 17)
    isha = ft[41:61]
    assert guid == b'\x00' * 16, 'non-zero guid'
    assert enc == 0, 'encrypted index'
    assert magic == PAK_MAGIC, f'bad magic {magic:#x}'
    assert ver == PAK_VERSION, f'bad version {ver}'
    assert ioff + isz <= sz

    idx = raw[ioff:ioff + isz]
    assert hashlib.sha1(idx).digest() == isha, 'primary index SHA-1 mismatch'

    o = 0
    mlen = struct.unpack_from('<i', idx, o)[0]; o += 4
    mount = idx[o:o + mlen]; o += mlen
    assert mount == b'../../../\x00', f'unexpected mount {mount!r}'
    cnt, seed = struct.unpack_from('<iQ', idx, o); o += 12
    assert cnt == len(expected_files)
    has_phi, phi_off, phi_sz = struct.unpack_from('<iQQ', idx, o); o += 20
    phi_sha = idx[o:o + 20]; o += 20
    has_fdi, fdi_off, fdi_sz = struct.unpack_from('<iQQ', idx, o); o += 20
    fdi_sha = idx[o:o + 20]; o += 20
    assert has_phi == 1 and has_fdi == 1
    enc_len = struct.unpack_from('<i', idx, o)[0]; o += 4
    enc_bytes = idx[o:o + enc_len]; o += enc_len
    unenc_cnt = struct.unpack_from('<i', idx, o)[0]; o += 4
    assert unenc_cnt == 0 and o == len(idx), f'index tail {len(idx) - o}'

    # Verify PHI
    phi = raw[phi_off:phi_off + phi_sz]
    assert hashlib.sha1(phi).digest() == phi_sha, 'PHI SHA-1 mismatch'
    po = 0
    pc = struct.unpack_from('<i', phi, po)[0]; po += 4
    assert pc == cnt
    phi_map = {}
    for _ in range(pc):
        h, eoff = struct.unpack_from('<Qi', phi, po); po += 12
        phi_map[eoff] = h
    # Parse PrunedDirectoryIndex
    pnd = struct.unpack_from('<i', phi, po)[0]; po += 4
    for _ in range(pnd):
        dl = struct.unpack_from('<i', phi, po)[0]; po += 4
        db = phi[po:po + dl]; po += dl
        assert db.endswith(b'\x00')
        fc = struct.unpack_from('<i', phi, po)[0]; po += 4
        for _ in range(fc):
            fl = struct.unpack_from('<i', phi, po)[0]; po += 4
            fb = phi[po:po + fl]; po += fl
            assert not fb.endswith(b'\x00')
            po += 4
    assert po == len(phi), f'PHI tail {len(phi) - po}'

    # Verify FDI & payloads
    fdi = raw[fdi_off:fdi_off + fdi_sz]
    assert hashlib.sha1(fdi).digest() == fdi_sha, 'FDI SHA-1 mismatch'
    fo = 0
    nd = struct.unpack_from('<i', fdi, fo)[0]; fo += 4
    found = {}
    for _ in range(nd):
        dl = struct.unpack_from('<i', fdi, fo)[0]; fo += 4
        db = fdi[fo:fo + dl]; fo += dl
        assert db.endswith(b'\x00')
        dn = db[:-1].decode('utf-8')
        fc = struct.unpack_from('<i', fdi, fo)[0]; fo += 4
        for _ in range(fc):
            fl = struct.unpack_from('<i', fdi, fo)[0]; fo += 4
            fb = fdi[fo:fo + fl]; fo += fl
            assert not fb.endswith(b'\x00')
            eoff = struct.unpack_from('<i', fdi, fo)[0]; fo += 4
            full = (dn + fb.decode('utf-8')).lstrip('/')
            assert phi_map[eoff] == fnv64_ue(full, seed), f'PHI hash mismatch for {full}'
            v, off, rsz = struct.unpack_from('<III', enc_bytes, eoff)
            assert v == 0xE0000000
            hdr = raw[off:off + 53]
            io0, csz, usz, meth, esha, efl, bsz = struct.unpack('<qqqi20sBI', hdr)
            assert io0 == 0 and csz == rsz and usz == rsz and meth == 0 and efl == 0 and bsz == 0
            payload = raw[off + 53:off + 53 + rsz]
            assert hashlib.sha1(payload).digest() == esha, f'inline SHA-1 mismatch for {full}'
            found[full] = payload
    assert fo == len(fdi), f'FDI tail {len(fdi) - fo}'
    assert found == expected_files, 'extracted file set/bytes mismatch'
    print(f'[OK] {pak_path} ({sz:,} B): Pak v{ver}, mount={MOUNT_POINT!r}, {len(found)} file(s), all SHA-1 & PHI FNV64 verified!')


UTOC_MAGIC = b'-==--==--==--==-'
UTOC_VERSION = 8
UTOC_HEADER_SIZE = 144
UTOC_PATCH_CONTAINER_ID = 0x50B0AAA0CBFD1244  # distinct from pakchunk0-Switch2 (0x50B0AAA0CBFD1243)


def build_empty_utoc_ucas(pak_path: str) -> tuple[str, str]:
    """Write a valid 144-byte empty UTOC v8 + 16-byte empty UCAS companion beside *_P.pak.

    CRITICAL (#56/#57): In UE 5.7 IoStore-enabled Shipping builds (GUseIoStore at main+0x9e811b0 == 1),
    FPakPlatformFile::Mount (main+0x11884fc..0x118862c) requires a companion .utoc file; without it,
    Mount sets Status="utoc not found" (0x7e04cf2) and aborts at main+0x11888ac without adding the
    already-validated FPakFile to PakFiles.
    """
    base = pak_path[:-4]
    utoc_path = base + '.utoc'
    ucas_path = base + '.ucas'

    hdr = bytearray(UTOC_HEADER_SIZE)
    hdr[0:16] = UTOC_MAGIC
    hdr[16] = UTOC_VERSION
    # 20..48: TocHeaderSize, TocEntryCount, TocCompressedBlockEntryCount,
    #         TocCompressedBlockEntrySize, CompressionMethodNameCount,
    #         CompressionMethodNameLength, CompressionBlockSize
    struct.pack_into('<7I', hdr, 20, UTOC_HEADER_SIZE, 0, 0, 12, 0, 32, 65536)
    # 48..64: DirectoryIndexSize=0, PartitionCount=1, ContainerId
    struct.pack_into('<IIQ', hdr, 48, 0, 1, UTOC_PATCH_CONTAINER_ID)
    # 64..80: EncryptionKeyGuid = 0
    # 80..88: ContainerFlags=0, Reserved[3]=0, TocChunkPerfectHashSeedsCount=0
    # 88..96: PartitionSize = UINT64_MAX (matches stock global.utoc & pakchunk0-Switch2.utoc)
    struct.pack_into('<Q', hdr, 88, 0xFFFFFFFFFFFFFFFF)
    # 96..144: TocChunksWithoutPerfectHashCount=0 + Reserved = 0

    with open(utoc_path, 'wb') as f:
        f.write(hdr)
    with open(ucas_path, 'wb') as f:
        f.write(b'\x00' * 16)

    # Verify UTOC header invariants checked by FIoStoreTocResource::Read (main+0x122260)
    raw = open(utoc_path, 'rb').read()
    assert len(raw) == 144
    assert raw[:16] == UTOC_MAGIC
    assert raw[16] == 8
    assert struct.unpack_from('<I', raw, 20)[0] == 0x90
    assert struct.unpack_from('<I', raw, 32)[0] == 0x0C
    assert struct.unpack_from('<IIQ', raw, 48) == (0, 1, UTOC_PATCH_CONTAINER_ID)
    assert struct.unpack_from('<Q', raw, 88)[0] == 0xFFFFFFFFFFFFFFFF
    print(f'[OK] {utoc_path} (144 B, UTOC v8, 0 entries, ContainerId={UTOC_PATCH_CONTAINER_ID:#x}) + .ucas (16 B)')
    return utoc_path, ucas_path


def main() -> None:
    root = os.path.dirname(os.path.abspath(__file__))
    dp_rel = 'hotwheels3/Platforms/Switch2/Config/Switch2DeviceProfiles.ini'
    eng_rel = 'hotwheels3/Platforms/Switch2/Config/Switch2Engine.ini'

    # CRITICAL (#47): rom:/__chunks contains only "0". UE5's FindFilesAtPath visitor (main+0x119e18c)
    # parses pakchunk<N> via main+0x865a0 and skips any chunk N not in __chunks via
    # FSwitch2ChunkInstall::GetChunkLocation (main+0xac0). Therefore the patch pak MUST be named
    # pakchunk0-Switch2_P.pak (chunk 0 -> accepted, _P adds +100 mount priority: 103 > 3).
    # CRITICAL (#56/#57): GUseIoStore (main+0x9e811b0) == 1 requires companion .utoc + .ucas beside
    # pakchunk0-Switch2_P.pak, otherwise FPakPlatformFile::Mount aborts with "utoc not found".
    jobs = [
        (
            os.path.join(root, 'presets', '8gen2-8gb-bringup.ini'),
            os.path.join(root, 'presets', 'Switch2Engine-8gen2-8gb-no-eos.ini'),
            os.path.join(root, 'overlays', '8gen2-8gb', 'hotwheels3', 'Content', 'Paks', 'pakchunk0-Switch2_P.pak'),
        ),
        (
            os.path.join(root, 'presets', '8gen2-8gb-60fps-test.ini'),
            os.path.join(root, 'presets', 'Switch2Engine-8gen2-8gb-60fps-no-eos.ini'),
            os.path.join(root, 'overlays', '8gen2-8gb-60fps-test', 'hotwheels3', 'Content', 'Paks', 'pakchunk0-Switch2_P.pak'),
        ),
        (
            os.path.join(root, 'presets', 'y900-16gb-1080p30.ini'),
            os.path.join(root, 'presets', 'Switch2Engine-offline-no-eos.ini'),
            os.path.join(root, 'overlays', 'y900-16gb-1080p30', 'hotwheels3', 'Content', 'Paks', 'pakchunk0-Switch2_P.pak'),
        ),
        (
            os.path.join(root, 'presets', 'y900-16gb-1080p60.ini'),
            os.path.join(root, 'presets', 'Switch2Engine-y900-60fps-no-eos.ini'),
            os.path.join(root, 'overlays', 'y900-16gb-1080p60', 'hotwheels3', 'Content', 'Paks', 'pakchunk0-Switch2_P.pak'),
        ),
        (
            os.path.join(root, 'presets', 'y900-16gb-1080p60.ini'),
            os.path.join(root, 'presets', 'Switch2Engine-y900-60fps-oq0.ini'),
            os.path.join(root, 'overlays', 'y900-16gb-1080p60-oq0', 'hotwheels3', 'Content', 'Paks', 'pakchunk0-Switch2_P.pak'),
        ),
        (
            os.path.join(root, 'presets', 'y900-16gb-1080p60-lean.ini'),
            os.path.join(root, 'presets', 'Switch2Engine-y900-60fps-oq0.ini'),
            os.path.join(root, 'overlays', 'y900-16gb-1080p60-lean', 'hotwheels3', 'Content', 'Paks', 'pakchunk0-Switch2_P.pak'),
        ),
        (
            os.path.join(root, 'presets', 'y900-16gb-720p60-fsr1.ini'),
            os.path.join(root, 'presets', 'Switch2Engine-y900-60fps-no-eos.ini'),
            os.path.join(root, 'overlays', 'y900-16gb-720p60-fsr1', 'hotwheels3', 'Content', 'Paks', 'pakchunk0-Switch2_P.pak'),
        ),
    ]
    for src_dp, src_eng, out_pak in jobs:
        dp_data = open(src_dp, 'rb').read()
        eng_data = open(src_eng, 'rb').read()
        files = [(dp_rel, dp_data), (eng_rel, eng_data)]
        build_pak_v12(out_pak, files)
        verify_pak_v12(out_pak, {dp_rel: dp_data, eng_rel: eng_data})
        build_empty_utoc_ucas(out_pak)


if __name__ == '__main__':
    main()
