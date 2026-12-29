import pathlib
import struct
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

MAIN = pathlib.Path(r'd:\playground\swap2-hotwheels\work\pack\android-pack\main.patched.bin')
data = MAIN.read_bytes()
TEXT_END = 0x7a30000
md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)

# 1. Find PLT entries for nn::nifm::* and nn::account::* network functions
# Parse ELF dynamic section / rela.plt or scan PLT stubs (around 0x7a20000..0x7a32000)
# First let's locate dynsym / dynstr / rela.plt from MOD0 header at 0x4 (or scan for DT_SYMTAB / DT_STRTAB)
# Actually easier: find all BL targets into PLT (0x7a28000..0x7a32000) OR parse MOD0!
mod0_off = struct.unpack_from('<I', data, 4)[0]
print(f'MOD0 off: {mod0_off:#x}, magic: {data[mod0_off:mod0_off+4]}')
dyn_rel, bss_s, bss_e, eh_s, eh_e, mod_obj = struct.unpack_from('<6i', data, mod0_off + 4)
dyn_va = mod0_off + dyn_rel
print(f'DYNAMIC VA: {dyn_va:#x}')

dt = {}
p = dyn_va
while True:
    tag, val = struct.unpack_from('<qQ', data, p)
    if tag == 0: break
    dt[tag] = val
    p += 16

strtab = dt[5]
symtab = dt[6]
jmprel = dt[23]
pltrelsz = dt[2]
print(f'strtab={strtab:#x} symtab={symtab:#x} jmprel={jmprel:#x} pltrelsz={pltrelsz:#x}')

def cstr(va):
    end = data.find(b'\x00', va)
    return data[va:end].decode('ascii', errors='replace')

# Build GOT -> symbol name map for jmprel (R_AARCH64_JUMP_SLOT = 1026)
got_to_sym = {}
want_syms = [
    'IsNetworkAvailable', 'SubmitNetworkRequest', 'HandleNetworkRequestErrorResult',
    'CancelNetworkRequest', 'EnsureNetworkServiceAccountAvailable', 'IsNetworkServiceAccountAvailable',
    'ShowError',
]
for off in range(jmprel, jmprel + pltrelsz, 24):
    r_off, r_info, r_add = struct.unpack_from('<QQq', data, off)
    sym_idx = r_info >> 32
    st_name = struct.unpack_from('<I', data, symtab + sym_idx * 24)[0]
    name = cstr(strtab + st_name)
    got_to_sym[r_off] = name

# Find PLT stub VA for each GOT entry (scan 0x7a28000..0x7a32000 for ADRP+LDR x17,[x16,#off])
plt_map = {}
for pc in range(0x7a28000, 0x7a32000, 4):
    w0, w1, w2, w3 = struct.unpack_from('<4I', data, pc)
    if (w0 & 0x9f00001f) == 0x90000010 and (w1 & 0xffc003ff) == 0xf9400211 and w3 == 0xd61f0220:
        imm = (((w0 >> 5) & 0x7ffff) << 2) | ((w0 >> 29) & 3)
        if imm & (1 << 20): imm -= (1 << 21)
        page = (pc & ~0xfff) + (imm << 12)
        got_va = page + (((w1 >> 10) & 0xfff) * 8)
        if got_va in got_to_sym:
            nm = got_to_sym[got_va]
            if any(k in nm for k in want_syms):
                plt_map[pc] = nm
                print(f'  PLT {pc:#010x} -> {nm}')

# Find ALL BL/B callers in .text to these PLT stubs!
words = memoryview(data[:0x7a28000]).cast('I')
callers = {va: [] for va in plt_map}
for idx in range(len(words)):
    w = words[idx]
    if (w & 0x7c000000) == 0x14000000:  # B or BL
        imm26 = w & 0x03ffffff
        if imm26 & (1 << 25): imm26 -= (1 << 26)
        tgt = idx * 4 + (imm26 << 2)
        if tgt in callers:
            callers[tgt].append((idx * 4, 'BL' if (w >> 31) else 'B'))

print('\n=== ALL CALLERS OF nn::nifm / nn::account / nn::err PLTs ===')
for va, nm in sorted(plt_map.items()):
    cs = callers[va]
    print(f'  {nm} ({va:#x}): {len(cs)} callers -> {[(hex(a), op) for a, op in cs[:20]]}')
