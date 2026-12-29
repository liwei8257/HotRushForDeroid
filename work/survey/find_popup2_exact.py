import pathlib
import struct
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

MAIN = pathlib.Path(r'd:\playground\swap2-hotwheels\work\pack\android-pack\main.patched.bin')
data = MAIN.read_bytes()
md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)

def dis(start, nbytes, title=''):
    print(f'\n=== {title} ({start:#x}..{start+nbytes:#x}) ===')
    for ins in md.disasm(data[start:start+nbytes], start):
        print(f'  {ins.address:#010x}: {ins.mnemonic:8s} {ins.op_str}')

# 1. Check what 0x4bb7c80..0x4bb7d20 sets x21 to (that's the exact FName for 0xbec9560!)
dis(0x4bb7c90, 0x90, '0x4bb7c90 (sets x21 -> 0xbec9560)')

# 2. Check URetryLoginFsmState vtable around 0x9357be8 (from 0x4bd1130!)
print('\n=== URetryLoginFsmState vtable at 0x9357be8 (game-range methods) ===')
for s in range(0, 120):
    fn = struct.unpack_from('<Q', data, 0x9357be8 + s*8)[0]
    if fn == 0 or fn > 0x7a30000: break
    if 0x4000000 <= fn < 0x5700000:
        print(f'  slot {s:3d} (+{s*8:#x}): {fn:#010x}')

# 3. Check UConnectionErrorMenuTagConfiguration or "Retry" / "Cancel" / "Offline" dialog classes in 0x4500000..0x5600000
# Search for UTF-16 "RETRY" or "CANCEL" or "ConnectionError" or "Offline" or "GenericError"
for s in ['ConnectionError', 'RetryLogin', 'ErrorDialog', 'OfflinePopup', 'NoNetwork', 'DIALOG_']:
    n = s.encode('utf-16-le')
    pos = 0; seen = set()
    print(f'\nU16 *{s}*:')
    while True:
        i = data.find(n, pos)
        if i < 0: break
        a = i
        while a >= 2 and data[a-1] == 0 and 0x20 <= data[a-2] < 0x7f and i - a < 100: a -= 2
        b = i + len(n)
        while b + 2 <= len(data) and data[b+1] == 0 and 0x20 <= data[b] < 0x7f and b - i < 160: b += 2
        txt = data[a:b].decode('utf-16-le', errors='replace')
        if txt not in seen and len(seen) < 25:
            seen.add(txt)
            print(f'  {a:#010x}: {txt}')
        pos = i + len(n)

# 4. Disassemble 0x4bceea0 (called at 0x4bcd630) and check UMpProfileInitializationFsmState ctor!
dis(0x4bceea0, 0x90, '0x4bceea0 (called at 0x4bcd630)')
