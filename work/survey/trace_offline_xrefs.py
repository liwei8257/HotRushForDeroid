import pathlib
import re
import struct
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

MAIN = pathlib.Path(r'd:\playground\swap2-hotwheels\work\pack\android-pack\main.patched.bin')
data = MAIN.read_bytes()
TEXT_END = 0x7a30000
md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)

# 1. Print all UTF-16LE *Login* and *Milenet* and *ConnectionError* and *Offline* and *Popup* strings
def dump_u16(terms):
    for sub in terms:
        needle = sub.encode('utf-16-le')
        pos = 0; seen = set()
        print(f'\n=== U16 *{sub}* ===')
        while True:
            idx = data.find(needle, pos)
            if idx < 0: break
            a = idx
            while a >= 2 and data[a-1] == 0 and 0x20 <= data[a-2] < 0x7f and idx - a < 140: a -= 2
            b = idx + len(needle)
            while b + 2 <= len(data) and data[b+1] == 0 and 0x20 <= data[b] < 0x7f and b - idx < 200: b += 2
            s = data[a:b].decode('utf-16-le', errors='replace')
            if s not in seen and len(seen) < 60:
                seen.add(s)
                print(f'  {a:#010x}: {s}')
            pos = idx + len(needle)

dump_u16(['LoginFsm', 'Milenet', 'MileNet', 'NintendoOnline', 'NetworkError', 'ErrorPopup', 'ConnectionError', 'IgnitionCoreSettings'])

# 2. Fast ADRP+ADD / ADRP+LDR scanner for target VAs!
def find_xrefs(targets):
    # targets: dict va -> name
    by_page = {}
    for va, name in targets.items():
        by_page.setdefault(va & ~0xfff, []).append((va, name))
    hits = {va: [] for va in targets}
    # Scan .text words
    words = memoryview(data[:TEXT_END]).cast('I')
    for idx in range(len(words) - 1):
        w = words[idx]
        # ADRP: (w & 0x9f000000) == 0x90000000
        if (w & 0x9f000000) != 0x90000000:
            continue
        pc = idx * 4
        immhi = (w >> 5) & 0x7ffff
        immlo = (w >> 29) & 3
        imm = (immhi << 2) | immlo
        if imm & (1 << 20):
            imm -= (1 << 21)
        page = (pc & ~0xfff) + (imm << 12)
        if page not in by_page:
            continue
        rd = w & 0x1f
        # Check next 6 instructions for ADD xd, xd, #off or LDR
        for k in range(1, 7):
            if idx + k >= len(words): break
            w2 = words[idx + k]
            # ADD (immediate 64-bit): (w2 & 0xffc00000) == 0x91000000
            if (w2 & 0xffc00000) == 0x91000000 and ((w2 >> 5) & 0x1f) == rd:
                off = (w2 >> 10) & 0xfff
                addr = page + off
                if addr in hits:
                    hits[addr].append((pc, pc + k*4, 'ADD'))
                    break
            # LDR 64-bit unsigned offset: (w2 & 0xffc00000) == 0xf9400000
            elif (w2 & 0xffc00000) == 0xf9400000 and ((w2 >> 5) & 0x1f) == rd:
                off = ((w2 >> 10) & 0xfff) * 8
                addr = page + off
                if addr in hits:
                    hits[addr].append((pc, pc + k*4, 'LDR'))
                    break
    return hits

# Also search .data/.rodata for 64-bit pointer to 0x08276007 (bSwitchNetworkInterfaceEnabled)
ptr_bytes = struct.pack('<Q', 0x08276007)
ppos = 0
print('\n=== 64-bit pointer refs to 0x08276007 (bSwitchNetworkInterfaceEnabled) ===')
while True:
    i = data.find(ptr_bytes, ppos)
    if i < 0: break
    print(f'  ptr at {i:#010x}: surrounding u32s = {[hex(x) for x in struct.unpack_from("<8I", data, i)]}')
    ppos = i + 8

targets = {
    0x07d9826c: 'MileNetOnline',
    0x08276007: 'bSwitchNetworkInterfaceEnabled',
    0x07d6488e: 'URetryLoginFsmState',
    0x07ca13ce: 'UConnectionErrorMenuTagConfiguration',
    0x07ca39fc: 'UIgnitionMilenetConnectionCheckOperation',
    0x07de2834: 'CommunicationErrorCode',
}
print('\n=== ADRP+ADD xrefs in .text ===')
xh = find_xrefs(targets)
for va, lst in xh.items():
    print(f'  {targets[va]} ({va:#x}): {len(lst)} hits -> {[(hex(a), hex(b), kind) for a, b, kind in lst[:15]]}')
