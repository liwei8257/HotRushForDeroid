#!/usr/bin/env python3
"""Complete audit of NVN2Memory pools (Allocate, Free, SubAlloc, GetBufferAddress, flags)
+ boot10_openworld_oom.log / boot10b.log placed-pool & image breakdown
+ RVT / Top-8 Open World image CVar investigation.
"""
import re, sys
from collections import Counter, defaultdict
from pathlib import Path
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

REPO = Path(r"d:\playground\swap2-hotwheels\Swap2-Native")
NUP_PATH = r"C:\Users\new\Desktop\playground\hot\HOT WHEELS INFINITE RUSH [0400DBB02626E000](v1.0.9)(10 DLC).nup"
LOG10 = Path(r"d:\playground\swap2-hotwheels\work\device\boot10_openworld_oom.log")
LOG10B = Path(r"d:\playground\swap2-hotwheels\work\device\boot10b.log")

sys.path.insert(0, str(REPO / "dm/tools"))
import nup, nso

def analyze_logs():
    for label, path in [("boot10_openworld_oom.log", LOG10), ("boot10b.log", LOG10B)]:
        if not path.exists():
            print(f"=== {label}: NOT FOUND ===")
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        lines = text.splitlines()
        print(f"\n================ {label} ({len(lines)} lines) ================")
        # 1. shader-code pool summary lines & file-backed pool summary lines
        for ln in lines:
            if any(k in ln for k in [
                "shader-code pools at present",
                "file-backed pools at present",
                "pool-place",
                "placed pools",
                "RAM pressure",
                "VMA ",
                "DMA-BUF",
                "unswappable",
                "GPU mem",
                "vk-mem",
                "top images",
                "dedicated images",
            ]):
                print("  " + ln[-240:])
        # 2. Parse individual shader-code pool first-use lines
        sc_reasons = Counter()
        sc_mib = defaultdict(float)
        sc_sizes = Counter()
        # [nvn] shader-code pool 0x...+<N> MiB (flags 0x64, Initialize ...): first <kind> at ...
        re_sc = re.compile(r"shader-code pool (0x[0-9a-f]+)\+([0-9.]+) MiB \(flags (0x[0-9a-f]+),.*?\): first ([^:]+?) at .*?: (.*)")
        for ln in lines:
            m = re_sc.search(ln)
            if m:
                addr, mib, fl, kind, action = m.group(1), float(m.group(2)), m.group(3), m.group(4), m.group(5)
                sc_reasons[(fl, kind, action)] += 1
                sc_mib[(fl, kind, action)] += mib
                sc_sizes[round(mib, 1)] += 1
        if sc_reasons:
            print("  -- shader-code pool first-use counts --")
            for k, cnt in sc_reasons.most_common(20):
                print(f"    {cnt:4d} pools ({sc_mib[k]:7.1f} MiB): flags={k[0]} kind={k[1]} -> {k[2]}")
            print(f"  -- shader-code pool size distribution (top 15): {sc_sizes.most_common(15)}")

        # 3. Parse mtl_pool_need / mtl_pool_place / pool placed lines
        place_lines = [ln for ln in lines if any(k in ln for k in [
            "placed for", "pool_need", "pool_place", "a texture in a shader-code pool",
            "the pool's address", "a command naming", "a linear texture", "a buffer texture",
            "a texture's address", "placed pools", "largest pools", "pool summary"
        ])]
        print(f"  -- matching place/pool lines: {len(place_lines)} (showing last 40 unique patterns / lines) --")
        reason_cnt = Counter()
        for ln in place_lines:
            for r in [
                "a texture in a shader-code pool",
                "the pool's address",
                "a command naming an address in a shader-code pool",
                "a linear texture",
                "a buffer texture",
                "a texture's address",
            ]:
                if r in ln:
                    reason_cnt[r] += 1
        if reason_cnt:
            print("  -- reason hits:", dict(reason_cnt))
        # Print the last big memory dump block (around "placed pools" or "largest")
        for i, ln in enumerate(lines):
            if "placed" in ln.lower() and ("mib" in ln.lower() or "mb" in ln.lower()):
                print(f"  [L{i+1}] {ln[-220:]}")

