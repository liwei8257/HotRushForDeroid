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

# 1. Find all callers of UIgnitionCoreSettings::StaticClass (0x3f55410) and GetDefault wrapper if any
c_sc = find_bl_callers([0x3f55410])[0x3f55410]
print(f'=== Callers of 0x3f55410 (UIgnitionCoreSettings::StaticClass): {len(c_sc)} ===')
for a, op in c_sc:
    # Check next 24 instructions for ldrb w*, [x*, #0x2c]
    has_2c = False
    for k in range(1, 30):
        w = words[a // 4 + k]
        if (w & 0xffc00000) == 0x39400000 and ((w >> 10) & 0xfff) == 0x2c:
            has_2c = True
            break
    print(f'  {a:#010x} ({op}) reads_0x2c={has_2c}')
    if has_2c:
        dis(a - 0x10, 0x90, f'UIgnitionCoreSettings::bSwitchNetworkInterfaceEnabled reader @ {a:#x}')

# 2. Check all 6 callers of 0x15cc0 (nifm SubmitNetworkRequestAndWait wrapper)
print('\n=== 6 callers of 0x15cc0 (nifm RequestNetwork) ===')
for va in [0x7fb4a8, 0x1056ea4, 0x3ccab74, 0x3ce3874, 0x3ce4c6c, 0x3ce5bd0]:
    dis(va - 0x28, 0x60, f'nifm caller {va:#x}')

# 3. Disassemble the 3 callers of 0x0470a380 and first 6 callers of 0x0470a504 (bOnlineOperationsEnabled)
for va in [0x46b2c1c, 0x46bad58, 0x4bd4f48]:
    dis(va - 0x20, 0x70, f'caller of 0x470a380 @ {va:#x}')

for va in [0x46d7c94, 0x4bc3e34, 0x4bceba4, 0x4bcf874, 0x4bd5194, 0x530aa68]:
    dis(va - 0x20, 0x70, f'caller of 0x470a504 (bOnlineOperationsEnabled) @ {va:#x}')
