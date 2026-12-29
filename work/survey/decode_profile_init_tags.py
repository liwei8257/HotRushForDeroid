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

# 1. Decode 0x4bb7d70..0x4bb7e60 (the FName transition tags 0xbec9540..0xbec9588!)
dis(0x4bb7d68, 0xf8, 'ProfileInit static FName transition tags 0xbec9540..0xbec9588')

# 2. Check strings at 0x82c6a33, 0x82c685a, 0x7c72a66
print('\n=== Key strings ===')
print(f'  0x082c6a33 (ASCII): "{cstr(0x082c6a33)}"')
print(f'  0x082c685a (ASCII): "{cstr(0x082c685a)}"')
print(f'  0x07c72a66 (U16):   "{u16str(0x07c72a66)}"')

# 3. Check 0x186228 (called at 0x581af48 with OnlineSubsystemNintendo, bEnabled, 1) and 0x4bd00b4 (called at 0x4bcd528)
dis(0x186228, 0x40, '0x186228 (GConfig::SetBool?)')
dis(0x4bd00b4, 0x40, '0x4bd00b4 (called at 0x4bcd528)')

# 4. Also check 0x4bd0108..0x4bd0170 (called at 0x4bcd4c8)
dis(0x4bd0108, 0x60, '0x4bd0108 (called at 0x4bcd4c8)')

# 5. Check ALL readers of [x19, #0x49] (bShowErrorDialog) / [x19, #0x83] / [x19, #0x156] in 0x4bcc000..0x4bd1000
#    AND check UMpProfileInitializationFsmState constructor to see default flags!
p8 = struct.pack('<Q', 0x4bccf54) # Tick function!
pos = 0
while True:
    i = data.find(p8, pos)
    if i < 0: break
    print(f'UMpProfileInitializationFsmState vtable slot pointing to Tick(0x4bccf54) at {i:#010x}')
    pos = i + 8
