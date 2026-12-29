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

def dis(va, count=80, title=""):
    print(f"\n=== {title} @ 0x{va:08x} ===")
    for insn in md.disasm(data[va:va + count*4], va):
        print(f"0x{insn.address:08x}: {insn.mnemonic:8s} {insn.op_str}")

# 1. Inspect UDialogToTransitionFsmState::0x052bfbf8..0x052bff00 (creates dialog & callback!)
dis(0x052bfbf8, 130, "UDialogToTransitionFsmState::CreateAndShowDialog (0x052bfbf8)")

# 2. Check UDialogToTransitionFsmState constructor (via 0x04f32a24 GetPrivateStaticClass!)
dis(0x04f32a24, 30, "UDialogToTransitionFsmState::GetPrivateStaticClass")

# 3. Check pakchunk0-Switch2.utoc compression method for OfflineLoginFsmState & MilenetInitializationFSM!
sys.path.insert(0, r"d:\playground\swap2-hotwheels\Swap2-Native\dm\tools")
sys.path.insert(0, r"d:\playground\swap2-hotwheels\Swap2-Native\dm\gfx\tools")
import romfs, uepak
NUP = r"C:\Users\new\Desktop\playground\hot\HOT WHEELS INFINITE RUSH [0400DBB02626E000](v1.0.9)(10 DLC).nup"
toc = uepak.Toc(f"{NUP}:base/romfs/hotwheels3/Content/Paks/pakchunk0-Switch2.utoc")
print(f"\nToc loaded: methods={getattr(toc, 'methods', None)}")
# Check dir(toc) to see how paths are stored
for attr in ["dir", "files", "entries", "chunks", "blocks", "methods", "block_size"]:
    if hasattr(toc, attr):
        v = getattr(toc, attr)
        print(f"  toc.{attr}: type={type(v).__name__}, len={len(v) if hasattr(v, '__len__') else v}")
