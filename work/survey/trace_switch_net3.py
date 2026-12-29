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

# 1. Disassemble the 2 callers of UIgnitionCoreSettings::StaticClass (0x3f57b40)
dis(0x4c18f80, 0xc0, 'UIgnitionCoreSettings caller #1 @ 0x4c18fb8')
dis(0x4d7e7d0, 0xc0, 'UIgnitionCoreSettings caller #2 @ 0x4d7e80c')

# Also check ADRP xrefs to 0xbe93050 (the cached UClass* of UIgnitionCoreSettings!)
print('\n=== Direct ADRP+LDR xrefs to 0xbe93050 (UIgnitionCoreSettings UClass* cache) ===')
for idx in range(len(words) - 1):
    w = words[idx]
    if (w & 0x9f000000) != 0x90000000: continue
    pc = idx * 4
    imm = (((w >> 5) & 0x7ffff) << 2) | ((w >> 29) & 3)
    if imm & (1 << 20): imm -= (1 << 21)
    page = (pc & ~0xfff) + (imm << 12)
    if page != 0xbe93000: continue
    rd = w & 0x1f
    for k in range(1, 6):
        w2 = words[idx + k]
        if ((w2 & 0xffc00000) == 0xf9400000 and ((w2 >> 5) & 0x1f) == rd and (((w2 >> 10) & 0xfff) * 8) == 0x50) or \
           ((w2 & 0xffc00000) == 0x91000000 and ((w2 >> 5) & 0x1f) == rd and ((w2 >> 10) & 0xfff) == 0x50):
            print(f'  {pc:#010x}')
            break

# 2. Disassemble 0x47106b0..0x4710720 (0x47106bc, 0x47106c4, 0x47106cc)
dis(0x47106a0, 0x80, 'MileNet OnlineSessionManager helpers 0x47106bc/c4/cc')

# 3. Disassemble 0x463c800..0x463c920 (CommunicationErrorCode xref at 0x463c864!)
dis(0x463c800, 0x110, 'CommunicationErrorCode xref @ 0x463c864')

# 4. Find URetryLoginFsmState & UMpCheckLoginFsmState & UCheckMileNetAllowedFsmState via Z_Construct / StaticClass
# Notice earlier ASCII search missed them because UClass names drop the leading 'U' or are in Z_Construct!
for needle in [b'RetryLoginFsmState', b'CheckMileNetAllowedFsmState', b'MileNetLoginFlow', b'IgnitionCoreSettings']:
    pos = 0; hits = []
    while True:
        i = data.find(needle, pos)
        if i < 0: break
        # grab whole cstr
        a = i
        while a > 0 and 0x20 <= data[a-1] < 0x7f: a -= 1
        b = data.find(b'\x00', i, i + 120)
        hits.append((a, data[a:b].decode('ascii', errors='replace')))
        pos = i + len(needle)
    print(f'\nASCII *{needle.decode()}*: {[(hex(a), s) for a, s in hits[:10]]}')
