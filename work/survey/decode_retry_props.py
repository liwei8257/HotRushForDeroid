import struct

BIN_PATH = r"d:\playground\swap2-hotwheels\work\pack\android-pack\main.patched.bin"
with open(BIN_PATH, "rb") as f:
    data = f.read()

def read_cstr(va, max_len=120):
    if not (0 <= va < len(data)): return ""
    end = data.find(b"\x00", va, va + max_len)
    if end == -1: end = va + max_len
    return data[va:end].decode("ascii", errors="replace")

def read_utf16(va, max_chars=90):
    if not (0 <= va < len(data) - 2): return ""
    out = []
    for i in range(max_chars):
        c = struct.unpack_from("<H", data, va + i*2)[0]
        if c == 0: break
        out.append(chr(c) if 32 <= c < 127 else f"\\u{c:04x}")
    return "".join(out)

print("=== URetryLoginFsmState default FNames ===")
print("  +0x54 (button 4):", repr(read_cstr(0x08086397)))
print("  +0x5c (button 2):", repr(read_cstr(0x081de80e)))
print("  +0x64 (button 8):", repr(read_cstr(0x081a44c4)))

print("\n=== Class at 0x05175d80 (whose +0x492 is set to 1 on button 2) ===")
print("  0x07c86354:", repr(read_utf16(0x07c86354)))
print("  0x07da9b42:", repr(read_utf16(0x07da9b42)))

def dump_props(name, start, end):
    print(f"\n=== Properties of {name} (0x{start:08x}..0x{end:08x}) ===")
    for addr in range(start, end, 8):
        p = struct.unpack_from("<Q", data, addr)[0]
        if not (0x8000000 <= p < len(data)):
            continue
        pname_va = struct.unpack_from("<Q", data, p)[0]
        pname = read_cstr(pname_va, 80)
        # UE5.7 FPropertyParamsBase: check raw u16s/u32s
        raw = [struct.unpack_from("<H", data, p + o)[0] for o in range(0x10, 0x38, 2)]
        print(f"  0x{p:08x}: '{pname}'  raw16@+10..+36={[hex(x) for x in raw[:12]]}")

dump_props("URetryLoginFsmState", 0x0975a4a8, 0x0975a4d8)
dump_props("UCheckConnectionStatusFsmState", 0x09476d28, 0x09476d68)
dump_props("UCheckMileNetAllowedFsmState", 0x09477f90, 0x09477fa0)
dump_props("UEnableOnlineOperationsFsmState", 0x09509a48, 0x09509a58)
dump_props("UMpProfileInitializationFsmState", 0x092f3c08, 0x092f3d18)
