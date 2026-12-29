import pathlib
import struct
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

MAIN = pathlib.Path(r'd:\playground\swap2-hotwheels\work\pack\android-pack\main.patched.bin')
data = MAIN.read_bytes()
TEXT_END = 0x7a30000
md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)

def dis(start, nbytes, title=''):
    print(f'\n=== {title} ({start:#x}..{start+nbytes:#x}) ===')
    for ins in md.disasm(data[start:start+nbytes], start):
        print(f'  {ins.address:#010x}: {ins.mnemonic:8s} {ins.op_str}')

# 1. Disassemble 0x470a390..0x470a530 (readers of +0x521 and +0x522!)
dis(0x470a390, 0x190, 'MileNet +0x521 (bEnabled) and +0x522 (bOnlineOperationsEnabled) users & getters')

# 2. Find callers of 0x15cc0 (nifm request), 0x470a4fc (getter +0x521), 0x470a504 (getter +0x522),
#    and find UIgnitionCoreSettings::StaticClass via 0x08e7f010
words = memoryview(data[:TEXT_END]).cast('I')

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

def find_adrp_xrefs(targets):
    by_page = {}
    for va in targets:
        by_page.setdefault(va & ~0xfff, []).append(va)
    out = {va: [] for va in targets}
    for idx in range(len(words) - 1):
        w = words[idx]
        if (w & 0x9f000000) != 0x90000000: continue
        pc = idx * 4
        imm = (((w >> 5) & 0x7ffff) << 2) | ((w >> 29) & 3)
        if imm & (1 << 20): imm -= (1 << 21)
        page = (pc & ~0xfff) + (imm << 12)
        if page not in by_page: continue
        rd = w & 0x1f
        for k in range(1, 7):
            if idx + k >= len(words): break
            w2 = words[idx + k]
            if (w2 & 0xffc00000) == 0x91000000 and ((w2 >> 5) & 0x1f) == rd:
                addr = page + ((w2 >> 10) & 0xfff)
                if addr in out: out[addr].append(pc); break
    return out

# Check 0x08e7f010 surrounding struct (ClassParams for UIgnitionCoreSettings)
print('\n=== Around 0x08e7f010 (UIgnitionCoreSettings ClassParams) ===')
for off in range(0x08e7eff0, 0x08e7f080, 8):
    v = struct.unpack_from('<Q', data, off)[0]
    print(f'  {off:#010x}: {v:#018x}')

# Find 64-bit ptrs to 0x08e7eff0..0x08e7f078 or ADRP xrefs to 0x08e7f010..0x08e7f070
c_bl = find_bl_callers([0x15cc0, 0x470a4fc, 0x470a504])
print('\n=== BL callers ===')
for t, lst in c_bl.items():
    print(f'  {t:#010x}: {len(lst)} callers -> {[(hex(a), op) for a, op in lst[:25]]}')

# Also find callers of 0x0470a390's enclosing function (scan backward for pacibsp/sub sp)
p = 0x470a3dc
while p > 0x470a000 and struct.unpack_from('<I', data, p)[0] != 0xd503237f:
    p -= 4
print(f'\nEnclosing function of 0x470a3dc starts at: {p:#010x}')
c_bl2 = find_bl_callers([p])
print(f'  callers of {p:#010x}: {[(hex(a), op) for a, op in c_bl2[p][:20]]}')

# Check 0x3cc0ce8, 0x3cd63d8, 0x3ce4fec (EnsureNetworkServiceAccountAvailable callers)
for va in [0x3cc0ce8, 0x3cd63d8, 0x3ce4fec]:
    dis(va - 0x40, 0x90, f'EnsureNetworkServiceAccountAvailable caller {va:#x}')
