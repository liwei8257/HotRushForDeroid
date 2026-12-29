import pathlib
import struct
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

MAIN = pathlib.Path(r'd:\playground\swap2-hotwheels\work\pack\android-pack\main.patched.bin')
data = MAIN.read_bytes()
md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)

def cstr(va):
    end = data.find(b'\x00', va, va + 200)
    return data[va:end].decode('ascii', errors='replace') if end > va else ''

def u16str(va):
    end = va
    while end + 2 <= len(data) and (data[end] != 0 or data[end+1] != 0) and end - va < 200: end += 2
    return data[va:end].decode('utf-16-le', errors='replace')

def dis(start, nbytes, title=''):
    print(f'\n=== {title} ({start:#x}..{start+nbytes:#x}) ===')
    for ins in md.disasm(data[start:start+nbytes], start):
        print(f'  {ins.address:#010x}: {ins.mnemonic:8s} {ins.op_str}')

print('=== Decoded ProfileInit FName tags (0x4bb7d68..0x4bb7e60) ===')
# Also check what x21 was set to before 0x4bb7d68!
dis(0x4bb7d20, 0x50, 'Before 0x4bb7d68 (sets x21 for 0xbec9560)')
for name, va, kind in [
    ('0xbec9528', 0x7e1c288, 'u16'),
    ('0xbec9568', 0x827e091, 'ascii'),
    ('0xbec9570', 0x81334a1, 'ascii'),
    ('0xbec9578', 0x813b16a, 'ascii'),
    ('0xbec9580', 0x80ac1a2, 'ascii'),
    ('0xbec9530', 0x825485d, 'ascii'),
    ('0xbec9538', 0x8254993, 'ascii'),
    ('0xbec9540', 0x8254b7b, 'ascii'),
    ('0xbec9548', 0x825467b, 'ascii'),
    ('0xbec9550', 0x8254c92, 'ascii'),
    ('0xbec9558', 0x82547e3, 'ascii'),
    ('0xbec9588', 0x7e93d5e, 'u16'),
]:
    val = u16str(va) if kind == 'u16' else cstr(va)
    print(f'  {name} = "{val}"')

# Check 0x4bd1118 (URetryLoginFsmState ctor!) strings:
print('\n=== URetryLoginFsmState ctor FName strings (0x4bd113c..0x4bd1178) ===')
for off_name, va in [('+0x58', 0x827e091), ('+0x60', 0x8086397), ('+0x68', 0x8201951)]:
    print(f'  {off_name} = "{cstr(va)}"')

# Check 0x4bd1340..0x4bd1460 (how URetryLoginFsmState binds Retry / Cancel buttons!)
dis(0x4bd1340, 0x100, 'URetryLoginFsmState dialog binding (0x4bd1340..0x4bd1440)')

# Check 0x4bd1050 (another method right before URetryLoginFsmState ctor at 0x4bd1118) strings:
print('\n=== Method before URetryLoginFsmState (0x4bd1000) strings ===')
for va in [0x816412b, 0x816417d, 0x8280e05, 0x8280e03]:
    print(f'  {va:#010x} = "{cstr(va)}"')

# Check 0x470b2f0 (called at 0x4bd125c inside URetryLoginFsmState::OnEnter!)
dis(0x470b2f0, 0xa0, '0x470b2f0 (called by URetryLoginFsmState::OnEnter)')

# Check what happens in State 5 (0x4bcd0a4): search for reads of [reg, #0x153] or writes of #5 to [reg, #0x130]
print('\n=== Check State 5 (0x4bcd79c) & who transitions out of State 5 ===')
words = memoryview(data[:0x7a30000]).cast('I')
for idx in range(0x04bcc000 // 4, 0x04bd1000 // 4):
    w = words[idx]
    # LDRB Wt, [Xn, #0x153] or STRB Wt, [Xn, #0x153]
    if ((w & 0xffc00000) in (0x39400000, 0x39000000)) and ((w >> 10) & 0xfff) == 0x153:
        print(f'  +0x153 access at {idx*4:#010x}')
