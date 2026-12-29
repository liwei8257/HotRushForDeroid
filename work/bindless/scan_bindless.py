import collections
import json
import os
import re
import struct
import subprocess
import sys

ROOT = r'd:\playground\swap2-hotwheels'
VDIR = os.path.join(ROOT, r'work\pack\shaders\lib\v-56169c5a249b')
RDIR = os.path.join(VDIR, 'results')
SMAP_P = os.path.join(ROOT, r'work\pack\shaders\shader_map.tsv')
OUT_DIR = os.path.join(ROOT, r'work\bindless')
os.makedirs(OUT_DIR, exist_ok=True)

smap = {}
for l in open(SMAP_P, encoding='utf-8'):
    c = l.strip().split('\t')
    if len(c) >= 4 and c[0].endswith('.bin'):
        smap[c[3]] = (c[0], int(c[1]), c[2], c[4] if len(c) > 4 else '')

hits = []
by_stage = collections.Counter()
by_msg = collections.Counter()
pat = re.compile(rb'Failed to find handle source[^"\x00\r\n]{0,120}')

for fn in os.listdir(RDIR):
    if not fn.endswith('.r'):
        continue
    data = open(os.path.join(RDIR, fn), 'rb').read()
    if b'Failed to find handle source' in data:
        k = fn[:-2]
        msgs = [m.decode('utf-8', 'replace') for m in pat.findall(data)]
        info = smap.get(k, ('?', -1, '?', ''))
        hits.append((k, info[0], info[1], info[2], len(msgs), sorted(set(msgs)), info[3]))
        by_stage[info[2]] += 1
        for m in msgs:
            by_msg[m] += 1

hits.sort(key=lambda x: (x[1], x[2]))
print(f'Total shaders with bindless failure: {len(hits)}')
print('By stage:', dict(by_stage))
print('By exact message:', dict(by_msg))

tsv_p = os.path.join(OUT_DIR, 'bindless_hits.tsv')
with open(tsv_p, 'w', encoding='utf-8') as f:
    for h in hits:
        f.write(f'{h[0]}\t{h[1]}\t{h[2]}\t{h[3]}\t{h[4]}\t{"; ".join(h[5])}\t{h[6]}\n')
print('Wrote:', tsv_p)

print('\n--- All CS hits ---')
for h in hits:
    if h[3] == 'compute':
        print(f'  {h[0]}  {h[1]}#{h[2]}  count={h[4]}  {h[5]}')

print('\n--- First 15 PS hits ---')
ps_hits = [h for h in hits if h[3] != 'compute']
for h in ps_hits[:15]:
    print(f'  {h[0]}  {h[1]}#{h[2]}  count={h[4]}  {h[5]}')
