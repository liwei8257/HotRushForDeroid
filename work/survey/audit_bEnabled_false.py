import pathlib
import struct
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

MAIN = pathlib.Path(r'd:\playground\swap2-hotwheels\work\pack\android-pack\main.patched.bin')
data = MAIN.read_bytes()
md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)

def u16str(va):
    end = va
    while end + 2 <= len(data) and (data[end] != 0 or data[end+1] != 0) and end - va < 200: end += 2
    return data[va:end].decode('utf-16-le', errors='replace')

def cstr(va):
    end = data.find(b'\x00', va, va + 200)
    return data[va:end].decode('ascii', errors='replace') if end > va else ''

def dis(start, nbytes, title=''):
    print(f'\n=== {title} ({start:#x}..{start+nbytes:#x}) ===')
    for ins in md.disasm(data[start:start+nbytes], start):
        print(f'  {ins.address:#010x}: {ins.mnemonic:8s} {ins.op_str}')

# 1. Decode class names of 0x4ff4080 (0x7d68442) and 0x5073e60!
print('=== Classes referencing DIALOG-OL_MILENET-GENERIC-ERROR ===')
print(f'  0x4ff4080 class: "{u16str(0x7d68442)}", +0x48="{u16str(0x7e33878)}"')
print(f'  0x5073e60 strings: +0x60="{u16str(0x7e89154)}" +0x80="{u16str(0x7c64cee)}" +0x90="{u16str(0x7cf4254)}" +0xa8="{u16str(0x7d86a24)}" +0xb0="{u16str(0x7d5d2d6)}" +0xb8="{u16str(0x7dadfac)}"')

# 2. Find constructor and class name of 0x0530b490!
dis(0x0530b420, 0x70, 'Before 0x530b490 (ctor of 0x530b490 class!)')
# Also check 0x530b8f0 (another IsMileNetEnabled caller right nearby!)
dis(0x0530b8c0, 0x80, '0x530b8f0 (nearby IsMileNetEnabled caller)')

# 3. Check ALL 42 readers of [reg, #0xa00] in main to see if ANY dereference [x, #0xa00] without NULL check!
words = memoryview(data[:0x7a30000]).cast('I')
print('\n=== Full NULL-safety audit of [reg, #0xa00] (MileNet client ptr, NULL when bEnabled=false) ===')
unsafe = []
total_a00 = 0
for idx in range(0x04500000 // 4, 0x05700000 // 4):
    w = words[idx]
    if (w & 0xffc00000) == 0xf9400000 and ((w >> 10) & 0xfff) == 0x140:
        total_a00 += 1
        pc = idx * 4
        rt = w & 0x1f; rn = (w >> 5) & 0x1f
        nxt = list(md.disasm(data[pc+4:pc+28], pc+4))
        nxt_s = ' ; '.join(f'{ins.mnemonic} {ins.op_str}' for ins in nxt[:4])
        # Safe if cbz/cbnz/cmp x{rt}, or TSharedPtr copy (ldr x*, [x{rn}, #0xa08] + cbz)
        safe = (f'cbz x{rt}' in nxt_s) or (f'cbnz x{rt}' in nxt_s) or ('#0xa08' in nxt_s) or (f'cmp x{rt}, #0' in nxt_s) or (f'str x{rt}' in nxt_s) or (f'stp x{rt}' in nxt_s) or (f'stp ' in nxt_s and f', x{rt}' in nxt_s)
        if not safe:
            unsafe.append((pc, rt, rn, nxt_s))
print(f'Total [reg, #0xa00] loads in game/ignition code: {total_a00}, potentially unchecked: {len(unsafe)}')
for pc, rt, rn, s in unsafe:
    print(f'  CHECK {pc:#010x}: ldr x{rt}, [x{rn}, #0xa00] | {s}')

# 4. Also check 0x04711260..0x04711910: what ELSE is skipped when [MileNetOnline] bEnabled=false?
#    Specifically check ALL stores to [x19, #off] between 0x4711268 and 0x4711910!
print('\n=== Fields of OnlineSessionManager initialized ONLY when [MileNetOnline] bEnabled=true (0x4711268..0x4711910) ===')
offs = set()
for ins in md.disasm(data[0x4711268:0x4711910], 0x4711268):
    if ins.mnemonic.startswith('st') and '[x19,' in ins.op_str:
        offs.add(ins.op_str)
for o in sorted(offs):
    print(' ', o)
