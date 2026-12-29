#!/usr/bin/env python3
"""Parse boot9.log texture lines + find exact callers of NVN texture upload/layout/device-flag functions in main NSO."""
import struct
import sys
from pathlib import Path
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

REPO = Path(r"d:\playground\swap2-hotwheels\Swap2-Native")
NUP_PATH = r"C:\Users\new\Desktop\playground\hot\HOT WHEELS INFINITE RUSH [0400DBB02626E000](v1.0.9)(10 DLC).nup"
BOOT9_LOG = Path(r"d:\playground\swap2-hotwheels\work\device\boot9.log")

sys.path.insert(0, str(REPO / "dm/tools"))
import nup
import nso

def check_boot9_log():
    print("=== BOOT9.LOG KEY TEXTURE / NVN LINES ===")
    kws = ("packaged texture", "WriteTexels", "CopyBuffer", "gob", "GOB", "0xa2", "soft texture",
           "re-uploaded", "tiled mip", "CPU-written", "Ounce", "device flag",
           "TextureBuilder", "sparse", "texture follow", "bands of its storage",
           "image cache", "bc alias", "zero-shared", "TEXINFO", "CopyTexture",
           "storage changed", "first use", "written by the CPU")
    with open(BOOT9_LOG, "r", encoding="utf-8", errors="replace") as f:
        for i, line in enumerate(f, 1):
            if "file-backed pools:" in line or "pool slot writes:" in line:
                continue
            if any(k in line for k in kws):
                print(f"L{i}: {line.rstrip()}")

def find_got_ldr_refs(text, t_off, target_addrs):
    """Find ADRP+LDR Xn, [Xd, #off] referencing any address in target_addrs."""
    by_page = {}
    for name, addr in target_addrs.items():
        by_page.setdefault(addr & ~0xFFF, {})[addr & 0xFFF] = (name, addr)
    hits = {name: [] for name in target_addrs}
    n = len(text)
    for off in range(0, n - 4, 4):
        w = struct.unpack_from("<I", text, off)[0]
        if (w & 0x9F000000) != 0x90000000:
            continue
        immlo = (w >> 29) & 3
        immhi = (w >> 5) & 0x7FFFF
        imm = (immhi << 2) | immlo
        if imm & 0x100000:
            imm -= 0x200000
        pc = t_off + off
        page = (pc & ~0xFFF) + (imm << 12)
        if page not in by_page:
            continue
        rd = w & 0x1F
        offs = by_page[page]
        for j in range(1, 6):
            if off + 4*j >= n:
                break
            w2 = struct.unpack_from("<I", text, off + 4*j)[0]
            # LDR Xt, [Xn, #pimm] (64-bit unsigned offset): (w2 & 0xFFC00000) == 0xF9400000
            if (w2 & 0xFFC00000) == 0xF9400000:
                rn = (w2 >> 5) & 0x1F
                pimm = ((w2 >> 10) & 0xFFF) * 8
                if rn == rd and pimm in offs:
                    name, _ = offs[pimm]
                    hits[name].append(pc)
                    break
            # ADD Xd, Xn, #imm12
            if (w2 & 0xFFC00000) == 0x91000000:
                rn = (w2 >> 5) & 0x1F
                imm12 = (w2 >> 10) & 0xFFF
                if rn == rd and imm12 in offs:
                    name, _ = offs[imm12]
                    hits[name].append(pc)
                    break
    return hits

def disasm_around(text, t_off, addr, before=12, after=16):
    md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
    start = max(0, addr - t_off - before * 4)
    end = min(len(text), addr - t_off + after * 4)
    for ins in md.disasm(text[start:end], t_off + start):
        mark = " <<<" if ins.address == addr else ""
        print(f"    {ins.address:#x}: {ins.mnemonic:8s} {ins.op_str}{mark}")