def analyze_main():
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

    # 1. Check NVN function pointer names in rodata/main for GetTextureAddress, MemoryPoolFinalize, etc.
    print("\n=== NVN API strings in rodata ===")
    for pat in [b"nvnTextureGetTextureAddress", b"nvnMemoryPoolFinalize", b"nvnMemoryPoolGetBufferAddress", b"nvnMemoryPoolInitialize"]:
        idx = rodata.find(pat)
        print(f"  {pat.decode()}: {'FOUND @ ' + hex(rodata_off + idx) if idx >= 0 else 'NOT FOUND'}")

    # 2. Disassemble FNVN2Memory::Allocate (0x13ba4b8..0x13ba6a0)
    dis(0x13ba4b8, 0x13ba6a0, "FNVN2Memory::Allocate")

    # 3. Disassemble sub-allocator chunk alloc (0x13d0200..0x13d04f0)
    dis(0x13d0200, 0x13d04f0, "SubAllocator Chunk Init / Alloc")

    # 4. Find ALL callers of 0x13ba4b8 (bl #0x13ba4b8) in NVN2RHI (0x13b0000..0x1425000)
    print("\n=== ALL CALLERS OF FNVN2Memory::Allocate (0x13ba4b8) ===")
    insns = list(md.disasm(text[0x13b0000:0x1425000], 0x13b0000))
    for i, ins in enumerate(insns):
        if ins.mnemonic in ("bl", "b") and ins.op_str == "#0x13ba4b8":
            ctx = " | ".join(f"{insns[j].address:#x}:{insns[j].mnemonic} {insns[j].op_str}" for j in range(max(0, i-6), i+1))
            print(f"  {ins.address:#x}: {ctx}")

    # 5. Find ALL callers of 0x13d0010 (nvnMemoryPoolInitialize wrapper) and search for nvnMemoryPoolFinalize
    print("\n=== ALL CALLERS OF 0x13d0010 (nvnMemoryPoolInitialize wrapper) ===")
    for i, ins in enumerate(insns):
        if ins.mnemonic in ("bl", "b") and ins.op_str == "#0x13d0010":
            ctx = " | ".join(f"{insns[j].address:#x}:{insns[j].mnemonic} {insns[j].op_str}" for j in range(max(0, i-5), i+1))
            print(f"  {ins.address:#x}: {ctx}")

    # 6. Disassemble FNVN2Memory::Free — find callers around 0x13ba6a0..0x13ba900 or 0x13d0050..0x13d0200
    dis(0x13ba6a0, 0x13ba860, "After Allocate (Free?)")
    dis(0x13d0010, 0x13d0160, "nvnMemoryPoolInitialize wrapper & neighbors")

    # 7. Disassemble FNVN2Texture allocation + ZCull (0x13e2d10..0x13e3100)
    dis(0x13e2d10, 0x13e3100, "FNVN2Texture pool select + Allocate + ZCull")

    # 8. Check CVars in rodata related to VirtualTexture / RVT / ReflectionCapture / 4096 heightmap
    print("\n=== Selected UE5 CVar strings in main rodata ===")
    for kw in [b"r.VT.PoolSizeScale", b"r.VT.FixedPoolSize", b"r.VT.PoolAutoGrow", b"r.VirtualTexture", b"r.ReflectionCaptureResolution", b"r.Shadow.Virtual", b"r.Heightfield", b"r.Landscape", b"r.Water"]:
        hits = []
        pos = 0
        while len(hits) < 12:
            idx = rodata.find(kw, pos)
            if idx < 0: break
            # extract printable string
            s = idx
            while s > 0 and 0x20 <= rodata[s-1] < 0x7f: s -= 1
            e = idx + len(kw)
            while e < len(rodata) and 0x20 <= rodata[e] < 0x7f: e += 1
            st = rodata[s:e].decode("ascii", errors="ignore")
            if st not in hits and len(st) < 80:
                hits.append(st)
            pos = idx + len(kw)
        print(f"  {kw.decode()}: {hits}")

if __name__ == "__main__":
    analyze_logs()
    analyze_main()
