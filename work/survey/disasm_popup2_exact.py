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

# 1. Disassemble 0x4bcb9a0..0x4bcbbc0 (DIALOG_OL_GENERIC_LOGIN_ERROR!)
dis(0x4bcb9a0, 0x220, '0x4bcb9a0 (DIALOG_OL_GENERIC_LOGIN_ERROR & Login/Cancel!)')

# 2. Disassemble 0x4bd1430..0x4bd14d0 (tail of 0x4bd13b0 & slot 89 0x4bd1468 of URetryLoginFsmState!)
dis(0x4bd1430, 0xa0, 'URetryLoginFsmState 0x4bd1430..0x4bd14d0')

# 3. Disassemble 0x4a86a1c and 0x4a86b84 (called by URetryLoginFsmState callback 0x4bd13b0!)
dis(0x4a86a1c, 0x80, '0x4a86a1c (URetryLoginFsmState transition helper)')
dis(0x4a86b84, 0x60, '0x4a86b84 (URetryLoginFsmState transition helper 2)')

# 4. Also check ALL xrefs to 0x4bcb9a0's enclosing function & search for "DIALOG_OL_GENERIC_LOGIN_ERROR" / "DIALOG-OL_MILENET-GENERIC-ERROR" (0x7e85b94)
words = memoryview(data[:0x7a30000]).cast('I')
for tgt, nm in [(0x7e85b2c, 'DIALOG_OL_GENERIC_LOGIN_ERROR'), (0x7e85b94, 'DIALOG-OL_MILENET-GENERIC-ERROR')]:
    pg = tgt & ~0xfff; lo = tgt & 0xfff
    hits = []
    for idx in range(0x04500000 // 4, 0x05700000 // 4):
        w = words[idx]
        if (w & 0x9f000000) != 0x90000000: continue
        pc = idx * 4
        imm = (((w >> 5) & 0x7ffff) << 2) | ((w >> 29) & 3)
        if imm & (1 << 20): imm -= (1 << 21)
        if (pc & ~0xfff) + (imm << 12) != pg: continue
        rd = w & 0x1f
        for k in range(1, 6):
            w2 = words[idx + k]
            if (w2 & 0xffc00000) == 0x91000000 and ((w2 >> 5) & 0x1f) == rd and ((w2 >> 10) & 0xfff) == lo:
                hits.append(hex(pc)); break
    print(f'\nXrefs to {nm} ({tgt:#x}): {hits}')
