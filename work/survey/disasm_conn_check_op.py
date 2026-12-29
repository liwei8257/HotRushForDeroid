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

# 1. Disassemble 0x455c8d4 (creates connection check op) & find its vtable +0x2b8 Execute()!
dis(0x455c8d4, 0xd0, '0x455c8d4 (CreateConnectionCheckOperation)')

# 2. Disassemble 0x4bcf1f0 (ShowErrorDialog in ProfileInit!)
dis(0x4bcf1f0, 0x160, '0x4bcf1f0 (ProfileInit ShowDialog / transition)')

# 3. Check 0x4709f50..0x470a1e0 (NULL safety of [x21, #0xa00] when [MileNetOnline] bEnabled=false!)
dis(0x4709f40, 0x60, '0x4709f58 ([x21, #0xa00] check)')
dis(0x470a120, 0x90, '0x470a140 ([x21, #0xa00] use)')

# 4. Find where bSwitchNetworkInterfaceEnabled is read via GConfig or CDO!
# Search ADRP+ADD xrefs to 0x7bcdbd6 ("/Script/ignitioncore.IgnitionCoreSettings") and 0x7bcdbaa ("UIgnitionCoreSettings")
# AND search for UTF-16 "bSwitch" or "SwitchNetwork" or "NetworkInterface"
for term in ['NetworkInterface', 'Switch2Engine', 'bEnabled', 'ShowError', 'DIALOG_OL_', 'DIALOG-OL_', 'Milestone services', 'communication error']:
    needle = term.encode('utf-16-le')
    pos = 0; hits = []
    while True:
        idx = data.find(needle, pos)
        if idx < 0: break
        end = idx
        while end + 2 <= len(data) and (data[end] != 0 or data[end+1] != 0) and end - idx < 160: end += 2
        hits.append((hex(idx), data[idx:end].decode('utf-16-le', errors='replace')))
        pos = idx + len(needle)
        if len(hits) >= 12: break
    if hits:
        print(f'\nU16 "{term}": {hits}')

# 5. Check 0x4709c40 (callback bound by 0x4709a6c at 0x4709ae8!)
dis(0x4709c40, 0xa0, '0x4709c40 (callback of 0x4709a6c connection check)')
