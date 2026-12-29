import pathlib
import struct
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

MAIN = pathlib.Path(r'd:\playground\swap2-hotwheels\work\pack\android-pack\main.patched.bin')
data = MAIN.read_bytes()
TEXT_END = 0x7a30000
md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
words = memoryview(data[:TEXT_END]).cast('I')

def u16str(va):
    if not (0x7a30000 <= va < 0x9e00000): return None
    end = va
    while end + 2 <= len(data) and (data[end] != 0 or data[end+1] != 0) and end - va < 200:
        if data[end+1] != 0 or not (0x20 <= data[end] < 0x7f):
            return None
        end += 2
    if end - va < 6: return None
    return data[va:end].decode('utf-16-le')

def cstr(va):
    if not (0x7a30000 <= va < 0x9e00000): return None
    end = data.find(b'\x00', va, va + 160)
    if end < 0 or end - va < 4: return None
    if not all(0x20 <= b < 0x7f for b in data[va:end]): return None
    return data[va:end].decode('ascii')

# 1. Scan 0x04bb8000..0x04bf0000 (IgnitionNetwork login/FSM code!) for all ADRP+ADD string refs!
print('=== String references in 0x04bb8000..0x04bf0000 (IgnitionNetwork Login/FSM) ===')
for idx in range(0x04bb8000 // 4, 0x04bf0000 // 4):
    w = words[idx]
    if (w & 0x9f000000) != 0x90000000: continue
    pc = idx * 4
    imm = (((w >> 5) & 0x7ffff) << 2) | ((w >> 29) & 3)
    if imm & (1 << 20): imm -= (1 << 21)
    page = (pc & ~0xfff) + (imm << 12)
    if not (0x7a30000 <= page < 0x8600000): continue
    rd = w & 0x1f
    for k in range(1, 6):
        w2 = words[idx + k]
        if (w2 & 0xffc00000) == 0x91000000 and ((w2 >> 5) & 0x1f) == rd:
            va = page + ((w2 >> 10) & 0xfff)
            s = u16str(va) or cstr(va)
            if s and any(kw in s.lower() for kw in ['login', 'retry', 'cancel', 'offline', 'popup', 'dialog', 'error', 'milenet', 'network', 'online', 'switch', 'comm', 'service', 'fail', 'connect', 'fsm', 'state']):
                print(f'  {pc:#010x} -> {va:#010x}: "{s}"')
            break

# 2. Also find ALL 64-bit pointers to 0x07d6488e (URetryLoginFsmState) or scan around 0x07d6488e!
print('\n=== U16 strings around 0x07d64800..0x07d65000 (around URetryLoginFsmState) ===')
p = 0x07d64700
while p < 0x07d64c00:
    s = u16str(p)
    if s and len(s) >= 6:
        print(f'  {p:#010x}: "{s}"')
        p += (len(s) + 1) * 2
        continue
    p += 2

# 3. Also check what 0x04bcd334, 0x04bcd49c, 0x04bcd954, 0x04bd0128 (callers of IsMileNetEnabled 0x470a4fc!) do!
print('\n=== Checking 0x04bce9c0..0x04bcec20 (around 0x4bceba4 SetOnlineOperationsEnabled) ===')
for ins in md.disasm(data[0x04bcea80:0x04bcebf0], 0x04bcea80):
    print(f'  {ins.address:#010x}: {ins.mnemonic:8s} {ins.op_str}')
