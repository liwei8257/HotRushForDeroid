import re, collections, pathlib

dev = pathlib.Path(r'd:\playground\swap2-hotwheels\work\device')
p8 = (dev / 'boot8b_probe.log').read_text(encoding='utf-8', errors='replace').splitlines()

print('=== FULL EXAMPLE LINES ===')
seen_ex = set()
for i, l in enumerate(p8):
    for s in ('serial 9817 ', 'serial 1809 '):
        if s in l and s not in seen_ex:
            seen_ex.add(s)
            print(f'[{s.strip()}] L{i+1}: {l}')
            for j in range(i-1, max(-1, i-30), -1):
                if re.search(r'draw \d+: vs ', p8[j]):
                    print(f'   DRAW L{j+1}: {p8[j]}')
                    break

draw_re = re.compile(r'draw (\d+): vs ([0-9a-f]+) fs ([0-9a-f]+) .*? into \[([^\]]*)\]')
tex_re = re.compile(
    r'draw (\d+):\s+stage (\d+) binding (\d+) texture ID (\d+).*?'
    r'serial (\d+) target (\d+) format (0x[0-9a-f]+) (\d+x\d+x\d+) levels (\d+) flags (0x[0-9a-f]+|\d+);'
    r'\s*view target (-?\d+) layers ([^;]+); (.*)'
)

draws = {}
cur_draw = None
max_draw_seen = -1

gbuf_tex = {}
ui_tex = {}
other_tex = {}

for l in p8:
    m = draw_re.search(l)
    if m:
        dnum = int(m.group(1))
        if dnum < max_draw_seen and max_draw_seen > 150:
            break
        max_draw_seen = dnum
        cur_draw = (dnum, m.group(2), m.group(3), m.group(4))
        draws[dnum] = cur_draw
        continue
    mt = tex_re.search(l)
    if mt and cur_draw is not None:
        dnum = int(mt.group(1))
        if dnum != cur_draw[0]:
            continue
        ser = int(mt.group(5))
        info = {
            'serial': ser,
            'target': int(mt.group(6)),
            'format': mt.group(7),
            'dims': mt.group(8),
            'levels': int(mt.group(9)),
            'flags': mt.group(10),
            'view_target': int(mt.group(11)),
            'view_rest': mt.group(12).strip(),
            'img_info': mt.group(13).strip(),
            'draws': set(),
            'fs': set(),
            'rt': cur_draw[3][:60],
        }
        rt = cur_draw[3]
        if '7266 ' in rt and '7269 ' in rt:
            bucket = gbuf_tex
        elif dnum >= 170:
            bucket = ui_tex
        else:
            bucket = other_tex
        if ser not in bucket:
            bucket[ser] = info
        bucket[ser]['draws'].add(dnum)
        bucket[ser]['fs'].add(cur_draw[2])

print(f'\nParsed 1 full frame: {len(draws)} draws (0..{max_draw_seen})')

def summarize(name, bucket):
    print(f'\n================ {name} ({len(bucket)} unique textures) ================')
    non1x1 = [v for v in bucket.values() if v['dims'] != '1x1x1' and v['target'] != 10]
    tbufs = [v for v in bucket.values() if v['target'] == 10]
    dummies = [v for v in bucket.values() if v['dims'] == '1x1x1']
    print(f'  Total: {len(bucket)} | Non-1x1 2D/3D/Cube: {len(non1x1)} | Target-10 TBUFs: {len(tbufs)} | 1x1 dummies: {len(dummies)}')
    fmt_lv = collections.Counter(
        (v['format'], 'lv=1' if v['levels'] == 1 else 'lv>1', 'flg=' + v['flags'], 'tgt=' + str(v['target']))
        for v in non1x1
    )
    print('  Breakdown (format, levels, flags, target):')
    for k, c in fmt_lv.most_common():
        print(f'    {k}: {c}')
    print('  All non-1x1 textures (sorted by serial):')
    for v in sorted(non1x1, key=lambda x: x['serial']):
        dlist = sorted(v['draws'])
        dstr = f'{dlist[0]}..{dlist[-1]}({len(dlist)})' if len(dlist) > 1 else str(dlist[0])
        print(f"    ser={v['serial']:5d} fmt={v['format']:4s} {v['dims']:13s} lv={v['levels']:2d} flg={v['flags']:4s} tgt={v['target']} draws={dstr:14s} | {v['img_info']}")

summarize('3D BASEPASS / GBUFFER TEXTURES', gbuf_tex)
summarize('LATE / 2D UI TEXTURES (draw >= 170)', ui_tex)

print('\n=== DRAWS 155..END (shader + RT) ===')
for dnum in sorted(draws):
    if dnum >= 155:
        _, vs, fs, rt = draws[dnum]
        print(f'  draw {dnum:3d}: vs={vs} fs={fs} into [{rt}]')
