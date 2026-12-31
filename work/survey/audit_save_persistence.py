#!/usr/bin/env python3
"""Workstream 1 Part 9: Confirm PlayerProfile vtable+0x308, SaveGame subobject serialization, and offline save gate check."""
import struct
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

BIN_PATH = r"d:\playground\swap2-hotwheels\work\pack\android-pack\main.patched.bin"
with open(BIN_PATH, "rb") as f:
    data = f.read()

md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)

def u32(va): return struct.unpack_from("<I", data, va)[0]
def u64(va): return struct.unpack_from("<Q", data, va)[0]

def read_cstr(va, max_len=160):
    if not (0 < va < len(data)): return ""
    end = data.find(b"\x00", va, min(len(data), va + max_len))
    if end == -1: end = min(len(data), va + max_len)
    b = data[va:end]
    if not b or not all(32 <= c < 127 for c in b): return ""
    return b.decode("ascii")

def dis(va, count=45, title=""):
    print(f"\n=== {title} @ 0x{va:08x} ===")
    adrp = {}
    for insn in md.disasm(data[va:va + count * 4], va):
        note = ""
        if insn.mnemonic == "adrp":
            p = insn.op_str.split(",")
            adrp[p[0].strip()] = int(p[1].strip().lstrip("#"), 16)
        elif insn.mnemonic == "add" and "#" in insn.op_str:
            p = [x.strip() for x in insn.op_str.split(",")]
            if len(p) == 3 and p[1] in adrp:
                try:
                    tva = adrp[p[1]] + int(p[2].lstrip("#"), 0)
                    s = read_cstr(tva, 80)
                    if len(s) >= 2: note = f"  ; '{s}'"
                except ValueError: pass
        print(f"  0x{insn.address:08x}: {insn.bytes.hex():8s}  {insn.mnemonic:8s} {insn.op_str}{note}")

# 1. Find PlayerProfile ctor start (before 0x050861f0) and locate its vtable store
p = 0x050861f0
while p > 0x05085e00:
    if u32(p) == 0xd503237f:
        break
    p -= 4
print(f"PlayerProfile ctor prologue: 0x{p:08x}")
dis(p, 35, "PlayerProfile ctor start")

# 2. Disassemble 0x040637f8 (Serialize of UIgnitionSaveGame in mgvs_writer)
dis(0x040637f8, 45, "mgvs UIgnitionSaveGame::Serialize @ 0x040637f8")

# 3. Check 0x0214d394 (called after SetFirstRace) & 0x05600354 (GetPlayerProfile)
dis(0x0214d394, 20, "sub_214d394")
dis(0x05600354, 25, "GetPlayerProfile (0x05600354)")

# 4. Disassemble GameSpecificPlayerProfileSaveGame ctor / save trigger & FirstBootUnlockVehiclesFsmState
dis(0x040557d0, 35, "IgnitionSaveGameSystem::SaveGameToSlot exec @ 0x040557d0")
dis(0x050c2930, 30, "SaveGameFsmState::OnAsyncSaveDone exec @ 0x050c2930")

# 5. Check vtable+0x308 of PlayerProfile if found in ctor; also inspect 0x04064af0 (called after mgvs_writer in caller1)
dis(0x04064af0, 35, "mgvs_writer_caller1 -> 0x04064af0 (async file write?)")
# Also check 0x055c0b00 & 0x055c0ec4 (called in 0x52bd56c before SetFirstRace — remember Cut #6 note!)
dis(0x055c0b00, 25, "sub_55c0b00 (called in SkipFirstBoot path)")
