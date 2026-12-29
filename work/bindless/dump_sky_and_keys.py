import json
idx = json.load(open(r'd:\playground\swap2-hotwheels\work\pack\shaders\lib\v-56169c5a249b\index.json', encoding='utf-8'))['shaders']
for k in ('60448baaf1107a8d', '733f2349d87798db', 'd2cb3ad9e2c8c50f', 'fd52f9038918908a', '55eb36da4bc1ac35', '10faf140f52e17c6'):
    sh = idx[k]
    print(f'=== {k} ({sh["stage"]} {sh["source"]}) fout={sh.get("fout")} notes={sh.get("notes")} ===')
    for b in sh['bindings']:
        print(' ', b['kind'], 'reg=', b['reg'], 'off=', b['off'], 'skind=', b['skind'], 'sreg=', b['sreg'], 'soff=', b['soff'], 'dim=', b['dim'])

# Also write exact list of 3,122 shaders with off > soff (same UBO)
swapped_keys = []
for k, sh in sorted(idx.items()):
    if any(b.get('kind') == 'tex_ubo' and b.get('skind') == 'samp_ubo' and b.get('reg') == b.get('sreg') and b.get('off') > b.get('soff') for b in sh.get('bindings', [])):
        swapped_keys.append(k)
out = r'd:\playground\swap2-hotwheels\work\bindless\swapped_3122_keys.txt'
open(out, 'w', encoding='utf-8').write('\n'.join(swapped_keys) + '\n')
print(f'\nWrote {len(swapped_keys)} keys to {out}')
