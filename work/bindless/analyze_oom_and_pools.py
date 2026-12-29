#!/usr/bin/env python3
"""1) Find where NVNmemoryPoolFlags (0x64 etc.) are set for each NVN2Memory pool type (0..3) in main NSO.
2) Parse work/device/boot10_openworld_oom.log for placed pool totals, file-backed pools, top-8 images, and OOM census.
"""
import re
import struct
import sys
from pathlib import Path
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

REPO = Path(r"d:\playground\swap2-hotwheels\Swap2-Native")
NUP_PATH = r"C:\Users\new\Desktop\playground\hot\HOT WHEELS INFINITE RUSH [0400DBB02626E000](v1.0.9)(10 DLC).nup"
OOM_LOG = Path(r"d:\playground\swap2-hotwheels\work\device\boot10_openworld_oom.log")

sys.path.insert(0, str(REPO / "dm/tools"))
import nup, nso

def analyze_oom_log():
    print("=== 1. BOOT10 OPEN WORLD OOM LOG SUMMARY ===")
    lines = OOM_LOG.read_text(encoding="utf-8", errors="replace").splitlines()
    print(f"Total lines: {len(lines)}")
    # Print key memory / census / pool / top-8 / shader-code / placement lines (last 100 matching or key ones)
    fb_pools = []
    placed_reasons = {}
    for i, ln in enumerate(lines, 1):
        m = re.search(r"file-backed pools: pool (0x[0-9a-f]+)\+([0-9.]+) MiB \(([^)]+)\)", ln)
        if m:
            fb_pools.append((i, m.group(1), float(m.group(2)), m.group(3)))
        if any(k in ln for k in (
            "memory census", "largest of", "memory: placed pools", "RAM saver", "image cache limit",
            "image cache pruned", "image cache over", "shader-code", "placed for", "placed by parts",
            "file-backed pools at present", "low-RAM", "soft textures", "large image", "Unreal",
            "OOM", "lmkd", "fps", "FPS", "MemoryPool"
        )):
            if "memory census allocator" not in ln or i > len(lines) - 250:
                pass
    # Print the last 80 lines of memory/census/largest/RAM saver/file-backed summary
    print("\n--- Key memory/census lines (last 60 matches) ---")
    hits = []
    for i, ln in enumerate(lines, 1):
        if any(k in ln for k in (
            "largest of", "memory: placed pools", "RAM saver:", "image cache limit",
            "image cache pruned", "image cache over", "file-backed pools at present",
            "memory census", "shader-code", "large image", "placed parts", "soft textures",
            "packaged textures:", "Unreal"
        )):
            hits.append((i, ln))
    for i, ln in hits[-50:]:
        print(f"L{i}: {ln}")

    print(f"\n--- File-backed pools logged ({len(fb_pools)} pools) ---")
    by_kind = {}
    for i, addr, mb, kind in fb_pools:
        by_kind.setdefault(kind, []).append(mb)
    for k, mbs in by_kind.items():
        print(f"  kind={k!r}: {len(mbs)} pools, sum={sum(mbs):.1f} MiB, sizes={[round(x,1) for x in mbs[:20]]}")

    print("\n--- Last 25 lines of boot10_openworld_oom.log ---")
    for i in range(max(0, len(lines) - 25), len(lines)):
        print(f"L{i+1}: {lines[i]}")

def analyze_pool_init():
    n = nup.open_nup(NUP_PATH)
    ex = {k: v for k, v in n.children(n.node("base/exefs"))}
    mod = nso.load(n.read(ex["main"]), "main")
    (t_off, t_sz), (r_off, r_sz), (d_off, d_sz) = mod.segments
    img = bytes(mod.image)
    text = img[t_off:t_off + t_sz]
    md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)

    # Check data at 0x9e817dc (the max sub-alloc threshold array per pool_type!)
    print("\n=== 2. THRESHOLD TABLE @ 0x9e817dc (per pool_type 0..5) ===")
    vals = struct.unpack_from("<8I", img, 0x9e817dc)
    print(f"  0x9e817dc: {[hex(v) for v in vals]}")

    # Check ALL places in NVN2Memory (0x13ba000..0x13d5000) that initialize allocator structs (writing flags at [alloc+4]!)
    # Look for function that creates FNVN2MemoryManager / calls 0x13d06d0 or initializes [x0+0x3258..0x32b0]
    print("\n=== 3. DISASM 0x13d09c0..0x13d0ba0 (NVN2MemoryManager init / refs 0xbd030e8!) ===")
    for ins in md.disasm(text[0x13d09c0:0x13d0ba0], 0x13d09c0):
        print(f"  {ins.address:#x}: {ins.mnemonic:8s} {ins.op_str}")

    # Search for immediate #0x64 (or #0x68 / #0x24 / #0x28 / #0x62 / #0x44 / #0x40) in NVN2RHI (0x13b8000..0x13d5000)!
    print("\n=== 4. MOV/ORR with NVN pool flag constants (0x64, 0x62, 0x68, 0x24, 0x28, 0x44, 0x40) in 0x13b8000..0x13d5000 ===")
    for ins in md.disasm(text[0x13b8000:0x13d5000], 0x13b8000):
        if ins.mnemonic in ("mov", "orr") and any(c in ins.op_str for c in ("#0x64", "#0x62", "#0x68", "#0x24", "#0x28", "#0x44", "#0x22", "#0x60")):
            # filter out small stack/struct offsets if obvious
            if ", #0x64" in ins.op_str or ", #0x62" in ins.op_str or ", #0x68" in ins.op_str or ", #0x44" in ins.op_str or ", #0x24" in ins.op_str or ", #0x28" in ins.op_str:
                print(f"  {ins.address:#x}: {ins.mnemonic:8s} {ins.op_str}")

    # Also check 0x13cf3a0..0x13cf800 (NVN2Manager init where memory pools / sub-allocators are constructed!)
    print("\n=== 5. SEARCH FOR 0x3258 / 0x3260 / 0x3298 / 0x32a8 IN 0x13c8000..0x13d5000 ===")
    for ins in md.disasm(text[0x13c8000:0x13d5000], 0x13c8000):
        if "#0x3258" in ins.op_str or "#0x3260" in ins.op_str or "#0x3298" in ins.op_str or "#0x32a8" in ins.op_str or "#0x32b0" in ins.op_str or "#0x3278" in ins.op_str:
            print(f"  {ins.address:#x}: {ins.mnemonic:8s} {ins.op_str}")

if __name__ == "__main__":
    analyze_oom_log()
    analyze_pool_init()
