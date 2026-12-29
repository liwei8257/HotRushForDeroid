#!/usr/bin/env python3
"""Verify Switch 2 vs X1 vs Linear block spatial coherence on boot9b_ser10026.bin (512x256 BC7_SRGB lv=10 skybox)."""
from pathlib import Path

RAW = Path(r"d:\playground\swap2-hotwheels\work\device\boot9b_ser10026.bin").read_bytes()
print(f"Loaded boot9b_ser10026.bin: {len(RAW):#x} bytes (expected 0x2b600)")

def deswizzle_lv0(buf, switch2, tileH):
    # 512x256 BC7: 128x64 blocks, 16 bpb -> row_bytes = 2048, rows = 64
    row_bytes, rows = 2048, 64
    kox = (0, 64, 256, 320) if switch2 else (0, 32, 256, 288)
    koy = (0, 16, 32, 48, 128, 144, 160, 176) if switch2 else (0, 16, 64, 80, 128, 144, 192, 208)
    bh = 1 << tileH
    block = 512 * bh
    gobs_x = row_bytes // 64
    out = []
    for y in range(rows):
        p = (y >> (3 + tileH)) * gobs_x * block + ((y & (8 * bh - 1)) >> 3) * 512 + koy[y & 7]
        row = []
        for j in range(128):
            off = p + (j >> 2) * block + kox[j & 3]
            row.append(buf[off:off + 16])
        out.append(row)
    return out

def coherence_score(grid):
    """Count identical/similar adjacent 16-byte BC7 blocks horizontally and vertically (skybox has smooth sky bands!)."""
    same_h = same_v = mode_h = mode_v = 0
    for y in range(64):
        for x in range(128):
            b = grid[y][x]
            m = (b[0] & -b[0]).bit_length() - 1 if b[0] else -1
            if x + 1 < 128:
                b2 = grid[y][x + 1]
                if b == b2: same_h += 1
                m2 = (b2[0] & -b2[0]).bit_length() - 1 if b2[0] else -1
                if m == m2: mode_h += 1
            if y + 1 < 64:
                b2 = grid[y + 1][x]
                if b == b2: same_v += 1
                m2 = (b2[0] & -b2[0]).bit_length() - 1 if b2[0] else -1
                if m == m2: mode_v += 1
    return same_h, same_v, mode_h, mode_v

for name, sw2, th in [
    ("Switch2 tileH=3 (nvn_tex_layout)", True, 3),
    ("Switch2 tileH=2", True, 2),
    ("Switch2 tileH=1", True, 1),
    ("Switch2 tileH=0", True, 0),
    ("X1      tileH=3", False, 3),
]:
    g = deswizzle_lv0(RAW, sw2, th)
    sh, sv, mh, mv = coherence_score(g)
    print(f"  {name:34s}: exact_adj H={sh:4d} V={sv:4d} (sum={sh+sv:4d}) | same_mode H={mh:4d} V={mv:4d}")

# Linear check
lin = [[RAW[(y*128+x)*16:(y*128+x+1)*16] for x in range(128)] for y in range(64)]
sh, sv, mh, mv = coherence_score(lin)
print(f"  {'Linear (unswizzled)':34s}: exact_adj H={sh:4d} V={sv:4d} (sum={sh+sv:4d}) | same_mode H={mh:4d} V={mv:4d}")
