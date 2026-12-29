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

def find_adrp_xrefs(targets):
    by_page = {}
    for va in targets: by_page.setdefault(va & ~0xfff, []).append(va)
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

# 1. Disassemble 0x4535580 (called by 0x47106cc = IsConnectedToOnlineServices)
dis(0x4535580, 0x60, '0x4535580 (IsConnectedToOnlineServices helper)')

# 2. Check ALL xrefs to HW.ForcedMenuFlowMode (0x7dd99b2) & bForceOfflineMode (0x7ddfd82) & OSSNull.ForceOfflineMode (0x7ddfda6)
#    AND OnlineSubsystemNintendo (check U16 "Nintendo" / "OnlineSubsystemNintendo")
# Find U16 "OnlineSubsystemNintendo" and "OnlineSubsystemNull"
for s in ['OnlineSubsystemNintendo', 'OnlineSubsystemNull', 'NativePlatformService', 'DefaultPlatformService', 'HW.ForcedMenuFlowMode']:
    n = s.encode('utf-16-le')
    pos = 0; hs = []
    while True:
        i = data.find(n, pos)
        if i < 0: break
        hs.append(hex(i)); pos = i + len(n)
    print(f'U16 "{s}": {hs[:6]}')

xh = find_adrp_xrefs([0x7dd99b2, 0x7ddfd82, 0x7ddfda6])
print('\nXrefs to ForcedMenuFlowMode / ForceOfflineMode:', {hex(k): [hex(a) for a in v] for k, v in xh.items()})
for va, lst in xh.items():
    for a in lst[:3]:
        dis(a - 0x20, 0x80, f'xref {a:#x} -> {va:#x}')

# 3. Check 0x4bcf334..0x4bcf420 (the actual ShowDialog inside 0x4bcf1f0!)
dis(0x4bcf330, 0x100, '0x4bcf330 (ShowDialog inside ProfileInit 0x4bcf1f0)')

# 4. Check what U16 string is at 0x7e791ce (from 0x4bcf344) and 0x7e89806 (from 0x4709c60) and 0x7c00642 (from 0x4bcd6f4)
def u16str(va):
    end = va
    while end + 2 <= len(data) and (data[end] != 0 or data[end+1] != 0) and end - va < 200: end += 2
    return data[va:end].decode('utf-16-le', errors='replace')
print('\nKey dialog/log strings:')
for va in [0x7e791ce, 0x7e89806, 0x7c00642]:
    print(f'  {va:#010x}: "{u16str(va)}"')

# 5. Check ALL callers of 0x4bcf800 (UMpProfileInitializationFsmState's StartLogin!)
# Find vtable pointing to 0x4bcf800 or BL callers
print('\n=== Callers / vtable refs to 0x4bcf800 and 0x4bcd240 ===')
for tgt in [0x4bcf800, 0x4bcd240, 0x4bd117c]:
    p8 = struct.pack('<Q', tgt)
    vts = []
    pos = 0
    while True:
        i = data.find(p8, pos)
        if i < 0: break
        vts.append(hex(i)); pos = i + 8
    bls = []
    for idx in range(len(words)):
        w = words[idx]
        if (w & 0x7c000000) == 0x14000000:
            imm = w & 0x03ffffff
            if imm & (1 << 25): imm -= (1 << 26)
            if idx * 4 + (imm << 2) == tgt:
                bls.append(hex(idx * 4))
    print(f'  {tgt:#x}: vtable_ptrs={vts[:6]}, BL/B={bls[:10]}')
