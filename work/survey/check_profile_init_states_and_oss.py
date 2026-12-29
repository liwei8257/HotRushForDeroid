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

# 1. Decode UMpProfileInitializationFsmState Tick jump table at 0x846f01d (states 1..13)
print('=== UMpProfileInitializationFsmState State Jump Table (state 1..13) ===')
for s in range(1, 14):
    off = data[0x846f01d + (s - 1)]
    tgt = 0x4bccfe8 + off * 4
    print(f'  state {s:2d} ({s:#x}): -> {tgt:#010x}')

# Disassemble states 9..13 (0x4bcd138..0x4bcd1ec)
dis(0x4bcd138, 0xc0, 'States around 0x4bcd138..0x4bcd1f8 (incl. state 0xa!)')

# 2. Check ALL callers of nn::account::TryOpenPreselectedUser / PopOpenUsers / GetUserId (is save0: dependent on OnlineSubsystemNintendo?)
# Find their PLT stubs first
mod0_off = struct.unpack_from('<I', data, 4)[0]
dyn_va = mod0_off + struct.unpack_from('<i', data, mod0_off + 4)[0]
dt = {}
p = dyn_va
while True:
    tag, val = struct.unpack_from('<qQ', data, p)
    if tag == 0: break
    dt[tag] = val; p += 16
strtab, symtab, jmprel, pltrelsz = dt[5], dt[6], dt[23], dt[2]
got_to_sym = {}
for off in range(jmprel, jmprel + pltrelsz, 24):
    r_off, r_info, _ = struct.unpack_from('<QQq', data, off)
    st_name = struct.unpack_from('<I', data, symtab + (r_info >> 32) * 24)[0]
    end = data.find(b'\x00', strtab + st_name)
    got_to_sym[r_off] = data[strtab+st_name:end].decode('ascii', errors='replace')

acct_plts = {}
for pc in range(0x7a28000, 0x7a32000, 4):
    w0, w1, w2, w3 = struct.unpack_from('<4I', data, pc)
    if (w0 & 0x9f00001f) == 0x90000010 and (w1 & 0xffc003ff) == 0xf9400211 and w3 == 0xd61f0220:
        imm = (((w0 >> 5) & 0x7ffff) << 2) | ((w0 >> 29) & 3)
        if imm & (1 << 20): imm -= (1 << 21)
        got_va = ((pc & ~0xfff) + (imm << 12)) + (((w1 >> 10) & 0xfff) * 8)
        nm = got_to_sym.get(got_va, '')
        if 'account' in nm and any(k in nm for k in ['Preselected', 'PopOpen', 'GetUserId', 'MountSave']):
            acct_plts[pc] = nm
        if 'MountSaveData' in nm:
            acct_plts[pc] = nm

callers = {va: [] for va in acct_plts}
for idx in range(len(words)):
    w = words[idx]
    if (w & 0x7c000000) == 0x14000000:
        imm = w & 0x03ffffff
        if imm & (1 << 25): imm -= (1 << 26)
        tgt = idx * 4 + (imm << 2)
        if tgt in callers: callers[tgt].append(hex(idx * 4))

print('\n=== nn::account / MountSaveData callers (checking OnlineSubsystemNintendo dependency!) ===')
for va, nm in sorted(acct_plts.items()):
    print(f'  {nm} ({va:#x}): {callers[va][:12]}')

# 3. Check 0x04571460 (called inside 0x4535580 IsConnectedToOnlineServices!) & check OnlineSubsystemNintendo bEnabled reader
dis(0x04571460, 0x40, '0x4571460 (called in IsConnectedToOnlineServices 0x4535580)')

# 4. Find xrefs to OnlineSubsystemNintendo (0x7c7a1c6, 0x801c2a4) & NativePlatformService (0x7df5bde) & DefaultPlatformService (0x7df5b7e)
targets = {0x7c7a1c6: 'OnlineSubsystemNintendo_1', 0x801c2a4: 'OnlineSubsystemNintendo_2', 0x7df5bde: 'NativePlatformService', 0x7df5b7e: 'DefaultPlatformService'}
by_page = {}
for va in targets: by_page.setdefault(va & ~0xfff, []).append(va)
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
        w2 = words[idx + k]
        if (w2 & 0xffc00000) == 0x91000000 and ((w2 >> 5) & 0x1f) == rd:
            va = page + ((w2 >> 10) & 0xfff)
            if va in targets:
                print(f'XREF {targets[va]} ({va:#x}) at {pc:#010x}')
                break
