import pathlib
import struct
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

MAIN = pathlib.Path(r'd:\playground\swap2-hotwheels\work\pack\android-pack\main.patched.bin')
data = MAIN.read_bytes()
md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)

def dis(start, nbytes):
    print(f'--- Disasm {start:#x}..{start+nbytes:#x} ---')
    for ins in md.disasm(data[start:start+nbytes], start):
        print(f'  {ins.address:#010x}: {ins.mnemonic:8s} {ins.op_str}')

# Inspect MileNetOnline bEnabled xrefs (especially 0x457af10, 0x45d2134, 0x4be2818, 0x4711244)
for va in [0x457aec0, 0x45d20f0, 0x4be27d0, 0x4711200]:
    dis(va, 0x100)

# Inspect UIgnitionCoreSettings FPropertyParams table around 0x08e7eec8
print('\n--- UIgnitionCoreSettings FPropertyParams around 0x08e7eec8 ---')
for off in range(0x08e7ee48, 0x08e7ef48, 8):
    v = struct.unpack_from('<Q', data, off)[0]
    s = ''
    if 0x07a00000 <= v < 0x09e00000:
        end = data.find(b'\x00', v, v + 80)
        if end > v and all(0x20 <= b < 0x7f for b in data[v:end]):
            s = f'  "{data[v:end].decode()}"'
    print(f'  {off:#010x}: {v:#018x}{s}')
