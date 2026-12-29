import pathlib
import struct
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

MAIN = pathlib.Path(r'd:\playground\swap2-hotwheels\work\pack\android-pack\main.patched.bin')
data = MAIN.read_bytes()
md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)

def u16str(va):
    end = va
    while end + 2 <= len(data) and (data[end] != 0 or data[end+1] != 0) and end - va < 240:
        end += 2
    return data[va:end].decode('utf-16-le', errors='replace')

def dis(start, nbytes, title=''):
    print(f'\n=== {title} ({start:#x}..{start+nbytes:#x}) ===')
    for ins in md.disasm(data[start:start+nbytes], start):
        print(f'  {ins.address:#010x}: {ins.mnemonic:8s} {ins.op_str}')

print('=== Key UTF-16 strings ===')
for va in [0x7e2caf6, 0x7e2ad20, 0x7b07902, 0x7ccbdec, 0x7ccbe10, 0x7ccbe18, 0x7d14056]:
    print(f'  {va:#010x}: "{u16str(va)}"')

dis(0x13b6868, 0x30, 'SetBitFuncs around bSwitchNetworkInterfaceEnabled (0x13b6880)')
dis(0x15d00, 0x1c0, 'nn::nifm wrapper (0x15d00..0x15ec0)')
dis(0x4711900, 0xa0, '0x4711910 target (when MileNetOnline key1 == false)')
dis(0x4be27d0, 0x140, '0x4be2818..0x4be28f0 (MileNetOnline key at 0x7b07902)')

# Search for UTF-16 "bOnlineOperationsEnabled" and "HW.ForcedMenuFlowMode"
for term in ['bOnlineOperationsEnabled', 'ForcedMenuFlowMode', 'bSwitchNetworkInterfaceEnabled', 'SwitchNetwork']:
    needle = term.encode('utf-16-le')
    pos = 0
    hits = []
    while True:
        idx = data.find(needle, pos)
        if idx < 0: break
        hits.append((idx, u16str(idx)))
        pos = idx + len(needle)
    print(f'\nU16 "{term}": {[(hex(a), s[:80]) for a, s in hits[:10]]}')
