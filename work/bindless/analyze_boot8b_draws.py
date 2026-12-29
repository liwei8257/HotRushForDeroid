import re, collections

lines = open(r'd:\playground\swap2-hotwheels\work\device\boot8b_probe.log', encoding='utf-8', errors='replace').read().splitlines()

# Find first frame's draw 0..249
draws = {}
cur = None
for l in lines:
    m = re.search(r'\[vk\] draw (\d+): (.*)', l)
    if not m:
        continue
    d = int(m.group(1))
    body = m.group(2)
    if body.startswith('vs '):
        if d in draws:
            break  # second frame started
        draws[d] = [body]
        cur = d
    elif cur == d:
        draws[d].append(body)

print(f'Parsed first frame: {len(draws)} draws (max draw {max(draws) if draws else -1})')

# 1. Print summary of draws 130..165 (lighting, shadows, sky, translucency)
print('\n=== Draws 130..165 ===')
for d in range(130, min(166, max(draws)+1)):
    if d not in draws: continue
    print(f'  draw {d:3d}: {draws[d][0][:185]}')

# 2. Check ALL textures bound in draw 0..249 by NVN format
fmt_cnt = collections.Counter()
bc7_tex = {}
for d, ls in draws.items():
    fs_m = re.search(r'fs ([0-9a-f]{16})', ls[0])
    fs = fs_m.group(1) if fs_m else '?'
    for l in ls[1:]:
        m = re.search(r'serial (\d+) target (\d+) format (0x[0-9a-f]+) (\d+x\d+x\d+) levels (\d+) flags (0x[0-9a-f]+|0).*?(image (?:made|not made))', l)
        if m:
            ser, tgt, fmt, dim, lv, fl, st = m.groups()
            fmt_cnt[fmt] += 1
            if fmt in ('0x4d', '0x4e', '0x4f', '0x50', '0x44', '0x48', '0x41', '0x45', '0x4b'):
                if fmt in ('0x4d', '0x4e', '0x4f', '0x50'):
                    bc7_tex[ser] = (fmt, dim, lv, fl, st, fs, d)
print('\n=== Texture format counts across frame ===')
for k, v in fmt_cnt.most_common():
    print(f'  {k}: {v}')
print(f'\n=== ALL BC6H/BC7 (0x4d..0x50) textures bound in Garage frame ({len(bc7_tex)}) ===')
for ser, info in sorted(bc7_tex.items(), key=lambda x: int(x[0])):
    print(f'  serial {ser}: fmt={info[0]} {info[1]} lv={info[2]} fl={info[3]} {info[4]} (fs={info[5]} draw={info[6]})')

# 3. Check ALL draws of 4dd87ffbbbd7bc24 and 60ac2962f0c345b0 (especially shadow mask binding & cull/blend/stencil)
print('\n=== ALL draws of 4dd87ffbbbd7bc24, 60ac2962f0c345b0, 84fa5f2e55033f3b ===')
for d, ls in sorted(draws.items()):
    if any(k in ls[0] for k in ('4dd87ffbbbd7bc24', '60ac2962f0c345b0', '84fa5f2e55033f3b')):
        print(f'  draw {d}: {ls[0]}')
        for l in ls[1:]:
            if 'binding 265' in l or 'binding 266' in l or 'binding 263' in l or 'binding 258' in l or 'image not made' in l:
                print('    ', l[:180])
