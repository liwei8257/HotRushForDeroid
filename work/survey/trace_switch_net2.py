import pathlib
import struct
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

MAIN = pathlib.Path(r'd:\playground\swap2-hotwheels\work\pack\android-pack\main.patched.bin')
data = MAIN.read_bytes()
TEXT_END = 0x7a30000
md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
words = memoryview(data[:TEXT_END]).cast('I')

def dis(start, nbytes, title=''):
    print(f'\n=== {title} ({start:#x}..{start+nbytes:#x}) ===')
    for ins in md.disasm(data[start:start+nbytes], start):
        print(f'  {ins.address:#010x}: {ins.mnemonic:8s} {ins.op_str}')

def find_bl_callers(targets):
    out = {t: [] for t in targets}
    for idx in range(len(words)):
        w = words[idx]
        if (w & 0x7c000000) == 0x14000000:
            imm = w & 0x03ffffff
            if imm & (1 << 25): imm -= (1 << 26)
            tgt = idx * 4 + (imm << 2)
            if tgt in out:
                out[tgt].append((idx * 4, 'BL' if (w >> 31) else 'B'))
    return out

# 1. Inspect 0x3f57b40 (UIgnitionCoreSettings::StaticClass) and its callers!
dis(0x3f57b40, 0x40, '0x3f57b40 (UIgnitionCoreSettings::StaticClass)')
c_ics = find_bl_callers([0x3f57b40])[0x3f57b40]
print(f'\nCallers of 0x3f57b40: {len(c_ics)} -> {[(hex(a), op) for a, op in c_ics]}')
for a, op in c_ics:
    for k in range(1, 35):
        w = words[a // 4 + k]
        if (w & 0xffc00000) == 0x39400000 and ((w >> 10) & 0xfff) == 0x2c:
            dis(a - 0x10, 0x90, f'Reads [UIgnitionCoreSettings + 0x2c] (bSwitchNetworkInterfaceEnabled) @ {a:#x}')
            break

# 2. Check the 3 callers of 0x470a380 (IsMileNetEnabled && IsOnlineOperationsEnabled && ...)
for va in [0x46b2c1c, 0x46bad58, 0x4bd4f48]:
    dis(va - 0x20, 0x80, f'caller of 0x470a380 @ {va:#x}')

# 3. Check 0x46d7c94 and 0x4bc3e34 (callers of bOnlineOperationsEnabled 0x470a504)
for va in [0x46d7c94, 0x4bc3e34]:
    dis(va - 0x30, 0x80, f'caller of 0x470a504 @ {va:#x}')

# 4. Find all callers of 0x470a504's second half (0x5310dd4, 0x5318f10, 0x531e8fc, 0x53cc28c, 0x54fbef0)
for va in [0x5310dd4, 0x5318f10, 0x531e8fc, 0x53cc28c, 0x54fbef0]:
    dis(va - 0x20, 0x60, f'caller of 0x470a504 @ {va:#x}')
