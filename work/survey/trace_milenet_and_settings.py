import pathlib
import struct
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

MAIN = pathlib.Path(r'd:\playground\swap2-hotwheels\work\pack\android-pack\main.patched.bin')
data = MAIN.read_bytes()
TEXT_END = 0x7a30000
md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)

def u16str(va):
    end = va
    while end + 2 <= len(data) and (data[end] != 0 or data[end+1] != 0) and end - va < 240:
        end += 2
    return data[va:end].decode('utf-16-le', errors='replace')

def cstr(va):
    end = data.find(b'\x00', va, va + 240)
    return data[va:end].decode('ascii', errors='replace') if end > va else ''

def dis(start, nbytes, title=''):
    print(f'\n=== {title} ({start:#x}..{start+nbytes:#x}) ===')
    for ins in md.disasm(data[start:start+nbytes], start):
        print(f'  {ins.address:#010x}: {ins.mnemonic:8s} {ins.op_str}')

print('=== Strings in 0x15d4c (nifm wrapper) ===')
for va in [0x7bce37c, 0x7af871a, 0x7df57d0]:
    print(f'  {va:#010x}: "{u16str(va)}"')

# Find what calls 0x4711244's enclosing function, and scan 0x46c0000..0x4760000 for ldrb [reg, #0x521] and #0x522!
print('\n=== Readers of [reg, #0x521] and [reg, #0x522] in MileNet/Online region (0x4500000..0x4c80000) ===')
words = memoryview(data[:TEXT_END]).cast('I')
for idx in range(0x4500000 // 4, 0x4c80000 // 4):
    w = words[idx]
    # LDRB Wt, [Xn, #imm]: (w & 0xffc00000) == 0x39400000
    if (w & 0xffc00000) == 0x39400000:
        imm = (w >> 10) & 0xfff
        if imm in (0x521, 0x522):
            pc = idx * 4
            rn = (w >> 5) & 0x1f
            rt = w & 0x1f
            print(f'  {pc:#010x}: ldrb w{rt}, [x{rn}, #{imm:#x}]')

# Find UIgnitionCoreSettings::StaticClass (search for ASCII "IgnitionCoreSettings" or UTF-16 0x7bcdbaa / 0x7bcdbd6)
# Find 64-bit pointer to 0x08e7eec8 (FPropertyParams for bSwitchNetworkInterfaceEnabled) to find Z_Construct_UClass_UIgnitionCoreSettings!
print('\n=== Finding UIgnitionCoreSettings StaticClass ===')
p8 = struct.pack('<Q', 0x08e7eec8)
pos = 0
while True:
    i = data.find(p8, pos)
    if i < 0: break
    print(f'  PropParams ptr at {i:#010x}')
    pos = i + 8

# Find ASCII "IgnitionCoreSettings"
for needle in [b'IgnitionCoreSettings\x00', b'RetryLoginFsmState\x00', b'CheckMileNetAllowedFsmState\x00', b'MileNetLoginFlow\x00', b'ConnectionErrorMenuTagConfiguration\x00']:
    pos = 0
    while True:
        i = data.find(needle, pos)
        if i < 0: break
        # find 64-bit ptrs to i
        ptrs = []
        pb = struct.pack('<Q', i)
        pp = 0
        while True:
            j = data.find(pb, pp)
            if j < 0: break
            ptrs.append(hex(j))
            pp = j + 8
        print(f'  ASCII "{needle[:-1].decode()}" at {i:#010x}, 64-bit ptrs={ptrs[:6]}')
        pos = i + 1

# Also check callers of 0x15ce0..0x15d30 (find prologue of 0x15d00)
dis(0x15cb0, 0x60, 'Prologue of nifm wrapper 0x15d00')
