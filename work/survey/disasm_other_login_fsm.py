import struct
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

BIN_PATH = r"d:\playground\swap2-hotwheels\work\pack\android-pack\main.patched.bin"
with open(BIN_PATH, "rb") as f:
    data = f.read()

md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
md.detail = False

def dis(va, count=55, title=""):
    print(f"\n=== {title} @ 0x{va:08x} ({count} insns) ===")
    for insn in md.disasm(data[va:va + count*4], va):
        print(f"0x{insn.address:08x}: {insn.mnemonic:8s} {insn.op_str}")
        if insn.mnemonic in ("retab", "ret") and insn.address > va + 8:
            # print a few more or stop? let's stop after 2 insns if next is pacibsp or udf
            pass

def dump_vtable_from_ctor(ctor_va, name):
    # Find adrp+add loading vtable in ctor
    print(f"\n*** Inspecting {name} ctor/helper 0x{ctor_va:08x} ***")
    dis(ctor_va, 30, name)

# Inspect the functions from the registration table!
funcs = [
    (0x052bf8e4, "UDialogToTransitionFsmState"),
    (0x04a77dc0, "UMpErrorFsmState"),
    (0x04a77830, "UMpCheckLoginFsmState"),
    (0x0530aa18, "UCheckConnectionStatusFsmState"),
    (0x052e3084, "UEnableOnlineOperationsFsmState"),
    (0x04bd0ae8, "UMpProfileLoadedFsmState"),
    (0x0531f240, "URetryLoginFsmState (0x975a840)"),
]

for va, name in funcs:
    dis(va, 55, name)
