import struct, sys, hashlib
sys.path.insert(0, r"d:\playground\swap2-hotwheels\Swap2-Native\dm\tools")
import romfs

NUP = r"C:\Users\new\Desktop\playground\hot\HOT WHEELS INFINITE RUSH [0400DBB02626E000](v1.0.9)(10 DLC).nup"
f = romfs.open(f"{NUP}:base/romfs/hotwheels3/Content/Paks/pakchunk0-Switch2.pak", "rb")
# Read UE5 Pak v12 footer (last 221 bytes = 16+1+4+8+8+20+160? Let's search for Pak magic 0x5A6F12E1 near end!)
f.seek(0, 2)
fsize = f.tell()
f.seek(fsize - 512)
tail = f.read(512)
m = tail.rfind(struct.pack("<I", 0x5A6F12E1))
print(f"Pak size={fsize}, magic offset from end=-{512-m}")
ver, idx_off, idx_size = struct.unpack_from("<IQQ", tail, m + 4)
print(f"Pak version={ver}, idx_off={idx_off}, idx_size={idx_size}")
# Read primary index
f.seek(idx_off)
idx = f.read(idx_size)
# Mount point FString
mlen = struct.unpack_from("<i", idx, 0)[0]
pos = 4
mp = idx[pos:pos+mlen].rstrip(b"\x00").decode("ascii", errors="replace")
pos += mlen
num_entries, path_hash_seed, has_path_hash_idx, path_hash_off, path_hash_size, has_full_dir_idx, full_dir_off, full_dir_size, enc_size = struct.unpack_from("<IQBQQBQQI", idx, pos)
pos += struct.calcsize("<IQBQQBQQI")
enc_entries = idx[pos:pos+enc_size]
print(f"Mount='{mp}', num_entries={num_entries}, full_dir_off={full_dir_off}, full_dir_size={full_dir_size}, enc_size={enc_size}")

# Parse full directory index to find AssetRegistry.bin, .locres, and any FSM/Dialog JSON/CSV/ini files!
f.seek(full_dir_off)
fdi = f.read(full_dir_size)
p = 0
dir_count = struct.unpack_from("<I", fdi, p)[0]; p += 4
found = []
for _ in range(dir_count):
    dlen = struct.unpack_from("<i", fdi, p)[0]; p += 4
    dname = fdi[p:p+dlen].rstrip(b"\x00").decode("utf-8", errors="replace"); p += dlen
    fcnt = struct.unpack_from("<I", fdi, p)[0]; p += 4
    for _ in range(fcnt):
        flen = struct.unpack_from("<i", fdi, p)[0]; p += 4
        fname = fdi[p:p+flen].rstrip(b"\x00").decode("utf-8", errors="replace"); p += flen
        enc_off = struct.unpack_from("<i", fdi, p)[0]; p += 4
        full = dname + fname
        fl = full.lower()
        if "assetregistry" in fl or (fl.endswith(".locres") and "/en/" in fl) or "fsm" in fl or "dialog" in fl or "offline" in fl or "login" in fl:
            found.append((full, enc_off))

print(f"\nFound {len(found)} interesting entries in pakchunk0-Switch2.pak:")
for full, enc_off in found[:60]:
    if enc_off >= 0:
        flags = struct.unpack_from("<I", enc_entries, enc_off)[0]
        comp_method = (flags >> 23) & 0x3f
        print(f"  comp={comp_method} off={enc_off:8d}  {full}")
    else:
        print(f"  unencoded({enc_off})  {full}")
