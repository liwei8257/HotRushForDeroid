import struct, sys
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

def dis(va, count=55, title=""):
    print(f"\n=== {title} @ 0x{va:08x} ===")
    for insn in md.disasm(data[va:va + count*4], va):
        print(f"0x{insn.address:08x}: {insn.mnemonic:8s} {insn.op_str}")

# 1. What class IS vtable 0x09357be8 (0x04bd117c)?
print("=== Vtable 0x09357be8 (0x04bd117c) ===")
p = struct.pack("<Q", 0x04bd117c)
idx = data.find(p, 0x8c00000, 0x9e00000)
print(f"  0x04bd117c vtable slot at 0x{idx:08x}")
if idx != -1:
    for off in range(-0x20, 0x40, 8):
        val = struct.unpack_from("<Q", data, idx + off)[0]
        s = ""
        if 0x7a30000 <= val < 0x8050000: s = "UTF16=" + repr(read_utf16(val, 60))
        elif 0x8050000 <= val < 0x863a000: s = "ASCII=" + repr(read_cstr(val, 60))
        print(f"    {off:+04x}: 0x{val:016x} {s}")

# 2. Check UMpErrorFsmState vtable & methods! (0x092eb428 had -0x28 = 0x04a76b78, +0x18 = 0x04a76d90)
print("\n=== UMpErrorFsmState vtable around 0x092eb428 ===")
for off in range(-0x40, 0x30, 8):
    val = struct.unpack_from("<Q", data, 0x092eb428 + off)[0]
    print(f"  {off:+04x}: 0x{val:016x}")
# Find where UMpErrorFsmState::OnEnter is! Search for its vtable by checking ctor in 0x04a76cdc
dis(0x04a76cdc, 40, "UMpErrorFsmState GetPrivateStaticClass (0x04a76cdc)")

# 3. Check ALL FsmState classes in /Script/hotwheels3 or /Script/ignitiongameplay that call 0x46a2da0 or 0x42307a4!
# Specifically check: what is 0x04bc3000..0x04bc3b40 (UIgnitionOnlineOperationsWithLoginState)?
# And what are ALL callers of 0x046a2da0 in 0x04ba0000..0x04bd5000 (the Ignition MP FSM file!)?
print("\n=== ALL callers of 0x046a2da0 in 0x04ba0000..0x04be2000 ===")
for c in [0x04ba90d4, 0x04bab294, 0x04bb0c44, 0x04bb35a8, 0x04bb9db8, 0x04bbae20, 0x04bbc048,
          0x04bc1850, 0x04bc4564, 0x04bc4aa0, 0x04bc5b08, 0x04bc6b38, 0x04bc9dbc, 0x04bcae94,
          0x04bce044, 0x04bd0518, 0x04be1d10]:
    # find enclosing pacibsp
    cur = c & ~3
    while cur > 0x4b00000 and struct.unpack_from("<I", data, cur)[0] != 0xd503237f:
        cur -= 4
    # find vtable ref to cur
    vp = data.find(struct.pack("<Q", cur), 0x8c00000, 0x9e00000)
    cname = ""
    if vp != -1:
        for d in range(-0x40, 0x80, 8):
            q = struct.unpack_from("<Q", data, vp + d)[0]
            if 0x7a30000 <= q < 0x8050000 and struct.unpack_from("<H", data, q)[0] == ord('U'):
                cname = read_utf16(q, 50)
                break
    # check if any mov w?, #imm in fn..c
    movs = []
    for insn in md.disasm(data[cur:c], cur):
        if insn.mnemonic == "mov" and "#0x" in insn.op_str:
            movs.append(insn.op_str)
    print(f"  0x{c:08x} in fn 0x{cur:08x} vtable={hex(vp) if vp!=-1 else 'none'} class='{cname}' movs={movs[:6]}")

# 4. Also check Manifest_UFSFiles_Switch2.txt inside .nup for Boot/Login/Title/MainMenu FSM assets!
sys.path.insert(0, r"d:\playground\swap2-hotwheels\Swap2-Native\dm\tools")
import nup
NUP_PATH = r"C:\Users\new\Desktop\playground\hot\HOT WHEELS INFINITE RUSH [0400DBB02626E000](v1.0.9)(10 DLC).nup"
with nup.Nup(NUP_PATH) as n:
    pkg = n.package("base")
    manifest = pkg.read("romfs", "Manifest_UFSFiles_Switch2.txt").decode("utf-8", errors="ignore")
    lines = [l.split("\t")[0] for l in manifest.splitlines() if any(k in l.lower() for k in ["fsm", "boot", "login", "retry", "offline", "error", "title", "dialog"])]
    print(f"\n=== Manifest_UFSFiles_Switch2.txt matching FSM/Boot/Login/Dialog ({len(lines)} total, showing FSM/Boot/Login/Dialog) ===")
    for l in lines:
        if any(k in l.lower() for k in ["fsm", "login", "retry", "offline", "startpage", "boot", "connection", "dialog"]):
            if l.endswith(".uasset"):
                print(" ", l)
