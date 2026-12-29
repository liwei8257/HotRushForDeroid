import struct
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

BIN_PATH = r"d:\playground\swap2-hotwheels\work\pack\android-pack\main.patched.bin"
with open(BIN_PATH, "rb") as f:
    data = f.read()

md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
md.detail = False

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

def dump_fclassparams(name, va):
    print(f"\n=== FClassParams for {name} @ 0x{va:08x} ===")
    for off in range(0, 0x60, 8):
        val = struct.unpack_from("<Q", data, va + off)[0]
        print(f"  +{off:02x}: 0x{val:016x}")
    # UE5 FClassParams layout:
    # +0x00 ClassNoRegisterFunc
    # +0x08 ClassConfigNameUTF8
    # +0x10 CppClassDynamicDefaults
    # +0x18 DependencySingletonFuncArray
    # +0x20 FuncInfo
    # +0x28 PropPointers
    # +0x30 ImplementedInterfaceArray
    # +0x38 NumDependencySingletons (u32), NumFuncs (u32)
    # +0x40 NumProperties (u32), NumInterfaces (u32)
    prop_arr = struct.unpack_from("<Q", data, va + 0x28)[0]
    num_props = struct.unpack_from("<I", data, va + 0x40)[0]
    print(f"  --> PropPointers=0x{prop_arr:08x}, NumProperties={num_props}")
    if 0x8000000 <= prop_arr < len(data) and 0 < num_props < 100:
        for i in range(num_props):
            p = struct.unpack_from("<Q", data, prop_arr + i*8)[0]
            if not (0x8000000 <= p < len(data)): continue
            # UE5 FPropertyParamsBase: +0x00 NameUTF8 (char*), +0x08 RepNotifyFuncUTF8, +0x10 PropertyFlags (u64), +0x18 Flags (u32), +0x1c ObjectFlags (u32), +0x20 SetterFunc, +0x28 GetterFunc, +0x30 ArrayDim (u16), +0x32 Offset (u16)!
            pname_va = struct.unpack_from("<Q", data, p)[0]
            pname = read_cstr(pname_va, 80)
            # Let's print the fields of the property struct to be sure of offset field location
            vals = struct.unpack_from("<QQIIHH", data, p + 0x10)
            # Also check +0x20..+0x38
            u16s = [struct.unpack_from("<H", data, p + o)[0] for o in range(0x18, 0x40, 2)]
            print(f"    prop[{i}] @ 0x{p:08x}: name='{pname}', u16s@+18..+3e={[hex(x) for x in u16s]}")

# Find FClassParams for each Z_Construct function
def find_classparams_from_zconstruct(fn_va):
    # look for adrp x1 + add x1 before bl #0x434e80
    adrp_x1 = 0
    for insn in md.disasm(data[fn_va:fn_va+0x60], fn_va):
        if insn.mnemonic == "adrp" and insn.op_str.startswith("x1,"):
            adrp_x1 = int(insn.op_str.split("#")[1], 16)
        elif insn.mnemonic == "add" and insn.op_str.startswith("x1, x1,"):
            return adrp_x1 + int(insn.op_str.split("#")[1], 0)
    return 0

for name, zc_va in [
    ("URetryLoginFsmState", 0x050ba300),
    ("UCheckConnectionStatusFsmState", 0x04ef1ed0),
    ("UCheckMileNetAllowedFsmState", 0x04ef2b80),
    ("UEnableOnlineOperationsFsmState", 0x04f4ba30),
    ("UDialogToTransitionFsmState", 0x04f32ae0),
    ("UMpProfileInitializationFsmState", 0x04a81910),
    ("UMpErrorFsmState", 0x04a76870),
    ("UMpCheckLoginFsmState", 0x04a75670),
]:
    cp = find_classparams_from_zconstruct(zc_va)
    if cp:
        dump_fclassparams(name, cp)
    else:
        print(f"Could not find ClassParams for {name} (zc=0x{zc_va:08x})")

# Also check what class 0x05175d80 is!
print("\n=== Class at 0x05175d80 ===")
for insn in md.disasm(data[0x05175d80:0x05175e20], 0x05175d80):
    print(f"  0x{insn.address:08x}: {insn.mnemonic:8s} {insn.op_str}")
print("  0x07eb5438:", read_utf16(0x07eb5438))
print("  0x07d99082:", read_utf16(0x07d99082))

# Also disassemble URetryLoginFsmState's constructor 0x050ba1d0!
print("\n=== URetryLoginFsmState ctor 0x050ba1d0 ===")
for insn in md.disasm(data[0x050ba1d0:0x050ba244], 0x050ba1d0):
    print(f"  0x{insn.address:08x}: {insn.mnemonic:8s} {insn.op_str}")
