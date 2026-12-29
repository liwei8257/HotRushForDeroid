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

def u16str(va):
    end = va
    while end + 2 <= len(data) and (data[end] != 0 or data[end+1] != 0) and end - va < 200:
        end += 2
    return data[va:end].decode('utf-16-le', errors='replace')

# 1. 0xf110 (checked at 0x4bcf8e0)
dis(0xf110, 0x60, '0xf110 (called at 0x4bcf8e0)')

# 2. 0x4bcf950..0x4bcfa60 (offline skip path 0x4bcf970 & state transitions!)
dis(0x4bcf950, 0x110, '0x4bcf950..0x4bcfa60 (offline skip vs connect)')

# 3. 0x4709a6c (called at 0x4bcf920 when 0xf110 returns 0!)
dis(0x4709a6c, 0x120, '0x4709a6c (called when 0xf110 == 0)')

# 4. 0x4bcd6c0..0x4bcd820 (error dialog path in UMpProfileInitializationFsmState!)
dis(0x4bcd6c0, 0x150, '0x4bcd6c0..0x4bcd810 (dialog/error path in ProfileInit)')

# 5. Also check 0x4714744 (called at 0x4bcf86c / 0x4bcf88c right before bOnlineOperationsEnabled!)
dis(0x4714744, 0x90, '0x4714744 (called right before IsOnlineOperationsEnabled)')

# 6. Check strings at 0x7dc9c2a, 0x7b6f990, 0x7e9ccfc, 0x7afe00a (from 0x4bcd1ec..0x4bcd214!)
print('\n=== Strings at 0x4bcd1ec..0x4bcd214 (UMpProfileInitializationFsmState) ===')
for va in [0x7dc9c2a, 0x7b6f990, 0x7e9ccfc, 0x7afe00a]:
    print(f'  {va:#010x}: "{u16str(va)}"')
