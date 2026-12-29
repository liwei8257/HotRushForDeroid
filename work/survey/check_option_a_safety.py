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

# 1. Disassemble 0x4bcd518..0x4bcd640 (Success exit path of UMpProfileInitializationFsmState!)
dis(0x4bcd518, 0x130, 'UMpProfileInitializationFsmState 0x4bcd518..0x4bcd648 (Success/Offline exit)')

# 2. Check what writes to 0xbec9560 / 0xbec9570 / 0xbec9578 / 0xbec9580 (the static FName transition tags!)
print('\n=== Initializers of 0xbec9560..0xbec9588 (ProfileInit FName transition tags) ===')
for idx in range(0x04bb0000 // 4, 0x04be0000 // 4):
    w = words[idx]
    if (w & 0x9f000000) != 0x90000000: continue
    pc = idx * 4
    imm = (((w >> 5) & 0x7ffff) << 2) | ((w >> 29) & 3)
    if imm & (1 << 20): imm -= (1 << 21)
    page = (pc & ~0xfff) + (imm << 12)
    if page != 0xbec9000: continue
    rd = w & 0x1f
    for k in range(1, 6):
        w2 = words[idx + k]
        if (w2 & 0xffc00000) == 0x91000000 and ((w2 >> 5) & 0x1f) == rd:
            off = (w2 >> 10) & 0xfff
            if 0x540 <= off <= 0x590:
                print(f'  {pc:#010x} -> 0xbec9{off:03x}')
            break

# 3. Check 0x581af28 (game-code xref to OnlineSubsystemNintendo!)
dis(0x581aef0, 0xa0, 'Game xref to OnlineSubsystemNintendo @ 0x581af28')

# 4. Check what 0x04bcec00..0x04bced20 does (tail of 0x4bceb44 - sets [x20+0x174] and State=0xb!)
dis(0x4bcebe8, 0xc0, 'Tail of 0x4bceb44 (sets exit tag and state 0xb)')

# 5. Check ALL xrefs to "Nintendo" UTF-16 or ASCII in 0x4500000..0x5900000 (game/ignition code) to see if anything hardcodes Get("Nintendo")!
n_u16 = 'Nintendo'.encode('utf-16-le')
n_vas = []
pos = 0
while True:
    i = data.find(n_u16, pos)
    if i < 0: break
    # check exact string "Nintendo\0"
    if i >= 2 and data[i-2:i] == b'\x00\x00' and data[i+16:i+18] == b'\x00\x00':
        n_vas.append(i)
    pos = i + 2
print(f'\nExact U16 "Nintendo" VAs: {[hex(x) for x in n_vas]}')
by_page = {}
for va in n_vas: by_page.setdefault(va & ~0xfff, []).append(va)
for idx in range(0x04500000 // 4, 0x05900000 // 4):
    w = words[idx]
    if (w & 0x9f000000) != 0x90000000: continue
    pc = idx * 4
    imm = (((w >> 5) & 0x7ffff) << 2) | ((w >> 29) & 3)
    if imm & (1 << 20): imm -= (1 << 21)
    page = (pc & ~0xfff) + (imm << 12)
    if page not in by_page: continue
    rd = w & 0x1f
    for k in range(1, 7):
        w2 = words[idx + k]
        if (w2 & 0xffc00000) == 0x91000000 and ((w2 >> 5) & 0x1f) == rd:
            va = page + ((w2 >> 10) & 0xfff)
            if va in n_vas:
                print(f'  Game-code xref to U16 "Nintendo" ({va:#x}) at {pc:#010x}')
                break
