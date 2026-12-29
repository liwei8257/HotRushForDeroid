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

# 1. Rest of URetryLoginFsmState::OnEnter (0x4bd1218..0x4bd1340)
dis(0x4bd1218, 0x130, 'URetryLoginFsmState::OnEnter tail (0x4bd1218..0x4bd1348)')

# 2. Check ALL readers of [reg, #0xa00] in 0x4500000..0x4800000 (is [OnlineSessionManager + 0xa00] ALWAYS null-checked when [MileNetOnline] bEnabled=false?)
print('\n=== Readers of [reg, #0xa00] in 0x4500000..0x4c80000 ===')
for idx in range(0x4500000 // 4, 0x4c80000 // 4):
    w = words[idx]
    # LDR Xt, [Xn, #0xa00]: (w & 0xffc00000) == 0xf9400000 and ((w>>10)&0xfff)*8 == 0xa00 -> imm12 = 0x140
    if (w & 0xffc00000) == 0xf9400000 and ((w >> 10) & 0xfff) == 0x140:
        pc = idx * 4
        rt = w & 0x1f; rn = (w >> 5) & 0x1f
        # Check next 5 insns for cbz/cbnz/cmp x{rt}, #0
        nxt = [f'{ins.mnemonic} {ins.op_str}' for ins in md.disasm(data[pc+4:pc+20], pc+4)]
        print(f'  {pc:#010x}: ldr x{rt}, [x{rn}, #0xa00]  |  ' + ' ; '.join(nxt[:3]))

# 3. Check what calls 0x4bcf7c0 (around 0x4bcf874 bOnlineOperationsEnabled) and what 0x4bcd180..0x4bcd2c0 (entry of UMpProfileInitializationFsmState!) does!
dis(0x4bcd180, 0x140, 'UMpProfileInitializationFsmState entry (0x4bcd180..0x4bcd2c0)')

# 4. Also check 0x3ccab50..0x3ccac20 and 0x3ce4c40..0x3ce4d00 (the OnlineSubsystemNintendo callers of nifm 0x15cc0!)
dis(0x3ccab50, 0x90, 'OnlineSubsystemNintendo nifm caller 0x3ccab74')
dis(0x3ce3840, 0x80, 'OnlineSubsystemNintendo nifm caller 0x3ce3874')