def main():
    check_boot9_log()

    n = nup.open_nup(NUP_PATH)
    exefs_node = n.node("base/exefs")
    exefs_files = {name: node for name, node in n.children(exefs_node)}
    raw = n.read(exefs_files["main"])
    mod = nso.load(raw, "main")
    (t_off, t_sz), (r_off, r_sz), (d_off, d_sz) = mod.segments
    text = bytes(mod.image[t_off:t_off + t_sz])
    ro = bytes(mod.image[r_off:r_off + r_sz])

    # Step 1: Parse the nvnLoadCProcs loader at 0x13c9000..0x13cd000 to get the EXACT GOT slot of every NVN proc!
    fn_names = [
        "nvnDeviceBuilderSetFlags",
        "nvnTextureBuilderSetPackagedTextureData",
        "nvnTextureBuilderSetPackagedTextureLayout",
        "nvnTextureBuilderSetFlags",
        "nvnTextureWriteTexels",
        "nvnTextureWriteTexelsStrided",
        "nvnCommandBufferCopyBufferToTexture",
        "nvnCommandBufferCopyTextureToTexture",
        "nvnCommandBufferCopyBufferToBuffer",
        "nvnCommandBufferSetCopyRowStride",
        "nvnCommandBufferSetCopyImageStride",
        "nvnMemoryPoolMapVirtual",
    ]
    str_addrs = {}
    for fn in fn_names:
        idx = ro.find(fn.encode("ascii") + b"\x00")
        if idx >= 0:
            str_addrs[fn] = r_off + idx

    # Find ADRP+ADD refs to str_addrs ONLY in the loader regions (0x13c8000..0x13ce000 and 0x7a25000..0x7a2b000)
    got_targets = {}
    for region_name, rlo, rhi in [("main_loader", 0x13c8000, 0x13ce000), ("sdk_loader", 0x7a25000, 0x7a2b000)]:
        md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
        insns = list(md.disasm(text[rlo:rhi], rlo))
        # Pattern:
        #   adrp x8, #got_page
        #   adrp x1, #str_page
        #   add  x1, x1, #str_off
        #   ldr  x8, [x8, #got_off]
        #   str  x0, [x8] (previous result!)
        #   mov  x0, x20
        #   blr  x19
        #   adrp x8, #next_got_page
        #   ...
        #   ldr  x8, [x8, #next_got_off]
        #   str  x0, [x8] (THIS result!)
        for idx, ins in enumerate(insns):
            if ins.mnemonic == "adrp" and ins.op_str.startswith("x1, ") and idx + 1 < len(insns):
                ins2 = insns[idx + 1]
                if ins2.mnemonic == "add" and ins2.op_str.startswith("x1, x1, #"):
                    s_page = int(ins.op_str.split("#")[1], 16)
                    s_off = int(ins2.op_str.split("#")[1], 16)
                    s_addr = s_page + s_off
                    for fn, sa in str_addrs.items():
                        if sa == s_addr:
                            # Result of blr x19 (at idx+5) is stored via adrp x8 at idx+6, ldr x8 at idx+9, str x0 at idx+10
                            # Wait: let's look forward up to 12 insns for blr, then next adrp x8 + ldr x8, [x8, #off] + str x0, [x8]
                            for k in range(idx + 2, min(len(insns) - 4, idx + 16)):
                                if insns[k].mnemonic == "blr":
                                    # Find next adrp x8 and ldr x8
                                    g_page = None
                                    for m in range(k + 1, min(len(insns), k + 8)):
                                        if insns[m].mnemonic == "adrp" and insns[m].op_str.startswith("x8, "):
                                            g_page = int(insns[m].op_str.split("#")[1], 16)
                                        elif g_page is not None and insns[m].mnemonic == "ldr" and insns[m].op_str.startswith("x8, [x8, #"):
                                            g_off = int(insns[m].op_str.split("#")[1].rstrip("]"), 16)
                                            got_targets[f"{region_name}:{fn}"] = g_page + g_off
                                            break
                                    break

    print("\n=== RESOLVED NVN GOT SLOTS ===")
    for k, v in sorted(got_targets.items()):
        print(f"  {k:55s} = {v:#x}")

    # Step 2: Find all code references in main to the main_loader GOT slots!
    main_gots = {k: v for k, v in got_targets.items() if k.startswith("main_loader:")}
    refs = find_got_ldr_refs(text, t_off, main_gots)
    print("\n=== CALLERS IN MAIN ===")
    for k, addrs in sorted(refs.items()):
        # Exclude the loader itself
        callers = [a for a in addrs if not (0x13c8000 <= a < 0x13ce000)]
        print(f"\n[{k}] ({len(callers)} callers):")
        for c in callers[:6]:
            print(f"  caller @ {c:#x}:")
            disasm_around(text, t_off, c, before=12, after=12)

if __name__ == "__main__":
    main()
