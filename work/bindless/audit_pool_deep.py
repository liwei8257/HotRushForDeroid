#!/usr/bin/env python3
"""Deep audit:
1) Untruncated file-backed / shader-code pool summary lines in boot10_openworld_oom.log & boot10b.log.
2) Find nvnTextureGetTextureAddress & nvnMemoryPoolFinalize function pointer slots & all callers in NVN2RHI.
3) Disassemble FNVN2Memory::Free and FNVN2Texture pool-type selection (0x13e2c80..0x13e2ea4).
4) Inspect 0x13c42d8 & 0x13e3098 (the only other Type 0 callers) to see if they use gpu_addr.
5) Search UTF-16LE CVar names in main rodata + RomFS Engine.ini for RVT/Reflection/4096 R16_UINT/R16F!
"""
import re, sys
from pathlib import Path
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

REPO = Path(r"d:\playground\swap2-hotwheels\Swap2-Native")
NUP_PATH = r"C:\Users\new\Desktop\playground\hot\HOT WHEELS INFINITE RUSH [0400DBB02626E000](v1.0.9)(10 DLC).nup"
LOG10 = Path(r"d:\playground\swap2-hotwheels\work\device\boot10_openworld_oom.log")
LOG10B = Path(r"d:\playground\swap2-hotwheels\work\device\boot10b.log")

sys.path.insert(0, str(REPO / "dm/tools"))
import nup, nso

def show_log_summaries():
    for label, p in [("boot10_openworld_oom.log", LOG10), ("boot10b.log", LOG10B)]:
        print(f"\n=== {label}: shader-code & file-backed & RAM summaries ===")
        lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
        for i, ln in enumerate(lines, 1):
            if any(k in ln for k in [
                "file-backed pools at present",
                "shader-code pools at present",
                "shader-code pool ",
                "pool-place",
                "RAM pressure",
                "dedicated images",
                "largest images",
                "RSS ",
                "rss ",
                "lmkd",
                "top ",
                "images alive",
                "textures alive",
            ]):
                print(f"  [L{i}] {ln}")

