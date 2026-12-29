import pathlib
import struct
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

MAIN = pathlib.Path(r'd:\playground\swap2-hotwheels\work\pack\android-pack\main.patched.bin')
data = MAIN.read_bytes()
md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)

def dis(start, nbytes, title=''):
    print(f'\n=== {title} ({start:#x}..{start+nbytes:#x}) ===')
    for ins in md.disasm(data[start:start+nbytes], start):
        print(f'  {ins.address:#010x}: {ins.mnemonic:8s} {ins.op_str}')

def cstr(va):
    end = data.find(b'\x00', va, va + 200)
    return data[va:end].decode('ascii', errors='replace') if end > va else ''

def u16str(va):
    end = va
    while end + 2 <= len(data) and (data[end] != 0 or data[end+1] != 0) and end - va < 200: end += 2
    return data[va:end].decode('utf-16-le', errors='replace')

dis(0x04ff4050, 0x140, 'DIALOG-OL_MILENET-GENERIC-ERROR #1 @ 0x4ff40c0')
dis(0x05073e20, 0x140, 'DIALOG-OL_MILENET-GENERIC-ERROR #2 @ 0x5073ea8')

# Also check what strings 0x04bcf1f0's dialog lookup (0x04a819bc) uses, AND check the remaining strings in UMpProfileInitializationFsmState ctor!
print('\n=== UMpProfileInitializationFsmState ctor strings ===')
for lbl, va, k in [('+0x98', 0x82d4cce, 'a'), ('+0xa8', 0x82a55f9, 'a'), ('+0xe0', 0x82a3f26, 'a'), ('+0xf0', 0x82a3868, 'a'), ('+0x108', 0x7b17836, 'u16')]:
    print(f'  {lbl}: "{cstr(va) if k=="a" else u16str(va)}"')

# Also search main for "RETRY" / "Retry" / "CANCEL" / "Cancel" / "Offline" in 0x4f00000..0x5600000 (hotwheels3 game code!)
words = memoryview(data[:0x7a30000]).cast('I')
# Find callers of 0x470a4fc (IsMileNetEnabled) in hotwheels3 game code (0x5200000..0x5600000): check 0x527d3d0, 0x52e30c0, 0x530b4b0, 0x53cc2a8
for va in [0x527d3d0, 0x530b4b0, 0x53ec624]:
    dis(va - 0x20, 0x60, f'hotwheels3 caller of IsMileNetEnabled @ {va:#x}')
