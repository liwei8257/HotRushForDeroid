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

# 1. Around 0x4bcd334 & 0x4bcd49c (IsMileNetEnabled in ProfileInit / Login!)
dis(0x4bcd2c0, 0x260, 'ProfileInit/Login IsMileNetEnabled checks (0x4bcd2c0..0x4bcd520)')
# 2. Around 0x4bcd954
dis(0x4bcd900, 0x100, 'IsMileNetEnabled check @ 0x4bcd954')
# 3. Around 0x4bcf7c0..0x4bcf980 (bOnlineOperationsEnabled checks @ 0x4bcf874 / 0x4bcf894!)
dis(0x4bcf7c0, 0x1a0, 'ProfileInit bOnlineOperationsEnabled checks (0x4bcf7c0..0x4bcf960)')
# 4. Around 0x4bd00d0..0x4bd0200 (IsMileNetEnabled check @ 0x4bd0128)
dis(0x4bd00d0, 0x130, 'IsMileNetEnabled check @ 0x4bd0128')
# 5. Around 0x4bd0e00..0x4bd1220 (URetryLoginFsmState "Retry" / "Failure"!)
dis(0x4bd0e00, 0x420, 'URetryLoginFsmState (0x4bd0e00..0x4bd1220)')