def audit_main():
    n = nup.open_nup(NUP_PATH)
    ex = {k: v for k, v in n.children(n.node("base/exefs"))}
    mod = nso.load(n.read(ex["main"]), "main")
    text = bytes(mod.image[mod.segments[0][0]:mod.segments[0][0] + mod.segments[0][1]])
    rodata_off, rodata_sz = mod.segments[1][0], mod.segments[1][1]
    rodata = bytes(mod.image[rodata_off:rodata_off + rodata_sz])
    md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)

    def dis(start, end, title):
        print(f"\n=== {title} ({start:#x}..{end:#x}) ===")
        for ins in md.disasm(text[start:end], start):
            print(f"  {ins.address:#x}: {ins.mnemonic:8s} {ins.op_str}")

    # 1. Find where nvnTextureGetTextureAddress and nvnMemoryPoolFinalize are resolved via nvnDeviceGetProcAddress
    # Search for ADRP+ADD referencing string addresses 0x80ee764 (GetTextureAddress) and 0x7ace594 (MemoryPoolFinalize)
    targets = {
        "nvnTextureGetTextureAddress": 0x80ee764,
        "nvnMemoryPoolFinalize": 0x7ace594,
        "nvnMemoryPoolGetBufferAddress": 0x80ee67e,
        "nvnMemoryPoolInitialize": 0x7ace577,
    }
    print("\n=== Resolve sites for NVN APIs (scanning 0x1380000..0x1450000 & 0x7000000..0x7a00000) ===")
    # Also scan full text for adrp matching page of target
    import struct
    for name, addr in targets.items():
        page = addr & ~0xfff
        off = addr & 0xfff
        hits = []
        # Fast scan for ADRP pointing to page
        for pc in range(0, len(text) - 8, 4):
            w = struct.unpack_from("<I", text, pc)[0]
            if (w & 0x9f000000) == 0x90000000:
                immhi = (w >> 5) & 0x7ffff
                immlo = (w >> 29) & 0x3
                imm = (immhi << 2) | immlo
                if imm & (1 << 20):
                    imm -= (1 << 21)
                tpage = (pc & ~0xfff) + (imm << 12)
                if tpage == page:
                    # check next 4 insns for ADD with off
                    for k in range(1, 5):
                        if pc + 4*k >= len(text): break
                        w2 = struct.unpack_from("<I", text, pc + 4*k)[0]
                        if (w2 & 0xffc00000) == 0x91000000 and ((w2 >> 10) & 0xfff) == off:
                            hits.append(pc)
                            break
        print(f"  {name} ({addr:#x}): refs at {[hex(h) for h in hits]}")
        for h in hits[:4]:
            for ins in md.disasm(text[h:h+0x40], h):
                print(f"    {ins.address:#x}: {ins.mnemonic:8s} {ins.op_str}")

    # 2. Find FNVN2Memory::Free by searching for calls to nvnMemoryPoolFinalize or looking around 0x13d0500..0x13d0b00
    dis(0x13d0600, 0x13d0980, "SubAllocator / Memory Free area (0x13d0600..0x13d0980)")

    # 3. Disassemble FNVN2Texture pool selection (0x13e2c80..0x13e2ea4)
    dis(0x13e2c80, 0x13e2ea4, "FNVN2Texture pool selection")

    # 4. Disassemble 0x13c42a0..0x13c4330 (other w1=0 caller)
    dis(0x13c42a0, 0x13c4330, "Caller 0x13c42d8 (w1=0)")

    # 5. Disassemble 0x13bb6e8..0x13bb858 (Pool table init)
    dis(0x13bb6e8, 0x13bb858, "Pool table init (0x13bb6e8..0x13bb858)")

    # 6. Check UTF-16LE CVar strings in main rodata
    print("\n=== UE5 UTF-16LE CVar strings in main rodata ===")
    for kw in ["r.VT.PoolSize", "r.VT.PoolAutoGrow", "r.VT.Max", "r.VirtualTexture", "r.ReflectionCaptureResolution", "r.Shadow.Virtual", "r.Landscape", "r.Water"]:
        pat = kw.encode("utf-16-le")
        hits = []
        pos = 0
        while len(hits) < 15:
            idx = rodata.find(pat, pos)
            if idx < 0: break
            # expand UTF-16LE printable
            s = idx
            while s >= 2:
                ch = int.from_bytes(rodata[s-2:s], "little")
                if 0x20 <= ch < 0x7f: s -= 2
                else: break
            e = idx + len(pat)
            while e + 2 <= len(rodata):
                ch = int.from_bytes(rodata[e:e+2], "little")
                if 0x20 <= ch < 0x7f: e += 2
                else: break
            st = rodata[s:e].decode("utf-16-le", errors="ignore")
            if st not in hits and len(st) < 90:
                hits.append(st)
            pos = idx + len(pat)
        print(f"  {kw}: {hits}")

    # 7. Check RomFS for .ini files (or list top-level RomFS/pak)
    print("\n=== Searching base/romfs for .ini files ===")
    def walk(node, prefix=""):
        for name, child in n.children(node):
            full = f"{prefix}/{name}" if prefix else name
            if name.lower().endswith(".ini"):
                print("  ROMFS INI:", full)
            if hasattr(child, "children") or n.is_dir(child):
                pass
    try:
        rnode = n.node("base/romfs")
        stack = [(rnode, "")]
        while stack:
            nd, pref = stack.pop()
            for name, ch in n.children(nd):
                full = f"{pref}/{name}" if pref else name
                if name.lower().endswith(".ini"):
                    print("  INI:", full)
                try:
                    sub = n.children(ch)
                    if sub:
                        stack.append((ch, full))
                except Exception:
                    pass
    except Exception as e:
        print("  romfs walk err:", e)

if __name__ == "__main__":
    show_log_summaries()
    audit_main()
