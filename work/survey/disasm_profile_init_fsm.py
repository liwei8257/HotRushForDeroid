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

# 1. Disassemble UMpProfileInitializationFsmState state-machine switch around 0x4bcd000 and 0x4bcd170!
dis(0x4bccf40, 0x260, 'UMpProfileInitializationFsmState Tick/Switch (0x4bccf40..0x4bcd1a0)')

# 2. Check ALL xrefs to HW.ForcedMenuFlowMode (0x7dd99ac)!
by_page = {0x7dd9000: 0x7dd99ac}
for idx in range(len(words) - 1):
    w = words[idx]
    if (w & 0x9f000000) != 0x90000000: continue
    pc = idx * 4
    imm = (((w >> 5) & 0x7ffff) << 2) | ((w >> 29) & 3)
    if imm & (1 << 20): imm -= (1 << 21)
    page = (pc & ~0xfff) + (imm << 12)
    if page != 0x7dd9000: continue
    rd = w & 0x1f
    for k in range(1, 7):
        w2 = words[idx + k]
        if (w2 & 0xffc00000) == 0x91000000 and ((w2 >> 5) & 0x1f) == rd and ((w2 >> 10) & 0xfff) == 0x9ac:
            print(f'HW.ForcedMenuFlowMode xref at {pc:#010x}')
            dis(pc - 0x20, 0x80, f'HW.ForcedMenuFlowMode registration @ {pc:#x}')
            break

# 3. Check 0x04bd0108 (called at 0x4bcd4c8 / 0x4bcd918!)
dis(0x4bd0108, 0x120, '0x4bd0108 (CheckMileNet / PrivilegeCheck?)')

# 4. Check 0x04bd031c (tail-called at 0x4bcd1e8 - exit of ProfileInit!)
dis(0x4bd031c, 0xc0, '0x4bd031c (ProfileInit state exit/transition)')

# 5. Check 0x04bcf470..0x4bcf600 (rest of ShowDialog 0x4bcf1f0 - what dialog tag it shows!)
dis(0x4bcf470, 0x150, '0x4bcf470 (ShowDialog 0x4bcf1f0 main path)')
